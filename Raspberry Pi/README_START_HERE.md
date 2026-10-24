# Raspberry Pi 5 test: step by step

This package lets you run a measurement of the vehicle assistant on a Raspberry Pi 5, from **any laptop**
(no screen or keyboard needed for the Pi). You will end up with one file, `pi_results.zip`, to send back.

**Time needed:** about 1 to 1.5 hours the first time (most of it is downloads and the test itself).

---

## Read this first: which computer does each command go on?

Most problems in earlier runs came from typing a command on the wrong machine. Every code block below is labelled.

| Label | Where to type it | How you can tell you are in the right place |
|---|---|---|
| **[LAPTOP]** | PowerShell on your Windows laptop | the prompt looks like `PS C:\Users\you>` |
| **[PI]** | the Pi, over SSH (or on its own screen) | the prompt looks like `raj@raj:~ $` (your user and host name) |

If you see `command not found` for `Set-ExecutionPolicy`, `scp ... C:\...` or similar, you are on the Pi
and the command belongs on the laptop. If you see `sudo : The term 'sudo' is not recognized`, you are on the
laptop and the command belongs on the Pi.

---

## What is in this package

| Item | What it is |
|---|---|
| `README_START_HERE.md` | this file |
| `TROUBLESHOOTING.md` | fixes for Wi-Fi, SSH, install and test problems |
| `pi_bundle.zip` | the code and data that goes onto the Pi (0.6 MB) |
| `laptop_scripts/1_send_to_pi.ps1` | copies the bundle to the Pi |
| `laptop_scripts/2_connect_to_pi.ps1` | opens a terminal on the Pi |
| `laptop_scripts/3_get_results.ps1` | brings the results back to the laptop |
| `PI_GUIDE.md` | the detailed technical guide (optional reading) |

## What you need

| Item | Notes |
|---|---|
| Raspberry Pi 5 | with its official **27 W USB-C power supply** (a weak charger makes the test invalid) |
| microSD card | 16 GB or more |
| Card reader or SD slot | to write the card from the laptop |
| A laptop | Windows 10/11 (the scripts are PowerShell). Mac/Linux commands are given too |
| Wi-Fi network | a phone hotspot or home Wi-Fi. **Home Wi-Fi or Ethernet is better** (downloads are 2-3 GB) |
| A cooler/fan (strongly recommended) | without one the board reached 72-77 C and set the "soft temperature limit" flag |

---

## Part 1: Prepare the SD card (on the laptop, 10 minutes)

1. Install **Raspberry Pi Imager** from https://www.raspberrypi.com/software/ .
2. Insert the microSD card into the laptop.
3. In Imager choose:
   - **Device:** Raspberry Pi 5
   - **OS:** Raspberry Pi OS (64-bit)
   - **Storage:** your microSD card (check the size: this card will be erased)
4. Click **Next**, then **Edit Settings** (gear icon) and fill in:

| Field | Enter |
|---|---|
| Hostname | `pi5` (any name you like; write it down) |
| Username | `pi` (any name you like; write it down) |
| Password | choose one and remember it |
| **Wi-Fi name (SSID)** | your Wi-Fi or hotspot name, exactly |
| **Wi-Fi password** | its password |
| **Wi-Fi country** | `IN` |
| **Services: Enable SSH** | on, "use password authentication" |

5. **Save**, then **Yes** to write. Wait until it says it has finished, then remove the card.

> **Your host name and user name are used everywhere below.** The examples say `pi5.local` and `pi`. If you chose
> other names (for example host `raj`, user `raj`), add `-PiHost raj.local -User raj` to every laptop script and
> use `raj@raj.local` in `ssh` and `scp`.

> If you use a **phone hotspot**: set it to **2.4 GHz**, security **WPA2**, a simple name (no spaces),
> and keep the hotspot settings screen open while the Pi starts.

## Part 2: Start the Pi (3 minutes)

1. Put the microSD card into the Pi (slot on the underside, contacts facing the board).
2. Turn your Wi-Fi/hotspot **on**.
3. Plug in the Pi's power. There is no power button.
4. Wait **3 minutes**. The green light flickers, then settles.
5. **Check it joined:** on the phone hotspot or router, open "connected devices". You should see your host name.
   Note its IP address (for example `192.168.43.25`).

## Part 3: Connect the laptop to the Pi (2 minutes)

1. Connect the **laptop to the same Wi-Fi** as the Pi.
2. Unzip this package somewhere easy (for example the Desktop).
3. Open **PowerShell** in the `laptop_scripts` folder (in File Explorer: click the address bar, type
   `powershell`, press Enter).
4. If PowerShell refuses to run scripts, run this once in that window **[LAPTOP]**:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

5. Test the connection **[LAPTOP]**:

