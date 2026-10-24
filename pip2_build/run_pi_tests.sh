#!/usr/bin/env bash
# One command for the whole Raspberry Pi measurement.
#
#   bash run_pi_tests.sh            full run (about 35-50 minutes)
#   bash run_pi_tests.sh --quick    20 questions per case (about 10 minutes)
#   bash run_pi_tests.sh --with-tests   also run the trust and isolation checks
#
# Results go to pi_results_<date>/ and are zipped to pi_results.zip: send that file back.
# Every case is pinned to 2 cores (taskset) and, if the system allows it, capped at 2 GB of RAM.
set -u
cd "$(dirname "$0")"

QUICK=0; WITH_TESTS=0
for a in "$@"; do
  [ "$a" = "--quick" ] && QUICK=1
  [ "$a" = "--with-tests" ] && WITH_TESTS=1
done
NQ=0; [ $QUICK -eq 1 ] && NQ=20

OUT="pi_results_$(date +%Y%m%d_%H%M)"
mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/run.log"; }

[ -f venv/bin/activate ] && . venv/bin/activate
export PYTHONWARNINGS=ignore

# ------------------------------------------------------------------ 0. system facts
{
  echo "== uname";           uname -a
  echo "== cpu";             grep -E "Model|model name|Hardware|CPU part" /proc/cpuinfo | sort -u
  echo "== memory";          free -h
  echo "== python";          python --version
  echo "== ollama";          (ollama --version 2>&1; ollama list 2>&1)
  echo "== temperature";     (vcgencmd measure_temp; vcgencmd get_throttled; vcgencmd measure_clock arm) 2>&1
  echo "== cpu governor";    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>&1
} > "$OUT/system.txt" 2>&1
[ "$(uname -m)" != "aarch64" ] && log "WARNING: this is not a 64-bit ARM system ($(uname -m)); results will not describe the Pi."
command -v ollama >/dev/null 2>&1 || { log "ERROR: ollama is not installed; the AI cases will fail."; }

# ------------------------------------------------------------------ 0b. preflight: the embedding model must be cached
# (the assistant runs the embedder offline; without a cached copy every case would fail at start-up)
EMBED_CHECK='from sentence_transformers import SentenceTransformer as S; S("BAAI/bge-small-en-v1.5")'
if ! HF_HUB_OFFLINE=1 python -c "$EMBED_CHECK" >/dev/null 2>&1; then
  log "embedding model not cached yet: downloading it once (about 130 MB, needs internet)"
  if ! HF_HUB_OFFLINE=0 python -c "$EMBED_CHECK" >> "$OUT/run.log" 2>&1; then
    log "ERROR: could not download the embedding model. Connect the Pi to the internet and run this script again."
    exit 2
  fi
fi

# ------------------------------------------------------------------ helpers
unload_models() {   # the model server keeps a model for 15 minutes; unload so each case measures only its own model
  command -v ollama >/dev/null 2>&1 || return 0
  for m in $(ollama ps 2>/dev/null | awk 'NR>1 {print $1}'); do ollama stop "$m" >/dev/null 2>&1; done
  sleep 2
}
cool_down() {   # wait (max 5 min) until the SoC is below 60 C so every case starts from the same thermal state
  command -v vcgencmd >/dev/null 2>&1 || return 0
  for _ in $(seq 1 60); do
    t=$(vcgencmd measure_temp 2>/dev/null | sed 's/[^0-9.]//g')
    [ -z "$t" ] && return 0
    awk "BEGIN{exit !($t < 60)}" && return 0
    sleep 5
  done
}

PIN=""; command -v taskset >/dev/null 2>&1 && PIN="taskset -c 0,1"
CAP=""
if command -v systemd-run >/dev/null 2>&1; then
  if systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 true >/dev/null 2>&1; then
    CAP="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0"
  fi
fi
[ -z "$CAP" ] && log "note: could not set a 2 GB memory cap; peak memory is still reported and compared with 2 GB."
log "pinning: '${PIN:-none}'   memory cap: '${CAP:-none}'"

run_case() {   # name, env assignments (or "-"), then arguments for pi_benchmark.py
  name="$1"; envs="$2"; shift 2
  unload_models
  cool_down
  log "case: $name   (temp before: $(vcgencmd measure_temp 2>/dev/null))"
  if [ "$envs" = "-" ]; then
    $CAP $PIN python pi_benchmark.py "$@" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1
  else
    env $envs $CAP $PIN python pi_benchmark.py "$@" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1
  fi
  rc=$?
  log "  finished with exit code $rc   (throttled: $(vcgencmd get_throttled 2>/dev/null))"
  [ $rc -ne 0 ] && log "  see $OUT/$name.log (exit 137 or 'Killed' means it did not fit in the memory cap)"
}

# ------------------------------------------------------------------ 1. the cases
run_case 1_noai          -                         --no-ai --questions "$NQ"
run_case 2_qwen05_default -                        --model qwen2.5:0.5b --threads 2 --questions "$NQ"
run_case 3_qwen15_option  -                        --model qwen2.5:1.5b --threads 2 --questions "$NQ"   # needs about 3 GB with the OS
# the 0.5B is not used as a question reader (measured), so the reader modes are measured with the 1.5B only
run_case 4_verify_15      VEHICLE_NLU_MODE=verify  --model qwen2.5:1.5b --threads 2 --questions 20
run_case 5_slm_reads_15   VEHICLE_NLU_MODE=first   --model qwen2.5:1.5b --threads 2 --questions 20

# ------------------------------------------------------------------ 2. optional checks
if [ $WITH_TESTS -eq 1 ]; then
  log "running trust and isolation checks"
  python tests_trust.py     > "$OUT/tests_trust.log" 2>&1;     log "  tests_trust exit $?"
  python isolation_demo.py  > "$OUT/isolation_demo.log" 2>&1;  log "  isolation_demo exit $?"
fi

# ------------------------------------------------------------------ 3. pack
{ echo "== after"; (vcgencmd measure_temp; vcgencmd get_throttled) 2>&1; } >> "$OUT/system.txt"
if command -v zip >/dev/null 2>&1; then
  zip -qr pi_results.zip "$OUT"
else
  python - "$OUT" <<'PY'
import sys, zipfile, pathlib
d = pathlib.Path(sys.argv[1])
with zipfile.ZipFile("pi_results.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in d.rglob("*"):
        z.write(p, p.as_posix())
PY
fi
log "done. Send back: pi_results.zip"
