# Sony A1 (ILCE-1) open gate test kit — firmware 4.00

**UNTESTED. Nothing in this kit has run on an A1.** Every step was built from the A1's own firmware 4.00 files and checked in emulation
only. It is a test kit for people who accept that.

What it aims for: a true **3840 x 2560 (3:2) recording of the whole sensor** in XAVC HS 4K, XAVC S 4K and XAVC S-I 4K at 24p (23.98p), or
25p on a PAL camera, the live view shown at 3:2, and **C3 cycling an anamorphic de-squeeze preview** (3:2, 2:1, 2.25:1, 2.4:1).

Everything is written into the running camera's **memory** over USB. Nothing is written to the firmware or to the settings. A cold boot
(battery out for 10 seconds) returns the camera to stock.

## Read this first: what to expect

The A1 II has the same sensor. Its kit uses the same sensor step as this one, and on the one A1 II that ran it:

- every step applied cleanly and the sensor took the new window,
- the live view showed the picture moved up with an empty purple/black band at the bottom,
- the camera then restarted itself (and came back stock; no harm done).

The cause is not known yet. The A1's image processing side is an older generation than the A1 II's (its raw buffer is larger and it lacks
a resize override the A1 II has), so the A1 **may or may not** behave the same. That is why this kit puts two small diagnostic tests
before the full apply. **Please run `test5_bottom_band` first and report what you see**: that one answer decides the next step for both
cameras.

### First A1 result (test5, 2026-11-29)

test5 applied cleanly, then about 27 seconds after the camera left USB mode (when Movie started) the A1 **restarted itself** with the
same forced exception as the A1 II ("S-Ele Refresh ng"). The restart takes about 3 seconds and the tester did not notice it; because
every A1 power-on restores a saved boot snapshot, the camera came back completely stock, which looked as if switching to Movie had
cleared the patch. It had not. So test5's answer on the A1 is **B**: the extra rows do not arrive. There is no need to repeat test5.

**On the A1 a restart is easy to miss.** Watch the screen when you set Movie (an odd or black picture for a moment, then a normal one).
The closing read-only session now reads the camera's logs and prints `THE CAMERA RESTARTED BY ITSELF` with the reason when it happens.

### Second A1 batch, and the next test: the ladder (2026-11-29)

Your second batch (test5 four times, test0 twice) gave the same answer every time: **test5 restarts the camera as soon as the 4K movie
view starts** (with the switch already on Movie, right at the end of the USB session), while **test0 runs stably in 4K Movie with the
sensor at full height**. The patch is never cleared by the Still/Movie switch: it survives USB sessions and Still mode; only the restart
clears it.

So the sensor takes the full-height setting, but the rows below the usual 16:9 band never reach the camera core. One question is left
before choosing the next approach, and **`test6_ladder`** answers it:

- It runs test5's design with the picture taken **0, 16, 32, 64, 128 and 256 rows lower**, from the lowest up, and stops at the first restart.
- **Start from a cold boot with the switch on Movie** (XAVC HS 4K 24p, or 25p on PAL; SteadyShot OFF) and the cable in. For each rung the
  script writes in one connection, then asks you to **unplug, watch the screen for 15 seconds, and plug in again**; a read-only session
  then reads whether the camera restarted. A rung that ran cleanly is put back before the next one.
- **Rung 0 restarts** → the full-height setting itself stalls the camera, wherever the picture is taken. **A later rung restarts first** →
  it measures how many extra rows the sensor really sends. Both answers are useful; a restart is harmless.
- At the end it prints `LADDER RESULT` and saves `ladder_<time>.json` in `windows/camera_private`. Send that and the newest folders,
  and say what the screen showed at each rung. Not run on a camera yet.

## One USB connection, and the desktop window (2026-11-29, not run on an A1 yet)

