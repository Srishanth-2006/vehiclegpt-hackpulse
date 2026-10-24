# Troubleshooting

Find your symptom, apply the fix, go back to the step you were on in `README_START_HERE.md`.
Convention: **[LAPTOP]** = PowerShell on your Windows laptop, **[PI]** = a terminal on the Pi (over SSH).

## 0. Wrong machine (the most common problem)

| You see | Meaning | Fix |
|---|---|---|
| `Set-ExecutionPolicy: command not found` | typed on the Pi | it belongs on the **laptop** |
| `sudo : The term 'sudo' is not recognized` | typed on the laptop | it belongs on the **Pi**: connect with SSH first |
| `scp` seems to hang at a `>` prompt | the command was typed on the Pi with a Windows path, and a trailing `\` made the shell wait for more | press **Ctrl+C**, type `exit` if you are on the Pi, and run `scp` from the **laptop** (no trailing `\` before the closing quote) |
| `tmux: command not found` | `tmux` is installed by `setup_on_pi.sh` | run setup first, or skip tmux |

## A. The Pi does not appear on Wi-Fi / hotspot

| Check | Fix |
|---|---|
| Hotspot is on **5 GHz** | Android: hotspot settings, AP band, **2.4 GHz**. iPhone: Personal Hotspot, **Maximize Compatibility** |
| Security is **WPA3** | Set the hotspot to **WPA2-Personal** |
| Hotspot switched itself off (idle timeout) | Disable "turn off hotspot automatically" and keep its settings screen open while the Pi boots |
| Wi-Fi **country** not set | Re-write the SD card with Imager and set country `IN` (README Part 1, step 4) |
| Name or password has spaces or odd characters | Use a simple name and a letters-and-digits password |
| Hotspot hidden | Make it visible (not hidden) |
| Imager settings were not saved | Re-write the SD card and check every field before pressing Write |

Quick test that the hotspot is visible: look for it on a second device. If no device can see it, the phone
is not broadcasting; toggle the hotspot, or restart the phone.

## B. The Pi is on Wi-Fi but the laptop cannot find it

| Symptom | Fix |
|---|---|
| `pi5.local` not found | Use the IP from the hotspot/router list: `.\2_connect_to_pi.ps1 -PiHost 192.168.x.x` |
| Host name differs from `pi5` | Pass your own: `-PiHost <hostname>.local -User <username>` |
| Right after a reboot | Wait 1-2 minutes; the Pi is still starting |
| Laptop is on a different network | Connect the laptop to the **same** Wi-Fi as the Pi |
| Phone hotspots can isolate devices | Use a home router or a laptop hotspot instead |
| Still nothing | Plug an **Ethernet cable** from the Pi to the router |

## C. SSH / scp problems

| Message | Fix |
|---|---|
| `ssh is not recognized` | Windows: Settings, Apps, Optional features, add **OpenSSH Client** |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | You re-wrote the card. **[LAPTOP]** `ssh-keygen -R pi5.local` (use your host name, and the IP if you used it), then connect again |
| `Permission denied` | Wrong password or user name. The user is what you typed in Imager |
| `Connection timed out` | The Pi is not on the network: see A and B |
| `running scripts is disabled on this system` | **[LAPTOP]** `Set-ExecutionPolicy -Scope Process Bypass`, then run the script again (this applies to that window only) |

## D. Setup on the Pi (`setup_on_pi.sh`)

| Symptom | Fix |
|---|---|
| `Could not resolve host` / download errors | The Pi has no internet. Check the Wi-Fi/hotspot has data; try again |
| Very slow download | Use home Wi-Fi or Ethernet for this step (2-3 GB) |
| `No space left on device` | Use a card of 16 GB or more; check with `df -h` |
| Stops partway | Run `bash setup_on_pi.sh` again |
| `ollama: command not found` after install | Close and reopen the SSH session, then continue |
| **Embedding model error**: `We couldn't connect to 'https://huggingface.co'`, `offline mode`, `Can't load the model for 'BAAI/bge-small-en-v1.5'` | The assistant runs the embedder offline, so it must be cached once. **[PI]** `cd ~/vehicle && source venv/bin/activate && HF_HUB_OFFLINE=0 python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-small-en-v1.5')"` . The current `setup_on_pi.sh` and `run_pi_tests.sh` do this for you; this only happens with an older bundle |

## E. Running the test (`run_pi_tests.sh`)

| Symptom | Fix |
|---|---|
| `throttled=0x...` is not `0x0` before starting | Reboot (`sudo reboot`), wait for it to cool, check `vcgencmd get_throttled` again. `0x80000` is a sticky "temperature limit was reached at some point" flag that only a reboot clears |
| Case shows exit code 137 / "Killed" | It did not fit in the 2 GB cap. That is a valid result; keep it and send the zip |
| `model not found` | `ollama pull qwen2.5:1.5b` and `ollama pull qwen2.5:0.5b` |
| `Connection refused` to port 11434 | Start the model server: `sudo systemctl start ollama` (or `ollama serve &`) |
| The SSH session closed mid-run | Run inside `tmux` (`tmux new -s pi`), reattach with `tmux attach -t pi` |
| Very slow first AI answer | Normal: the first call loads the model (about 15 s) |
| `taskset: command not found` | `sudo apt install -y util-linux` |
| **Peak RAM about 2.4 GB for the 0.5B or verify cases** | The model server keeps the previous case's model loaded for 15 minutes, so both were counted. Current scripts unload between cases and count only the model under test. For an old bundle: `ollama stop qwen2.5:1.5b; ollama stop qwen2.5:0.5b` before each run |
| Memory cap "does not apply" | `systemd-run MemoryMax` limits the Python test process only, not the Ollama service. The benchmark measures both and compares the sum with 2 GB |

## F. Getting the results back

| Symptom | Fix |
|---|---|
| `pi_results.zip: No such file` | The test did not finish. **[PI]** `ls ~/vehicle/pi_results.zip` and look at `~/vehicle/pi_results_*/run.log` |
| `scp` fails | Use the IP and your names: `.\3_get_results.ps1 -PiHost 192.168.x.x -User <username>` |
| Easier alternative | Copy the file to a USB stick on the Pi: `cp ~/vehicle/pi_results.zip /media/<user>/<stick-name>/` |

## G. Safety and housekeeping

- Shut the Pi down before unplugging: `sudo shutdown now`, wait until the green light stops flickering.
- The package contains **no passwords and no private keys**. The Wi-Fi password you typed in Imager is stored only
  on your SD card.
- Close the PowerShell windows when finished (`Set-ExecutionPolicy -Scope Process` ends with the window), and turn
  off the phone hotspot.
- To start from scratch, re-write the SD card with Imager (README Part 1).
