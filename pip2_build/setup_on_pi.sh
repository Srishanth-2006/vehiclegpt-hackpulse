#!/usr/bin/env bash
# Run ONCE on the Raspberry Pi, from the folder where pi_bundle.zip was unzipped:
#     bash setup_on_pi.sh
# It installs everything the test needs (about 2-3 GB of downloads, 10-25 minutes).
set -e
cd "$(dirname "$0")"

echo "== check: this must be a 64-bit ARM system"
ARCH="$(uname -m)"
echo "   architecture: $ARCH"
[ "$ARCH" = "aarch64" ] || echo "   WARNING: not aarch64. The test will run but will not describe the Raspberry Pi."
echo "   free disk here:"; df -h . | tail -1
echo "   memory:";          free -h | head -2

echo
echo "== 1/5 system packages"
sudo apt update
sudo apt install -y python3-venv python3-pip util-linux zip tmux

echo
echo "== 2/5 python environment"
python3 -m venv venv
# shellcheck disable=SC1091
. venv/bin/activate
pip install --upgrade pip

echo
echo "== 3/5 PyTorch (CPU build) and the project requirements (about 1 GB)"
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements_pi.txt

echo
echo "== 3b/5 embedding model BAAI/bge-small-en-v1.5 (about 130 MB)"
# the assistant forces offline mode for speed, so this one-off download is required
HF_HUB_OFFLINE=0 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5'); print('   embedding model cached')"
HF_HUB_OFFLINE=1 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5'); print('   embedding model loads offline: ok')"

echo
echo "== 4/5 model server (Ollama)"
if command -v ollama >/dev/null 2>&1; then
  echo "   already installed: $(ollama --version 2>&1 | head -1)"
else
  curl -fsSL https://ollama.com/install.sh | sh
fi

echo
echo "== 5/5 language models (about 1.5 GB)"
ollama pull qwen2.5:1.5b
ollama pull qwen2.5:0.5b

echo
echo "== quick self-check"
python -c "import torch, sentence_transformers, pandas, yaml, rank_bm25, psutil, cryptography; print('python packages: ok')"
vcgencmd measure_temp 2>/dev/null || true
vcgencmd get_throttled 2>/dev/null || true

echo
echo "Setup finished."
echo "Next:  bash run_pi_tests.sh --quick     (about 10 minutes)"
echo "       bash run_pi_tests.sh             (full run, 25-40 minutes)"
