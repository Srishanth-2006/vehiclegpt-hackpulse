# Raspberry Pi 5 test guide

Goal: measure on a real ARM board what the case study asks about: RAM, time to the first answer, time to the AI-written
answer, and whether 2 cores / 2 GB are enough. You run one command; I read the result file.

## How to read a Pi 5 result (important)
The brief names Cortex-A5x-class cores. The Pi 5 has Cortex-A76 cores at 2.4 GHz, roughly 2-3 times faster than an
A55. Pinned to 2 cores and capped at 2 GB, a Pi 5 result is a **best case**: "on a 2-core, 2 GB ARM Linux system
(Cortex-A76)". It will not be quoted as an A5x result; if it meets the targets with margin, the real board will be
slower but within reach, and if it fails here it will fail there.

> **Default model:** qwen2.5 0.5B with all answer checks (fits a 2 GB-class board). The 1.5B is optional and needs about 3 GB
> once the operating system is counted. See `PI_RESULTS_review.md`.

## 0. What you need
- Raspberry Pi 5 with **Raspberry Pi OS 64-bit** (check: `uname -m` prints `aarch64`).
- **Official 27 W power supply** (a weaker one makes the CPU throttle and the numbers meaningless).
- **Active cooler** or at least a heatsink and airflow (the run keeps the CPU busy for 30+ minutes).
- About 6 GB free disk and internet for the first install.
- Close the desktop and everything else; run over SSH if you can.

## 1. On this PC: the bundle
`pip2_build/pi_bundle.zip` is ready (code, rulebook, demo database, public key, this guide; no private key).
If you changed anything: `cd pip2_build && python make_pi_bundle.py`. Copy it to the Pi (USB stick or `scp`).

## 2. On the Pi: install (once)
Shortcut: `bash setup_on_pi.sh` does all of this section in one go. The manual commands are below.

```bash
mkdir -p ~/vehicle && cd ~/vehicle
unzip ~/pi_bundle.zip
sudo apt update && sudo apt install -y python3-venv python3-pip util-linux zip
python3 -m venv venv && source venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements_pi.txt
```
Install the model server and the two models yourself (the install script is the vendor's; read it first if you like):
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:1.5b
ollama pull qwen2.5:0.5b
```
Optional, steadier numbers (not required): `sudo cpupower frequency-set -g performance`.

## 3. Check the board is healthy
```bash
vcgencmd measure_temp     # start below ~55 C, otherwise wait
vcgencmd get_throttled    # must print throttled=0x0
free -h                   # note the total RAM (4 or 8 GB on a Pi 5)
```

## 4. Run everything
```bash
cd ~/vehicle && source venv/bin/activate
bash run_pi_tests.sh            # full run, 35-50 minutes
# or a quick first try:
bash run_pi_tests.sh --quick    # about 10 minutes
```
Optional extras: `bash run_pi_tests.sh --with-tests` also runs the trust and isolation checks.

What it does, case by case (each pinned to cores 0,1, memory capped at 2 GB when the system allows it, and started
after the board has cooled below 60 C):

| Case | What it measures |
|---|---|
| 1 no AI | the deterministic path: the answers that must be under 2 s |
| 2 qwen2.5:0.5b (default) | whole-system RAM, first-answer time, AI-rewrite time of the default model |
| 3 qwen2.5:1.5b (optional) | the larger model; needs about 3 GB with the operating system |
| 4 verify mode, 1.5b | cost of the model double-checking the matcher in the background |
| 5 model reads every question, 1.5b | cost if the model were the reader (the design you proposed) |

The 0.5b is not used as a question reader (measured: 26/36 and 13/20 correct against 33/36 and 18/20 for the 1.5b),
so cases 4 and 5 use the 1.5b.

If a case ends with exit code 137 / "Killed", it did not fit in 2 GB: that is itself the answer.

## 5. Send back
`pi_results.zip` (created next to the script). It contains one JSON per case, `system.txt` (CPU, RAM, temperature,
throttling flags) and `run.log`. Also tell me the Pi 5 RAM size (4 or 8 GB).

## What I will do with it
| Result | How I will describe it |
|---|---|
| First answers under 2 s, final AI answer within a few seconds, peak RAM under 2 GB | "meets the stated targets on Cortex-A76 pinned to 2 cores and 2 GB (a best case for A5x)" |
| Throttled during a case (`get_throttled` not 0x0) | I discard that case and ask for a rerun after cooling |
| 1.5B killed by the cap | "does not fit in 2 GB"; the 0.5B case then decides the model |
| Verify or SLM-reader too slow | keep them off; the matcher stays the reader |

## Manual commands (if you prefer them over the script)
```bash
taskset -c 0,1 python pi_benchmark.py --no-ai                           --out pi_noai.json
taskset -c 0,1 python pi_benchmark.py --model qwen2.5:0.5b --threads 2  --out pi_0p5b.json    # default model
taskset -c 0,1 python pi_benchmark.py --model qwen2.5:1.5b --threads 2  --out pi_1p5b.json    # optional
VEHICLE_NLU_MODE=verify taskset -c 0,1 python pi_benchmark.py --model qwen2.5:1.5b --threads 2 --questions 20 --out pi_verify.json
```

## Notes added after the first real run (2026-10-15)
These come from a real run on a Raspberry Pi 5 (see `PI_RESULTS_review.md`).

| Topic | Note |
|---|---|
| Embedding model | The assistant runs the embedder offline, so it must be cached once. `setup_on_pi.sh` now downloads it and `run_pi_tests.sh` checks for it before starting |
| Memory figures | Each case now counts only the model under test (the model server keeps a model for 15 minutes; the runner unloads it between cases). The figure covers our processes only: **add about 0.3-0.5 GB for the operating system** when comparing with a 2 GB board |
| Which computer? | Every block in `README_START_HERE.md` is labelled [LAPTOP] or [PI]; most past problems were commands typed on the wrong machine |
| User and host names | If you chose names other than `pi` / `pi5` in Imager, pass `-PiHost <host>.local -User <user>` to the laptop scripts |
| Throttle flag | `0x80000` means "the soft temperature limit was reached at some point" (sticky until reboot). Without a cooler the board reached 72-77 C; a cooler is recommended |
| Verify mode | Keeps the first answer at ~85 ms; the check arrives ~3.5 s later. "SLM reads every question" does not meet the 2 s target |
