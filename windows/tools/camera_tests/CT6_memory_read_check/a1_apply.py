# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 (ILCE-1) firmware 4.00: apply, or put back, the open-gate state in the camera's MEMORY.

  python a1_apply.py test5 | test0 | test1 | test2  [--dry-run]                   (the diagnostics: run test5 first)
  python a1_apply.py putback-test5 | putback-test0  [--dry-run]                   (T6 / B6: put back test5 or test0 only)
  python a1_apply.py ladder  [--dry-run | --selftest]       (after test5: test5's design with the picture 0..256 rows lower, rung by rung)
  python a1_apply.py apply    [--no-screen] [--no-meta] [--no-si] [--real-rows] [--panel-3x2] [--dry-run]
  python a1_apply.py putback  [--no-screen] [--no-si] [--real-rows] [--panel-3x2] [--dry-run]
  python a1_apply.py screen | screen-putback  [--panel-3x2] [--dry-run]
  every one also takes --selftest (each step's self-test, nothing sent), --replug and --movie-check (below)

ONE USB SESSION (2026-11-29): every step of a run goes to the camera in ONE service session (one_session.py): one wait for the camera as a
USB drive, no unplugging between steps. A run that writes (apply, screen, the tests) starts that session with the kit's READ-ONLY check
(check_readonly's library): nothing is written unless it says VERDICT READY, so no separate check_readonly run is needed first. Each step is
still the pinned library, run by a1_run.py's own per-library code; the session stops at the first step that does not end in DONE or NOTHING
TO DO. Before the camera, the whole plan runs on the simulated camera. NOT RUN ON AN A1 YET (it ran on an A7 IV and an FX2).
  --replug       the old way: each step in its own USB session, with an unplug and replug in between (and the newest saved
                 check_readonly must say READY first)
  --movie-check  after apply, screen or a test: the closing read-only dump in Movie (a second connection; see below). Off by default;
                 the test launchers pass it: on this camera a restart is quick and easy to miss, and that dump reads the logs that show one.
  --dry-run / --selftest also run the whole plan as ONE simulated session (not with --replug).

The A1 port (2026-11-28) of the open-gate state that works on the A7 IV, A7S III and FX3: a true 3840x2560 file of the whole 3:2 sensor,
shown at 3:2 on the rear screen, with the C3 button cycling an anamorphic preview. NOTHING OF THIS KIT HAS RUN ON AN A1. How it is built
(modding/A1_PORT.md and its part notes):
  - The A1 reads its full-frame 4K picture 2x2-binned from a 16:9 band of the sensor (4320x2430). The sensor sets that band with two
    register-matrix cells (start block, half-height); L5 sets them to the full height in the 4K modes' own sensor setting (4320x2880, 3:2),
    keeps the 4K mode's line timing, and squeezes the taller picture into the stock 4320x2430 first-stage picture (the A7 IV's ogsq_v3 method),
    in the four drive modes that share the 4K picture records (0x820, 0x2820, 0x8c0, 0x28c0).
    --real-rows uses R5 instead: the same window, and the first scaler keeps all 2,880 rows (the second scaler then makes 3840x2560 at 1.125 on
    both axes).
  - L16 makes the 4K output 3840x2560; L19 sets up the XAVC HS 4K and XAVC S 4K encoders and the MP4 headers for it; I19 does the same for
    XAVC S-I 4K (--no-si leaves it out).
  - S16 makes a 4:3 rear screen and viewfinder show the picture at 3:2 (the A7S III's step; the A1's panels are expected to be 4:3, the
    closing dump reads the panel type); --panel-3x2 adds W16, the A7 IV's step for a 3:2 panel. C19 makes C3, in movie mode, cycle the
    preview 3:2 -> 2:1 -> 2.25:1 -> 2.4:1 -> 3:2 (de-squeeze for 1.33x, 1.5x and 1.6x anamorphic lenses; the file does not change).
  - No raw-write-buffer step: the A1's stock buffer already holds the taller first stage (also at 2 bytes per pixel, unlike the A1 II's).

  WHY THE DIAGNOSTICS COME FIRST. The A1 II has this same sensor, the same sensor tables and ran this same sensor design (2026-11-26):
  every step applied, but the live view showed the picture moved up with an empty band at the bottom and the camera restarted itself
  ('S-Ele Refresh ng': a stage waited for rows that did not arrive). Why is not known. The A1's processing side is an older generation
  than the A1 II's (its raw buffer is larger, it has no resize override), so the A1 may behave differently; the tests tell:
    test5  T5 only (ogbb_a1_v1): the full-height sensor step with the stock-size 2,446-row picture taken from the BOTTOM of the frame:
           a normal 16:9 picture framed ~9% LOWER than stock if the sensor delivers its full height; a purple/black band at the bottom
           (~18%) and a restart if only ~2,462 lines arrive
    test0  B5 only (fhband_a1_v1): only the sensor's window registers and the read-out length: the framing moves UP by ~9% if the sensor
           follows the registers, stays as stock if not
    test1  L5 only (the squeezed full-height sensor step, nothing else)
    test2  R5 only (the same window, the first scaler keeps every row)
  each followed by the closing read-only dump. A restart is harmless (the patch is memory only; the camera comes back stock).

  apply    L5 sensor side (ogsq_a1_v1), L16 output size (outsz2560_a1_v1), L19 encoder side (ogfile2560_hs_s_a1_v2), I19 XAVC S-I 4K
           (ogfilesi2560_a1_v1), S16 screen at 3:2 (lcdratio32_a1_v1), C19 the C3 preview routine (lcdcycle_a1_v1); each its own USB
           session. --no-screen leaves out S16 and C19; --no-meta uses N19 (the MP4 headers keep 3840x2160); --no-si leaves out I19;
           --real-rows uses R5 for L5; --panel-3x2 adds W16 (lcdfill_a1_v1). A step that finds its bytes already applied says NOTHING
           TO DO and counts as passed.
  putback  the reverse: C20, (W17,) S17, I20, L20, L17, L6 (R6 with --real-rows; steps that find stock say NOTHING TO DO). Put the
           screen back with the preview in its 3:2 state (press C3 until it is). A cold boot (battery out for 10 seconds) also undoes everything.
  screen / screen-putback   only the screen steps or their put back.

The closing session (apply, screen and the tests): the script asks for Movie and an unplug and replug and runs the read-only dump itself,
which reads what the four stored records program (the window), the register matrix's window cells, the resize view, the panel type, the
screen state and the camera's logs. Nothing is written in that session.

Rules it keeps:
- It writes only after the read-only check of this kit says VERDICT READY: in the same session (the default), or, with --replug, the
  newest saved check_readonly.
- It stops at the first step that does not end in DONE or NOTHING TO DO, and says what state that leaves.
- Each step is one pinned library; the runner (a1_run.py) refuses any other bytes (in one session: each write must be that step's
  pinned library, in the planned order).
Nothing is written to a firmware file or to the camera's settings. What is written lives in the running camera's memory. A cold
boot (battery out for 10 seconds) removes it, and so, very likely, does the power switch: every A1 power-on, even after a battery
pull, restores a saved boot snapshot (WARMBOOT), coprocessor memory included (first run, 2026-11-29). So does any restart. Keep the
A1 switched on from the first step to the last.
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

FIRMWARE = a1_run.FIRMWARE
STEPS = {"apply": ("L5", "L16", "L19", "I19"), "putback": ("I20", "L20", "L17", "L6"), "screen": ("S16", "C19"), "screen-putback": ("C20", "S17"),
         # the diagnostics (README.md): the bottom band, the sensor window alone, the squeezed sensor step alone, the real-rows sensor step alone
         "test5": ("T5",), "putback-test5": ("T6",), "test0": ("B5",), "putback-test0": ("B6",), "test1": ("L5",), "test2": ("R5",),
         # the full state under the A1 II kit's names: test3 = apply, test4 = apply --real-rows
         "test3": ("L5", "L16", "L19", "I19"), "test4": ("R5", "L16", "L19", "I19")}
WHOLE = ("apply", "putback", "test3", "test4")
RUNNER = HERE / "a1_run.py"
LISTER = HERE.parent / "CT1_usb_first_contact" / "ct1_stage2_service.py"
STILL = "still images (the Still/Movie/S&Q switch under the mode dial on Still; the mode dial on P, A, S or M)"
MOVIE = ("Movie (the Still/Movie/S&Q switch on Movie; File Format XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera; "
         "Proxy Recording off)")


def say(text=""):
    print(text, flush=True)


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
            current = "a1read_v1 " in f.get("header", "") and "ILCE-1 4.00" in f.get("header", "")      # this kit's helper only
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
                say("The camera is not showing as a USB drive. Turn it on, set %s, connect USB (USB Connection Mode: Mass Storage (MSC))." % STILL)
            else:
                say(">>> Unplug the USB cable from the camera and plug it in again.")
                say(">>> Do NOT power the camera off or pull the battery: that would leave the steps half done.")
            say("Waiting for the camera (Ctrl+C to stop) ...")
            asked = True
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def wait_for_replug(timeout=900):
    """Wait until the camera has been unplugged and shows up as a USB drive again. False on timeout."""
    end = time.time() + timeout
    while usb_state() != "other":                    # still plugged in, as a drive or in service mode
        if time.time() > end:
            return False
        time.sleep(1)
    while usb_state() != "drive":
        if time.time() > end:
            return False
        time.sleep(2)
    return True


def movie_session():
    """The closing read-only session, taken in movie mode."""
    say()
    say("=" * 78)
    say("One more session, and it only READS: it records what the camera holds after the apply, for the report.")
    say(">>> 1. Unplug the USB cable.")
    say(">>> 2. Set %s." % MOVIE)
    say("       Look at the rear screen for five seconds and remember it: the whole 3:2 picture, or anything odd (lines, colours, black parts)?")
    say("       Press C3 a few times: the picture should get narrower bands (2:1, 2.25:1, 2.4:1) and come back to 3:2.")
    say(">>> 3. Plug the USB cable in again, still in Movie.")
    say(">>> Do NOT switch the camera off: on the A1 that very likely removes the patch (every power-on restores a boot snapshot).")
    say("Waiting for the unplug and the replug (Ctrl+C to stop; the patch stays applied either way) ...")
    if not wait_for_replug():
        say("The camera did not come back as a USB drive. The steps are applied all the same.")
        return
    cmd = [sys.executable, "-I", "-B", str(RUNNER), "dump", "--go", "--firmware-shown", FIRMWARE]
    clear = last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = step_outcome()
    say()
    if rc or which != "dump" or not f:
        say("The read-only session did not finish. The steps are applied all the same.")
        return
    rs = f.get("restart") or {}
    if rs.get("state") == "restarted":
        say("!" * 78)
        say("THE CAMERA RESTARTED BY ITSELF after the steps (it takes about 3 seconds and is easy to miss). A restart returns the A1 to")
        say("stock, so the camera is now STOCK and what you saw after the restart was the stock picture.")
        for ln in a1_run.restart_lines(rs)[2:]:
            say(ln)
        say("This is a result, not a fault of the run: please send the newest folders in camera_private and say what the screen did")
        say("right after you set Movie (a few seconds of an odd picture, then black, then a normal picture is what a restart looks like).")
        say("!" * 78)
        say(">>> Unplug USB now. Nothing needs putting back: the restart already did that.")
        return "restarted"
    if rs.get("state") == "no restart":
        say("No restart since the cold boot (kernel log and coprocessor log agree).")
    decoded = f.get("decoded") or {}
    w = (decoded.get("design_mode_windows") or {}).get("0x8c0")
    if w:
        say("The 4K 24p mode's stored record programs a %d-row window, band row %d (%s; stock 2430 rows from band row 222)." % (w["height"], w["band_row"], w["state"]))
    mc = decoded.get("matrix_column_2_window_cells")
    if mc:
        say("The sensor's window cells in the 4K setting: start block %s, half-height %s (%s; open gate 1 and 30)." % (mc["start_block"], mc["half_height"], mc["state"]))
    panel = (decoded.get("display") or {}).get("panel_types")
    if panel:
        say("The rear panel reports type %d (%s), the viewfinder type %d (%s). Please send this folder: it settles the A1's panel shape."
            % (panel["rear"], panel["rear_aspect"], panel["evf"], panel["evf_aspect"]))
        if panel["rear"] == 3:
            say("  A 3:2 rear panel: run screen with --panel-3x2 (it adds W16) so that the picture fills it.")
    say("(After --real-rows the read-only check counts the four picture records as OTHER and says NOT READY: that is expected, they hold R5's bytes.)")
    say(">>> Unplug USB now.")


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
    if a.no_si:
        steps = tuple(k for k in steps if k not in ("I19", "I20"))
    if a.real_rows:
        steps = tuple({"L5": "R5", "L6": "R6"}.get(k, k) for k in steps)
    scr, scr_back = STEPS["screen"], STEPS["screen-putback"]
    if a.panel_3x2:
        scr, scr_back = ("S16", "W16", "C19"), ("C20", "W17", "S17")
    if a.what == "screen":
        return scr
    if a.what == "screen-putback":
        return scr_back
    if a.what in ("apply", "putback", "test3", "test4") and not a.no_screen:
        steps = steps + scr if a.what != "putback" else scr_back + steps
    return steps


# ------------------------------------------------------------ one USB session (one_session.py, 2026-11-29)

HELPER_LABEL = 'a1read_v1 '                  # the read-only helper last_check() accepts

NOT_READY_TEXT = b"a1read a1read_v1 check for ILCE-1 4.00; read-only\n== summary\nVERDICT NOT READY (simulated)\n== done\n"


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
    say("The %d steps in ONE session on the simulated camera: every check passed. Nothing was sent to any device." % len(plan))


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
    say("All %d steps in ONE USB connection (no replug)%s. Each library is the pinned one; the session stops at the first step that is not"
        % (len(plan), ", the read-only check first" if plan[0] == "check" else ""))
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
    say("STOPPED %s: %s." % ("at step %d (%s)" % (n, plan[n - 1]) if n else "before the first step", res.get("one_session_stop") or "see the lines above"))
    checked = plan[0] == "check" and rec.get("done", 0) >= 1
    written = rec.get("done", 0) - (1 if checked else 0)          # write steps that passed
    if plan[0] == "check" and not checked:
        say("The read-only check did not say READY (or did not finish): NOTHING WAS WRITTEN. Its lines are above.")
        say("Start from a cold boot (battery out for 10 seconds) in %s, and run this again." % STILL)
        say("(If a state or test of this kit is applied in this power-on, the check says NOT READY: put it back, or pull the battery, first.)")
    elif written == 0:
        say("No step of this run was %s. To be sure of the camera's state: cold boot it (battery out for 10 seconds)." % ("applied" if applying else "put back"))
    else:
        say("Steps before it are %s, the rest are not. To be sure of the camera's state: cold boot it (battery out for 10 seconds)."
            % ("applied" if applying else "put back"))
        say("If the camera does not take a second library in one session, run this again after a cold boot with --replug.")
    ct6 = (rec.get("steps") or [{}])[-1].get("ct6") or {}
    if ct6.get("library_sent") and ct6.get("library_on_camera_after") is not False:
        say("This step's library may still be on the camera's service partition (a cold boot does not remove it). It is not loaded again")
        say("  by itself, and the next run of any launcher of this kit deletes it before doing anything else.")
    say("Please send the newest folders in camera_private.")
    raise SystemExit(1)


# ------------------------------------------------------------ the ladder (2026-11-29)
# test5 (the stage taken 450 rows down a full-height frame) restarted the camera every time its 4K pipeline ran (4 of 4), while test0 (the
# sensor's window at full height, the stock stage) ran stably in 4K Movie (2 of 2). The ladder takes test5's design with the stage N rows
# down, N = 0, 16, 32, 64, 128, 256 (the same 9 table sites and stored records as test5, other picture records), and runs them upwards
# until the first restart:
#   rung 0 restarts      -> the full-height tables alone stall the camera core, wherever the picture is taken (the frame height the
#                           receiver is told), so the stage position is not the question
#   first restart at N   -> rows arrive at least (previous rung) rows below the stock band's end, but not N: that measures the sensor's line
#                           count in this mode, and rung 0 passing shows test5's own records were not the cause
#   none up to 256       -> at least 256 more rows arrive; test5's 450 is the first known to fail
LADDER = (("D", 0), ("E", 16), ("G", 32), ("H", 64), ("J", 128), ("K", 256))
LADDER_VERSION = "ladder v1 (2026-11-29)"


def rung_verdict(f):
    """What the closing dump of one rung says: "restarted", "ran" (no restart, the camera in a 4K movie mode with the sensor at the
    full-height window), "not tested" (no restart, but not in 4K Movie or not at full height) or "not known" (no logs)."""
    rs = (f.get("restart") or {}).get("state")
    if rs == "restarted":
        return "restarted"
    d = f.get("decoded") or {}
    sw = d.get("sensor_window_registers_now") or {}
    rv = d.get("resize_view") or {}
    full = (sw.get("start_block") or {}).get("shadow") == 1 and (sw.get("half_height") or {}).get("shadow") == 30
    if rs == "no restart" and rv.get("mode") in a1_run.DESIGN_MODES and full:
        return "ran"
    return "not known" if rs in (None, "not known") else "not tested"


def ladder_reading(results):
    """One paragraph: what the ladder's results say."""
    ran = [n for n, v in results if v == "ran"]
    fail = next((n for n, v in results if v == "restarted"), None)
    if fail == 0:
        return ("Rung 0 restarted the camera: the full-height tables stall the camera core even with the picture taken at its stock place. "
                "The rows the receiver is told to expect (2,880) do not arrive; where the stage reads them is not the question.")
    if fail is not None:
        return ("First restart at rung %d, last clean run at rung %d: between %d and %d rows below the stock band's end still arrive from "
                "the sensor in this mode; rung 0 running cleanly shows test5's records were not the cause." % (fail, ran[-1] if ran else 0, ran[-1] if ran else 0, fail))
    if ran and ran[-1] == LADDER[-1][1]:
        return "No restart up to rung 256: at least 256 rows below the stock band arrive; test5 (450) is the first known to fail."
    return "The ladder did not reach a result (a rung was not tested in 4K Movie, or the dump did not finish)."


def run_dump():
    """The read-only dump in its own connection (after the unplug and replug). Returns the dump's facts, or None."""
    cmd = [sys.executable, "-I", "-B", str(RUNNER), "dump", "--go", "--firmware-shown", FIRMWARE]
    clear = last_result_sha()
    if clear:
        cmd += ["--clear-result", clear]
    rc = subprocess.run(cmd).returncode
    which, f = step_outcome()
    return f if not rc and which == "dump" and f else None


def ladder(a):
    rungs = [(k, n) for k, n in LADDER]
    for k, _ in rungs:
        for s in (k + "5", k + "6"):
            name, sha, _ = a1_run.WRITE_STEPS[s]
            p = a1_run.S3 / name
            if not p.is_file() or c.sha256(p.read_bytes()) != sha:
                raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    say("=" * 78)
    say("A1 open gate kit, %s" % LADDER_VERSION)
    say("=" * 78)
    say("A1 4.00, ladder: %d rungs, from the lowest up, each:" % len(rungs))
    say("  one USB session: the read-only check (nothing is written unless READY), then the rung; you unplug and watch the screen in Movie")
    say("  for 15 seconds and plug in again; the read-only dump reads whether the camera restarted; a rung that ran cleanly is put back in")
    say("  one more session before the next. The ladder stops at the first restart (the restart itself returns the camera to stock).")
    for k, n in rungs:
        say("  rung %3d: %s5 / %s6  %s  (library %s...)" % (n, k, k, a1_run.WRITE_STEPS[k + "5"][2], a1_run.WRITE_STEPS[k + "5"][1][:16]))
    if a.dry_run or a.selftest:
        mode = "--selftest" if a.selftest else "--dry-run"
        for s in ["check", "dump"] + [k + x for k, _ in rungs for x in ("5", "6")]:
            r = subprocess.run([sys.executable, "-I", "-B", str(RUNNER), s, mode], capture_output=True, text=True, encoding="utf8", errors="replace")
            out = (r.stdout.rstrip() or r.stderr.rstrip()).splitlines()
            good = not r.returncode and (not a.selftest or any("all checks passed" in x for x in out))
            say("  %-5s %s %s" % (s, mode, "passed" if good else "FAILED"))
            if not good:
                raise SystemExit("STOP: %s's %s failed:\n%s" % (s, mode, (r.stderr or r.stdout)[-1200:]))
        for p in (("check", rungs[0][0] + "5"), (rungs[0][0] + "6",)):       # each rung's two sessions, as ONE simulated session each
            one_session_selftest(p)
        say()
        say("Self-test only: nothing was sent to any device." if a.selftest else "Dry run only: nothing was sent to any device.")
        return
    say()
    say("This WRITES into the running camera's memory (not its firmware, not its settings). Each rung is a test; a restart is expected")
    say("somewhere on the ladder and is harmless: the A1 comes back stock by itself in about 3 seconds.")
    say("Before you go on: a camera that was COLD BOOTED (battery out for 10 seconds), the Still/Movie/S&Q switch on MOVIE, File Format")
    say("XAVC HS 4K 24p (or 25p on a PAL camera), SteadyShot OFF, USB Connection Mode set to Mass Storage (MSC) if you can (if the camera")
    say("asks which USB mode, choose Image Transfer (MSC)), and the USB cable connected. Keep the switch on Movie for the whole ladder.")
    if input("Firmware version in the camera's menu: ").strip() != FIRMWARE:
        raise SystemExit("Not %s. Nothing was sent." % FIRMWARE)
    if input("Type YES to write to the camera's memory: ").strip() != "YES":
        raise SystemExit("Not confirmed. Nothing was sent.")
    results = []
    for k, n in rungs:
        say()
        say("=" * 78)
        say("RUNG %d (%s5): the stock-size picture %d rows lower in a full-height frame" % (n, k, n))
        one_session_apply("ladder rung %d" % n, ("check", k + "5"), FIRMWARE, True)
        say()
        say(">>> 1. Unplug the USB cable now. Keep the switch on MOVIE.")
        say(">>> 2. Watch the rear screen for 15 seconds: a picture, or a dark screen / lines / bars and then black (a restart)?")
        say(">>> 3. Plug the USB cable in again (if the camera asks which USB mode, choose Image Transfer (MSC)).")
        say("Waiting for the unplug and the replug (Ctrl+C to stop) ...")
        if not wait_for_replug():
            results.append((n, "not known"))
            say("The camera did not come back as a USB drive. Stopping the ladder: cold boot the camera (battery out for 10 seconds).")
            break
        f = run_dump()
        v = rung_verdict(f) if f else "not known"
        results.append((n, v))
        say()
        if v == "restarted":
            say("RUNG %d: THE CAMERA RESTARTED (the camera is stock again):" % n)
            for ln in a1_run.restart_lines(f["restart"])[2:]:
                say("  " + ln)
            break
        if v != "ran":
            say("RUNG %d: %s. %s" % (n, v.upper(), "The dump did not finish." if not f else
                "The dump found no restart, but the camera was not in a 4K movie mode with the sensor at the full-height window: was the switch on "
                "Movie with File Format XAVC HS 4K 24p (or 25p)?"))
            say("Putting the rung back and stopping the ladder; run it again from a cold boot.")
            one_session_apply("ladder put back %d" % n, (k + "6",), FIRMWARE, False)
            break
        say("RUNG %d RAN CLEANLY in 4K Movie (no restart; the sensor at the full-height window). Putting it back before the next rung." % n)
        one_session_apply("ladder put back %d" % n, (k + "6",), FIRMWARE, False)
    say()
    say("=" * 78)
    say("LADDER RESULT: " + ", ".join("rung %d %s" % (n, v) for n, v in results))
    reading = ladder_reading(results)
    say(reading)
    out = c.PRIVATE_ROOT / ("ladder_%s.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()))
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"kit": "a1", "firmware": FIRMWARE, "results": results, "reading": reading}, indent=1) + "\n", encoding="utf8")
        say("Saved %s. Please send the newest folders in camera_private and this file, with what the screen showed at each rung." % out.name)
    except OSError as exc:
        say("Could not save the summary (%s); please copy the lines above." % exc)
    say("The camera is stock now (each clean rung was put back; a restart puts everything back). A cold boot makes sure.")
    say("(%s finished)" % LADDER_VERSION)