- **One connection for the whole run.** Every write launcher now sends all its steps in **one** USB connection: plug in once and leave the cable in until the script says it is finished. The script starts with this kit's read-only check (the same program `check_readonly` runs) in that connection and writes nothing unless it says VERDICT READY, so a separate `check_readonly` run first is no longer needed. Each step is still the same pinned program, checked the same way, and the run stops at the first step that does not end in DONE or NOTHING TO DO. This way of running has worked on an A7 IV and an FX2; **it has not run on an A1 yet**. If a run stops at its second step saying the camera may not take a second program in one session, cold boot and run it again with `--replug` added (the old way: one connection per step, with an unplug and replug between, after a saved READY check).
- **The closing read-only session is now optional**: add `--movie-check` (or tick the box in the window or the app) to have it after an apply. Without it the script says what to do instead.
- **The tests still end with the closing read-only session** (their launchers pass `--movie-check`): on this camera a restart is quick and easy to miss, and that session reads the logs that show one.
- **The desktop window**: `windows/open_gate_window.cmd`, `macos/open_gate_window.command` and `linux/open_gate_window.sh` open a window with every write launcher as a button, the boxes *Replug between steps* and *Movie check after apply*, the extra options, Self-test and Dry run. It runs the same script as the launchers and asks its questions in dialogs; on macOS and Linux it asks for your password once per run. It needs a Python with Tk (python.org's installer has it). Not run with a camera yet; more in `desktop/README.md`.
- **Android app 0.3**: the same one connection; a *Replug between steps* box and a *Movie dump after apply* box.
- **App 0.6 (2026-11-29): USB fix.** The app now sends every USB write to the camera in pieces of 16 KB, as a PC does. Before, a phone often failed to send the larger programs (about 50 KB) in one go: the run stopped with "The write got no answer" and the camera dropped off USB (seen on an A7S III tester's phone). The camera receives exactly the same data, and the kit's files are unchanged. Not run on a phone yet.
- **App 0.4 (2026-11-29): new screen.** It scrolls at any text size, with *Setup* and *Log* tabs; *Self-test*, *Dry run*, *USB devices* and *Export logs* are under *Tools*; a run shows its last line, whether the camera is on USB and then the result in a bar at the bottom, and *Share zip* sends the exported logs from the phone. The buttons run the same steps as before.

## Requirements

- A1 with firmware **4.00** exactly (Menu, Setup, Version).
- A charged battery, a USB cable that carries data, a memory card in the camera.
- Camera: **USB Connection Mode = Mass Storage (MSC)**, the Still/Movie/S&Q switch on **Still**, mode dial on P, A, S or M, SteadyShot **Off**.
- Start from a cold boot (battery out for 10 seconds) that has not been in Movie since.

## Setup

| System | Do once | Launchers |
|---|---|---|
| Windows | `windows\setup.cmd` (Python 3.10+ and the libusb driver: it explains) | `windows\*.cmd` |
| macOS | `macos/setup.command` | `macos/*.command` |
| Linux | `linux/setup.sh` | `linux/*.sh` (live runs ask for your password: the card's USB driver has to be taken over) |
| Android | install `android/A1-OpenGate.apk`, connect the camera with a USB-C cable (phone as host) | buttons in the app |

Every launcher accepts `--dry-run` (shows what would be sent; sends nothing).

**Windows driver (once):** install the libusb-win32 driver for the camera with [Zadig](https://zadig.akeo.ie): Options, List All
Devices, pick the camera, choose libusb-win32, Replace Driver. The first run switches the camera to service mode, where it shows up as a
new device: install the driver for that one too, then run the step again.

**macOS:** each live run asks for your Mac password (it hands the camera's USB connection to the script). If macOS refuses to open a
`.command` file: System Settings, Privacy & Security, "Open Anyway".

If a run stops, it prints the reason and whether anything was sent. Two common ones: *the camera is in service mode but that device has
no libusb driver yet* (do the Zadig step for the new device and run again); *a libJit.so is already on the service partition* (a session
broke half-way: replug and run the same step with `--remove-only`).

## Order of work

1. **`check_readonly`**: reads only. It must end in `VERDICT READY`. (Since 2026-11-29 every write launcher also runs this check first in its own connection and writes nothing unless it says READY.)
2. **`test5_bottom_band`** (the important one). In Movie (XAVC HS 4K 24p), on a tripod, compare the **bottom edge** with the stock view:
   - **A)** a normal 16:9 picture framed about 9% **lower** than stock, no band, no restart: the sensor delivers its full height. Good news.
   - **B)** a purple/black band at the bottom (about 18% of the height) and/or a restart: only the 16:9 band's lines arrive.

   Stripes or a colour cast in the extra rows are possible and are not the question. Put back with `test5_putback` or a cold boot.
3. **`test6_ladder`** (after test5; cold boot, switch on **Movie**): see "the ladder" above.
   Optional: `test0_sensor_band` (only the sensor's window registers; the framing should move **up** about 9%), `test1_sensor_only`,
   `test2_real_rows_only`.
4. **`open_gate_apply`**: the full state, the read-only check and six steps in ONE USB connection (leave the cable in); with
   `--movie-check` (or the window's box) then one closing read-only session in Movie. Variants: `open_gate_apply_no_screen`, `open_gate_apply_real_rows` (the first scaler keeps
   all 2,880 rows), `open_gate_apply_no_meta` (MP4 headers left at 3840x2160).
5. `open_gate_putback` (or a cold boot) returns to stock. Press C3 until the preview is back at 3:2 before putting the screen steps back.

If the camera restarts or freezes: do **not** pull the battery or switch it off (that wipes the logs). Replug USB and run `dump_info`,
then send the folder (see below). The dump copies the camera's own logs, which name the cause and show whether a restart happened.

## While it is applied

- Use only XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera.
- **8K cannot record** (the encoder step gives its memory class to the 4K modes). Put back or cold boot restores it.
- Do not record 30p, 60p, 120p, S&Q, the Super 35 crop or with Proxy Recording.
- Keep the camera switched on between the steps. Switching it off very likely clears the patch (every A1 power-on, even after a
  battery pull, restores a saved boot snapshot), and so does any restart.
- In Movie, C3 does not run its assigned function; it cycles the preview. Every 16:9 picture is shown at 3:2 on the screen and viewfinder.
- Sony's XML metadata still says 3840x2160; the MP4 headers say 3840x2560.

## What to send back

Zip `windows/camera_private` (every OS writes there; the Android app has an Export logs button) and say:

- what the screen showed in Movie after each test (a phone photo helps), and whether the camera restarted,
- for a recording: the file's resolution and whether the picture is the whole 3:2 frame,
- what the closing session printed about the panel type (the A1's panel shape is expected to be 4:3 but was not readable from the firmware).

## What is inside

`windows/tools` holds everything every OS runs: the session scripts, 23 pinned helper libraries with their C source and build scripts,
the designs (JSON: every byte each step changes, with the stock bytes it must find first), the builders and emulations that produced
them, and a pinned copy of Sony-PMCA-RE for the USB service login. `PORT_NOTES.md` has the technical summary.

Safety rules the scripts keep: each library is checked against its pinned hash before it is sent; each step first compares the camera's
bytes with the stock firmware's and writes nothing if anything differs; a step that fails half way puts back what it wrote; the camera's
identity is checked by four code pages unique to A1 4.00.

Licence: GPL-3.0 (see `LICENSE`). Use at your own risk.

## Licence and credit

Copyright (C) 2026 Arcane Lantern — https://github.com/ArcaneLantern

Licensed under the GNU General Public License, version 3 only (GPL-3.0-only), with additional terms under section 7. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

If you use this work, or anything taken from it (code, designs, patch sites and values, helper libraries, findings), including a port to another camera:

- keep the copyright line and the link above, and the LICENSE and NOTICE files;
- credit **Arcane Lantern** with a link to https://github.com/ArcaneLantern, in your source, your README and where your program shows its legal notices;
- mark your changes, and don't present this work, or a work based on it, as your own original work or claim copyright in it;
- keep the licence: a work based on this one stays GPL-3.0-only with the NOTICE terms, so it can't be relicensed (MIT, Apache or closed source);
- don't use the name Arcane Lantern, or our contributors' names, to promote your work or in its name: "based on Arcane Lantern's work" with the link is the credit to give.

Thank you to Maximapple, leogenot (macOS layer) and gsaintmartin (Linux layer). Sony-PMCA-RE (MIT, ma1co) is vendored in `windows/tools/third_party`. See NOTICE for every contribution and third-party licence.

Contributors keep the copyright in their own contributions (see NOTICE). Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.
