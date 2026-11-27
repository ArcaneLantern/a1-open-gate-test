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

1. **`check_readonly`**: reads only. It must end in `VERDICT READY`; the write steps refuse to start otherwise.
2. **`test5_bottom_band`** (the important one). In Movie (XAVC HS 4K 24p), on a tripod, compare the **bottom edge** with the stock view:
   - **A)** a normal 16:9 picture framed about 9% **lower** than stock, no band, no restart: the sensor delivers its full height. Good news.
   - **B)** a purple/black band at the bottom (about 18% of the height) and/or a restart: only the 16:9 band's lines arrive.

   Stripes or a colour cast in the extra rows are possible and are not the question. Put back with `test5_putback` or a cold boot.
3. Optional: `test0_sensor_band` (only the sensor's window registers; the framing should move **up** about 9%), `test1_sensor_only`,
   `test2_real_rows_only`.
4. **`open_gate_apply`**: the full state, six steps, each its own USB session (the script tells you when to unplug and replug), then
   one closing read-only session in Movie. Variants: `open_gate_apply_no_screen`, `open_gate_apply_real_rows` (the first scaler keeps
   all 2,880 rows), `open_gate_apply_no_meta` (MP4 headers left at 3840x2160).
5. `open_gate_putback` (or a cold boot) returns to stock. Press C3 until the preview is back at 3:2 before putting the screen steps back.

If the camera restarts or freezes: do **not** pull the battery yet. Set the switch to Still, replug USB, run `dump_info`, then send the
folder (see below). The dump copies the camera's own logs, which usually name the cause.

## While it is applied

- Use only XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera.
- **8K cannot record** (the encoder step gives its memory class to the 4K modes). Put back or cold boot restores it.
- Do not record 30p, 60p, 120p, S&Q, the Super 35 crop or with Proxy Recording.
- Keep the camera switched on between the steps. Whether the power switch alone clears the patch on the A1 is not known.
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
