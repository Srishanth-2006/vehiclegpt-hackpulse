# PIP3 on the Raspberry Pi: what to do

This tests the whole PIP3 (word lists, rules, views, the fine-tuned 0.5B reader, verified answers, plain wording) on the Pi.
It measures: speed per question, memory (against 2 GB), accuracy on about 330 questions, and CAN input on a virtual CAN bus.

## You need
- Raspberry Pi 4 or 5 with a 64-bit OS, Python 3.10+, and Ollama installed (the same setup as the earlier PIP2 test; if you did that one, the venv, torch and Ollama are already there).
- Both items from the `PIP3` folder: `pi3_bundle.zip` and the `pi3_model` folder (Modelfile + `v2b.q8.gguf`, 531 MB).

## Steps
```bash
mkdir -p ~/pip3 && cd ~/pip3
unzip pi3_bundle.zip                    # copy pi3_model/ next to the unzipped files first, so ~/pip3/pi3_model/ exists
python3 -m venv venv && . venv/bin/activate     # skip if you reuse the earlier venv (then just "pip install -r requirements_pi3.txt")
pip install torch --index-url https://download.pytorch.org/whl/cpu      # skip if torch is already installed
bash setup_pi3.sh                       # installs python-can and cantools, creates the Ollama model "vehicle-reader-v2b"
# optional, for the CAN case (needs sudo):
sudo modprobe vcan && sudo ip link add dev vcan0 type vcan && sudo ip link set up vcan0
bash run_pi3_tests.sh --quick           # about 10-15 minutes. Use no flag for the full run (40-70 minutes).
```
Send back `pi3_results.zip` (created in the same folder).

## What runs
| case | what it is |
|---|---|
| 1_rules_only | all of PIP3 without the reader model |
| 2_reader_v2b | all of PIP3 with the fine-tuned reader (the real configuration) |
| 3_can_vcan | stored telemetry sent as CAN frames over vcan0 and decoded again (skipped if vcan0 is missing) |
| tests_pip3 | the wording and unit checks |

Each case is pinned to 2 cores, and capped at 2 GB RAM when `systemd-run` allows it (otherwise peak memory is reported and compared with 2 GB).
If a case dies with "Killed" or exit 137, the reader plus the rest did not fit in 2 GB: that is a result, send it back anyway.

## Notes
- First run downloads the small embedding model (about 130 MB) once, so the Pi needs internet for that single step.
- Let the Pi cool down and use a proper power supply; the script records throttling so a slow run is explained.
- Nothing here contains the private signing key; the rulebook can be verified but not re-signed on the Pi.
