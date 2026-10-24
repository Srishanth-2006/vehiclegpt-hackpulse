#!/bin/bash
cd "$(dirname "$0")"
export PYTHONWARNINGS=ignore
for m in qwen2.5:0.5b qwen2.5:1.5b; do
  python speed_eval.py $m selective --threads 2 > results/q_${m//[:.]/_}.log 2>&1
  cp results/speed_${m//:/_}_selective.json results/pi_review_${m//[:.]/_}.json
done
echo done > results/pi_review_done.flag
