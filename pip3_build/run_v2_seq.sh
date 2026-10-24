#!/bin/bash
# Round-2 fine-tuning, run A then run B, 10 threads each. Safe to re-run after an interruption: both resume from their checkpoints.
cd "$(dirname "$0")"
export USE_TF=0 TRANSFORMERS_NO_TF=1
rm -f results/_v2_done.flag
[ -f models/v2a/model.safetensors ] || python ft_reader2.py --name v2a --init models/v1/qwen05_ft_merged_safetensors --replay 700 --lr 1e-4 --steps 127 --threads 10 >> results/ft2_v2a_stdout.log 2>&1
[ -f models/v2b/model.safetensors ] || python ft_reader2.py --name v2b --init models/qwen05_hf --steps 210 --lr 2e-4 --threads 10 >> results/ft2_v2b_stdout.log 2>&1
echo done > results/_v2_done.flag
