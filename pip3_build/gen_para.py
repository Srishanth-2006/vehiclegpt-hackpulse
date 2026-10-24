"""Paraphrase the seed questions with a local model (qwen2.5:1.5b) for training-data variety. Background job; low CPU.
Output: pip3_build/data/para.json  [{"src","text","topic","style"}]. signal_lookup and unclear seeds are not paraphrased
(sensor labels could drift; vague text has no stable paraphrase)."""
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from train_seeds import SEEDS

OUT = Path(__file__).resolve().parent / "data"
OUT.mkdir(exist_ok=True)
STYLES = ["casual and slangy, the way a tired person talks, maybe one small typo",
          "longer and chatty: first a short remark about the situation, then the same request"]


def ask(text, style):
    prompt = (f"Rewrite this message that a driver says to a car assistant. Style: {style}. "
              f"Keep exactly the same request and meaning. Do not answer it. Output only the new message.\nMessage: {text}\nNew message:")
    body = {"model": "qwen2.5:1.5b", "prompt": prompt, "stream": False, "keep_alive": "30m",
            "options": {"temperature": 0.9, "num_predict": 60, "num_thread": 3, "num_ctx": 512}}
    req = urllib.request.Request("http://localhost:11434/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=120).read())["response"].strip().split("\n")[0].strip(' "')
    except Exception:
        return None
    return r if 8 <= len(r) <= 220 and not re.match(r"(?i)(sure|here|new message|rewrite)", r) else None


def main():
    jobs = [(t, topic, s) for topic, lines in SEEDS.items() if topic not in ("signal_lookup", "unclear")
            for t in lines for s in STYLES]
    rows = []
    with ThreadPoolExecutor(2) as ex:
        for (t, topic, s), r in zip(jobs, ex.map(lambda j: ask(j[0], j[2]), jobs)):
            if r:
                rows.append(dict(src=t, text=r, topic=topic, style=s[:6]))
            if len(rows) % 100 == 0 and rows:
                (OUT / "para.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    (OUT / "para.json").write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
    print("paraphrases", len(rows), "of", len(jobs))


if __name__ == "__main__":
    main()
