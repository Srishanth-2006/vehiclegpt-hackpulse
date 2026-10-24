#!/bin/bash
cd "$(dirname "$0")"
export PYTHONWARNINGS=ignore
python pi_benchmark.py --no-ai --out results/pc_noai.json > results/pc_noai.log 2>&1
python pi_benchmark.py --model qwen2.5:1.5b --threads 2 --out results/pc_1p5b.json > results/pc_1p5b.log 2>&1
echo done > results/pc_bench_done.flag
