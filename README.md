# Sony A1 (ILCE-1) open gate test kit 0.13 — firmware 4.00

**A test kit: nobody has seen its 3:2 picture on an A1 yet.** On 27 December 2026 an A1 took the whole open gate of kit 0.12, recorded in 3840 x 2560 and
did not restart. So the 3840 x 2560 output, the encoder, the screen and C3 work on an A1. But that camera was in its **APS-C / Super 35 crop**, which the
open gate is not set up for: the clip is the normal 16:9 picture, stretched. What is still open is the sensor side, the full 3:2 height in full frame. It was
built from the A1's own firmware 4.00 files and checked in emulation only. The kit is for people who accept that.

**The same open gate records clean on an A1 II**, which has the same sensor: on 26 December 2026 it made two 3840 x 2560 clips with the sensor values
of this kit, in two separate runs, without a restart, and without the blue cast and the bands of the versions before (jacky5ting-ops,
[issue 4](https://github.com/ArcaneLantern/a1ii-open-gate-test/issues/4) of the A1 II kit). So if you have an A1 on firmware 4.00, this is the version to
try.

What it aims for: a true **3840 x 2560 (3:2) recording of the whole sensor** in XAVC HS 4K, XAVC S 4K and XAVC S-I 4K at 24p (23.98p), or
25p on a PAL camera, the live view shown at 3:2, and **C3 cycling an anamorphic de-squeeze preview** (3:2, 2:1, 2.25:1, 2.4:1).

Everything is written into the running camera's **memory** over USB. Nothing is written to the firmware or to the settings. A cold boot
(battery out for 10 seconds) returns the camera to stock.

## Right now: run `open_gate_apply` and send us a short clip

Two settings first: **[APS-C S35 Shooting: Off](#keep-the-aps-c-crop-off)** and [power saving off](#keep-the-camera-awake). In Movie, watch the picture for
15 to 20 seconds before you press REC. No test has to come first.

## Keep the APS-C crop off

**The open gate is for the full frame only.** Set **MENU → Shooting → Image Quality → APS-C S35 Shooting: Off**. On *Auto*, the camera switches to the crop by
itself when an APS-C lens is on it.

In the crop the file still comes out 3840 x 2560, but it holds the normal 16:9 picture, stretched: everything looks about 16% narrower, and there is no more
of the scene above or below. The closing check and `dump_info` say so when the camera was in the crop. An APS-C lens does not cover the full sensor, so with
*Off* the corners go dark: use a full-frame lens if you can.

## Keep the camera awake

**When the camera goes to sleep or is switched off, only half of the open gate goes away:** the sensor side, the output size and the screen go back to
stock, and the encoder stays at 3:2 (seen on an A1 II on 26 December, and on an A1 on 27 December). Don't record in that state: the encoder expects a taller
picture than the camera then sends. So before you apply, set in the camera's menu
**MENU → Setup → Power Setting Option → Power Save Start Time: Off**.

If the camera went to sleep all the same, or was switched off: unplug USB, take the battery out for 10 seconds, switch on, and apply again.

## What kit 0.13 changes

The open gate itself does not change: the same values and the same program files as in kit 0.12.

- **"In place" now means all of it.** The closing check and `dump_info` compare every place they look at with what your run wrote: on the camera core,
  on the encoder side and for the screen. They give the numbers, for example *sensor side (L5) 22 of 22 places*, and name what does not match. Before,
  one matching place on the camera core was enough. If something is missing or could not be read, they say so, and what to do. Nothing is ever
  applied again by itself. The steps for XAVC S-I and the C3 preview change other places, which this does not look at; it says that too.
  jacky5ting-ops asked for this, and Maximapple found the gap in the code.
- **The scripts ask you to switch power saving off first,** and they know a sleep when they see one.
- **The APS-C crop has a name now.** The scripts ask you to switch it off, and the closing check and `dump_info` say so when the camera was in it. Kit 0.12
  said only *not in a 4K movie mode*, although the camera had been in Movie.
- **The camera core's own message log is read** instead of called *NOT AS EXPECTED*. It lies a little further on than where the dump looked for its header. It holds only the
  core's starts and stops, so the report can say in one line whether the camera has slept or been switched off.

## How it got here

**Why the kits before 0.8 restarted the camera.** The sensor settings those kits changed choose only the rows the *autofocus* reads. The
*picture* has its own window in the sensor: an on/off switch, a first row and a number of rows. In the 4K modes that switch is off, and
the sensor then always sends its 16:9 band. The camera had been told to wait for 2,880 rows. They never came, and a stage that waits for
missing rows restarts the camera. Since kit 0.8 the kit switches the picture's window on and sets it.

**Kit 0.12 went back to the open gate that had recorded, with one change.** An A1 II recorded with the values of kit 0.8. With those of kit 0.11 the live
picture of the same camera broke up and it restarted, twice (jacky5ting-ops, [issue 4](https://github.com/ArcaneLantern/a1ii-open-gate-test/issues/4)
of the A1 II kit). Between the two we had changed the first row of the sensor's window, the margins around the picture and some of the picture
settings. So these runs cannot say which of the changes restarts the camera, and making them all at once was a mistake of ours. Kit 0.12 took kit
0.8's open gate again and moved only the window's first row, from 83 to 87, with the settings that name this row. With these values the A1 II records
clean.

**Why the first row.** In this read-out setting a window starts on a step of 8 sensor rows: every one of Sony's own movie windows starts 7 rows after
a multiple of 8, and the camera's focus magnifier rounds its position to 8 rows. Row 83 is four rows off that step, and the fine bands in the blue
clips repeat every 8 sensor rows. An A1 II ran test 7 from row 79, on the step, without a restart, and the blue cast and those bands were gone. Row 87
is on the step too, and the whole window then lies inside the rows that Sony's own modes read.

**The bands in that test 7 clip came from the test itself, by all we can read in the firmware.** They repeat every 30 rows of the 4K picture. The
sensor's autofocus pixels sit in fixed rows, the same ones in every 60 sensor rows. The camera corrects these rows with a map, and its picture settings
say at which sensor row the picture starts. That test moved the picture by 224 rows and left those settings alone, so the camera corrected the wrong
rows. The full open gate sets both, and there they fit. So test 7 cannot tell whether the open gate is right, and the open gate comes first.
Since kit 0.11 test 7 moves the picture by 120 rows, four times 30, so that the map fits.

**Two smaller things.** 16 settings of the open gate hold the stock margin of 8 rows above the picture again, as in the version that recorded,
although the new frame has 6. And the settings for RAW output over HDMI, which ordinary recording does not use, leave empty what the camera leaves
empty (since kit 0.11).

All of this is worked out from the camera's own firmware 4.00 files and checked in emulation. **On an A1 nobody has seen it at work yet:** the one that took
it was in the crop, which has a sensor set-up of its own.

**The report.** `dump_info` compares the sensor's registers with the table in the camera's memory, and shows the comparison with Sony's own table
beside it (kit 0.10). It names no time for a restart when the camera's clock can have gone round, which it does after 36 minutes. And it now says
that it counts the seconds to a restart from the start of the USB session that wrote the steps, not from the last step (kit 0.12). jacky5ting-ops
found the first and the last of these on an A1 II.

### What has run on an A1 so far

| Date (2026) | What ran | Result |
|---|---|---|
| 29 November | test 5 of the first kits, five times | every step DONE; the camera restarted each time the 4K movie view started |
| 29 November | test 0 (only the autofocus rows), twice | ran stably, no restart |
| 30 November | the ladder test: the normal-size picture taken 0 and then 16 rows lower | 0 rows lower ran; 16 rows lower restarted the camera. The sensor was sending its 16:9 band and nothing more |
| 17 December | the whole open gate of the 29 November kit | all six steps DONE; the camera restarted two seconds after the closing check had ended, so the kit did not see it |
| 17 December | the ladder again, 0 rows lower | **ran for more than 200 seconds. The kit said that this had restarted the camera, and that was wrong**: it had found the older restart in the camera's log. Fixed in kit 0.8 |
| 27 December | **kit 0.12, `open_gate_apply`**, two runs ([issue 2](https://github.com/ArcaneLantern/a1-open-gate-test/issues/2)) | all six steps DONE; **recorded in 3840 x 2560, no restart**, C3 cycled the preview. The picture was the normal 16:9 one, stretched: the camera was in its APS-C / Super 35 crop |

## Requirements

- A1 with firmware **4.00** exactly (Menu, Setup, Version).
- A charged battery, a USB cable that carries data, a memory card in the camera.
- Camera: **USB Connection Mode = Mass Storage (MSC)**, the Still/Movie/S&Q switch on **Still**, mode dial on P, A, S or M, SteadyShot **Off**.
- **[APS-C S35 Shooting: Off](#keep-the-aps-c-crop-off)**, and [power saving off](#keep-the-camera-awake).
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
broke half-way: replug and run the same step with `--remove-only`). A rare one: *the camera did not come back as a service device within 5 seconds*. Nothing
was written then. **Take the battery out for 10 seconds before you try again:** when one A1 was tried again without that, it restarted by itself. The try
after that worked.

## Order of work

1. **A stock clip to compare with.** Put the camera on a tripod in front of a scene with clear detail along the top and the bottom edge.
   Movie, XAVC HS 4K at 24p (25p on PAL), SteadyShot Off, APS-C S35 Shooting Off, manual focus. Record 5 seconds. From here on, do not move the camera and do not
   touch the focus or the zoom.
2. **`open_gate_apply`.** Set Still, cold boot (battery out for 10 seconds), connect USB and run it. It asks for the firmware version and a
   typed YES, checks the camera first and writes nothing unless that check says `VERDICT READY`. It applies the whole state in one USB
   connection: the sensor window at full height, the 3840 x 2560 output, the encoders, the screen and C3. Leave the cable in until the script
   asks for the closing Movie check (below), and record the test clip there: **watch the picture for 15 to 20 seconds first, and only then press REC**. The camera's
   logs do not say when a recording starts, so this tells us whether the picture or the recording brings on a restart. You should see the whole 3:2
   picture on the screen, C3 should cycle the preview, and the clip should be 3840 x 2560 with the colours of your stock clip. Bands show best on
   a plain, bright surface: a wall or the sky.
3. **`test5_bottom_band`, only if `open_gate_apply` restarted the camera.** It takes a normal-size picture from the bottom of the full-height
   frame. Compare the **bottom edge** with stock: **A)** a normal 16:9 picture framed about 9% **lower**, or **B)** a purple/black band and/or
   a restart.
4. **`test7_window`, only if the picture of `open_gate_apply` has bands or a colour cast.** It keeps the number of rows as it is and moves the
   picture up by 120 rows. Compare its clip with the stock clip:
   - **Clean, and the picture moved by about 5% of its height** (more of the scene at the top, less at the bottom): the window and the map are right.
     The fault is then in the full height itself.
   - **Bands or a colour cast:** please send the clip, and a short one of a plain, bright surface. How far apart the bands are says where they come from.
   - **Framed exactly as stock:** please report that.
   Put one test back before you run the next (`test7_putback`, `test5_putback`, `open_gate_putback`), or cold boot.
5. `open_gate_putback` (or a cold boot) returns to stock. Press C3 until the preview is back at 3:2 before putting the screen steps back.

`check_readonly` only reads. Every launcher that applies something runs the same check by itself, so you only need it to see whether your
camera is on the right firmware, or how much of the open gate is in place (its last lines, **WHAT THIS SAYS**). Three more launchers are for
later: `open_gate_apply_no_screen`, `open_gate_apply_real_rows` (the first scaler keeps all 2,880 rows; only after the plain apply has
worked) and `open_gate_apply_no_meta` (the MP4 headers stay at 3840 x 2160).

### The closing Movie check

Every apply and every test ends with one more USB session that **only reads**. The script asks you to:

1. unplug the cable and set **Movie** at 4K 24p (25p on PAL), APS-C S35 Shooting Off,
2. watch the screen for 15 seconds, and only then record a clip of 3 to 5 seconds,
3. plug the cable in again, still in Movie, without switching the camera off or letting it go to sleep.

It then says whether **everything** is still in place, step by step, or what is missing, whether the camera restarted since the steps were
written, what the sensor's window registers hold, and what the panels report. It is always on now because a restart on this camera takes
about 3 seconds and is easy to miss: an odd or dark picture for a moment, then a normal one, which is the stock camera again. Once the kit
works on your camera you can leave the check out with `--no-movie-session` (in the window: *Skip the closing Movie check*).

The script waits for your unplug and counts only a cable that has been out for 8 seconds. A camera that restarts by itself leaves USB and
comes back too. If that takes 8 seconds or more, it looks like your unplug, and the check says which of the two it was.

### If the camera restarts

That is a result too, and it does no harm: the patch is only in memory, and the camera comes back stock. **Leave the battery
in, do not switch the camera off,** and plug USB in again when the script asks. It reads the camera's own logs, which say when the restart
was and why. If no script is waiting any more, run `dump_info`: its last lines, **WHAT THIS SAYS**, say what it found. If the camera does not
respond at all, take the battery out.

### The steps said DONE, but the clip is 3840 x 2160 and `dump_info` reads stock

Both are right. DONE means that every place was written, and read back from the camera, in that USB session. It holds until the camera
restarts, is switched off or goes to sleep. A camera that restarts by itself is back at stock: its next clip is an ordinary 3840 x 2160
one, and `dump_info` finds the camera's own values. The restart is easy to miss: the screen goes dark for a moment, and the camera is on
again. A tester of our ZV-E10 II kit ran into this ([issue 17](https://github.com/ArcaneLantern/zve10ii-open-gate-test/issues/17) there). (The files of test 7 and test 5 are
3840 x 2160 ones by design: there only the framing tells the difference.)

Since kit 0.9 `dump_info` says so itself. Its last lines, **WHAT THIS SAYS**, compare the camera with your newest apply and read the crash
record in the camera's own log: which task stopped, and where. The camera keeps that log over a restart. Taking the battery out clears it,
and so does the power switch. So run `dump_info` **before** you switch the camera off or take the battery out.

If the crash record names the task `CAM_VD_SEQUENCE` and pc `0x0042b1ba`, the restart is the camera's own doing: after 11 frames that did
not finish, its software stops on purpose and starts again. Testers' A1s have stopped that way.
[jeromykovatana](https://github.com/jeromykovatana) worked this out on the ZV-E10 II. If yours shows a crash record, please send the folder.
`PORT_NOTES.md` has the technical side.

### The clip is 3840 x 2560, but it looks like the stock picture, stretched

The camera was in its APS-C / Super 35 crop. [Switch the crop off](#keep-the-aps-c-crop-off) and record again. As long as the camera has stayed on and awake,
the open gate is still in its memory: `dump_info` tells you.

## One USB connection, the desktop window and the phone app

- **One connection for the whole run.** Plug in once and leave the cable in until the script asks for the closing check. The run stops at
  the first step that does not end in DONE or NOTHING TO DO. DONE holds until the camera restarts, is switched off or goes to sleep
  ([above](#the-steps-said-done-but-the-clip-is-3840-x-2160-and-dump_info-reads-stock)).
  This has run on an A1, an A7 IV and an FX2. If a run stops at its second step because the camera does not take a second program in one
  session, cold boot and run it again with `--replug` (one connection per step, after a saved READY check).
- **The desktop window**: `windows/open_gate_window.cmd`, `macos/open_gate_window.command` and `linux/open_gate_window.sh` open a window
  with every write launcher as a button, two boxes (*Replug between steps*, *Skip the closing Movie check*), the extra options, Self-test
  and Dry run. It runs the same script as the launchers and asks its questions in dialogs; on macOS and Linux it asks for your password
  once per run. It needs a Python with Tk (python.org's installer has it). Not run with a camera yet; more in `desktop/README.md`.
- **The Android app 0.13** (`android/A1-OpenGate.apk`) carries the scripts and libraries of kit 0.13 and runs them unchanged. Press
  **Open gate**. Test 5 is under *If the open gate restarts the camera*, Test 7 under *If its picture has bands or a colour cast*. *Self-test*,
  *Dry run*, *USB devices* and *Export logs* are under *Tools*. The earlier app has run on an A1; this version has not run on a phone yet.

## While it is applied

- Use only XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera.
- **8K cannot record** (the encoder step gives its memory class to the 4K modes). Put back or cold boot restores it.
- Do not record 30p, 60p, 120p, S&Q, the Super 35 crop or with Proxy Recording, and keep RAW output over HDMI off. (In the
  crop a clip comes out 3840 x 2560, but [stretched](#keep-the-aps-c-crop-off).)
- Keep the camera on and awake ([how](#keep-the-camera-awake)). After a sleep or the power switch: battery out for 10 seconds, then apply again. A restart
  clears the open gate, and so does taking the battery out for 10 seconds: do that when you want to be sure of stock.
- In Movie, C3 does not run its assigned function; it cycles the preview. Every 16:9 picture is shown at 3:2 on the screen and viewfinder.
- Sony's XML metadata still says 3840x2160; the MP4 headers say 3840x2560.

## What to send back

- The newest folders in `windows/camera_private`, zipped (every system writes there; the Android app has *Export logs*).
- The stock clip and the test clip of the same scene from the same tripod position, or one full-size frame from each.
- What the screen showed in Movie, and whether and when the camera restarted. If it did: had you pressed REC by then, and is there a cut-off or
  0-byte MP4 file on the card? (Only a recording that was running leaves one.)
- The recording mode, the focus mode and the SteadyShot setting. The camera's logs do not hold them.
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

Thank you to moonlitkat-beep (test runs on an A1), patrickronaghi (the tripod comparison on an A1 II), jacky5ting-ops (the runs of kits 5.0 to 5.4 on an A1 II, the first clean clips, the measured bands, the state after a sleep and three faults in the report), Maximapple (the start row, the sensor tables, telling a restart in the picture from one in a recording, the gap in the closing check), jeromykovatana (the reading of the camera's own stop), leogenot (macOS layer) and gsaintmartin (Linux layer). Sony-PMCA-RE (MIT, ma1co) is vendored in `windows/tools/third_party`. See NOTICE for every contribution and third-party licence.

Contributors keep the copyright in their own contributions (see NOTICE). Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.
