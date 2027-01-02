# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 (ILCE-1) firmware 4.00: apply, or put back, the open-gate state in the camera's MEMORY.

  python a1_apply.py apply    [--no-screen] [--no-meta] [--no-si] [--real-rows] [--rate30 | --rate60] [--panel-3x2] [--dry-run]      (run this one FIRST)
  python a1_apply.py putback  [--no-screen] [--no-si] [--real-rows] [--panel-3x2] [--dry-run]
  python a1_apply.py test5 | putback-test5  [--dry-run]                          (only if the full apply restarts the camera)
  python a1_apply.py test7 | putback-test7  [--dry-run]                          (only if the full apply's picture has bands or a colour cast)
  python a1_apply.py screen | screen-putback  [--panel-3x2] [--dry-run]
  every one also takes --selftest (each step's self-test, nothing sent), --replug and --no-movie-session (below)

ONE USB SESSION (2026-11-29): every step of a run goes to the camera in ONE service session (one_session.py): one wait for the camera as a
USB drive, no unplugging between steps. A run that writes (apply, screen, the tests) starts that session with the kit's READ-ONLY check
(check_readonly's library): nothing is written unless it says VERDICT READY, so no separate check_readonly run is needed first. Each step is
still the pinned library, run by a1_run.py's own per-library code; the session stops at the first step that does not end in DONE or NOTHING
TO DO. Before the camera, the whole plan runs on the simulated camera. (This route has run on an A1, with the kit of 29 November 2026.)
  --replug             the old way: each step in its own USB session, with an unplug and replug in between (and the newest saved
                       check_readonly must say READY first)
  --no-movie-session   without the closing Movie check (below), which otherwise ends every apply and every test
  --movie-check        the closing Movie check after screen as well
  --dry-run / --selftest also run the whole plan as ONE simulated session (not with --replug).

The A1 port (2026-11-28) of the open-gate state that works on the A7 IV, A7S III and FX3: a true 3840x2560 file of the whole 3:2 sensor,
shown at 3:2 on the rear screen, with the C3 button cycling an anamorphic preview.
IT RECORDS: on 28 December 2026 an A1 made a clean 3840x2560 clip of the whole 3:2 picture with these steps, without a restart (rrm30008 with
kit 0.13, issue 2). An A1 II, whose sensor tables are the same, had done so with the same values two days before (jacky5ting-ops, issue 4 of the
A1 II kit). With kit 0.14 that A1 and a second one recorded more of them, at 29.97p as well, and the first one also at 59.94p (rrm30008, issue 2; hehemetaball-stack,
issue 3). With kit 0.15 the second one recorded with R5 too, for 11 seconds, in the right shape (issue 5; THE REAL ROWS, below). T5, corrected in kit 0.16 (THE COLUMNS, below), and P16
have not run on a camera in their present form. How it is built (modding/A1_PORT.md and its part notes):
  - The A1 reads its full-frame 4K picture 2x2-binned from a 16:9 band of the sensor (4320x2430). The picture has its own window registers
    (on/off, first row, rows / 4); the 4K modes leave them off, and the sensor then sends that fixed band. L5 switches the window on at the
    full height in the 4K modes' own sensor setting (4320x2880, 3:2) with the autofocus rows to match, keeps the 4K mode's line timing, and
    squeezes the taller picture into the stock 4320x2430 first-stage picture (the A7 IV's ogsq_v3 method), in the four drive modes that
    share the 4K picture records (0x820, 0x2820, 0x8c0, 0x28c0).
    --real-rows uses R5 instead: the same window, and the first scaler keeps all 2,880 rows (the second scaler then makes 3840x2560 at 1.125 on
    both axes).
  - L16 makes the 4K output 3840x2560; L19 sets up the XAVC HS 4K and XAVC S 4K encoders and the MP4 headers for it; I19 does the same for
    XAVC S-I 4K (--no-si leaves it out).
    --rate30 uses M19 and J19 in their places: the same with 29.97p (30p) as well. --rate60 does so too, and adds H19: 59.94p and 50p.
  - S16 makes a 4:3 rear screen and viewfinder show the picture at 3:2 (the A7S III's step; the A1's panels both report 4:3); --panel-3x2
    adds W16, the A7 IV's step for a 3:2 panel. C19 makes C3, in movie mode, cycle the preview 3:2 -> 2:1 -> 2.25:1 -> 2.4:1 -> 3:2
    (de-squeeze for 1.33x, 1.5x and 1.6x anamorphic lenses; the file does not change).
  - No raw-write-buffer step: the A1's stock buffer already holds the taller first stage (also at 2 bytes per pixel, unlike the A1 II's).

  THE PICTURE WINDOW (kit 0.8). The kits before it changed only the sensor's AUTOFOCUS rows and left the picture window off: the sensor went on
  sending its 16:9 band while the tables waited for 2,880 rows, and a stage that waits for rows that never come restarts the camera ('S-Ele
  Refresh ng'). moonlitkat-beep's runs on an A1 and patrickronaghi's tripod comparison on an A1 II (the same sensor) showed it. Kit 0.8
  switched the window on. That kit was not run on an A1, but an A1 II recorded with the same values, for whole clips and without a restart
  (jacky5ting-ops, issue 4 of the A1 II kit): there the rows arrive.

  THE START ROW (kit 0.10). Those clips had a strong blue cast and fine bands that repeat every 8 sensor rows. Sony's own windows in this read-out
  setting all start 7 rows after a multiple of 8, and the focus magnifier's code rounds its position down to 8 rows; kit 0.8 started on row 83,
  four rows off that step. Kit 0.10 started on row 79: on an A1 II, test 7 ran with it, and the blue cast and those bands were gone (jacky5ting-ops,
  issue 4 of the A1 II kit, 26 December 2026).

  THE AUTOFOCUS ROWS (kit 0.11). That clip had other bands, every 30 rows of the 4K picture: by the firmware, the test's own. The autofocus pixels
  sit in fixed rows of the sensor, the same ones in every 60. The camera corrects these rows by a map, and each picture record says at which row
  of the sensor its picture starts. Test 7 moved the picture by 224 rows and left the records alone, so the wrong rows were corrected. The full
  open gate writes the records itself, so its picture and its map belong together. Test 7 can therefore not say whether the open gate is right,
  and the open gate now comes first. Since then test 7 moves the picture by 120 rows, four times the map's 30: the map fits again.
  The same check found two things in the picture records of the kits before it. 16 places of each pair kept the stock margin of 8 rows above the
  picture, where the frame then had 4; and the pair for RAW output over HDMI had row counts in 98 places that the camera leaves empty. Kit 0.11
  changed both.

  THE VERSION THAT RECORDED (kit 0.12). The values of kit 0.11 (kit 5.3 of the A1 II) broke up the live picture and restarted the A1 II that had
  recorded with those of kit 0.8 (kit 5.0 there), in both of its runs (jacky5ting-ops, 26 December 2026). Between the two the start row, the
  margins and those places in the picture records had all changed, so the runs do not say which of them does it (most likely THE COLUMNS, below). Kit 0.12 took kit 0.8's open
  gate again and changed one thing: the window starts on row 87 instead of 83, on the step of 8 rows, and the places that name that row go with
  it. The margins are the old ones again. Only the records for RAW output over HDMI, which ordinary recording does not use, keep their 98
  places empty, as the camera leaves them. With the same values the A1 II then recorded two clean 3:2 clips, without a restart (its kit 5.4,
  26 December 2026), and so did an A1 with kit 0.13 (28 December).

  KIT 0.13 CHANGES NO VALUE of the open gate. In that tester's second run a sleep or a switch-off had put the camera core back to stock and left the
  encoder side as it was: a state not to record in. So the apply asks for power saving to be switched off first. And the closing check says "in
  place" only if every place that the dump looks at holds what the run wrote; before, one place on the camera core was enough (asked for by
  jacky5ting-ops, the gap in the code named by Maximapple).

  29.97p (kit 0.14; asked for by hehemetaball-stack, issue 3). L5 already covers the 29.97p mode (0x820): that mode uses the same column of the register
  matrix and the same picture records as 23.98p, and one frame has room for the taller read-out. What was missing is the encoder side: the camera's
  tables hold entries of their own for 29.97p. --rate30 (the launcher open_gate_apply_rate30) changes those as well: M19 for L19 and J19 for I19, with
  the same bytes in every place that L19 and I19 write. Checked in emulation on the camera's own encoder code. Two A1s record with it (28 and 29 December 2026).

  59.94p AND 50p (kit 0.14; asked for by jacky5ting-ops, issue 4 of the A1 II kit). The sensor side needs nothing here either: for full-frame 4K at 59.94p and 50p the camera
  picks the modes 0x820 and 0x2820, the ones of 29.97p. In them the sensor reads 59.94 (or 50) frames a second at either frame rate, and the taller
  read-out fits into one such frame: 3,189 rows, of the 5,056 that there is time for (5,888 at 50p). Missing was the encoder side again: 22 more entries
  of its tables. --rate60 (the launcher open_gate_apply_rate60) is --rate30 with one more step for them, H19, which H20 puts back. It covers XAVC S 4K,
  XAVC S-I 4K and the 4:2:0 10-bit settings of XAVC HS 4K. The 4:2:2 10-bit settings of XAVC HS 4K are left out at 59.94p and 50p: their reference
  pictures would need 59 MB, and the memory that the camera has for them is 50.8 MB. Checked in emulation on the camera's own encoder code. 59.94p
  records on an A1 (rrm30008, 29 December 2026) and on an A1 II (jacky5ting-ops, the day before); nobody has reported 50p.

  THE FREEZE (kit 0.15 warns of it before it writes, and again in its last lines). The output size is set for each format and not for each frame rate, so the camera asks its
  encoder tables for 3840x2560 at every frame rate. Where no step changed an entry, it finds none. With kit 0.14 and --rate60, XAVC HS 4K at 59.94p with 4:2:2 10-bit
  is such a case: the recording stayed at 0:00, the card light went on blinking, and neither the menu nor USB answered until the battery had been out for 10 seconds; the camera
  did not restart (rrm30008 on an A1, issue 2, 29 December 2026). In emulation the camera's own search comes back empty in the same way for 29.97p, 50p and 59.94p after the plain
  apply, for 50p and 59.94p after --rate30, and after each of them for 100p, 119.88p and S&Q. Nobody has reported trying those. not_set_up() names them. No step of the
  open gate changed for this: only what the scripts say.

  A PAL CAMERA (kit 0.15; found by marcusguacamole on an A1 II, issue 5 of its kit's repository, the first run on a PAL camera that anyone has reported). With still images this camera
  runs its sensor at 60 Hz, whatever NTSC/PAL Selector says. So on a PAL camera the way into Movie changes to 50 Hz, and the camera then works out the stored records of
  all its sensor modes again, from the tables in its memory. The open gate's tables are among them, so nearly all of it comes through. But for the vertical sampling
  ratio the camera's routine can only write a whole number: 2, where the open gate needs 27/16. So the four records lose it (4 of the 22 places of L5). From that ratio the camera works out which part of the picture goes
  into the file: a clip would hold the normal 16:9 picture, 1.185 times too tall. The way back does the same. S&Q and playback do not, and an NTSC camera never changes.
  So on a PAL camera a run starts with the mode dial on MOVIE (the film symbol), at 4K 25p, and that stays there until the last clip. One PAL A1 II took every step like
  that and kept them all in Movie; nobody has reported it from an A1, whose code is the same.
  sensor_form() reads which form the sensor side went on in, and the closing check knows the state (what_it_says.worked_out_again()). Shown in emulation on the camera's own
  routines, which give the very bytes of that tester's dump. What it leaves out is a repair of the state: a cold boot, and the same run on MOVIE, is the way.

  THE REAL ROWS (kit 0.15; R5, --real-rows). Up to kit 0.14 the stored records of this step kept the camera's own sampling ratio. The camera's resize calculation then takes the middle 2,430
  of the 2,880 rows and stretches them to 2,560: the normal 16:9 framing, 1.185 times too tall. The one time it ran, on an A1, for six seconds, that went unnoticed, by us as well.
  Now the records carry the ratio of L5, and the whole picture goes into the file in its right shape: shown with the camera's own calculation in emulation, which for other states
  gives the very numbers that three dumps of testers' cameras hold (emu_fit_rows_a1.py, in the modding folder). On 31 December 2026 it recorded on an A1 (hehemetaball-stack, issue 5):
  264 pictures in the right shape, no restart, and no more detail than with L5, not even at 3x magnification. So L5 stays the one to use.

  THE COLUMNS (kit 0.16; T5, test5). The camera makes each picture in two halves, left and right. One number in the right half's record is the first COLUMN that this half hands on: 16 in
  the full-frame 4K modes, where the halves overlap. Our builder had taken it for a row: the one on which the first stage starts, rounded up to 16. In the open gate and the real rows that
  stage starts on row 14, as in stock, and 16 is right. In test 5 it starts on row 458, and the number became 464: the right half handed on 832 of its 1,280 columns. Such a
  picture is never finished, and after 11 of them the camera restarts by itself. So up to kit 0.15 this test could only restart a camera, whatever its sensor sends. Now the number is the
  camera's own again. The open gate of kit 0.11 had the same fault (32 instead of 16), and that is the most likely reason for its two restarts on an A1 II (its kit 5.3). All of it comes from
  the camera's own tables and code, read and run on a PC. The corrected test has not run on a camera.

  WHAT TO RUN, in this order:
    apply  the full open gate (the launcher open_gate_apply)
    apply --rate30  the same with 29.97p (30p) as well (the launcher open_gate_apply_rate30): after the plain one has worked on your camera
    apply --rate60  the same with 59.94p and 50p (60p / 50p) too (the launcher open_gate_apply_rate60): after the plain one as well
    test5  only if the full open gate restarts the camera. T5 only (ogbb_a1_v6): the full height, with the stock-size picture taken from the
           BOTTOM of the frame. It shows whether the rows below the stock band arrive.
    test7  only if the full open gate's picture has bands or a colour cast. P16 only (fhband_a1_v4): the picture window on, with as many rows as
           stock, moved up by 120 rows of the picture. No stage can run out of rows. The framing moves by about 5% of the picture height: more
           of the scene at the TOP, less at the bottom. A clean clip says that the window and the map are right, and that the fault is in the
           full height itself.
  Each ends with the closing Movie check. A restart is harmless (the patch is memory only; the camera comes back stock).

  apply    L5 sensor side (ogsq_a1_v5), L16 output size (outsz2560_a1_v1), L19 encoder side (ogfile2560_hs_s_a1_v2), I19 XAVC S-I 4K
           (ogfilesi2560_a1_v1), S16 screen at 3:2 (lcdratio32_a1_v1), C19 the C3 preview routine (lcdcycle_a1_v1).
           --no-screen leaves out S16 and C19; --no-meta uses N19 (the MP4 headers keep 3840x2160); --no-si leaves out I19;
           --real-rows uses R5 for L5; --rate30 uses M19 and J19 (29.97p as well: ogfile2560_hs_s_a1_v3, ogfilesi2560_a1_v2);
           --rate60 does so too and adds H19 (59.94p and 50p: ogfile2560r60_a1_v1);
           --panel-3x2 adds W16 (lcdfill_a1_v1). A step that finds its bytes already applied says NOTHING TO DO and counts as passed.
  putback  the reverse: C20, (W17,) S17, H20, J20, M20, L17, L6 (R6 with --real-rows; steps that find stock say NOTHING TO DO). H20, J20 and M20
           put back whichever encoder steps were applied (H19; I19 or J19; L19, N19 or M19). Put the screen back with the preview in its 3:2 state
           (press C3 until it is). A cold boot (battery out for 10 seconds) also undoes everything.
  screen / screen-putback   only the screen steps or their put back.

The closing Movie check: the script asks you to unplug, watch the picture in Movie and plug in again, and runs the read-only dump itself. It
says whether the camera restarted after the steps (restart_log.py) and whether every place that it looks at still holds what they wrote
(what_it_says.py), and reads what the four stored records program, the sensor's window
registers, the resize view, the panel type, the screen state and the camera's logs. Nothing is written in that session.

WHAT DONE IS WORTH (kit 0.9, 2026-12-24; found with zve10ii-open-gate-test issue 17): every place was written, and read back from the camera, in
that USB session. It holds until the camera restarts, is switched off or goes to sleep: then the steps are gone. A camera that restarts by itself leaves USB and comes back, which
looks like an unplug from here if it is away for GONE seconds or more. So the texts say to run dump_info before the camera is switched off or the
battery comes out: its last lines tell the two apart. The sentences stand in what_it_says.py.

THE EXIT CODE (kit 0.14; asked about by jacky5ting-ops, issue 4 of the A1 II kit): 0 when every step ended in DONE or NOTHING TO DO and the closing check, if there is one, says that
everything is in place. 1 when the run stopped before that. 3 when the steps were applied, but the closing check found something else or did not finish: the last
lines say which.

Rules it keeps:
- It writes only after the read-only check of this kit says VERDICT READY: in the same session (the default), or, with --replug, the
  newest saved check_readonly.
- It stops at the first step that does not end in DONE or NOTHING TO DO, and says what state that leaves.
- Each step is one pinned library; the runner (a1_run.py) refuses any other bytes (in one session: each write must be that step's
  pinned library, in the planned order).
Nothing is written to a firmware file or to the camera's settings. What is written lives in the running camera's memory. A cold boot (battery
out for 10 seconds) removes it, and so does any restart. The power switch, like a sleep (power saving), only suspends the main processor: on an
A1 II that removed what is on the camera core and left the encoder side, which is not a state to record in. So keep the A1 on and awake from the
first step to the last clip, and take the battery out to be sure of stock.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
import ct1_common as c  # noqa: E402
import a1_run  # noqa: E402
import restart_log  # noqa: E402
import what_it_says  # noqa: E402

FIRMWARE = a1_run.FIRMWARE
STEPS = {"apply": ("L5", "L16", "L19", "I19"), "putback": ("H20", "J20", "M20", "L17", "L6"), "screen": ("S16", "C19"), "screen-putback": ("C20", "S17"),
         # optional RAM-only hot/dead-pixel fix (ddxbase_a1_v1; OFFLINE-EMULATED ONLY — not yet tested on physical hardware):
         # apply writes cave before commit; putback undoes commit before zeroing cave.
         "hotpixel": ("D16", "E16", "F16", "G16"), "hotpixel-putback": ("G17", "F17", "E17", "D17"),
         # the tests (README.md): the picture window with as many rows as stock (if the picture has bands), the bottom of the full-height frame (if the apply restarts)
         "test7": ("P16",), "putback-test7": ("P17",), "test5": ("T5",), "putback-test5": ("T6",)}
TESTS = ("test7", "test5")
WHOLE = ("apply", "putback")
HELPER_LABEL = "a1read_v6 "                       # the read-only helper of this kit: a check made with another kit does not count
RUNNER = HERE / "a1_run.py"
LISTER = HERE.parent / "CT1_usb_first_contact" / "ct1_stage2_service.py"
# Where the camera has to stand for a run: at still images, or on a PAL camera in Movie (A PAL CAMERA, above).
ON_STILL = "the mode dial on P, A, S or M (still images)"
ON_MOVIE = "the mode dial on MOVIE (the film symbol)"
STAND = "%s; on a PAL camera %s, at 4K 25p" % (ON_STILL, ON_MOVIE)
MOVIE = ("Movie (the mode dial on Movie, the film symbol; 24p (23.98p) in XAVC HS 4K, XAVC S 4K or XAVC S-I 4K, or on a PAL camera 25p in XAVC S 4K or "
         "XAVC S-I 4K; APS-C S35 Shooting Off; Proxy Recording off)")
MOVIE_30 = ("Movie (the mode dial on Movie, the film symbol; File Format XAVC S 4K or XAVC S-I 4K, Rec Frame Rate 30p (25p on a PAL camera); "
            "APS-C S35 Shooting Off; Proxy Recording off)")
MOVIE_60 = MOVIE_30.replace("30p (25p on a PAL camera)", "60p (50p on a PAL camera)")
AT_24P = ("0x8c0", "0x28c0")                      # the 23.98p modes of the four that the open gate changes; 29.97p and 59.94p are 0x820 or 0x2820


def say(text=""):
    print(text, flush=True)


def count(n):
    return "1 step" if n == 1 else "%d steps" % n


def sessions():
    """Saved sessions of this kit, newest first: (folder, manifest)."""
    root = c.PRIVATE_ROOT
    out = []
    if root.is_dir():
        for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True):
            try:
                out.append((folder, json.loads((folder / "manifest.json").read_text(encoding="utf8"))))
            except (OSError, ValueError):
                continue
    return out


def last_check():
    """The newest saved read-only check of this kit that fetched a result: (folder name, ready?) or None. A check that stopped before the
    camera answered says nothing and is skipped. A check made with another kit does not count: its header is not this helper's."""
    for folder, man in sessions():
        res = man.get("results", {})
        f = (res.get("ct6", {}).get("result") or {}).get("s3")
        if res.get("which") in ("check", "dump") and f:       # a dump makes every check the check makes, and gives the same verdict
            current = HELPER_LABEL in f.get("header", "") and "ILCE-1 4.00" in f.get("header", "")
            return folder.name, current and bool(f.get("ready")) and not f.get("identity_differs")
    return None


def last_result_sha():
    """The SHA-256 of the result the newest session fetched: the runner deletes a result left on the RAM disk only if it has this hash."""
    for _, man in sessions():
        try:
            return man["results"]["ct6"]["result"]["sha256"]
        except (KeyError, TypeError):
            continue
    return None


def usb_state():
    r = subprocess.run([sys.executable, "-I", "-B", str(LISTER), "--list"], capture_output=True, text=True, encoding="utf8", errors="replace", cwd=str(LISTER.parent))
    import re
    m = re.search(r"libusb sees: (\d+) Sony mass-storage device\(s\).*?, (\d+) Sony service device\(s\)", r.stdout)
    if not m:
        return "other"
    return "drive" if int(m.group(1)) == 1 and int(m.group(2)) == 0 else "service" if int(m.group(2)) else "other"


def wait_for_drive(first, timeout=600):
    asked, end = False, time.time() + timeout
    while usb_state() != "drive":
        if not asked:
            say()
            if first:
                say("The camera is not showing as a USB drive. Turn it on (%s)," % STAND)
                say("  wait until you see the picture, and connect USB (USB Connection Mode: Mass Storage (MSC)).")
            else:
                say(">>> Unplug the USB cable from the camera and plug it in again.")
                say(">>> Do NOT power the camera off or pull the battery: that would leave the steps half done.")
            say("Waiting for the camera (Ctrl+C to stop) ...")
            asked = True
        if time.time() > end:
            return False
        time.sleep(2)
    return True


GONE = 8                                          # seconds in a row without the camera on USB that count as an unplug
AWAY = ("(A camera that restarts by itself leaves USB and comes back too. If that takes %d seconds or more, this goes on before you have unplugged "
        "anything, and the dump says so.)" % GONE)


def wait_for_replug(timeout=900, state=None, clock=time):
    """Wait until the cable was out (no camera on USB for GONE seconds in a row) and the camera shows up as a USB drive again. False on
    timeout. When a session ends, the camera leaves USB by itself and is back as a drive within 1 to 3 seconds: that is not a replug. A camera that
    restarts by itself leaves USB and comes back too; when that takes longer it looks like a replug, and the dump tells the two apart."""
    state = state or usb_state
    end, since, out = clock.time() + timeout, None, False
    while clock.time() <= end:
        seen = state()
        if seen == "other":
            since = clock.time() if since is None else since
            out = out or clock.time() - since >= GONE
        elif seen == "drive" and out:
            return True
        elif since is not None and not out:
            since = None
            say("(The camera is back on USB after a moment. After a session it does that by itself, and a camera that restarts does it too: the closing check will")
            say(" say so. Still waiting: unplug the cable and leave it out while you look.)")
        clock.sleep(1)
    return False


class FakeBus:
    """A clock and a USB bus that play a list of (seconds, state): the offline check of wait_for_replug()."""

    def __init__(self, *script):
        self.now, self.script = 0.0, script

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def state(self):
        end = 0
        for seconds, seen in self.script:
            end += seconds
            if self.now < end:
                return seen
        return self.script[-1][1]


def replug_selftest():
    global say
    keep, said = say, []
    say = lambda text="": said.append(text)
    cases = []
    try:
        own = ((2, "service"), (3, "other"))                  # the end of a session, as every saved log shows it
        bus = FakeBus(*own, (999, "drive"))
        cases.append((not wait_for_replug(60, bus.state, bus) and len(said) == 2, "the camera's own re-connect after a session is not taken for a replug"))
        bus = FakeBus(*own, (10, "drive"), (20, "other"), (999, "drive"))
        cases.append((wait_for_replug(60, bus.state, bus) and bus.now >= 35, "a real unplug and replug after it is"))
        bus = FakeBus((1, "service"), (30, "other"), (999, "drive"))
        cases.append((wait_for_replug(60, bus.state, bus) and bus.now >= 31, "a cable pulled at once counts too"))
        bus = FakeBus((5, "drive"), (4, "other"), (10, "drive"), (15, "other"), (999, "drive"))
        cases.append((wait_for_replug(60, bus.state, bus) and bus.now >= 34, "a cable out for 4 seconds does not count, the next time does"))
        bus = FakeBus((5, "drive"), (999, "other"))
        cases.append((not wait_for_replug(60, bus.state, bus), "a camera that does not come back ends in the timeout"))
    finally:
        say = keep
    for ok, what in cases:
        say("%s  closing check: %s" % ("PASS" if ok else "FAIL", what))
    if not all(ok for ok, _ in cases):
        raise SystemExit("STOP: the replug check's self-test failed. Nothing was sent to any device.")


def si_left_out(steps):
    """--no-si: the encoder steps without the one for XAVC S-I 4K, so that format is not set up."""
    return bool({"L19", "N19", "M19"} & set(steps)) and not {"I19", "J19"} & set(steps)


def not_set_up(a):
    """The frame rates and formats that this apply leaves without an entry in the camera's encoder tables (THE FREEZE, above)."""
    if a.rate60:
        return "XAVC HS 4K at 60p or 50p with a 4:2:2 10bit setting, 120p, 100p and S&Q"
    return ("" if a.rate30 else "30p, ") + "60p, 50p, 120p, 100p and S&Q"


def freeze_warning(a):
    """The freeze (kit 0.15): above the last lines before the questions, so that the window's dialogs show it too, and again at the end."""
    out = ["NOT SET UP BY THIS APPLY: %s. Do not record in them: such a recording can FREEZE THE CAMERA." % not_set_up(a),
           "  It happened to an A1, in XAVC HS 4K at 60p with a 4:2:2 10bit setting: the recording stayed at 0:00, and neither the menu nor USB answered any more.",
           "  If that happens: battery out for 10 seconds, then apply again."]
    if a.what == "apply" and not a.rate60:
        out.append("  For 60p or 50p run open_gate_apply_rate60." if a.rate30 else "  For 30p run open_gate_apply_rate30, for 60p or 50p open_gate_apply_rate60.")
    return out


def record_in(a):
    """The last lines of an apply: what it set up, what it did not, and what that can do."""
    at_24p, others = ("XAVC HS 4K or XAVC S 4K", "XAVC S 4K") if a.no_si else ("XAVC HS 4K, XAVC S 4K or XAVC S-I 4K", "XAVC S 4K or XAVC S-I 4K")
    out = ["While it is applied, record only in what it sets up, always full frame:"]
    if a.rate60:
        out += ["  24p (23.98p) in %s; 30p (25p on a PAL camera) in %s;" % (at_24p, others),
                "  60p (50p on a PAL camera) in XAVC S 4K, XAVC S-I 4K, or XAVC HS 4K with a 4:2:0 10bit record setting."]
    elif a.rate30:
        out += ["  24p (23.98p) in %s; 30p (29.97p; 25p on a PAL camera) in %s." % (at_24p, others)]
    else:
        out += ["  24p (23.98p) in %s, or on a PAL camera 25p in %s." % (at_24p, others)]
    return out + freeze_warning(a) + ["Do not use %s8K, the Super 35 / APS-C crop or Proxy Recording either." % ("XAVC S-I 4K (its step was left out), " if a.no_si else "")]


def movie_setting(steps):
    """The movie setting that a run with these steps is to be looked at in: 30p after apply --rate30 and 60p after apply --rate60, which is what those are for."""
    text = MOVIE_60 if "H19" in steps else MOVIE_30 if "M19" in steps else MOVIE
    return text.replace(", XAVC S 4K or XAVC S-I 4K", " or XAVC S 4K").replace("XAVC S 4K or XAVC S-I 4K", "XAVC S 4K") if si_left_out(steps) else text


def only_24p(f, steps):
    """What to say when 29.97p (or 59.94p) was set up as well, but the camera was in a 23.98p mode when the closing dump was made. (On a PAL camera all four modes are
    25p, and its stored records say so.)"""
    mode = ((f.get("decoded") or {}).get("resize_view") or {}).get("mode")
    if "M19" not in steps or mode not in AT_24P or "PAL" in str((f.get("stored_records") or {}).get(mode)):
        return []
    rate, exact = ("60p", "59.94p") if "H19" in steps else ("30p", "29.97p")
    return ["The camera was at 24p (23.98p) when this was read, so this run does not show yet whether %s (%s) records." % (rate, exact),
            ">>> Please set %s in XAVC S 4K%s, record a few seconds, and run dump_info before the camera is switched off." % (rate, "" if si_left_out(steps) else " or XAVC S-I 4K")]


def sensor_form(steps):
    """The form in which the newest run wrote the stored records of the sensor side: "PAL" (50 Hz) or "NTSC" (60 Hz); "" if no step of this run loses anything when the camera
    works them out again. The library takes the form that the camera is in, and with still images that is 60 Hz on a PAL camera too (A PAL CAMERA, above)."""
    if not set(steps) & set(a1_run.SAYS.rebuilt):
        return ""
    for _, man in sessions():
        res = man.get("results") or {}
        for e in (res.get("one_session") or {}).get("steps") or [dict(res, step=res.get("which"))]:
            text = (((e.get("ct6") or {}).get("result") or {}).get("s3") or {}).get("timing_variant")
            if e.get("step") in a1_run.SAYS.rebuilt and text:
                return "PAL" if "PAL" in text else "NTSC"
    return ""


def where_to_stand(form):
    """The line under step 2 of the closing check, by sensor_form()."""
    return {"PAL": ["       The mode dial is on MOVIE already: leave it there until you have your clips. (The open gate went on in its form for 50 Hz, PAL. On the way to still images the camera would drop a part of it.)"],
            "NTSC": ["       (IS YOUR CAMERA SET TO PAL? The open gate went on in its form for 60 Hz, so a part of it is lost on the way into Movie. Then battery out for 10 seconds, and",
                     "       run this again with the mode dial on MOVIE (the film symbol), at 4K 25p.)"]}.get(form, [])


def neither_form(f):
    """What to say when a sensor step refused the stored records: they hold neither the camera's own values nor this kit's."""
    if not any("hold neither timing variant" in ln for ln in (f or {}).get("problem_lines", ())):
        return []
    return ["That is what a PAL camera leaves after the way between still images and Movie with an open gate applied (README.md, On a PAL camera). Nothing was written.",
            "  Battery out for 10 seconds: that puts everything back. To apply: with %s, at 4K 25p, and connect USB when you see the picture." % ON_MOVIE]


def saw_4k_movie(f):
    """Whether the camera was in one of the four 4K movie modes when this dump was made (or in none since the last one)."""
    d = f.get("decoded") or {}
    return (d.get("resize_view") or {}).get("mode") in a1_run.DESIGN_MODES or (d.get("sensor_window_registers_now") or {}).get("state") not in (None, "another mode")


def closing_answer(f, steps):
    """What the closing dump says about these steps: "in place", or what it found instead; and the lines that say so. "In place" takes both: no restart,
    and every place that the dump looks at holds what the steps wrote, on the camera core, on the encoder side and for the screen."""
    restart = (f.get("restart") or {}).get("state", "not known")
    log = restart_log.describe(f["restart"], "A1") if f.get("restart") else []
    held, words = what_it_says.closing(f, steps, a1_run.SAYS)
    if held == "worked out again":                            # a PAL camera on its way between still images and Movie: known, and nothing to report
        return held, ["!" * 78, *words, "!" * 78, ">>> Unplug USB now, and take the battery out for 10 seconds."]
    if held == "in place" and restart != "restarted" or held == "not looked at" and restart == "no restart":
        return "in place", ["NO RESTART. " + words[0], *words[1:], *(ln for ln in log[1:] if "WHAT THIS SAYS" not in ln)]
    unsure = held not in ("gone", "in place")                 # a part is still there, or not every place could be read
    out = ["!" * 78, *(words if unsure else ["THE STEPS ARE NOT IN THE CAMERA'S MEMORY ANY MORE:"] if restart != "restarted" else []), *log]
    if held == "encoder only":
        out.append("  (that is the camera core; the encoder side still holds its steps)")
    if restart == "restarted":
        out += ["What you saw after the restart was the stock picture. This is a result, not a fault of the run: please send the newest folders in",
                "camera_private, and say what the camera's log does not: what the screen did after you set Movie (odd or dark for a few seconds, then a",
                "normal picture?), whether you had pressed REC by then, and which recording mode, focus mode and SteadyShot setting were on."]
    else:
        out.append("Please send the newest folders in camera_private, and say whether the camera was switched off, went to sleep or had its battery out.")
    out += ["!" * 78, ">>> Leave the camera on and run dump_info." if held == "not known" else ">>> Unplug USB now, and take the battery out for 10 seconds." if unsure else
            ">>> Unplug USB now. Nothing needs putting back."]
    return held if unsure else restart if restart != "no restart" else held, out


def closing_selftest(steps):
    """closing_answer() on made-up dumps of a camera that holds these steps, all of them or not. Nothing is sent to any device."""
    cam, places, seen = a1_run.SAYS, a1_run.expected()["cp_sites"], [k for k in steps if k not in a1_run.SAYS.elsewhere]
    core, encoder = [k for k in seen if not k.endswith("19")], [k for k in seen if k.endswith("19")]

    def answer(held, change=None, state=None, words=None, **kw):
        f = a1_run.check_result(what_it_says.read_out(held, cam, places, change=change, words=words, **kw).encode())["s3"]
        left = a1_run.any_left(f, steps)
        wrote = "20261227T000000Z"
        start = {"kind": "restart", "start": restart_log.utc(wrote) + 40, "exact": True, "reason": []}
        f["restart"] = dict(restart_log.verdict(b"", wrote, None, left), state=state or ("no restart" if left else "switched off"), written_utc=wrote, starts=[start], restart=0)
        got, lines = closing_answer(f, steps)
        return got, "\n".join(lines)

    names = [x["name"] for x in places if what_it_says.agreement(a1_run.check_result(what_it_says.read_out(seen, cam, places, change={x["name"]: "STOCK"}).encode())["s3"], seen, cam)[2]]
    good = answer(seen)
    cases = [(good[0] == "in place" and good[1].startswith("NO RESTART. Everything is still in place: ") and "!!!" not in good[1], "every place holds its value and no restart: in place")]
    for state, want in (("STOCK", "partly"), ("OTHER", "partly"), ("NOT READ", "not known")):
        got = [answer(seen, {n: state}) for n in names if len(seen) > 1 or len(names) > 1]
        cases.append((all(g[0] == want and "NO RESTART" not in g[1] and "Everything is still in place" not in g[1] and "Do not record" in g[1] for g in got),
                      "any one of the %d places on the camera core at %s: %s, and it says not to record" % (len(names), state, want)))
    if core and encoder:
        slept = answer(encoder)
        cases.append((slept[0] == "encoder only" and "ONLY THE ENCODER SIDE" in slept[1] and "battery out for 10 seconds" in slept[1], "only the encoder side is left (a sleep): a mixed state"))
        if any(k in cam.preview_steps for k in seen) and "L5" in seen:
            c3 = [answer(encoder, words=w) for w in a1_run.preview_words().values()]
            cases.append((len(c3) == 4 and all(g[0] == "partly" and "NO RESTART" not in g[1] and "restart since the steps were applied: none" not in g[1] and "went to sleep" in g[1]
                                               and "Do not record" in g[1] for g in c3), "a sleep, and C3 pressed after it: not in place, and not called a camera that never slept"))
        cases.append((answer(core)[0] == "partly" and answer(encoder, {"av-cam.bin": "NOT READ"})[0] != "in place", "the camera core without the encoder side: not in place"))
    if set(seen) & set(cam.rebuilt):
        pal, half = answer(seen, system="pal", again=a1_run.DESIGN_MODES), answer(seen, system="pal", again=a1_run.DESIGN_MODES[:1])
        cases.append((pal[0] == "worked out again" and all(ln in pal[1] for ln in cam.rebuilt_words) and "Please send" not in pal[1] and "Everything is still in place" not in pal[1]
                      and "ON MOVIE" in pal[1] and half[0] == "partly" and "Please send" in half[1] and answer(seen, system="pal")[0] == "in place",
                      "a PAL camera that has been in Still since: it says why a part is gone, and to apply on MOVIE; one record alone is not taken for that"))
        cases.append((where_to_stand("PAL") and where_to_stand("NTSC") and not where_to_stand("") and neither_form({"problem_lines": ["!! the stored records hold neither timing variant (x)"]})
                      and not neither_form({"problem_lines": []}) and not neither_form(None), "the sensor side's form (50 or 60 Hz) has its lines, and so has a refusal of records in neither form"))
    modes = [not_in_4k({"decoded": {"resize_view": {"mode": m}, "sensor_window_registers_now": {"state": "another mode"}}}) for m in ("0x8c1", "0x5001", "0x5000")]
    cases.append(("APS-C / SUPER 35 CROP" in modes[0][0] and a1_run.CROP_MENU in modes[0][1] and all(len(m) == 1 and "NOT IN A 4K MOVIE MODE" in m[0] for m in modes[1:])
                  and "APS-C S35 Shooting Off" in MOVIE, "a clip made in the APS-C / Super 35 crop: it says so, and which setting to change"))
    seen_at = lambda mode, system="NTSC": only_24p({"decoded": {"resize_view": {"mode": mode}}, "stored_records": {mode: "applied (%s)" % system}}, steps)
    rate = "60p" if "H19" in steps else "30p" if "M19" in steps else ""                       # what this run is to be looked at in; "" = 24p or 25p
    cases.append((all((rate and "whether %s (" % rate in " ".join(seen_at(m)) and ">>> Please set %s in" % rate in " ".join(seen_at(m))) if rate else not seen_at(m) for m in AT_24P)
                  and not any(seen_at(m) for m in ("0x820", "0x2820", "0x5001", None)) and not only_24p({}, steps) and not any(seen_at(m, "PAL") for m in AT_24P)
                  and [x for x in ("30p", "60p") if "Rec Frame Rate %s (" % x in movie_setting(steps)] == ([rate] if rate else []) and ("M19 writes 48 more places" in good[1]) == bool(rate)
                  and all(x in movie_setting(steps) for x in ("APS-C S35 Shooting Off", "Proxy Recording off")),
                  "it asks for %s, names the places that nobody looked at, and says so when the clip was made at 24p" % rate if rate else "it asks for 24p or 25p, and says nothing about 30p or 60p"))
    stock, again = answer([]), answer([], state="restarted")
    cases.append((stock[0] == "switched off" and again[0] == "restarted" and "NOT IN THE CAMERA'S MEMORY" in stock[1] and "BY ITSELF" in again[1], "nothing left: switched off, or restarted by itself"))
    for ok, what in cases:
        say("%s  closing check: %s" % ("PASS" if ok else "FAIL", what))
    if not all(ok for ok, _ in cases):
        raise SystemExit("STOP: the closing check's self-test failed. Nothing was sent to any device.")


def not_in_4k(f):
    """What to say when everything is in place but the camera was in none of the open gate's modes when the closing dump was made."""
    if a1_run.crop(f) == "movie":
        return ["Everything is in place, but the camera was in its APS-C / SUPER 35 CROP (see above), so this does not show the open gate yet.",
                ">>> Set %s to Off." % a1_run.CROP_MENU]
    return ["Everything is in place, but the camera was NOT IN A 4K MOVIE MODE since then, so this shows nothing about it yet."]


def movie_session(steps):
    """The closing read-only session: what the camera did in Movie, and whether everything that was applied is still in place. Returns "in place", what
    it found instead (closing_answer), or None if there is no result."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: it says whether everything is still in place or the camera restarted, and records its state.")
    say(">>> 1. Unplug the USB cable. Leave it out during steps 2 and 3.")
    say(">>> 2. Set %s." % movie_setting(steps))
    for ln in where_to_stand(sensor_form(steps)):
        say(ln)
    say("       Watch the rear screen for 15 seconds and remember what you see: a normal picture, or anything odd (lines, colours, black parts, a")
    say("       dark screen for a few seconds and then a normal picture = a restart)?")
    if "C19" in steps:
        say("       Press C3 a few times: the picture should get narrower bands (2:1, 2.25:1, 2.4:1) and come back to 3:2.")
    say(">>> 3. Only after those 15 seconds: record one clip of 3 to 5 seconds. (If the camera restarts, we then know whether you were recording.)")
    if "H19" in steps:
        say("       Please note the frame rate of that clip: at 30p and at 60p the camera uses the same sensor mode, so this check cannot tell the two apart.")
    say(">>> 4. Plug the USB cable in again, still in Movie. Do NOT switch the camera off, and do not let it go to sleep.")
    for tries_left in (1, 0):
        say(AWAY)
        say(what_it_says.WAITING)
        if not wait_for_replug():
            say(what_it_says.NOT_BACK)
            return None
        cmd = [sys.executable, "-I", "-B", str(RUNNER), "dump", "--go", "--firmware-shown", FIRMWARE]
        clear = last_result_sha()
        if clear:
            cmd += ["--clear-result", clear]
        rc = subprocess.run(cmd).returncode
        which, f = step_outcome()
        say()
        if rc or which != "dump" or not f:
            say(what_it_says.NOT_FINISHED)
            return None
        state, answer = closing_answer(f, steps)
        if state != "in place" or saw_4k_movie(f):
            break
        for ln in not_in_4k(f):
            say(ln)
        if tries_left:
            say(">>> Unplug the cable, set %s," % movie_setting(steps))
            say("    watch the screen for 15 seconds, only then record a short clip, and plug the cable in again, still in Movie.")
        else:
            say("Please run dump_info after you have been in Movie, before the camera is switched off.")
    for ln in answer:
        say(ln)
    if state != "in place":
        return state
    for ln in only_24p(f, steps):
        say(ln)
    decoded = f.get("decoded") or {}
    w = (decoded.get("design_mode_windows") or {}).get("0x8c0")
    if w:
        say("The 4K 24p mode's stored record programs a %d-row window, band row %d (%s; stock 2430 rows from band row 222)." % (w["height"], w["band_row"], w["state"]))
    mc = decoded.get("matrix_column_2_window_cells")
    if mc:
        say("The sensor set-up of the 4K modes: %s (%s)." % (a1_run.window_text(mc["cells"]), mc["state"]))
    panel = (decoded.get("display") or {}).get("panel_types")
    if panel:
        say("The rear panel reports type %d (%s), the viewfinder type %d (%s)." % (panel["rear"], panel["rear_aspect"], panel["evf"], panel["evf_aspect"]))
        if panel["rear"] == 3:
            say("  A 3:2 rear panel: run screen with --panel-3x2 (it adds W16) so that the picture fills it.")
    say("(While a state of this kit is applied the read-only check may say NOT READY: that is expected, the sites hold its bytes.)")
    say(">>> Unplug USB now.")
    return state


def step_outcome():
    for _, man in sessions():
        f = man.get("results", {}).get("ct6", {}).get("result", {}).get("s3")
        return (man.get("results", {}).get("which"), f) if f else (None, None)
    return None, None


def plan(a):
    """The steps of one run, in order."""
    steps = STEPS[a.what]
    if a.no_meta:
        steps = tuple("N19" if k == "L19" else k for k in steps)
    if a.rate30:
        steps = tuple({"L19": "M19", "I19": "J19"}.get(k, k) for k in steps)
    if a.rate60:                                              # one more encoder step, after the two that it goes with
        steps += ("H19",)
    if a.no_si:
        steps = tuple(k for k in steps if k not in ("I19", "J19", "J20"))
    if a.real_rows:
        steps = tuple({"L5": "R5", "L6": "R6"}.get(k, k) for k in steps)
    scr, scr_back = STEPS["screen"], STEPS["screen-putback"]
    if a.panel_3x2:
        scr, scr_back = ("S16", "W16", "C19"), ("C20", "W17", "S17")
    if a.what == "screen":
        return scr
    if a.what == "screen-putback":
        return scr_back
    if a.what in ("hotpixel", "hotpixel-putback"):
        return steps
    if a.hotpixel:
        steps = (steps + STEPS["hotpixel"]) if a.what == "apply" else (STEPS["hotpixel-putback"] + steps)
    if a.what in WHOLE and not a.no_screen:
        steps = steps + scr if a.what == "apply" else scr_back + steps
    return steps


# ------------------------------------------------------------ one USB session (one_session.py, 2026-11-29)

NOT_READY_TEXT = b"a1read a1read_v6 check for ILCE-1 4.00; read-only\n== summary\nVERDICT NOT READY (simulated)\n== done\n"


def check_ready(facts):
    """The read-only check as last_check() reads a saved one: this kit's helper, this camera's software, VERDICT READY. (ok, text)"""
    f = facts.get("s3") or {}
    head = f.get("header", "")
    current = HELPER_LABEL in head and "ILCE-1 4.00" in head
    ok = bool(facts.get("header_ok")) and current and bool(f.get("ready")) and not f.get("identity_differs")
    return ok, "%s%s" % (f.get("verdict", "no verdict line"), "" if ok else ": nothing is written unless the read-only check says READY")


def one_session_plan(steps, applying):
    """The read-only check first for a run that writes (nothing is written unless it says READY), then the steps."""
    return (("check",) if applying else ()) + tuple(steps)


def kit_adapter(plan):
    import one_session as osn
    return osn, osn.KitAdapter(a1_run.R, a1_run.c, a1_run, check_ok=check_ready, name="a1_one_session_%dsteps" % len(plan))


def one_session_selftest(plan):
    """The whole plan as ONE session on the simulated camera (one_session.selftest). Nothing is sent to any device."""
    osn, ad = kit_adapter(plan)
    libs = osn.libraries(plan, ad)
    good, bad = osn.selftest(plan, libs, ad)
    if plan[0] == "check":                                         # this kit's gate: a check that says NOT READY stops before any write
        keep = a1_run.run_helper
        a1_run.run_helper = lambda data: (NOT_READY_TEXT, "canned") if a1_run.WHICH == "check" else keep(data)   # use() puts it in the runner
        try:
            s, sim, stopped = osn.simulate(plan, libs, ad)
        finally:
            a1_run.run_helper = keep
        writes = [e["name"] for e in s.events if e["kind"] == "service_out"].count("SET_FILE2")
        (good if stopped and writes == 1 else bad).append("the read-only check says NOT READY: the session stops after it, no write step is sent")
    for line in good:
        say("PASS  one session: " + line)
    for line in bad:
        say("FAIL  one session: " + line)
    if bad:
        raise SystemExit("STOP: the one-session self-test failed. Nothing was sent to any device.")
    say("%s in ONE session on the simulated camera: every check passed. Nothing was sent to any device." % count(len(plan)))


def one_session_apply(what, plan, shown, applying):
    """Every step in ONE USB session: one wait for the camera, the read-only check first (a run that writes), no replug. Stops at the first
    step that is not done; a step whose undo did not complete always stops."""
    try:
        ready = wait_for_drive(True)
    except KeyboardInterrupt:
        ready = False
    if not ready:
        say()
        say("STOPPED: the camera did not show up as a USB drive. Nothing was sent.")
        raise SystemExit(1)
    osn, ad = kit_adapter(plan)
    libs = osn.libraries(plan, ad)
    say()
    say("%s in ONE USB connection (no replug)%s. Each library is the pinned one; the session stops at the first step that is not"
        % (count(len(plan)), ", the read-only check first" if plan[0] == "check" else ""))
    say("done. Before it, the whole plan runs on the simulated camera, and each library passes its own refusals and self-test.")
    import platform
    res = osn.run_live(plan, libs, ad, shown, first_clear=last_result_sha(),
                       record={"which": "one_session", "model": a1_run.MODEL, "what": what,
                               "pc": {"platform": platform.platform(), "python": sys.version.split()[0]}})
    rec = res.get("one_session") or {}
    for n, e in enumerate(rec.get("steps", []), 1):
        say("Step %d (%s): %s." % (n, e.get("step"), e.get("text")))
    if rec.get("done") == len(plan):
        return
    n = rec.get("stopped_at")
    say()
    say("STOPPED %s: %s." % ("at step %d (%s)" % (n, plan[n - 1]) if n else "before the first step", str(res.get("one_session_stop") or "see the lines above").replace("before the first step: ", "", 1)))
    if n and plan[n - 1] != "check":
        say(what_it_says.IF_IT_RESTARTED)
    checked = plan[0] == "check" and rec.get("done", 0) >= 1
    written = rec.get("done", 0) - (1 if checked else 0)          # write steps that passed
    if plan[0] == "check" and not checked:
        say("The read-only check did not say READY (or did not finish): NOTHING WAS WRITTEN. Its lines are above.")
        say("Start from a cold boot (battery out for 10 seconds) with %s, and run this again." % STAND)
        if "did not come back as a service device" in str(res.get("one_session_stop")):
            say("Do take the battery out first: when one A1 was tried again without that, it restarted by itself. The try after that worked.")
        say("(If a state or test of this kit is applied in this power-on, the check says NOT READY: put it back, or pull the battery, first.)")
    elif written == 0:
        say("No step of this run was %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
    else:
        say("Steps before it are %s, the rest are not. To be sure of the camera's state: cold boot it (battery out for 10 seconds)."
            % ("applied" if applying else "put back"))
        say("If the camera does not take a second library in one session, run this again after a cold boot with --replug.")
    ct6 = (rec.get("steps") or [{}])[-1].get("ct6") or {}
    for line in neither_form((ct6.get("result") or {}).get("s3")):
        say(line)
    if ct6.get("library_sent") and ct6.get("library_on_camera_after") is not False:
        say("This step's library may still be on the camera's service partition (a cold boot does not remove it). It is not loaded again")
        say("  by itself, and the next run of any launcher of this kit deletes it before doing anything else.")
    say("Please send the newest folders in camera_private.")
    raise SystemExit(1)


CREDIT = ["%s %s (build %s) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern" % (c.KIT_NAME, c.KIT_VERSION, c.KIT_BUILD),
          "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."]


def main():
    for line in CREDIT:                                                     # Appropriate Legal Notices (GPL-3.0 section 0; NOTICE term 1b)
        say(line)
    say()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=sorted(STEPS))
    ap.add_argument("--dry-run", action="store_true", help="show the steps and what each would send; nothing is sent")
    ap.add_argument("--no-screen", action="store_true", help="with apply or putback: without the screen steps (S16 and C19 / C20 and S17)")
    ap.add_argument("--selftest", action="store_true", help="each step's self-test on the simulated camera, and the whole run as ONE simulated session; nothing is sent")
    ap.add_argument("--replug", action="store_true", help="the old way: each step in its own USB session, with an unplug and replug in between "
                                                          "(and the newest saved check_readonly must say READY first)")
    ap.add_argument("--movie-check", action="store_true", help="after screen: also end with the read-only check in Movie (apply and the tests always do)")
    ap.add_argument("--no-movie-session", action="store_true", help="with apply or a test: without the closing read-only check in Movie")
    ap.add_argument("--no-meta", action="store_true", help="with apply: the encoder step without the MP4 header heights (N19); the headers keep saying 3840x2160")
    ap.add_argument("--no-si", action="store_true", help="with apply or putback: without the XAVC S-I 4K step (I19 or J19 / J20)")
    ap.add_argument("--real-rows", action="store_true", help="with apply or putback: the real-rows sensor step (R5 / R6) instead of L5 / L6")
    ap.add_argument("--rate30", action="store_true", help="with apply: the encoder steps with 29.97p (30p) as well (M19 for L19, J19 for I19); the put back is the same either way")
    ap.add_argument("--rate60", action="store_true", help="with apply: --rate30, and one more encoder step for 59.94p and 50p (H19); the put back is the same either way")
    ap.add_argument("--panel-3x2", action="store_true", help="with apply, putback, screen or screen-putback: also the 3:2-panel screen words (W16 / W17); only if a dump read rear panel type 3")
    ap.add_argument("--hotpixel", action="store_true", help="with apply or putback: also apply/put back the optional RAM-only hot/dead-pixel fix ddxbase_a1_v1 (D16-G16 / G17-D17; OFFLINE-EMULATED ONLY)")
    a = ap.parse_args()
    if a.movie_check and a.no_movie_session:
        raise SystemExit("--movie-check and --no-movie-session say opposite things. Nothing was sent.")
    whole = a.what in WHOLE
    if a.panel_3x2 and a.what not in ("apply", "putback", "screen", "screen-putback"):
        raise SystemExit("--panel-3x2 goes with apply, putback, screen or screen-putback. Nothing was sent.")
    if (a.no_screen or a.no_si or a.hotpixel) and not whole:
        raise SystemExit("--no-screen, --no-si and --hotpixel go with apply or putback. Nothing was sent.")
    if a.real_rows and not whole:
        raise SystemExit("--real-rows goes with apply or putback. Nothing was sent.")
    if a.no_meta and a.what != "apply":
        raise SystemExit("--no-meta goes with apply (the put back puts back every encoder version). Nothing was sent.")
    rate = "--rate60" if a.rate60 else "--rate30"
    a.rate30 = a.rate30 or a.rate60                  # 60p comes on top of 30p
    if a.rate30 and a.what != "apply":
        raise SystemExit("%s goes with apply (the put back puts back every encoder version). Nothing was sent." % rate)
    if a.no_meta and a.rate30:
        raise SystemExit("--no-meta and %s do not go together (the 29.97p encoder step has the MP4 header heights). Nothing was sent." % rate)
    if a.no_si and a.rate60:
        raise SystemExit("--no-si and --rate60 do not go together (the 59.94p encoder step has XAVC S-I 4K entries too). Nothing was sent.")
    steps = plan(a)
    applying = a.what in ("apply", "screen", "hotpixel") + TESTS
    for k in steps:                                  # every library must be the pinned one before anything starts
        name, sha, _ = a1_run.WRITE_STEPS[k]
        p = a1_run.S3 / name
        if not p.is_file() or c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    movie = applying and not a.no_movie_session and (a.what not in ("screen", "hotpixel") or a.movie_check)
    oplan = one_session_plan(steps, applying)          # (plan() is this script's step list)
    say("A1 4.00, %s: %s, %s" % (a.what, count(len(steps)), "one USB session per step, with a replug in between" if a.replug else
                                       "all in ONE USB session" + (", after the read-only check in the same session" if applying else "")))
    if not a.replug and applying:
        say("  0. check  %s  (library %s...)" % ("the read-only check: nothing is written unless it says VERDICT READY", a1_run.PINS["check"][1][:16]))
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, a1_run.WRITE_STEPS[k][2], a1_run.WRITE_STEPS[k][1][:16]))
    if movie:
        say("  then the closing check in Movie, read-only: are the steps still in place, or did the camera restart? Nothing is written in it.")
    elif a.movie_check:
        say("  (--movie-check goes with apply, screen or a test: there is no closing check after %s)" % a.what)
    if a.dry_run or a.selftest:
        mode = "--selftest" if a.selftest else "--dry-run"
        for k in (oplan if not a.replug else steps):
            say()
            say("--- %s, %s:" % (k, "its self-test on the simulated camera" if a.selftest else "what the session would send"))
            r = subprocess.run([sys.executable, "-I", "-B", str(RUNNER), k, mode], capture_output=True, text=True, encoding="utf8", errors="replace")
            out = (r.stdout.rstrip() or r.stderr.rstrip()).splitlines()
            say("\n".join(out[-4:] if a.selftest else out))
            if r.returncode or (a.selftest and not any("all checks passed" in x for x in out)):
                raise SystemExit("STOP: %s's %s failed:\n%s" % (k, mode, (r.stderr or r.stdout)[-1200:]))
        if not a.replug:
            say()
            one_session_selftest(oplan)
        if movie:
            replug_selftest()
            closing_selftest(steps)
        say()
        say("Self-test only: nothing was sent to any device." if a.selftest else "Dry run only: nothing was sent to any device.")
        return
    chk = last_check()
    if a.replug and applying and (chk is None or not chk[1]):     # in one session the check runs first in the same connection instead
        raise SystemExit("The newest saved read-only check of this kit %s. Run check_readonly first and get VERDICT READY. Nothing was sent."
                         % ("does not exist" if chk is None else "(%s) does not say READY" % chk[0]))
    say()
    say("This WRITES into the running camera's memory (not its firmware, not its settings).")
    if applying:
        if a.what == "hotpixel" or a.hotpixel:
            say("HOT/DEAD-PIXEL FIX (ddxbase_a1_v1): OFFLINE-EMULATED ONLY — not yet tested on physical hardware.")
            say("  Applies ddxcopy_a1 (412 B at 0xb11d90) then hook 0x7d63f0, then ddxbase_a1 (156 B at 0xb11f4c) then hook 0x7d6ca0 (RAM only, no flash writes).")
            say("  Put back reverses the order (G17 -> F17 -> E17 -> D17). Battery out for 10 seconds returns the camera to stock.")
        if a.what == "test7":
            say("THIS SENSOR STEP HAS NOT RUN ON AN A1 YET. On an A1 II an earlier test 7 did: no blue cast, but bands of its own every 30 rows, because")
            say("  it moved the picture by 224 rows. This one moves it by 120. It was checked against the A1's own firmware in emulation only.")
        elif a.what not in ("screen", "hotpixel"):
            if a.what == "apply" and not a.real_rows:
                say("THIS OPEN GATE HAS RECORDED: two A1s made clean 3:2 clips with it on 28 and 29 December 2026 (kits 0.13 and 0.14, XAVC HS 4K 23.98p), without a restart,")
                say("  the longest two minutes, with AF-C. An A1 II has done more with the same values: a take of 3 minutes in XAVC S-I 4K, and a clip with SteadyShot on. Still open")
                say("  on an A1: whether AF-C stays on the subject, SteadyShot, 25p, long takes, and playback in the camera. Please tell us what you find.")
            elif a.what == "apply":
                say("THIS SENSOR STEP HAS RECORDED ON AN A1: on 31 December 2026 (kit 0.15), for 11 seconds in XAVC S 4K at 23.98p, in the right shape and without a restart. Its owner compared")
                say("  the clip with one of the plain open_gate_apply and saw no more detail, not even at 3x magnification. So the plain one stays the one to use. Nobody has reported")
                say("  long takes, 30p, 60p, XAVC HS or XAVC S-I with this one.")
            else:
                say("THIS TEST HAS NOT RUN ON A CAMERA IN THIS FORM YET. Up to kit 0.15 it had a fault of ours that restarts any camera, so it could not have told us anything: the right half")
                say("  of the picture handed on only 832 of its 1,280 columns. It is corrected now, and checked against the A1's own firmware code and tables in emulation only.")
                say("  The sensor step of open_gate_apply does not have that fault, and it records.")
        if a.what not in ("screen",):
            say("  Possible outcomes are listed in README.md. A restart is harmless: the patch is memory only, the camera comes back stock.")
        if a.what == "apply":
            say("  No test has to run before it. If its picture has bands or a colour cast, send us a short clip of it, then run test7_window.")
        if a.what == "test5":
            say("  This one is for the case that open_gate_apply restarted the camera.")
        if a.what == "test7":
            say("  This one is for the case that the picture of open_gate_apply had bands or a colour cast.")
        if a.rate60:
            say("  --rate60: the encoder is set up for 60p (59.94p; 50p on a PAL camera) and 30p (29.97p) as well as for 24p and 25p. 60p has recorded on an A1 (29 December 2026,")
            say("  XAVC HS 4K with a 4:2:0 10bit setting, 21 seconds) and on an A1 II, 30p on two A1s (up to 4:32 minutes). NOBODY HAS REPORTED 50p YET. The other steps are those of the")
            say("  plain open_gate_apply, and 24p works as with it. At 60p and 50p use XAVC S 4K, XAVC S-I 4K, or XAVC HS 4K with a 4:2:0 10bit record setting.")
        elif a.rate30:
            say("  --rate30: the encoder is set up for 29.97p (30p) as well as for 23.98p and 25p. 30p has recorded on two A1s (28 and 29 December 2026, XAVC S 4K and XAVC S-I 4K,")
            say("  up to 4:32 minutes). The other steps are those of the plain open_gate_apply, and 24p works as with it.")
        if a.real_rows:
            say("  --real-rows: the first scaler keeps all 2,880 rows. Try it only after the default (squeezed) apply has worked on your camera.")
    else:
        say("It has to follow an apply of this kit (with the same --no-si / --real-rows choices).")
    say("A cold boot (battery out for 10 seconds) returns the camera to stock. On an A1 II a SLEEP (power saving) or the POWER SWITCH undid only a part")
    say("of it, and a clip recorded then is no good. So keep the camera ON AND AWAKE until you have your clips. In the camera's menu, before you go on:")
    say("  MENU > Setup > Power Setting Option: set Power Save Start Time to Off.")
    if a.what in ("apply",) + TESTS:
        if a.what in TESTS:
            say("You need a clip to compare with: the camera on a TRIPOD, manual focus, and a short STOCK clip of the scene (XAVC HS 4K 23.98p, or")
            say("  XAVC S 4K 25p on a PAL camera). Record it BEFORE the cold boot below, and do not move the camera or the lens afterwards.")
        say("SteadyShot: set it to OFF (and say so in your report if you also try Active).")
        say("The APS-C / SUPER 35 CROP: set %s to OFF. The open gate is for the full frame" % a1_run.CROP_MENU)
        say("  only: in the crop the clip is the normal 16:9 picture, stretched. On Auto, an APS-C lens switches the crop on by itself.")
        if a.what == "apply":
            say()
            for line in freeze_warning(a):
                say(line)
            say()
        say("Before you go on: a charged battery, and a cold boot (battery out for 10 seconds) with the camera set like this:")
        say("  NTSC (24p, 30p, 60p): %s. If it has been in Movie or S&Q since the battery was out, cold boot it again." % ON_STILL)
        say("  PAL (25p, 50p): %s, at 4K 25p, AND LEAVE IT THERE: on the way from still images into Movie a PAL camera drops a part of the open gate." % ON_MOVIE)
        say("  Connect USB only when you see the picture. (If this state is already applied in this power-on, its steps will say NOTHING TO DO: that is fine.)")
    else:
        say("Before you go on: a charged battery, and the camera where it was for the apply (%s)." % STAND)
    if input("Firmware version in the camera's menu: ").strip() != FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % FIRMWARE)
    if input("Type YES to write to the camera's memory: ").strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    if not a.replug:
        one_session_apply(a.what, oplan, FIRMWARE, applying)
    for n, k in enumerate(steps if a.replug else (), 1):
        if not wait_for_drive(n == 1):
            raise SystemExit("The camera did not show up as a USB drive. Stopped before step %d (%s)." % (n, k))
        say()
        say("=" * 78)
        say("Step %d of %d: %s, %s" % (n, len(steps), k, a1_run.WRITE_STEPS[k][2]))
        cmd = [sys.executable, "-I", "-B", str(RUNNER), k, "--go", "--writes-memory", "--firmware-shown", FIRMWARE]
        clear = last_result_sha()
        if clear:
            cmd += ["--clear-result", clear]
        rc = subprocess.run(cmd).returncode
        which, f = step_outcome()
        if rc or which != k or not f or not f.get("ok"):
            say()
            say("STOPPED at step %d (%s): %s" % (n, k, "the session did not finish" if rc or which != k or not f else "outcome " + f["outcome"]))
            say("Steps before it are %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
            for line in neither_form(f):
                say(line)
            say(what_it_says.IF_IT_RESTARTED)
            say("Please send the newest folders in camera_private.")
            raise SystemExit(1)
    say()
    say("Done: %s (%s)." % (count(len(steps)), a.what))
    if applying:
        for line in what_it_says.done_means(steps, a1_run.SAYS, a.what == "screen"):
            say(line)
    if a.what == "test7":
        say("test7: only the sensor's picture window is switched on, with as many rows as stock, moved up by 120 rows of the picture.")
        say("  Compare the clip you are about to record with your stock clip of the same scene (tripod, same focus):")
        say("  MOVED AND CLEAN: about 5% of the picture height MORE of the scene at the TOP and less at the bottom, as clean as the stock clip")
        say("         -> the window is right. Bands or a colour cast in open_gate_apply's picture then come from the full height, not from the window.")
        say("  BANDS or a COLOUR CAST -> please send a short clip of a plain, bright surface too: how far apart the bands are says where they come from.")
        say("  SAME: exactly the stock framing -> the window registers do nothing in this mode.")
        say("  Also report any restart, or a coloured or black band at an edge.")
    if a.what == "test5":
        say("test5: the full-height sensor step, with the stock-size picture taken from the BOTTOM of the frame (everything else stock).")
        say("  Compare the clip you are about to record with your stock clip of the same scene (tripod, same focus), at the BOTTOM edge:")
        say("  A) a normal 16:9 picture framed about 9% LOWER than stock (more of the scene at the bottom, less at the top), no band, no restart")
        say("     -> the sensor sends its full height.")
        say("  B) a purple or black band at the bottom (up to 18% of the height) and/or a restart -> rows are still missing.")
        say("  Report A or B (a photo of the screen helps) and whether the recording works. Stripes or a colour cast in the extra rows are")
        say("  possible (the sensor's fixed-row corrections are stock); report them, they are not the question here.")
    if a.what == "apply":
        if a.no_meta:
            say("The files' MP4 headers say 3840x2160 (--no-meta): editors may open them squeezed; a remux to 3840x2560 fixes that.")
        else:
            say("The files' MP4 headers (tkhd, stsd, Sony's PROF) now say 3840x2560: editors should open them at 3:2 without a remux.")
            say("  Sony's XML (in the file and the sidecar) still says 3840x2160, 16:9.")
        say("8K CANNOT RECORD while this is applied (the encoder step gives the 8K class the 4K memory). Put back or a cold boot restores 8K.")
        say("In-camera playback of the 3840x2560 clips is expected to work (the A1's decoder code is the A7 IV's), but it is not traced")
        say("  end to end: try ONE clip, and if the camera says it cannot display it, do not retry; check clips on a computer.")
    if (a.what == "screen" or not a.no_screen) and a.what in ("apply", "screen"):
        say("The screen steps: in Movie the rear screen and the viewfinder should now show the whole picture at 3:2 (bars left and right on a")
        say("  4:3 panel are normal). A circle should look round.")
        say("  C3 cycles the preview 3:2 -> 2:1 (1.33x lens) -> 2.25:1 (1.5x) -> 2.4:1 (1.6x) -> 3:2, in Movie only; the file does not change.")
        say("  While this is applied C3 does not run the function assigned to it in Movie, and every 16:9 picture is shown at 3:2.")
        say("  Please report: the screen in each C3 state (a photo of something round helps), and whether the focus frames sit right.")
    if applying:
        state = movie_session(steps) if movie else "in place"
        if not movie:
            say(">>> BEFORE you unplug: set %s. Then unplug USB." % movie_setting(steps))
            say("  Watch the screen: a restart is quick (about 3 seconds: an odd or black picture, then the normal one) and returns the camera to stock.")
            for line in what_it_says.TO_FIND_OUT:
                say(line)
        elif state not in ("in place", None):                 # closing_answer() has said what it found, and what to do
            raise SystemExit(3)
        say()
        if a.what in TESTS:
            say("While the test is applied use only 4K at 23.98p (25p on a PAL camera), full frame. Then go back to stock: %s_putback, or battery out" % a.what)
            say("  for 10 seconds. Please send the newest folders in camera_private, with one frame each of the stock clip and the test clip.")
        else:
            if a.what == "screen":
                say("These are only the screen steps. Record in what your open gate sets up (its last lines named the frame rates and formats): any other can freeze the camera.")
            else:
                for line in record_in(a):
                    say(line)
                if sensor_form(steps) == "PAL":
                    say("This is a PAL camera: stay on MOVIE. After a visit to still images: battery out for 10 seconds, and apply again on MOVIE.")
            say("If the picture has bands or a colour cast, please send a short clip of a plain, bright surface with your report. Then test7_window can")
            say("  help to find the cause. If the camera restarts, test5_bottom_band can.")
            say("To return to stock: battery out for 10 seconds. After a sleep or the power switch: the same, then apply again.")
        for line in what_it_says.if_it_restarts("Replug USB"):
            say(line)
        if state is None:                                    # the last words of a run that nobody has confirmed
            say()
            for line in what_it_says.NOT_CONFIRMED:
                say(line)
            raise SystemExit(3)


if __name__ == "__main__":
    main()
