#!/bin/bash
# Test a round-2 reader: bash run_test_v2.sh <short name, e.g. v2a> <ollama model name>
cd "$(dirname "$0")"
export USE_TF=0 TRANSFORMERS_NO_TF=1
n=$1; m=$2
python pip3_eval4.py set4_${n}gated --mode single --mentor $m --v2 --short > results/set4_${n}gated.log 2>&1
python pip3_eval4.py real_${n}gated --mode single --mentor $m --v2 --short --file real_test.json > results/real_${n}gated.log 2>&1
python pip3_eval4.py set4_${n}trust --mode single --mentor $m --v2 --short --trust > results/set4_${n}trust.log 2>&1
python pip3_eval4.py real_${n}trust --mode single --mentor $m --v2 --short --trust --file real_test.json > results/real_${n}trust.log 2>&1
python pip3_eval3.py ev3_${n}gated --mentor $m --v2 --short > results/ev3_${n}gated.log 2>&1
echo done > results/_test_${n}.flag
