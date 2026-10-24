"""LoRA fine-tune of Qwen2.5-0.5B-Instruct to turn a driver message into the request form (topic, sensor, statistic, period).
  python ft_reader.py [--epochs 2] [--max-steps N]
Trains on data/train.json only (held-out questions were removed from it by build_train.py). CPU only.
Output: models/qwen05_ft (merged safetensors) + results/ft_log.txt."""
import json
import os
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
BASE = HERE / "models" / "qwen05_hf"
OUT = HERE / "models" / "qwen05_ft"
SYSTEM = "Fill the car request form for the driver's message."
torch.set_num_threads(int(os.environ.get("FT_THREADS", "10")))
random.seed(7)
torch.manual_seed(7)


def target(r):
    return json.dumps({"topic": r["topic"], "sensor": r["sensor"], "statistic": r["stat"], "period": r["period"]})


def encode(tok, r):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Message: {r['text']}"}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    t_ids = tok(target(r) + "<|im_end|>", add_special_tokens=False)["input_ids"]
    return p_ids + t_ids, [-100] * len(p_ids) + t_ids


def main():
    epochs = int(sys.argv[sys.argv.index("--epochs") + 1]) if "--epochs" in sys.argv else 2
    max_steps = int(sys.argv[sys.argv.index("--max-steps") + 1]) if "--max-steps" in sys.argv else 10 ** 9
    tok = AutoTokenizer.from_pretrained(BASE)
    model = AutoModelForCausalLM.from_pretrained(BASE, torch_dtype=torch.float32)
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    rows = json.loads((HERE / "data" / "train.json").read_text(encoding="utf-8"))
    seeds = sorted({r["seed"] for r in rows})
    hold = set(random.sample(seeds, max(10, len(seeds) // 12)))              # monitoring split, by seed (no leakage)
    train = [encode(tok, r) for r in rows if r["seed"] not in hold]
    val = [encode(tok, r) for r in rows if r["seed"] in hold]
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2e-4, weight_decay=0.0)
    bs = 16
    total = min(max_steps, epochs * ((len(train) + bs - 1) // bs))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 10) * max(0.05, 1 - s / total))

    def batch(items):
        L = max(len(i[0]) for i in items)
        ids = torch.tensor([i[0] + [tok.pad_token_id] * (L - len(i[0])) for i in items])
        lab = torch.tensor([i[1] + [-100] * (L - len(i[1])) for i in items])
        att = torch.tensor([[1] * len(i[0]) + [0] * (L - len(i[0])) for i in items])
        return ids, att, lab

    log = open(HERE / "results" / "ft_log.txt", "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        log.write(s + "\n")
        log.flush()

    say(f"train {len(train)} val {len(val)} total steps {total} bs {bs}")
    model.train()
    step, t0 = 0, time.time()
    while step < total:
        random.shuffle(train)
        for i in range(0, len(train), bs):
            if step >= total:
                break
            ids, att, lab = batch(train[i:i + bs])
            loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            step += 1
            if step % 10 == 0 or step == 5:
                say(f"step {step}/{total} loss {loss.item():.4f} {(time.time() - t0) / step:.1f}s/step")
    model.eval()
    with torch.no_grad():
        vl = []
        for i in range(0, len(val), 16):
            ids, att, lab = batch(val[i:i + 16])
            vl.append(model(input_ids=ids, attention_mask=att, labels=lab).loss.item())
    say(f"validation loss (held-out seeds) {sum(vl) / len(vl):.4f}")
    merged = model.merge_and_unload()
    OUT.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(OUT, safe_serialization=True)
    tok.save_pretrained(OUT)
    say(f"saved {OUT} in {(time.time() - t0) / 60:.1f} min")


main()
