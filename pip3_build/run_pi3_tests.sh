#!/usr/bin/env bash
# One command for the PIP3 measurement on the Raspberry Pi.
#
#   bash run_pi3_tests.sh            full run (about 40-70 minutes)
#   bash run_pi3_tests.sh --quick    60 questions per case (about 10-15 minutes)
#
# Cases (each pinned to 2 cores, and capped at 2 GB of RAM if the system allows it):
#   1_rules_only   the whole PIP3 without the reader model (word lists, rules, views, verified answers)
#   2_reader_v2b   the whole PIP3 with the fine-tuned 0.5B reader (the real configuration)
#   3_can_vcan     CAN frames over a virtual CAN interface (skipped if vcan0 does not exist)
# Results go to pi3_results_<date>/ and are zipped to pi3_results.zip: send that file back.
set -u
cd "$(dirname "$0")"
QUICK=0
for a in "$@"; do [ "$a" = "--quick" ] && QUICK=1; done
NQ=0; [ $QUICK -eq 1 ] && NQ=60

OUT="pi3_results_$(date +%Y%m%d_%H%M)"
mkdir -p "$OUT"
log() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$OUT/run.log"; }
[ -f venv/bin/activate ] && . venv/bin/activate
export PYTHONWARNINGS=ignore

{
  echo "== uname";        uname -a
  echo "== cpu";          grep -E "Model|model name|Hardware|CPU part" /proc/cpuinfo | sort -u
  echo "== memory";       free -h
  echo "== python";       python --version
  echo "== ollama";       (ollama --version 2>&1; ollama list 2>&1)
  echo "== temperature";  (vcgencmd measure_temp; vcgencmd get_throttled; vcgencmd measure_clock arm) 2>&1
  echo "== governor";     cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>&1
} > "$OUT/system.txt" 2>&1
[ "$(uname -m)" != "aarch64" ] && log "WARNING: not a 64-bit ARM system ($(uname -m)); results will not describe the Pi."

# the reader model must exist (setup_pi3.sh creates it from the GGUF file)
if ! ollama list 2>/dev/null | grep -q "vehicle-reader-v2b"; then
  log "ERROR: the reader model 'vehicle-reader-v2b' is not in Ollama. Run: bash setup_pi3.sh   (needs the pi3_model folder next to this one)"
  exit 2
fi

EMBED_CHECK='from sentence_transformers import SentenceTransformer as S; S("BAAI/bge-small-en-v1.5")'
if ! HF_HUB_OFFLINE=1 python -c "$EMBED_CHECK" >/dev/null 2>&1; then
  log "embedding model not cached yet: downloading it once (about 130 MB, needs internet)"
  HF_HUB_OFFLINE=0 python -c "$EMBED_CHECK" >> "$OUT/run.log" 2>&1 || { log "ERROR: could not download the embedding model."; exit 2; }
fi

unload_models() { command -v ollama >/dev/null 2>&1 || return 0; for m in $(ollama ps 2>/dev/null | awk 'NR>1 {print $1}'); do ollama stop "$m" >/dev/null 2>&1; done; sleep 2; }
cool_down() {
  command -v vcgencmd >/dev/null 2>&1 || return 0
  for _ in $(seq 1 60); do
    t=$(vcgencmd measure_temp 2>/dev/null | sed 's/[^0-9.]//g'); [ -z "$t" ] && return 0
    awk "BEGIN{exit !($t < 60)}" && return 0; sleep 5
  done
}
PIN=""; command -v taskset >/dev/null 2>&1 && PIN="taskset -c 0,1"
CAP=""
if command -v systemd-run >/dev/null 2>&1; then
  systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 true >/dev/null 2>&1 && CAP="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0"
fi
[ -z "$CAP" ] && log "note: could not set a 2 GB memory cap; peak memory is still reported and compared with 2 GB."
log "pinning: '${PIN:-none}'   memory cap: '${CAP:-none}'"

run_case() {   # name, then arguments for pi3_run.py
  name="$1"; shift
  unload_models; cool_down
  log "case: $name   (temp before: $(vcgencmd measure_temp 2>/dev/null))"
  $CAP $PIN python pi3_run.py "$@" --out "$OUT/$name.json" > "$OUT/$name.log" 2>&1
  rc=$?
  log "  finished with exit code $rc   (throttled: $(vcgencmd get_throttled 2>/dev/null))"
  [ $rc -ne 0 ] && log "  see $OUT/$name.log (exit 137 or 'Killed' means it did not fit in the memory cap)"
}
run_case 1_rules_only --reader none --threads 2 --questions "$NQ"
run_case 2_reader_v2b --reader vehicle-reader-v2b --threads 2 --questions "$NQ"

log "case: 3_can_vcan"
python pi_can_test.py > "$OUT/3_can_vcan.log" 2>&1; log "  exit $? : $(tail -n 1 "$OUT/3_can_vcan.log")"
log "running the wording and unit checks"
python tests_pip3.py > "$OUT/tests_pip3.log" 2>&1; log "  tests_pip3 exit $?"

{ echo "== after"; (vcgencmd measure_temp; vcgencmd get_throttled) 2>&1; } >> "$OUT/system.txt"
if command -v zip >/dev/null 2>&1; then zip -qr pi3_results.zip "$OUT"; else
  python - "$OUT" <<'PY'
import sys, zipfile, pathlib
d = pathlib.Path(sys.argv[1])
with zipfile.ZipFile("pi3_results.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in d.rglob("*"):
        z.write(p, p.as_posix())
PY
fi
log "done. Send back: pi3_results.zip"
