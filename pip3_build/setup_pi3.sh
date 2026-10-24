#!/usr/bin/env bash
# One-time setup for the PIP3 test on the Raspberry Pi (run after the earlier setup_on_pi.sh steps: venv, torch, Ollama).
#   bash setup_pi3.sh [path/to/pi3_model]     default: ../pi3_model or ./pi3_model
set -u
cd "$(dirname "$0")"
[ -f venv/bin/activate ] && . venv/bin/activate
pip install -r requirements_pi3.txt || { echo "pip install failed"; exit 1; }
M="${1:-}"
[ -z "$M" ] && for c in ./pi3_model ../pi3_model; do [ -f "$c/Modelfile" ] && M="$c" && break; done
[ -z "$M" ] && { echo "ERROR: cannot find the pi3_model folder (it holds Modelfile and v2b.q8.gguf). Pass its path as an argument."; exit 1; }
[ -f "$M/v2b.q8.gguf" ] || { echo "ERROR: $M/v2b.q8.gguf is missing"; exit 1; }
( cd "$M" && ollama create vehicle-reader-v2b -f Modelfile ) || { echo "ollama create failed"; exit 1; }
ollama list | grep vehicle-reader-v2b && echo "reader model ready"
echo "For the CAN test (optional, needs sudo):"
echo "  sudo modprobe vcan && sudo ip link add dev vcan0 type vcan && sudo ip link set up vcan0"
