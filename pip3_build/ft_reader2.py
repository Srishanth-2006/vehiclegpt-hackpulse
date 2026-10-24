"""LoRA fine-tune round 2 with CHECKPOINTS (resume by running the same command again).
  Run A (continue from v1):  python ft_reader2.py --name v2a --init models/v1/qwen05_ft_merged_safetensors --replay 700 --lr 1e-4 --steps 127 --threads 5
  Run B (from the base):     python ft_reader2.py --name v2b --init models/qwen05_hf --steps 210 --lr 2e-4 --threads 5
Data: data/train2.json (v1 rows + no_data seeds + MASSIVE/CLINC150/NHTSA). Run A trains on the NEW rows plus --replay random v1 rows,
so it does not forget. A checkpoint (adapter + optimizer + step) is written every --ckpt-every steps to models/<name>_ckpt/.
Output: models/<name>/ (merged safetensors), results/ft2_<name>_log.txt."""
import json
import os
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict  # noqa: E402
from safetensors.torch import load_file  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
SYSTEM = "Fill the car request form for the driver's message."
V1_ORIGINS = {"seed", "aug", "para", "para_aug"}


def arg(k, d=None, cast=str):
    return cast(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d


def target(r):
    return json.dumps({"topic": r["topic"], "sensor": r["sensor"], "statistic": r["stat"], "period": r["period"]})


def encode(tok, r):
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": f"Message: {r['text']}"}]
    p_ids = tok(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True), add_special_tokens=False)["input_ids"]
    t_ids = tok(target(r) + "<|im_end|>", add_special_tokens=False)["input_ids"]
    return p_ids + t_ids, [-100] * len(p_ids) + t_ids


def main():
    name, init = arg("--name"), HERE / arg("--init")
    steps, lr, replay = arg("--steps", 200, int), arg("--lr", 2e-4, float), arg("--replay", 0, int)
    every, bs = arg("--ckpt-every", 20, int), 16
    torch.set_num_threads(arg("--threads", 5, int))
    ckpt, out = HERE / "models" / f"{name}_ckpt", HERE / "models" / name
    ckpt.mkdir(parents=True, exist_ok=True)
    log = open(HERE / "results" / f"ft2_{name}_log.txt", "a", encoding="utf-8")

    def say(s):
        print(s, flush=True)
        log.write(s + "\n")
        log.flush()

    tok = AutoTokenizer.from_pretrained(init)
    model = get_peft_model(AutoModelForCausalLM.from_pretrained(init, dtype=torch.float32),
                           LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    rows = json.loads((HERE / "data" / "train2.json").read_text(encoding="utf-8"))
    seeds = sorted({r["seed"] for r in rows})
    hold = set(random.Random(7).sample(seeds, max(20, len(seeds) // 14)))        # monitoring split, by seed
    tr_rows = [r for r in rows if r["seed"] not in hold]
    if replay:                                                                   # run A: new rows + a sample of old ones
        old = [r for r in tr_rows if r["origin"] in V1_ORIGINS]
        new = [r for r in tr_rows if r["origin"] not in V1_ORIGINS]
        tr_rows = new + random.Random(11).sample(old, min(replay, len(old)))
    train = [encode(tok, r) for r in tr_rows]
    val = [encode(tok, r) for r in rows if r["seed"] in hold]
    n = len(train)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 10) * max(0.05, 1 - s / steps))
    step = 0
    state_f = ckpt / "state.pt"
    if state_f.exists():                                                         # resume
        st = torch.load(state_f, weights_only=False)
        set_peft_model_state_dict(model, load_file(str(ckpt / "adapter_model.safetensors")))
        opt.load_state_dict(st["opt"])
        sched.load_state_dict(st["sched"])
        step = st["step"]
        say(f"RESUMED from checkpoint at step {step}")
    say(f"{name}: train rows {n}, monitoring rows {len(val)}, steps {steps} (about {steps * bs / n:.2f} epochs), lr {lr}, init {init.name}")

    def batch(items):
        L = max(len(i[0]) for i in items)
        ids = torch.tensor([i[0] + [tok.pad_token_id] * (L - len(i[0])) for i in items])
        lab = torch.tensor([i[1] + [-100] * (L - len(i[1])) for i in items])
        att = torch.tensor([[1] * len(i[0]) + [0] * (L - len(i[0])) for i in items])
        return ids, att, lab

    def order(epoch):
        idx = list(range(n))
        random.Random(1234 + epoch).shuffle(idx)
        return idx

    model.train()
    t0, t_start = time.time(), step
    while step < steps:
        epoch, pos = divmod(step * bs, n)
        idx = order(epoch)[pos:pos + bs]
        if len(idx) < bs:
            idx += order(epoch + 1)[:bs - len(idx)]
        ids, att, lab = batch([train[i] for i in idx])
        loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        sched.step()
        opt.zero_grad()
        step += 1
        if step % 5 == 0:
            say(f"step {step}/{steps} loss {loss.item():.4f} {(time.time() - t0) / (step - t_start):.1f}s/step")
        if step % every == 0 or step == steps:
            model.save_pretrained(ckpt / "tmp_adapter")
            os.replace(ckpt / "tmp_adapter" / "adapter_model.safetensors", ckpt / "adapter_model.safetensors")
            torch.save({"opt": opt.state_dict(), "sched": sched.state_dict(), "step": step}, ckpt / "state_tmp.pt")
            os.replace(ckpt / "state_tmp.pt", state_f)
            say(f"checkpoint saved at step {step}")
    model.eval()
    vl = []
    with torch.no_grad():
        for i in range(0, len(val), 16):
            ids, att, lab = batch(val[i:i + 16])
            vl.append(model(input_ids=ids, attention_mask=att, labels=lab).loss.item())
    say(f"validation loss (held-out seeds) {sum(vl) / len(vl):.4f}")
    merged = model.merge_and_unload()
    out.mkdir(parents=True, exist_ok=True)
    merged.save_pretrained(out, safe_serialization=True)
    tok.save_pretrained(out)
    say(f"saved {out} in {(time.time() - t0) / 60:.1f} min this session")


main()