CREDIT = ["%s %s (build %s) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern" % (c.KIT_NAME, c.KIT_VERSION, c.KIT_BUILD),
          "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."]


def main():
    for line in CREDIT:                                                     # Appropriate Legal Notices (GPL-3.0 section 0; NOTICE term 1b)
        say(line)
    say()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=sorted(STEPS) + ["ladder"])
    ap.add_argument("--dry-run", action="store_true", help="show the steps and what each would send; nothing is sent")
    ap.add_argument("--no-screen", action="store_true", help="with apply or putback: without the screen steps (S16 and C19 / C20 and S17)")
    ap.add_argument("--selftest", action="store_true", help="each step's self-test on the simulated camera, and the whole run as ONE simulated session; nothing is sent")
    ap.add_argument("--replug", action="store_true", help="the old way: each step in its own USB session, with an unplug and replug in between "
                                                          "(and the newest saved check_readonly must say READY first)")
    ap.add_argument("--movie-check", action="store_true", help="after apply, screen or a test: end with the read-only dump in movie mode (a second connection)")
    ap.add_argument("--no-movie-session", action="store_true", help="without the closing read-only session: the default since 2026-11-29 (kept for old launchers)")
    ap.add_argument("--no-meta", action="store_true", help="with apply: the encoder step without the MP4 header heights (N19); the headers keep saying 3840x2160")
    ap.add_argument("--no-si", action="store_true", help="with apply or putback: without the XAVC S-I 4K step (I19 / I20)")
    ap.add_argument("--real-rows", action="store_true", help="with apply or putback: the real-rows sensor step (R5 / R6) instead of L5 / L6")
    ap.add_argument("--panel-3x2", action="store_true", help="with apply, putback, screen or screen-putback: also the 3:2-panel screen words (W16 / W17); only if a dump read rear panel type 3")
    a = ap.parse_args()
    if a.movie_check and a.no_movie_session:
        raise SystemExit("--movie-check and --no-movie-session say opposite things. Nothing was sent.")
    if a.what == "ladder":
        if a.no_screen or a.no_si or a.real_rows or a.panel_3x2 or a.no_meta or a.replug:
            raise SystemExit("ladder takes only --dry-run, --selftest (it has its own read-only dumps). Nothing was sent.")
        return ladder(a)
    whole = a.what in WHOLE
    if a.panel_3x2 and a.what not in ("apply", "putback", "screen", "screen-putback", "test3", "test4"):
        raise SystemExit("--panel-3x2 goes with apply, putback, screen or screen-putback. Nothing was sent.")
    if (a.no_screen or a.no_si) and not whole:
        raise SystemExit("--no-screen and --no-si go with apply, putback, test3 or test4. Nothing was sent.")
    if a.real_rows and a.what not in ("apply", "putback"):
        raise SystemExit("--real-rows goes with apply or putback (test2 and test4 are the real-rows targets). Nothing was sent.")
    if a.no_meta and a.what not in ("apply", "test3", "test4"):
        raise SystemExit("--no-meta goes with apply (the put back L20 puts back either encoder step). Nothing was sent.")
    steps = plan(a)
    applying = a.what in ("apply", "screen", "test0", "test1", "test2", "test3", "test4", "test5")
    for k in steps:                                  # every library must be the pinned one before anything starts
        name, sha, _ = a1_run.WRITE_STEPS[k]
        p = a1_run.S3 / name
        if not p.is_file() or c.sha256(p.read_bytes()) != sha:
            raise SystemExit("%s is missing or is not the pinned build. Nothing was sent." % name)
    movie = applying and a.movie_check
    oplan = one_session_plan(steps, applying)          # (plan() is this script's step list)
    say("A1 4.00, %s: %d steps, %s" % (a.what, len(steps), "one USB session per step, with a replug in between" if a.replug else
                                       "all in ONE USB session" + (", after the read-only check in the same session" if applying else "")))
    if not a.replug and applying:
        say("  0. check  %s  (library %s...)" % ("the read-only check: nothing is written unless it says VERDICT READY", a1_run.PINS["check"][1][:16]))
    for n, k in enumerate(steps, 1):
        say("  %d. %s  %s  (library %s...)" % (n, k, a1_run.WRITE_STEPS[k][2], a1_run.WRITE_STEPS[k][1][:16]))
    if movie:
        say("  then one read-only session (dump) in Movie: it records the state for the report. Nothing is written in it.")
    elif a.movie_check:
        say("  (--movie-check goes with apply, screen or a test: there is no closing session after %s)" % a.what)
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
        say("NOTHING OF THIS KIT HAS RUN ON AN A1 YET. The same method works on the A7 IV, A7S III and FX3; on the A1 every step was")
        say("  checked against the A1's own firmware code and tables in emulation only. Possible outcomes are listed in README.md.")
        if a.what in ("apply", "test1", "test2", "test3", "test4"):
            say("  On the A1 II (the same sensor) this sensor step left an empty band at the bottom and the camera restarted itself. The A1 may")
            say("  or may not do the same: run test5_bottom_band first if you have not, and report it. A restart is harmless (memory only).")
        if a.real_rows:
            say("  --real-rows: the first scaler keeps all 2,880 rows. Try it only after the default (squeezed) apply has worked on your camera.")
    else:
        say("It has to follow an apply of this kit (with the same --no-si / --real-rows choices).")
    say("A cold boot (battery out for 10 seconds) returns the camera to stock, and so, very likely, does the power switch on the A1:")
    say("so KEEP THE CAMERA SWITCHED ON from now until the script says it is finished.")
    if a.what in ("apply", "test0", "test1", "test2", "test3", "test4", "test5"):
        say("SteadyShot: set it to OFF for every test (and say so in your report if you also try Active).")
        say("Before you go on: %s, a charged battery," % STILL)
        say("and a camera that was cold booted and has not been in Movie or S&Q since. (If it starts in Movie: set the switch to Still,")
        say("pull the battery for 10 seconds, put it back and switch on: it starts in stills.)")
        say("(If the open-gate state is already applied in this power-on, its steps will say NOTHING TO DO: that is fine.)")
    else:
        say("Before you go on: a charged battery, and %s." % STILL)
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
            say("Please send the newest folders in camera_private.")
            raise SystemExit(1)
    say()
    say("All %d steps passed (%s)." % (len(steps), a.what))
    if a.what == "test0":
        say("test0: only the sensor's window registers are at full height; the picture records and every other table are stock.")
        say("  Set MOVIE (XAVC HS 4K 24p or 25p, SteadyShot OFF) and compare the framing with the stock view of the same scene (tripod):")
        say("  MOVED: clearly MORE is visible above (about 9% of the picture height) and less below -> the sensor reads its full height.")
        say("  SAME: exactly the stock framing -> the sensor does not read beyond its 16:9 band in this setting.")
        say("  Also report any restart, purple or black band. To put test0 back: test0_putback, or a cold boot.")
    if a.what == "test5":
        say("test5: the full-height sensor step, with the stock-size picture taken from the BOTTOM of the frame (everything else stock).")
        say("  Set MOVIE (XAVC HS 4K 24p or 25p, SteadyShot OFF) and compare with the stock view of the same scene (tripod), looking at the")
        say("  BOTTOM edge of the picture:")
        say("  A) a normal 16:9 picture framed about 9% LOWER than stock (more visible below, less above), no band, no restart")
        say("     -> the sensor delivers its full height: the open gate can work on the A1.")
        say("  B) a purple or black band at the bottom (about 18% of the height) and/or a restart")
        say("     -> only about 2,462 lines arrive from the sensor.")
        say("  Report A or B (a photo of the screen helps) and whether a 10-second recording works. Stripes or a colour cast in the extra")
        say("  rows are possible (the sensor's fixed-row corrections are stock); report them, they are not the question here.")
        say("  To put test5 back: test5_putback, or a cold boot (battery out for 10 seconds).")
    if a.what in ("test1", "test2"):
        say("%s: only the sensor step is applied. In Movie (XAVC HS 4K 24p or 25p), with SteadyShot OFF, look at the rear screen:" % a.what)
        if a.what == "test1":
            say("  EXPECTED if the sensor delivers the full height: the WHOLE 3:2 sensor picture squeezed into the 16:9 view (things look about")
            say("  16% shorter), no purple or black band at the bottom, no restart; a recording is a 3840x2160 file squeezed the same way.")
        else:
            say("  EXPECTED if the sensor delivers the full height: a normal-looking 16:9 picture (the middle of the 3:2 frame), no purple or")
            say("  black band at the bottom, no restart; a recording is a normal 3840x2160 file.")
        say("  A purple/black band at the bottom or a restart: report it (and whether it happened before or at recording).")
    if a.what in ("apply", "test3", "test4"):
        if a.no_meta:
            say("The files' MP4 headers say 3840x2160 (--no-meta): editors may open them squeezed; a remux to 3840x2560 fixes that.")
        else:
            say("The files' MP4 headers (tkhd, stsd, Sony's PROF) now say 3840x2560: editors should open them at 3:2 without a remux.")
            say("  Sony's XML (in the file and the sidecar) still says 3840x2160, 16:9.")
        say("8K CANNOT RECORD while this is applied (the encoder step gives the 8K class the 4K memory). Put back or a cold boot restores 8K.")
        say("In-camera playback of the 3840x2560 clips is expected to work (the A1's decoder code is the A7 IV's), but it is not traced")
        say("  end to end: try ONE clip, and if the camera says it cannot display it, do not retry; check clips on a computer.")
    if (a.what == "screen" or not a.no_screen) and a.what in ("apply", "screen", "test3", "test4"):
        say("The screen steps: in Movie the rear screen and the viewfinder should now show the whole picture at 3:2 (bars left and right on a")
        say("  4:3 panel are normal). A circle should look round.")
        say("  C3 cycles the preview 3:2 -> 2:1 (1.33x lens) -> 2.25:1 (1.5x) -> 2.4:1 (1.6x) -> 3:2, in Movie only; the file does not change.")
        say("  While this is applied C3 does not run the function assigned to it in Movie, and every 16:9 picture is shown at 3:2.")
        say("  Please report: the screen in each C3 state (a photo of something round helps), whether the focus frames sit right, and")
        say("  what the closing session says about the panel type.")
    if applying:
        say("Watch the screen when you set Movie: on the A1 a restart is quick (about 3 seconds: an odd or black picture, then the normal")
        say("  one) and returns the camera to stock. The closing session reads the logs and says whether one happened.")
        if not movie:
            say(">>> BEFORE you unplug: set %s. Then unplug USB." % MOVIE)
            say("  To find out afterwards whether the camera restarted: run dump_info before you switch it off.")
        elif movie_session() == "restarted":
            return
        say()
        say("Use only XAVC HS 4K, XAVC S 4K or XAVC S-I 4K at 24p (23.98p), or 25p on a PAL camera, while it is applied. 29.97p/30p shares")
        say("  the sensor's tall window and its picture records but its encoder is not set up: do not record it. Do not use 8K, 60p, 120p,")
        say("  S&Q, the Super 35 / APS-C crop or Proxy Recording.")
        say("If the camera stops or restarts later: do NOT pull the battery or switch it off. Replug USB and run dump_info (it reads the logs")
        say("  that say why), then send camera_private.")
        say("To return to stock: battery out for 10 seconds.")


if __name__ == "__main__":
    main()
