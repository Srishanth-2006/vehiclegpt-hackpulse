#!/bin/bash
cd "$(dirname "$0")"
for cap in 60 90 120; do
  VEHICLE_AI_TOKENS=$cap PYTHONWARNINGS=ignore python speed_eval.py qwen2.5:1.5b selective --threads 2 > results/cap_${cap}.log 2>&1
  cp results/speed_qwen2.5_1.5b_selective.json results/cap_${cap}.json
done
echo done > results/cap_done.flag
