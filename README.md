# Sony A1 (ILCE-1) open gate test kit 0.8 — firmware 4.00

**A test kit: its sensor steps have not run on an A1 yet.** They were built from the A1's own firmware 4.00 files and checked in emulation
only. The USB route and the other steps (the 3840 x 2560 output, the encoders, the screen, C3) have been applied on an A1 and ended in
DONE, but nobody has recorded a clip with them yet. It is for people who accept that.

What it aims for: a true **3840 x 2560 (3:2) recording of the whole sensor** in XAVC HS 4K, XAVC S 4K and XAVC S-I 4K at 24p (23.98p), or
25p on a PAL camera, the live view shown at 3:2, and **C3 cycling an anamorphic de-squeeze preview** (3:2, 2:1, 2.25:1, 2.4:1).

Everything is written into the running camera's **memory** over USB. Nothing is written to the firmware or to the settings. A cold boot
(battery out for 10 seconds) returns the camera to stock.

## Right now: run `test7_window` first and tell us whether the picture moved

**Why every earlier kit restarted the camera.** The sensor settings those kits changed choose only the rows the *autofocus* reads. The
*picture* has its own window in the sensor: an on/off switch, a first row and a number of rows. In the 4K modes that switch is off, and
the sensor then always sends its 16:9 band. The camera had been told to wait for 2,880 rows. They never came, and a stage that waits for
missing rows restarts the camera. The A1 II has the same sensor and did the same.

Kit 0.8 switches the picture's window on and sets it. **What nobody knows yet is whether the sensor obeys it in the 4K movie mode**: none
of Sony's own movie modes uses it for a picture taller than 16:9. `test7_window` finds out. It keeps the number of rows as it is, so
nothing should have to wait for rows that are missing, and only takes them from the top of the sensor:

- **The picture moves by about 9% of its height** (more of the scene at the top, less at the bottom): the window works. Run
  `open_gate_apply` next.
- **The picture is framed exactly as stock**: the sensor ignores the window in this mode. Please report that and stop there.

### What has run on an A1 so far

| Date (2026) | What ran | Result |
|---|---|---|
| 29 November | test 5 of the first kits, five times | every step DONE; the camera restarted each time the 4K movie view started |
| 29 November | test 0 (only the autofocus rows), twice | ran stably, no restart |
| 30 November | the ladder test: the normal-size picture taken 0 and then 16 rows lower | 0 rows lower ran; 16 rows lower restarted the camera. The sensor was sending its 16:9 band and nothing more |
| 17 December | the whole open gate of the 29 November kit | all six steps DONE; the camera restarted two seconds after the closing check had ended, so the kit did not see it |
| 17 December | the ladder again, 0 rows lower | **ran for more than 200 seconds. The kit said that this had restarted the camera, and that was wrong**: it had found the older restart in the camera's log. Fixed in this kit |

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

1. **A stock clip to compare with.** Put the camera on a tripod in front of a scene with clear detail along the top and the bottom edge.
   Movie, XAVC HS 4K at 24p (25p on PAL), SteadyShot Off, manual focus. Record 5 seconds. From here on, do not move the camera and do not
   touch the focus or the zoom.
2. **`test7_window`.** Set Still, cold boot (battery out for 10 seconds), connect USB and run it. It asks for the firmware version and a
   typed YES, checks the camera first and writes nothing unless that check says `VERDICT READY`. Leave the cable in until the script asks
   for the closing Movie check (below), and record the test clip there. Then compare the framing of the two clips.
3. **`open_gate_apply`, only if test 7 moved the picture.** Put test 7 back first (`test7_putback`) or cold boot. It applies the whole state
   in one USB connection: the sensor window at full height, the 3840 x 2560 output, the encoders, the screen and C3. You should see the
   whole 3:2 picture on the screen, C3 should cycle the preview, and a recording should be 3840 x 2560.
4. **`test5_bottom_band`, only if test 7 moved the picture but `open_gate_apply` restarted the camera.** It takes a normal-size picture from
   the bottom of the full-height frame. Compare the **bottom edge** with stock: **A)** a normal 16:9 picture framed about 9% **lower**, or
   **B)** a purple/black band and/or a restart.
5. `open_gate_putback` (or a cold boot) returns to stock. Press C3 until the preview is back at 3:2 before putting the screen steps back.

`check_readonly` only reads. Every launcher that applies something runs the same check by itself, so you only need it to see whether your
camera is on the right firmware. Three more launchers are for later: `open_gate_apply_no_screen`, `open_gate_apply_real_rows` (the first
scaler keeps all 2,880 rows; only after the plain apply has worked) and `open_gate_apply_no_meta` (the MP4 headers stay at 3840 x 2160).

