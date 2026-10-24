#!/bin/bash
# Final test matrix for the verdict. Runs sequentially so timings are not distorted by each other.
cd "$(dirname "$0")"
export USE_TF=0 TRANSFORMERS_NO_TF=1
run() {  # name mentor extra-flags
  n=$1; m=$2; shift 2
  python pip3_eval4.py set4_$n --mode single --mentor $m "$@" > results/set4_$n.log 2>&1
  python pip3_eval4.py real_$n --mode single --mentor $m --file real_test.json "$@" > results/real_$n.log 2>&1
  python pip3_eval3.py ev3_$n --mentor $m "$@" > results/ev3_$n.log 2>&1
}
run nomentor none
run ftgated vehicle-reader05 --short
run fttrust vehicle-reader05 --short --trust
run q15gated qwen2.5:1.5b
echo done > results/_final.flag