```powershell
.\2_connect_to_pi.ps1                    # or: .\2_connect_to_pi.ps1 -PiHost raj.local -User raj
```

   - Type `yes` to the fingerprint question, then the Pi password.
   - You should see a prompt like `pi@pi5:~ $`. **That is the Pi.** Type `exit` to leave it.
   - If the name is not found, use the IP address: `.\2_connect_to_pi.ps1 -PiHost 192.168.43.25`
   - If it says `REMOTE HOST IDENTIFICATION HAS CHANGED` you re-wrote the card: run `ssh-keygen -R pi5.local`
     (use your host name) and try again.

## Part 4: Send the files to the Pi (1 minute)

**[LAPTOP]**, in the `laptop_scripts` folder:

```powershell
.\1_send_to_pi.ps1                         # add -PiHost / -User if you chose other names
```

## Part 5: Install on the Pi (10-25 minutes, once)

Open the Pi's terminal **[LAPTOP]**:

```powershell
.\2_connect_to_pi.ps1
```

Then, at the `pi@pi5:~ $` prompt **[PI]**:

```bash
mkdir -p ~/vehicle && cd ~/vehicle
unzip -o ~/pi_bundle.zip
bash setup_on_pi.sh
```

This installs Python packages, PyTorch, the embedding model, the model server and two small language models
(2-3 GB of downloads). It takes a while and prints its progress. When it ends it prints **"Setup finished."**

> If the connection drops during a long step, reconnect and run `bash setup_on_pi.sh` again: finished steps are
> quick to repeat. After setup has run once, `tmux` is installed: `tmux new -s pi` keeps a long job running even
> if the SSH window closes (reattach with `tmux attach -t pi`; detach with Ctrl+B then D).

## Part 6: Check the board, then run the test (10 to 40 minutes)

**[PI]**:

```bash
cd ~/vehicle && source venv/bin/activate
vcgencmd measure_temp          # start below about 55 C
vcgencmd get_throttled         # should print throttled=0x0
bash run_pi_tests.sh --quick   # first try, about 10 minutes
```

If the quick run worked, run the full one **[PI]**:

```bash
bash run_pi_tests.sh           # 35-50 minutes
```

Optional extras (security and isolation checks): `bash run_pi_tests.sh --with-tests`

What the script does by itself: checks the embedding model is available, unloads any language model left in
memory from the previous case (so each case measures only its own model), pins each case to 2 CPU cores, caps
memory at 2 GB for the test process, waits for the board to cool between cases, and records temperature and
throttling.

| Case | What it measures |
|---|---|
| 1 no AI | answers without the language model (must be under 2 s) |
| 2 qwen2.5 **0.5B** (the default model) | RAM and speed of the AI-written explanations |
| 3 qwen2.5 1.5B (optional) | the larger model; needs about 3 GB with the operating system |
| 4 verify mode, 1.5B | the model double-checks the matcher in the background |
| 5 model reads every question, 1.5B | cost if the model were the reader (does not meet the 2 s target) |

(The 0.5B is not used as a question reader: measured, it is clearly less accurate than the 1.5B at that job, so
cases 4 and 5 use the 1.5B.)

When it finishes it prints **"done. Send back: pi_results.zip"**.

## Part 7: Bring the results back (1 minute)

**[LAPTOP]**, in the `laptop_scripts` folder:

```powershell
.\3_get_results.ps1                        # add -PiHost / -User if you chose other names
```

`pi_results.zip` appears in this package folder. **Send that file back**, and also tell me:
1. the Pi 5's **RAM size** (4 GB or 8 GB),
2. whether you used a **cooler** and the **official power supply**.

## Part 8: Shut down safely

**[PI]**:

```bash
sudo shutdown now
```

Wait until the green light has stopped flickering (20-30 seconds), then unplug the power. Never pull the power while
the green light is flickering.

---

## Mac or Linux laptop instead of Windows

Run these in a normal terminal on the laptop (replace user and host with yours):

```bash
scp pi_bundle.zip pi@pi5.local:~/              # send
ssh pi@pi5.local                               # connect
scp pi@pi5.local:~/vehicle/pi_results.zip .    # get results
```

## How to read the result (so you know what it means)

| Result | Meaning |
|---|---|
| Common answers under 2 s | meets the speed target on this board |
| `ram_peak_mb` under 2048 | the assistant and the model together fit in 2 GB **on their own**. A real 2 GB board also has to run its operating system (about 0.3-0.5 GB), so leave that much room |
| The 1.5B case was "Killed" | the larger model does not fit in the 2 GB cap; the 0.5B default is the one to use |
| `throttled=0x0` | no under-voltage or heat limiting happened |
| `throttled=0x80000` | the board reached its soft temperature limit at some point; the speeds are still usable but a cooler is advised |
| Anything else in `throttled` | the numbers are invalid (weak power supply or heat); fix and rerun |

A Pi 5 has Cortex-A76 cores, which are faster than the Cortex-A5x of the brief. A pass here is a **best case**.
The result will be described that way, not as an A5x measurement.

If anything fails, open `TROUBLESHOOTING.md`.