### The closing Movie check

Every apply and every test ends with one more USB session that **only reads**. The script asks you to:

1. unplug the cable and set **Movie** at 4K 24p (25p on PAL),
2. watch the screen for 15 seconds and record a clip of 3 to 5 seconds,
3. plug the cable in again, still in Movie, without switching the camera off.

It then says whether the camera restarted since the steps were written, what the sensor's window registers hold, and what the panels
report. It is always on now because a restart on this camera takes about 3 seconds and is easy to miss: an odd or dark picture for a
moment, then a normal one, which is the stock camera again. Once the kit works on your camera you can leave the check out with
`--no-movie-session` (in the window: *Skip the closing Movie check*).

### If the camera restarts

That is a result too, and it does no harm: the patch is only in memory, and the camera comes back stock. **Leave the battery in** and plug
USB in again when the script asks. It reads the camera's own log, which says when the restart was. If no script is waiting any more, run
`dump_info`. If the camera does not respond at all, take the battery out.

## One USB connection, the desktop window and the phone app

- **One connection for the whole run.** Plug in once and leave the cable in until the script asks for the closing check. The run stops at
  the first step that does not end in DONE or NOTHING TO DO. This has run on an A1, an A7 IV and an FX2. If a run stops at its second step
  because the camera does not take a second program in one session, cold boot and run it again with `--replug` (one connection per step,
  after a saved READY check).
- **The desktop window**: `windows/open_gate_window.cmd`, `macos/open_gate_window.command` and `linux/open_gate_window.sh` open a window
  with every write launcher as a button, two boxes (*Replug between steps*, *Skip the closing Movie check*), the extra options, Self-test
  and Dry run. It runs the same script as the launchers and asks its questions in dialogs; on macOS and Linux it asks for your password
  once per run. It needs a Python with Tk (python.org's installer has it). Not run with a camera yet; more in `desktop/README.md`.
- **The Android app 0.8** (`android/A1-OpenGate.apk`) carries exactly the files in `windows/tools` and runs them unchanged. Press **Test 7
  (first)**, and **Open gate** only if the picture moved. *Self-test*, *Dry run*, *USB devices* and *Export logs* are under *Tools*. The
  earlier app has run on an A1; this version has not run on a phone yet.

## While it is applied

- Use only XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera.
- **8K cannot record** (the encoder step gives its memory class to the 4K modes). Put back or cold boot restores it.
- Do not record 30p, 60p, 120p, S&Q, the Super 35 crop or with Proxy Recording, and keep RAW output over HDMI off.
- Keep the camera switched on from the first step to the last. The power switch only suspends this camera (its log goes on afterwards), and
  whether the patch survives that is not known. A restart clears it, and so does taking the battery out for 10 seconds: do that when you want to be sure of stock.
- In Movie, C3 does not run its assigned function; it cycles the preview. Every 16:9 picture is shown at 3:2 on the screen and viewfinder.
- Sony's XML metadata still says 3840x2160; the MP4 headers say 3840x2560.

## What to send back

- The newest folders in `windows/camera_private`, zipped (every system writes there; the Android app has *Export logs*).
- The stock clip and the test clip, or one frame from each, of the same scene from the same tripod position.
- What the screen showed in Movie, and whether and when the camera restarted.
- After `open_gate_apply`: the recording's resolution, whether it shows the whole 3:2 frame, and what C3 did.

## What is inside

`windows/tools` holds everything every OS runs: the session scripts, 23 pinned helper libraries with their C source and build scripts,
the designs (JSON: every byte each step changes, with the stock bytes it must find first), the builders and emulations that produced
them, and a pinned copy of Sony-PMCA-RE for the USB service login. `PORT_NOTES.md` has the technical summary.

Safety rules the scripts keep: each library is checked against its pinned hash before it is sent; each step first compares the camera's
bytes with the stock firmware's and writes nothing if anything differs; a step that fails half way puts back what it wrote; the camera's
identity is checked by four code pages unique to A1 4.00. The builders refuse any design whose tables wait for more rows than the
sensor's window sends.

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

Thank you to moonlitkat-beep (test runs on an A1), patrickronaghi (the tripod comparison on an A1 II), Maximapple, leogenot (macOS layer) and gsaintmartin (Linux layer). Sony-PMCA-RE (MIT, ma1co) is vendored in `windows/tools/third_party`. See NOTICE for every contribution and third-party licence.

Contributors keep the copyright in their own contributions (see NOTICE). Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.
