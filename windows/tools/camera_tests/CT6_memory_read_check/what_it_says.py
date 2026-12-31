# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# The camera's own stop in a crash record: worked out by jeromykovatana on the ZV-E10 II (zve10ii-open-gate-test issues 3, 4 and 6; see NOTICE).
"""WHAT THIS SAYS: what a check or a dump of this kit means, in plain words. (2026-12-24; made to be the same file in every kit, apart from line 3.
This version, 2026-12-31, is in the kits for the A1 and the A1 II first.)

Why: a step says DONE after it has read every place back. That holds until the camera restarts: then the steps are gone. A camera can restart by
itself, and quickly, so a tester sees DONE on one side and stock on the other (zve10ii-open-gate-test issue 17). So a check and a dump end with a
few lines: what is in place now, whether that fits the newest saved run that applied steps, and what the camera core's own log holds. The
sentences that the apply script says about it stand here too, so that both say the same.

IN PLACE MEANS ALL OF IT (2026-12-27; asked for by jacky5ting-ops, the gap in the code named by Maximapple: a1ii-open-gate-test issue 4). One
place that still holds a step's value shows only that the camera core has not started again since: a start puts all of it back. So "in place" is said
when every place of every step that a check and a dump look at holds that step's value: on the camera core, on the encoder side and for the screen.
Less than that is "partly", and a place that could not be read makes it "not known". What a step writes comes from its design file
(modding/designs). Nothing is ever applied again by itself.

A STEP THAT CONTAINS ANOTHER ONE (2026-12-28). The encoder step with 29.97p (M19) writes every place of the one for 24p and 25p (L19) with the same bytes, and
more places. A check and a dump look at L19's places only. So they tell whether those are in place, and the text says how many more places there are that
nobody has looked at. From the places alone the two steps look the same; then the text says that it cannot tell.

THE C3 PREVIEW. The routine behind C3 writes the screen step's places itself, all of them, with the values of the preview that it changes to (3:2, 2:1,
2.25:1, 2.4:1). So they count as in place in any of these four states, but only if every one that was read fits the same state (preview_state()).

SLEEP. On the A1 II a sleep or a switch-off put the whole camera core back to stock (the sensor side, the output size and the screen) and left the
encoder side as it was: a mixed state, not one to record in (26 December 2026, the same issue). Power saving does that by itself.

WORKED OUT AGAIN (2026-12-31; found by marcusguacamole, a1ii-open-gate-test issue 5). A camera can work out its stored records again by itself, from the
tables in its memory, this kit's among them. On the A1 and the A1 II every change between 50 Hz and 60 Hz does it, so a PAL camera does it on every way
between Still and Movie. Everything of the step comes through but one value. The runner names what the records read like then (camera(): rebuilt), and the
text says what has happened and how to apply so that it lasts, because a cold boot and the same run again would only end in the same state.

THE KEPT LOG. The camera core (the coprocessor) keeps a text log at 0xe0000. It outlives a restart, and a crash first writes a record into it:
registers, stack, task, cause. A start that finds no log writes "Initialize kprint log", a start that finds one "Detect & keep kprint log".
Taking the battery out clears it. On the A1, the A1 II, the A9 III and the A7 IV the power switch was seen to clear it too: there the main
processor only sleeps, and its own log goes on and tells of it (a sleep by itself, from power saving, looks the same in it).
On the other bodies nobody has looked. So the texts ask for both: until dump_info has run, do not switch the camera off and leave the battery in.

THE CAMERA'S OWN STOP. One record is known by its addresses ("FW: S-Ele Refresh ng force exception"): the task CAM_VD_SEQUENCE counts the frames
that did not finish and at 11 writes to address 0, on purpose. The runner gives the addresses, read from this body's own firmware file (camera()).
Two more numbers are known only when the stack shows that the stop came from the function that runs at every frame: the time stamp of that
frame (2 MHz from the camera core's start, 32 bits: it wraps after 35.8 minutes) and the frames counted since. A time is given only when the two
make a possible frame rate as they stand (20 to 130 a second) and would not make one if the clock had gone round once. Without that second
condition, 44 minutes at 24 frames a second read as 8 minutes at 130.

Nothing here talks to a camera.
"""
import calendar
import json
import re
import struct
import time
from types import SimpleNamespace

KEPT_LOG, KEPT_LOG_BYTES = 0xE0000, 0x20000
LONG = 16                                                                    # a check prints the bytes of a place up to this length


def camera(steps, designs, names, parts, records=None, core="camera core", elsewhere=(), elsewhere_words="", others=(), header="the MP4 header heights",
           own_stop=None, own_stop_from=None, frames=None, stamp=None, switch_clears_log=False, preview=None, preview_steps=(), wider=None, wider_words="",
           rebuilt=None, rebuilt_words=()):
    """What is special to one body, given once by its runner:
    steps              the runner's WRITE_STEPS: {name: (library, sha256, what it does)}
    designs            a function: the content of the design file of a step (what it writes, and where), or None if the file is not there
    names              {step: what it changes, in two or three words}
    parts              {part of the open gate, in words: the steps that make it}: the sensor side, the output size, the encoder side. The last two are of
                       no use without all three
    records            {step: the runner's word for the stored records that this step leaves (f["stored_records"])}
    core               the kit's word for the coprocessor
    elsewhere          the steps whose places a check and a dump do not look at; elsewhere_words: which those are, in words
    others             the steps that write other values than the ones that a check and a dump call TARGET
    header             what the encoder step without the file header leaves at the camera's own values, in words
    own_stop           (pc, lr) of the camera's own stop; None if this firmware has none
    own_stop_from      the return address at sp + 0x14 when that stop came from the function that runs at every frame
    frames, stamp      the registers that then hold the frames counted and the time stamp (a number: the word that far above sp)
    switch_clears_log  on this body the power switch was seen to clear the kept log, while the main processor's log went on
    preview            a function: {state of the C3 preview: {address: bytes}}, every word that the C3 routine writes in it; empty without its design file
    preview_steps      the screen steps whose places these are: the one for this body's panel first
    wider              {step: the step that it contains}: it writes every place of that one with the same bytes, and more, which a check and a dump do not
                       look at; wider_words: what those are for, in words
    rebuilt            {step: the runner's word for its stored records after the camera has worked them out again by itself}; it is the word of another step
                       in records, which leaves them like that on purpose. rebuilt_words: the lines that say when the camera does it, and what to do"""
    records, wider, rebuilt = records or {}, wider or {}, rebuilt or {}
    unknown = [k for k in (*elsewhere, *others, *names, *records, *preview_steps, *wider, *wider.values(), *rebuilt, *sum(parts.values(), ())) if k not in steps]
    unknown += [w for w in rebuilt.values() if w not in records.values()]
    assert not unknown, unknown
    return SimpleNamespace(**{k: v for k, v in locals().items() if k != "unknown"})


# ------------------------------------------------------------------ the camera core's kept log

def crash_records(text, cam):
    """The crash records in the log's text, oldest first."""
    out = []
    for part in text.split("[register dump]")[1:]:
        part = part.split("kprint log @")[0]                                # up to the first line of the next start
        reg = {k: int(v, 16) for k, v in re.findall(r"\b(r\d+|fp|sp|lr|pc): (0x[0-9a-fA-F]{8})", part.split("[stack dump]")[0])}
        stack = {int(at, 16) + 4 * i: int(w, 16) for at, words in re.findall(r"^(0x[0-9a-fA-F]{8}):((?: 0x[0-9a-fA-F]{8})+)", part, re.M)
                 for i, w in enumerate(words.split())}
        task, cause = re.search(r"Running Task: (\S+)", part), re.search(r"cause: \d+\(([^)]+)\)", part)
        rec = {"task": task.group(1) if task else None, "cause": cause.group(1) if cause else None, "pc": reg.get("pc"), "lr": reg.get("lr")}
        rec["own_stop"] = cam.own_stop is not None and (rec["pc"], rec["lr"]) == tuple(cam.own_stop)
        if rec["own_stop"] and stack.get(reg.get("sp", 0) + 0x14) == cam.own_stop_from:
            frames, stamp = reg.get(cam.frames), reg.get(cam.stamp) if isinstance(cam.stamp, str) else stack.get(reg.get("sp", 0) + cam.stamp)
            if frames is not None and stamp and 20 <= frames / (stamp / 2e6) <= 130 and frames / ((stamp + 2 ** 32) / 2e6) < 20:      # else it has, or can have, wrapped: no time
                rec["seconds"], rec["frame_rate"] = round(stamp / 2e6, 1), round(frames / (stamp / 2e6), 1)
        out.append(rec)
    return out


def kept_log(blob, cam):
    """The kept log: how often the camera core has started again since the log was cleared, and the crash records. None if it is not there."""
    if not blob or blob[:4] != b"GOLK":
        return None
    text = blob[12:16 + struct.unpack_from("<I", blob, 4)[0]].decode("latin-1")
    return {"started_again": text.count("Detect & keep kprint log"), "crash_records": crash_records(text, cam)}


# ------------------------------------------------------------------ what the places hold

PCIE = "== file /proc/driver/pcie/"                                              # what a write step's result calls an entry of that folder
A_FOLDER = "!! read failed -21"


def problem_lines(lines):
    """The lines of a result that report a problem ("!! ..."). One of them is none: a write step first copies a few files to its result, among them every
    entry of /proc/driver/pcie, and on these cameras all ten are folders. Reading a folder as a file fails with -21 (it is a folder); nothing of the step
    depends on it. (150 saved results of an A1 and an A1 II: the line stands there ten times or not at all. Asked by jacky5ting-ops.)"""
    out, name = [], ""
    for ln in lines:
        if ln.startswith("== "):
            name = ln
        elif ln.startswith("!!") and not (ln == A_FOLDER and name.startswith(PCIE)):
            out.append(ln)
    return out


def site_counts(f):
    """The places on the camera core that were read: (how many, how many of them hold the camera's own value). A place whose value the camera fills in
    at run time counts only if that value is a known one."""
    st = [s["state"] for s in f.get("coprocessor_sites", []) if "not counted" not in s["state"] and s["state"] != "NOT READ"]
    return len(st), st.count("STOCK")


def unread(f):
    """How many places on the camera core could not be read."""
    return sum(s["state"] == "NOT READ" for s in f.get("coprocessor_sites", []))


def encoder_counts(f):
    """The places on the encoder side, libmpr.so and av-cam.bin: (how many, the camera's own value, the 3840x2560 state's value). (0, 0, 0) if one of
    the two was not read, or not all of it."""
    lm = [ln.rsplit("  ", 1)[-1] for ln in f.get("libmpr_sites", [])]
    av = f.get("avcam_stock", 0) + f.get("avcam_target", 0) + f.get("avcam_other", 0)
    return (len(lm) + av, lm.count("STOCK") + f["avcam_stock"], lm.count("TARGET") + f["avcam_target"]) if lm and av and "NOT MAPPED" not in lm else (0, 0, 0)


def encoder_side(f, cam):
    """The encoder side in words."""
    n, stock, ours = encoder_counts(f)
    if not n:
        return "not read"
    if stock == n:
        return "stock"
    if ours == n:
        return "3840x2560 open gate applied"
    if stock + ours == n and not f["avcam_stock"]:
        return "3840x2560 open gate applied, without %s" % cam.header
    if not ours:
        return "%s %d places hold neither the camera's own value nor the 3840x2560 state's" % ("%d of" % (n - stock) if stock else "all", n)
    return "%d of %d places hold the 3840x2560 state's values, %d the camera's own, %d neither" % (ours, n, stock, n - stock - ours)


def writes(design):
    """What a design file writes: ({address: bytes} on the camera core, {offset} in libmpr.so, how many places in av-cam.bin)."""
    core, lm, av = {}, set(), 0
    for q in design.get("patches") or design.get("sites") or ():
        if "binary" not in q:
            core[int(q.get("addr") or q["ram_address"], 16)] = bytes.fromhex(q["new"])
        elif q["binary"] == "libmpr.so":
            lm.add(int(q["va"], 16))
        else:
            av += q["binary"] == "av-cam.bin"
    return core, lm, av


def read_as(step, cam):
    """The step whose places a check and a dump look at for this one: itself, or the one that it contains."""
    return cam.wider.get(step, step)


def about_wider(steps, cam):
    """One line for each of these steps that contains another one: how many of its places a check and a dump do not look at."""
    size = lambda k: (lambda core, lm, av: len(core) + len(lm) + av)(*writes(cam.designs(k)))
    return tuple("  (%s: %s writes %d more places for it, which this does not look at.)" % (cam.wider_words, k, size(k) - size(cam.wider[k]))
                 for k in steps if k in cam.wider and cam.designs(k) and cam.designs(cam.wider[k]))


def preview_state(f, cam):
    """The state that the C3 preview was left in ("2:1"), or None: the one that all the screen words of the read-out hold."""
    at = {int(s["address"], 16): s["shown"] for s in f.get("coprocessor_sites", []) if s["length"] <= LONG}
    for state, words in (cam.preview() if cam.preview else {}).items():
        seen = [at[a] == b.hex() for a, b in words.items() if a in at]
        if seen and all(seen):
            return state
    return None


def steps_held(f, other, cam):
    """How much of each step is there. Two things, for the runner to keep as f["steps_held"] and f["loose_places"]:
    {step: {"places": how many of its places a check and a dump look at, "ours": how many of those hold the step's value, "other": the names of those
    that hold another one, "not read": how many could not be read}}, and {place: the steps whose value it holds} for the places that hold neither the
    camera's own value nor that of a step which is there in full. other: {name: bytes} of the long places that hold no value the read-out knows (it
    prints only theirs). (None, {}) without the design files."""
    designs = {k: cam.designs(k) and cam.designs(read_as(k, cam)) for k in cam.steps if k not in cam.elsewhere and not undoes(cam.steps[k][2])}
    if not all(designs.values()):
        return None, {}
    plans = {k: writes(d) for k, d in designs.items()}
    known = {at: new for k, (core, _, _) in plans.items() if k not in cam.others for at, new in core.items()}       # what a long place holds at TARGET
    encoder = {int(ln.split()[1], 16): ln.rsplit("  ", 1)[-1] for ln in f.get("libmpr_sites", [])}
    own, target, neither = (f.get(k, 0) for k in ("avcam_stock", "avcam_target", "avcam_other"))
    records = f.get("stored_records") or {}
    held, names, preview = {}, {}, preview_state(f, cam)
    for k, (core, offsets, av) in plans.items():
        good, bad, missing = [], [], 0
        for s in f.get("coprocessor_sites", []):
            at, n = int(s["address"], 16), s["length"]
            parts = [(max(a, at) - at, new[max(a, at) - a:at + n - a]) for a, new in core.items() if a < at + n and at < a + len(new)]
            if not parts:
                continue
            state = s["state"]
            holds = (None if state == "NOT READ" else bytes.fromhex(s["shown"]) if n <= LONG else other.get(s["name"]) if state.startswith("OTHER")
                     else known.get(at) if state == "TARGET" else b"")                                               # b"": the camera's own value
            if holds is None:
                missing += 1
            else:
                (good if all(holds[o:o + len(b)] == b for o, b in parts) or preview and k in cam.preview_steps else bad).append(s["name"])
        for mode, text in records.items() if k in cam.records else ():
            if text == "not read":
                missing += 1
            else:
                (good if text.startswith(cam.records[k] + " (") else bad).append("stored record " + mode)
        states = [encoder.get(o, "NOT MAPPED") for o in sorted(offsets)]
        bad += ["libmpr.so 0x%x" % o for o, x in zip(sorted(offsets), states) if x not in ("TARGET", "NOT MAPPED")]
        missing += states.count("NOT MAPPED") + (max(0, av - own - target - neither) if av else 0)
        ours = len(good) + states.count("TARGET") + (target if av else 0)
        wrong = len(bad) + (own + neither if av else 0)
        if av and own + neither:
            bad.append("%d in av-cam.bin" % (own + neither))
        if ours + wrong + missing:
            held[k], names[k] = {"places": ours + wrong + missing, "ours": ours, "other": bad, "not read": missing}, good
            if preview and k in cam.preview_steps[1:]:
                held[k]["set by C3"] = True                   # the step for another panel: its places cannot tell it from the preview
    changed = [s["name"] for s in f.get("coprocessor_sites", []) if not s["name"].startswith("stored_record_")
               and "not counted" not in s["state"] and s["state"] not in ("STOCK", "NOT READ")]
    changed += ["stored record " + m for m, text in records.items() if text not in ("other", "not read") and not text.startswith("stock")]
    there, holders = found(held), {x: [k for k in held if x in names[k]] for x in changed}
    loose = {x: ks for x, ks in holders.items() if not any(k in there for k in ks)}
    n, stock, _ = encoder_counts(f)
    if stock < n and not any(k.endswith("19") for k in there):
        loose[ENCODER] = [k for k in held if k.endswith("19") and held[k]["ours"]]
    return held, loose


def found(held):
    """The steps that are there in full, as far as their places could be read. Of two encoder steps the larger one: the other is a part of it."""
    there = [k for k, h in held.items() if h["ours"] and not h["other"]]
    encoder = [k for k in there if k.endswith("19")]
    return [k for k in there if k not in encoder or k == max(encoder, key=lambda x: held[x]["places"])]


def mixed(held, cam):
    """In words, if the output size or the encoder side is there and not all three parts of the open gate are; else ""."""
    there = found(held)
    have = ["the " + part for part, steps in cam.parts.items() if any(k in there for k in steps)]
    miss = ["the " + part for part in cam.parts if "the " + part not in have]
    return "%s without %s" % (" and ".join(have), " and ".join(miss)) if miss and any(k in there for k in sum(list(cam.parts.values())[1:], ())) else ""


def in_words(steps, held, cam):
    """How much of each step is there: "sensor side (L5) 22 of 22 places, output size (L16) 1 of 1"."""
    return ", ".join("%s (%s) %d of %d%s" % (cam.names.get(k, "step"), k, held[k]["ours"], held[k]["places"], "" if n else " places") for n, k in enumerate(steps))


def listed(names, most=8):
    return ", ".join(names[:most]) + (" and %d more" % (len(names) - most) if len(names) > most else "")


def could_not(missing):
    return "%d place%s could not be read." % (missing, "" if missing == 1 else "s")


def holding(other, missing):
    """The line that names the places of a step that is there in part."""
    return "  Holding something else: %s.%s" % (listed(other), " " + could_not(missing) if missing else "")


def about_preview(f, cam):
    """One line on the C3 preview, if it is not at the whole picture."""
    state = preview_state(f, cam)
    return ["  (The C3 preview is at %s. That changes only what the screen shows: press C3 in Movie until the whole 3:2 picture is back.)" % state] if state not in (None, "3:2") else []


def agreement(f, steps, cam):
    """Whether everything that these steps wrote is still there, as far as a check and a dump look: ("in place", "partly", "gone" or "not known"; how
    much of each step, in words; the names of the places that hold something else; how many places could not be read)."""
    held = f.get("steps_held") or {}
    seen = [k for k in steps if k in cam.steps and k not in cam.elsewhere]
    if not seen or any(k not in held for k in seen):
        return "not known", "", [], 0
    other, missing = [x for k in seen for x in held[k]["other"]], sum(held[k]["not read"] for k in seen)
    what = "in place" if not other and not missing else "not known" if not other else "partly" if any(held[k]["ours"] for k in seen) else "gone"
    return what, in_words(seen, held, cam), other, missing


def worked_out_again(f, steps, cam):
    """Whether the camera has worked out the stored records of these steps again by itself, and nothing else is missing: all of them read as that leaves them."""
    held, records = f.get("steps_held") or {}, f.get("stored_records") or {}
    seen = [k for k in steps if k in cam.steps and k not in cam.elsewhere]
    word = next((cam.rebuilt[k] for k in seen if k in cam.rebuilt), None)
    if word is None or not records or any(k not in held for k in seen):
        return False
    return (all(text.startswith(word + " (") for text in records.values()) and not any(held[k]["not read"] for k in seen)
            and {x for k in seen for x in held[k]["other"]} == {"stored record " + mode for mode in records})


def verdict(f, cam):
    """What is in place, from the places alone: "stock" (nothing), "encoder only" (a mixed state: the camera core is back at its own values, the encoder
    side is not), "in place" (each value that is not the camera's own belongs to a step that is there in full), "mixed" (the same, but a part of the
    open gate is there without the others), "partly" (some values belong to no step that is there in full), or "not known"."""
    (n, stock), (en, estock, _), held = site_counts(f), encoder_counts(f), f.get("steps_held")
    if n and stock < n:
        return ("not known" if held is None else "partly" if f.get("loose_places") else "not known" if any(held[k]["not read"] for k in found(held))
                else "mixed" if mixed(held, cam) else "in place")
    return "not known" if not n or not en else "stock" if estock == en else "encoder only"


def encoder_alone(steps, cam):
    """Whether the steps whose places are looked at are all on the encoder side (their names end in 19)."""
    seen = [k for k in steps if k in cam.steps and k not in cam.elsewhere]
    return bool(seen) and all(k.endswith("19") for k in seen)


def restarted(f):
    """Whether the kept log shows that the camera's restarts were by itself: every start that found the log has a crash record before it."""
    log = (f.get("decoded") or {}).get("kept_log")
    return bool(log and log["crash_records"]) and len(log["crash_records"]) >= log["started_again"]


# ------------------------------------------------------------------ what the apply script says

DO_NOT_RECORD = "  Do not record like this. Unplug USB, take the battery out for 10 seconds, switch on, and apply again."
LOOKS_LIKE_AN_UNPLUG = ("(If this goes on before you have unplugged anything, the camera left USB by itself: for a moment, as it can after a session, or because it restarted.\n"
                        " The dump says whether it restarted. If the steps are still in place, do what is asked above all the same, then run dump_info.)")
ENCODER = "the encoder side"
NO_DESIGNS = "the kit's design files (tools/modding/designs) are not there to compare the camera with; unpack the kit again"
WAITING = "Waiting for the unplug and the replug (Ctrl+C to stop; that changes nothing on the camera) ..."
NOT_BACK = "The camera did not come back as a USB drive, so it is not known whether the steps are still in place. Run dump_info before you record: it says so."
NOT_FINISHED = "The read-only session did not finish, so it is not known whether the steps are still in place. Run dump_info before you record: it says so."
NOT_CONFIRMED = (">>> APPLIED, BUT NOT CONFIRMED: the closing check did not finish (its last lines are further up). Leave the camera on, plug USB in and run dump_info",
                 "    before you record: its last lines say whether everything is in place.")
IF_IT_RESTARTED = "If the camera restarted by itself: plug USB in and run dump_info BEFORE you switch it off or take the battery out. Either can clear the camera's log."
TRY_AGAIN = ("Please send the newest folders in camera_private: the last one holds what was read just now. To try again: battery out for 10 seconds, switch on",
             "  with the camera set as at the start of this run (the lines before its questions say how), and run this once more.")
TO_FIND_OUT = (">>> Then plug USB in again, still in movie mode, and run dump_info BEFORE you switch the camera off or take the battery out: its last lines",
               "    say whether the steps are still in place, or whether the camera restarted by itself.")


def if_it_restarts(how="Set stills mode, replug USB"):
    """What to do when the camera stops or restarts later on."""
    return ("If the camera stops or restarts: do NOT switch it off and do NOT take the battery out yet (either can clear its log). %s and run dump_info:" % how,
            "  its last lines say what happened. Then send camera_private. If the camera freezes: take the battery out, there is no other way.")


def looked_at(steps, cam):
    """Whether a check and a dump look at the places of any of these steps."""
    return any(k in cam.steps and k not in cam.elsewhere for k in steps)


def done_means(steps, cam, screen=False):
    """What DONE is worth, for the end of a run that applied these steps (screen: only the screen step)."""
    gone = (("this step is gone;" if len(steps) == 1 else "these steps are gone;", "dump_info reads from the camera's own log whether it restarted.") if not looked_at(steps, cam) else
            ("the screen step is gone,", "and dump_info says so.") if screen else ("the steps are gone,", "and dump_info says so.") if encoder_alone(steps, cam) else
            ("the steps are gone: its next", "clip is an ordinary one, and dump_info says so."))
    return ("DONE means that every place was written, and read back from the camera, in this USB session. It holds until the camera %s." % (
                "restarts, is switched off or goes to sleep" if cam.switch_clears_log else "restarts"),
            "  A camera can restart by itself, and that is easy to miss: the screen goes dark for a moment and the camera is on again. Then %s" % gone[0], "  %s" % gone[1])


def closing(f, steps, cam):
    """What the closing session's dump says about the steps just applied: ("in place" (all of it), "encoder only" or "mixed" (a part of the open gate
    without the others), "worked out again" (the camera has changed the stored records by itself, and only those), "partly", "gone", "not known" or
    "not looked at"; the lines that say so)."""
    if not looked_at(steps, cam):
        return "not looked at", (
            "This dump does not look at the places of what was applied here. WHAT THIS SAYS, above, tells whether the camera's log holds a crash: then the",
            "  camera restarted by itself, and a step applied before that is gone.")
    what, words, other, missing = agreement(f, steps, cam)
    if verdict(f, cam) == "encoder only" and not encoder_alone(steps, cam):
        what = "encoder only"
    elif verdict(f, cam) == "mixed" and what == "in place":
        what = "mixed"
    elif what == "partly" and worked_out_again(f, steps, cam):
        what = "worked out again"
    unseen = (("  (%s: this dump does not look at the places of those steps.)" % cam.elsewhere_words,) if any(k in cam.elsewhere for k in steps) else ()) + about_wider(steps, cam)
    return what, {
        "in place": ("Everything is still in place: %s." % words, *about_preview(f, cam)) + unseen,
        "partly": ("NOT EVERYTHING IS IN PLACE ANY MORE: %s." % words, holding(other, missing), DO_NOT_RECORD),
        "worked out again": ("NOT EVERYTHING IS IN PLACE ANY MORE: %s." % words, *cam.rebuilt_words),
        "mixed": ("What was applied here is in place (%s), but the open gate is not whole: %s." % (words, mixed(f.get("steps_held") or {}, cam)), DO_NOT_RECORD),
        "gone": ("THE STEPS ARE NOT IN PLACE ANY MORE: the camera has started again since (WHAT THIS SAYS, above). A clip you record now is an ordinary one.",),
        "encoder only": ("ONLY THE ENCODER SIDE IS STILL IN PLACE, the %s is not: a mixed state (WHAT THIS SAYS, above)." % cam.core, DO_NOT_RECORD),
        "not known": ("NOT KNOWN WHETHER EVERYTHING IS STILL IN PLACE: %s" % ("%s. %s" % (words, could_not(missing)) if words else NO_DESIGNS + "."),
                      "  Do not record yet. Leave the camera on, plug USB in again and run dump_info: its last lines say whether everything is in place."),
    }[what]


# ------------------------------------------------------------------ the saved sessions

def saved_manifests(root):
    """The saved sessions of this kit, newest first: (folder name, manifest). A session still running has none."""
    for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True) if root.is_dir() else ():
        try:
            man = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
        except (OSError, ValueError):
            continue
        if isinstance(man, dict):
            yield folder.name, man


def undoes(what):
    """Whether a step's text says that it puts something back."""
    return what.startswith(("put back", "LOCAL: put back", "switch the 4K table entry back"))


def newest_applied(sessions, cam):
    """The newest saved run that wrote steps whose places are looked at, if it applied any: {"folder", "what", "steps", "started_utc"}. None if it only
    put back, or if there is none. sessions: (folder name, manifest), newest first. A session holds the steps of one connection (one_session.py; on the
    FX2 fx2_batch.py as well, which saves them as {step: its result}) or a single step."""
    passed = lambda ct6: bool((((ct6 or {}).get("result") or {}).get("s3") or {}).get("ok"))
    for folder, man in sessions:
        res = man.get("results") or {}
        one, batch = res.get("one_session"), res.get("steps") if isinstance(res.get("steps"), dict) else None
        if one:
            done = [e.get("step") for e in one.get("steps", []) if e.get("ok")]
        elif batch is not None:
            done = [k for k in res.get("plan") or batch if passed(batch.get(k))]
        else:
            done = [res.get("which")] if passed(res.get("ct6")) else []
        done = [k for k in done if k in cam.steps and k not in cam.elsewhere]
        if done:
            done = [k for k in done if not undoes(cam.steps[k][2])]
            form = res.get("what") or res.get("form") or (str(res.get("which")).replace("batch_", "") if batch is not None else None)
            return {"folder": folder, "what": form, "steps": done, "started_utc": man.get("started_utc")} if done else None
    return None


def ago(started_utc, now=None):
    """ "3 minutes" since a session's start stamp (20261224T050131Z), or None."""
    try:
        s = (time.time() if now is None else now) - calendar.timegm(time.strptime(started_utc, "%Y%m%dT%H%M%SZ"))
    except (TypeError, ValueError):
        return None
    if s < 0:
        return None
    return "%d seconds" % s if s < 90 else "%d minutes" % round(s / 60) if s < 5400 else "%d hours" % round(s / 3600)


# ------------------------------------------------------------------ the block

THEN_AND_NOW = "  So they were in place then, and the camera has started again since: that puts everything back to stock."


def newest_run(applied, now=None):
    """The newest saved run that applied steps, in words: "apply: L5 L16 L19 S16; started 3 minutes before this"."""
    started, steps = ago(applied.get("started_utc"), now), " ".join(applied["steps"])
    return "%s%s" % ("%s: %s" % (applied["what"], steps) if applied.get("what") else steps, "; started %s before this" % started if started else "")


def places_in_words(f, cam, applied, now):
    """What is there, step by step, when the camera core holds a value that is not its own."""
    held, loose = f.get("steps_held"), dict(f.get("loose_places") or {})
    if held is None:
        return ["Some places hold values that are not the camera's own, but this cannot say which steps they belong to: %s." % NO_DESIGNS]
    run, out = [k for k in (applied or {}).get("steps", ()) if k in held], []
    is_encoder = lambda k: k.endswith("19")
    again = bool(run) and worked_out_again(f, run, cam)
    there = [k for k in found(held) if k not in run and not held[k].get("set by C3") and not (is_encoder(k) and any(map(is_encoder, run)))]
    if run:
        what, words, other, missing = agreement(f, run, cam)
        which = newest_run(applied, now)
        if what == "in place":
            out.append("Everything that the newest saved run applied is in place, as far as this looks (%s): %s." % (which, words))
        elif what == "not known":
            out += ["NOT KNOWN whether everything that the newest saved run applied is in place (%s): %s. %s" % (which, words, could_not(missing)),
                    "  Do not record yet: run dump_info once more."]
        else:
            out += ["NOT EVERYTHING that the newest saved run applied is in place (%s): %s." % (which, words), *(cam.rebuilt_words if again else (holding(other, missing),))]
    if there:
        missing = sum(held[k]["not read"] for k in there)
        out.append("%s: %s.%s" % ("Also in place" if run else "In place, every place of each step that this looks at" if not missing else "In place, as far as it could be read",
                                  in_words(there, held, cam), " " + could_not(missing) if missing else ""))
    part = list(run)
    while True:                                              # what is left belongs to steps that are there in part: the one that is there most, first
        loose = {x: ks for x, ks in loose.items() if not any(k in part for k in ks) and not any(x in held[k]["other"] for k in part) and not (x == ENCODER and any(map(is_encoder, part)))}
        left = [k for k in held if any(k in ks for ks in loose.values())]
        if not left:
            break
        k = max(left, key=lambda k: held[k]["ours"] / held[k]["places"])
        part.append(k)
        by_itself = worked_out_again(f, [k], cam)
        again = again or by_itself
        out += ["There in part only: %s." % in_words([k], held, cam), *(cam.rebuilt_words if by_itself else (holding(held[k]["other"], held[k]["not read"]),))]
    odd = [x for x in loose if x != ENCODER]
    if odd:
        out.append("%d place%s neither the camera's own value nor one of this kit's: %s." % (len(odd), " holds" if len(odd) == 1 else "s hold", listed(odd)))
    if not any(map(is_encoder, there + part)):
        out.append("The encoder side: %s." % encoder_side(f, cam))
    if verdict(f, cam) == "mixed" and not (run and what in ("partly", "gone")):
        out.append("A MIXED STATE: %s." % mixed(held, cam))
    if (loose or part != run or run and what in ("partly", "gone") or verdict(f, cam) == "mixed") and not again:              # the lines on that say it themselves
        out.append(DO_NOT_RECORD)
    out += about_preview(f, cam)
    if cam.elsewhere_words:
        out.append("  (%s: those steps change other places, which this does not look at.)" % cam.elsewhere_words)
    out += about_wider(run, cam)
    if any(k in there for k in cam.wider.values()):
        out.append("  (%s: whether the encoder side is set up for it as well, this cannot tell. It does not look at those places.)" % cam.wider_words)
    return out


def since_then(f, cam, log, kernel_restarts):
    """Everything is stock although a run ended in DONE: what the logs say about it."""
    out = [THEN_AND_NOW]
    if f.get("decoded") is None:
        return out + ["  Run dump_info before you switch the camera off or take the battery out: it reads whether the camera restarted by itself."]
    if log is None:
        return out
    again, crashes = log["started_again"], len(log["crash_records"])
    if restarted(f):
        return out + ["  IT RESTARTED BY ITSELF: see the crash record below."]
    if crashes:
        return out + ["  Its log shows %d restarts since it was last cleared, %d of them after a crash." % (again, crashes)]
    if again:
        out += ["  Its log shows %d restart%s since it was last cleared, and no crash record: %s." % (again, "" if again == 1 else "s", (
            "it restarted without leaving one" if cam.switch_clears_log else "it was switched off and on, or went to sleep, or it restarted without leaving one"))]
    else:
        out += ["  Its log has started afresh, so the battery was out, or it was switched off and on, or it went to sleep. If it had restarted by itself before that, the crash record is gone."]
    if kernel_restarts:                                                         # by itself: only where it is known that a switch-off does not reach that log
        out.append("  The main processor's log%s shows %d restart%s%s since the battery was last out: see the top of this report." % (
            ", which the power switch does not clear," if cam.switch_clears_log else "", kernel_restarts, "" if kernel_restarts == 1 else "s", " by itself" if cam.switch_clears_log else ""))
    return out


def lines(f, cam, applied=None, now=None, kernel_restarts=None, since=None):
    """The state of the camera in plain words. f: a check's or a dump's facts; applied: newest_applied(); kernel_restarts: how many restarts the main
    processor's log shows, where a kit reads it; since: the runner's own lines about what happened since that run, in place of since_then()'s."""
    (n, stock), (en, estock, _) = site_counts(f), encoder_counts(f)
    what, log = verdict(f, cam), (f.get("decoded") or {}).get("kept_log")
    crashes = (log or {}).get("crash_records", [])
    out = []
    if n and unread(f):
        out.append("%d place%s on the %s could not be read. What follows is about the others." % (unread(f), "" if unread(f) == 1 else "s", cam.core))
    if not n:
        out.append("The places on the %s were not read, so this cannot say whether the open gate is in place." % cam.core)
    elif what == "stock":
        out.append("Nothing of the open gate is in place: all %d places on the %s and all %d on the encoder side that this looks at hold the camera's own values (stock)." % (n, cam.core, en))
        if cam.elsewhere_words:
            out.append("  (%s: those steps change other places, which this does not look at.)" % cam.elsewhere_words)
        if applied:
            out.append("The newest saved run that applied steps (%s) ended with each of them DONE, read back from the camera." % newest_run(applied, now))
            out += since_then(f, cam, log, kernel_restarts) if since is None else since
    elif what == "encoder only" and applied and applied.get("what") and encoder_alone(applied["steps"], cam):
        out += ["The %s is at stock, and the encoder side is not: %s." % (cam.core, encoder_side(f, cam)),
                "  The newest saved run applied just that, on purpose (%s: %s). It is not a state to record in: take the battery out for 10 seconds before any recording." % (
                    applied["what"], " ".join(applied["steps"]))]
    elif what == "encoder only":
        out += ["A MIXED STATE: the %s is back at stock, but the encoder side is not: %s." % (cam.core, encoder_side(f, cam)),
                "  A sleep (power saving) leaves this behind, and so does switching the camera off with the battery in. On a ZV-E1 in this state a 4K 24p clip",
                "  held the 16:9 picture between two black bands, and 60p crashed the camera.", DO_NOT_RECORD]
    elif stock == n:
        out.append("All %d places on the %s hold the camera's own values (stock). The encoder side was not read, so this cannot say whether anything is left there." % (n, cam.core))
    else:
        out += places_in_words(f, cam, applied, now)
    kept = "kept over a restart; %s" % ("switching off or taking the battery out clears it" if cam.switch_clears_log else "taking the battery out clears it, and switching off can")
    if crashes:
        c1 = crashes[-1]
        out.append("The %s's log (%s) holds %s task %s, cause %s, pc %s, lr %s." % (
            cam.core, kept, "1 crash record:" if len(crashes) == 1 else "%d crash records. The newest:" % len(crashes), c1["task"] or "?", c1["cause"] or "?",
            *("0x%08x" % v if v is not None else "?" for v in (c1["pc"], c1["lr"]))))
        if c1["own_stop"]:
            out.append("  That is the camera's own stop: 11 frames did not finish, so it restarts itself.")
        if c1.get("seconds"):
            out.append("  It came %.1f seconds after the %s had started; until then the picture ran at %.1f frames a second on average." % (c1["seconds"], cam.core, c1["frame_rate"]))
        if n and stock < n:
            out.append("  It is older than the values that are in place now: a restart would have undone them.")
    elif log and not (what == "stock" and applied):
        out.append("The %s's log (%s) holds no crash record." % (cam.core, kept))
    elif log is None and f.get("decoded") is not None:
        out.append("The %s's log could not be read, so this cannot say whether the camera crashed." % cam.core)
    return out


def block(session, f, cam, root, **kw):
    """The report's last lines. None for the check at the start of an apply's one session, where the steps follow (one_session.StepSession.step tells);
    a dump has them in every session. session: None when an apply script says them itself, after the session."""
    if getattr(session, "step", None) not in (None, "dump"):
        return []
    return ["WHAT THIS SAYS:"] + ["  " + w for w in lines(f, cam, newest_applied(saved_manifests(root), cam), **kw)]


# ------------------------------------------------------------------ offline checks

def selftest(cam, filler):
    """The reading of a restart, on made-up logs, facts and saved sessions (nothing of a tester's). filler: 32 hex digits, what the registers and the
    stack hold where it does not matter. Returns the lines that passed."""
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    start, again = "\n\n\n\n\nInitialize kprint log @ 0x000E0000\nFirmVer: made up\n", "\n\nDetect & keep kprint log @ 0x000E0000\nFirmVer: made up\n"
    fill, own = struct.unpack(">4I", bytes.fromhex(filler)), cam.own_stop is not None
    here = cam if own else SimpleNamespace(**dict(vars(cam), own_stop=(0x00111110, 0x00111103), own_stop_from=0x00222223, frames="fp", stamp="r9"))      # a firmware without that stop

    def crash(ticks, frames, pc=here.own_stop[0], back=here.own_stop_from, task="CAM_VD_SEQUENCE"):
        reg = dict({"r1": fill[0], "r8": fill[1], "r9": 0, "r10": 0, "fp": 0, "ip": fill[2]}, **{here.frames: frames})
        if isinstance(here.stamp, str):
            reg[here.stamp] = ticks
        word = [fill[0], fill[1] if isinstance(here.stamp, str) else ticks, fill[2], fill[3], 0x02000020, back, 0, 0]
        return ("Snapshot Debug Image Saved\n\n%s\n[register dump]\nr0: 0x00000000  r1: 0x%08x  r2: 0x00000003  r3: 0x00000008\n"
                "r8: 0x%08x  r9: 0x%08x r10: 0x%08x  fp: 0x%08x\nip: 0x%08x  sp: 0x02000000  lr: 0x%08x  pc: 0x%08x\n\n[stack dump]\n"
                "0x02000000: 0x%08x 0x%08x 0x%08x 0x%08x\n0x02000010: 0x%08x 0x%08x 0x%08x 0x%08x\n\n[current task]\ncpu: 0, Task Context,\n"
                "Running Task: %s (tid:0x00000001)\n\n[Exception Syndrome]\ncause: 4(data abort)\n"
                % (("=" * 78, reg["r1"], reg["r8"], reg["r9"], reg["r10"], reg["fp"], reg["ip"], here.own_stop[1], pc) + tuple(word) + (task,)))

    def log(*parts):
        raw = "".join(parts).encode("latin-1")
        return (b"GOLK" + struct.pack("<II", len(raw) - 4, 0) + raw).ljust(KEPT_LOG_BYTES, b"\xff")

    k = kept_log(log(start), cam)
    check(k == {"started_again": 0, "crash_records": []} and kept_log(b"\xff" * KEPT_LOG_BYTES, cam) is None and kept_log(None, cam) is None,
          "kept log: a cold start holds no crash record; no log there reads as none")
    k = kept_log(log(start, crash(200000000, 5994), again, crash(400000000, 9590), again), cam)
    r = k["crash_records"]
    check(k["started_again"] == 2 and len(r) == 2 and all((x["task"], x["cause"], x["pc"], x["lr"]) == ("CAM_VD_SEQUENCE", "data abort") + tuple(here.own_stop) and x["own_stop"] == own for x in r)
          and [(x.get("seconds"), x.get("frame_rate")) for x in r] == ([(100.0, 59.9), (200.0, 48.0)] if own else [(None, None)] * 2),
          "kept log: two crash records, each with its time after the start and its frame rate" if own else "kept log: two crash records; this firmware has no stop of its own, so none is claimed")
    r = kept_log(log(start, crash(2000000, 90000), again, crash(200000000, 5994, back=fill[3]), again, crash(200000000, 5994, pc=0x00123456, task="OTHER_TASK"), again), cam)["crash_records"]
    check([x["own_stop"] for x in r] == [own, own, False] and r[2]["task"] == "OTHER_TASK" and not any("seconds" in x for x in r),
          "kept log: no time for a wrapped time stamp, nor when the stop came another way; another crash is not taken for the camera's own stop")
    r = kept_log(log(start, crash(1000000000, 60000), again, crash(1000000000, 47000), again), cam)["crash_records"]
    check([x.get("seconds") for x in r] == ([None, 500.0] if own else [None] * 2),
          "kept log: no time when it could be a wrapped time stamp (60000 frames: 500 s at 120, or 2647 s at 22.7 a second)")

    part = lambda name, *said: ["== file " + name, "", *said, "", "== end 0 bytes"]
    ten = sum((part("/proc/driver/pcie/" + x, A_FOLDER) for x in ("0", "1", "2", "3", "4", "pcie_c", "pcie_i", "pcie_n", "pcie_m0", "pcie_m1")), [])
    check(problem_lines(ten + ["== level 19", "DONE: made up"]) == [] and problem_lines(["!! a", *ten, "== level 19", A_FOLDER, *part("/proc/version", A_FOLDER), *part("/proc/driver/pcie/0", "!! read failed -5")])
          == ["!! a", A_FOLDER, A_FOLDER, "!! read failed -5"], "problem lines: the ten folders of /proc/driver/pcie are none; the same line anywhere else is one, and so is any other failed read there")

    # A made-up body: L5 writes three places of 4 bytes, the first of the steps with other values writes the same three, L16 the output size, L19 six places
    # in libmpr.so and 101 in av-cam.bin, N19 the same without two of the six.
    at, stock, mine, theirs = [0x1000 + 0x100 * i for i in range(3)], bytes(4), b"\x11" * 4, b"\x22" * 4
    made_up = {"L5": [{"addr": hex(a), "new": mine.hex()} for a in at], "L16": [{"ram_address": "0x2000", "new": mine.hex()}],
               "L19": [{"binary": "libmpr.so", "va": hex(i), "new": "00"} for i in range(6)] + [{"binary": "av-cam.bin"}] * 101}
    made_up["N19"] = made_up["L19"][:4] + made_up["L19"][6:]
    made_up.update({k: made_up["L19"] + [{"binary": "av-cam.bin"}] * 48 for k in cam.wider})                      # contains L19: 48 more places in av-cam.bin
    if cam.others:
        made_up[cam.others[0]] = [{"addr": hex(a), "new": theirs.hex()} for a in at]
    cam = SimpleNamespace(**dict(vars(cam), designs=lambda k: {"patches": made_up.get(k, [{"addr": "0x9000", "new": "00"}])},
                                 records={"L5": "applied"}, names=dict(cam.names, L5="sensor side", L16="output size", L19="encoder side"),
                                 rebuilt={"L5": "applied without the ratio"}, rebuilt_words=("  why the camera does it", "  what to do")))

    def facts(states, enc=(6, 101), all_lm=6, all_av=101, neither=0, size="STOCK", record="stock", cam=cam, **dec):
        """states: of L5's three places ("OTHER": the value of the step with other values, "ODD": of none); size: of the output size; enc: how many places of
        each encoder file hold the camera's own value."""
        lm, av, bytes_of = *enc, {"STOCK": stock, "TARGET": mine, "OTHER": theirs, "ODD": b"\x33" * 4}
        place = lambda name, a, st: {"name": name, "address": hex(a), "length": 4, "state": "OTHER" if st == "ODD" else st, "shown": bytes_of[st].hex() if st in bytes_of else None}
        f = {"coprocessor_sites": [place("cell%d" % i, a, st) for i, (a, st) in enumerate(zip(at, states))] + [place("outsize", 0x2000, size)]
             + [{"name": "stored_record_0x8c0", "address": "0x3000", "length": 368, "state": "OTHER (not counted: filled at run time)", "shown": "9"}],
             "stored_records": {"0x8c0": record if record in ("other", "not read") else "%s (NTSC)" % record},
             "libmpr_sites": ["lm 0x%x at 0x1 bytes 00  %s" % (i, "STOCK" if i >= all_lm - lm else "TARGET") for i in range(all_lm)],
             "avcam_stock": av, "avcam_target": all_av - av - neither, "avcam_other": neither, **({"decoded": dec} if dec else {})}
        f["steps_held"], f["loose_places"] = steps_held(f, {}, cam)
        return f

    whole = lambda **kw: facts(**dict(dict(states=["TARGET"] * 3, enc=(0, 0), size="TARGET", record="applied"), **kw))      # everything of L5, L16 and L19
    step = lambda k, ok=True: {"step": k, "ok": ok}
    run = lambda steps, form="apply", key="what": ("CT6_x", {"started_utc": "20261224T050000Z", "results": {"which": "one_session", key: form, "one_session": {"steps": steps}}})
    good = {"result": {"s3": {"ok": True}}}
    alone = lambda k: ("CT6_z", {"started_utc": "20261224T050000Z", "results": {"which": k, "ct6": good}})
    newest = lambda *sessions: newest_applied(sessions, cam)
    plan, passed = ["L5", "L16", "L19"], [step(k) for k in cam.elsewhere[:1]]             # steps that every kit has, and one that is not looked at, if there is one
    applied = newest(("CT6_y", {"results": {"which": "dump", "ct6": {"result": {"s3": {}}}}}), run([step("check")] + passed, "other"), run([step("check")] + [step(k) for k in plan] + passed))
    check(applied and applied["what"] == "apply" and applied["steps"] == plan and newest(run([step("L5")], "form name", "form"))["what"] == "form name"
          and newest(alone("L6"), run([step("L5")])) is None and newest(run([step("L20"), step("L17")], "putback"), run([step("L5")])) is None
          and newest(run([step("check"), step("L5", False)])) is None and newest() is None and newest(alone("L16"), alone("L19"))["steps"] == ["L16"],
          "saved sessions: the newest run that applied steps this reads is found; a put back after it, or no DONE step, counts as none")
    batch = newest(("CT6_b", {"results": {"which": "batch_some", "plan": ["check"] + plan, "steps": {"L19": {}, "L16": good, "L5": good, "check": good}, "ct6": good}}))
    check(batch["what"] == "some" and batch["steps"] == ["L5", "L16"], "saved sessions: the steps of one connection saved as {step: its result} are read too")
    now = 1798088580.0                                                                  # 2026-12-24 05:03:00 UTC: three minutes after the made-up run
    say = lambda f, applied=applied, **kw: "\n".join(lines(f, cam, applied, now, **kw))
    one, none = kept_log(log(start, crash(200000000, 5994), again), cam), kept_log(log(start), cam)
    text = say(facts(["STOCK"] * 3, kept_log=one))
    check("Nothing of the open gate is in place: all 4 places" in text and "apply: L5 L16 L19; started 3 minutes before this" in text and "RESTARTED BY ITSELF" in text
          and "task CAM_VD_SEQUENCE, cause data abort, pc 0x%08x, lr 0x%08x" % tuple(here.own_stop) in text and ("came 100.0 seconds after" in text) == ("own stop" in text) == own,
          "everything stock after a run that ended in DONE, and a crash record: the text says that the camera restarted by itself, with task, cause, pc and lr")
    text = say(facts(["STOCK"] * 3, kept_log=none))
    check("started again since" in text and "has started afresh" in text and "record is gone" in text and "BY ITSELF" not in text and "restart by itself since" not in text,
          "the same with a fresh log: the battery was out or it was switched off; no claim that it restarted by itself")
    text, main = say(facts(["STOCK"] * 3, kept_log=none), since=["our own words"]), say(facts(["STOCK"] * 3, kept_log=none), kernel_restarts=2)
    check("shows 2 restarts%s since the battery was last out" % (" by itself" if cam.switch_clears_log else "") in main and ("switch does not clear" in main) == cam.switch_clears_log
          and "our own words" in text and "started again since" not in text,
          "the same when the main processor's log shows restarts: said so (by itself only where the power switch is known not to reach that log), or in the runner's own words")
    text = say(facts(["STOCK"] * 3, kept_log=kept_log(log(start, again), cam)))
    check("shows 1 restart since it was last cleared, and no crash record" in text and "BY ITSELF" not in text, "a restart without a crash record: said so, without a claim")
    text = say(facts(["STOCK"] * 3, kept_log=kept_log(log(start, crash(200000000, 5994), again, again), cam)))
    check("shows 2 restarts since it was last cleared, 1 of them after a crash" in text and "BY ITSELF" not in text, "one crash and two restarts: counted, without a claim")
    text = say(facts(["STOCK"] * 3))
    check("Run dump_info before you switch the camera off or take the battery out" in text and "crash record" not in text, "the same from a check, which reads no log: it points to dump_info")
    text = say(facts(["STOCK"] * 3, kept_log=none), None)
    check("Nothing of the open gate is in place" in text and ("does not look at" in text) == bool(cam.elsewhere_words) and "started again" not in text and "holds no crash record" in text,
          "everything stock and no run before it: no restart is claimed")
    text = say(whole(kept_log=one))
    check("Everything that the newest saved run applied is in place" in text and "sensor side (L5) 4 of 4 places, output size (L16) 1 of 1, encoder side (L19) 107 of 107." in text
          and "started again since" not in text and "1 crash record" in text and "older than the values" in text and "NOT " not in text,
          "all of the open gate in place: said so, step by step, and an older crash record is still shown")
    text = say(whole(), None)
    check("In place, every place of each step that this looks at: sensor side (L5) 4 of 4 places" in text and "saved run" not in text and "(L19) 107 of 107" in text and "NOT " not in text,
          "the same without a saved run: the steps that are there in full are named")
    header_less = dict(applied, steps=["L5", "L16", "N19"]) if "N19" in cam.steps else None
    text = say(whole(enc=(2, 0)))
    check("NOT EVERYTHING that the newest saved run applied is in place" in text and "(L19) 105 of 107" in text and "libmpr.so 0x4, libmpr.so 0x5" in text and DO_NOT_RECORD in text
          and (not header_less or ("Everything that the newest" in say(whole(enc=(2, 0)), header_less) and "105 of 105" in say(whole(enc=(2, 0)), header_less))),
          "two places of the encoder side at the camera's own values: not everything after L19, everything after the step without the file header")
    for k in cam.wider:
        more = dict(applied, steps=["L5", "L16", k])
        text, (state, words), short = say(whole(), more), closing(whole(), more["steps"], cam), closing(whole(enc=(0, 1)), more["steps"], cam)
        check("Everything that the newest saved run applied is in place" in text and state == "in place" and all("(%s) 107 of 107" % k in x and "%s writes 48 more places" % k in x for x in (text, " ".join(words)))
              and "cannot tell" not in text and short[0] == "partly" and "(%s) 106 of 107" % k in short[1][0],
              "the step that contains another one (%s): its places that are read are in place, and the text names the 48 that are not looked at" % k)
        check("this cannot tell" in say(whole(), None) and "this cannot tell" not in say(whole()) and "more places" not in say(whole()) + say(whole(), None),
              "the same without a saved run: the text says that it cannot tell the two steps apart; after a run with the smaller one it says nothing about it")
    text = say(facts(["STOCK"] * 3, (0, 0), other_log=1))
    check("MIXED STATE" in text and "3840x2560 open gate applied" in text and "Unplug USB" in text and "log could not be read" in text,
          "the camera core at stock and the encoder side not: a mixed state, with the way out")
    purpose, left = newest(run([step("check"), step("L19")], "one form")), newest(alone("L19"))
    text = say(facts(["STOCK"] * 3, (0, 0)), purpose)
    check("applied just that, on purpose (one form: L19)" in text and "MIXED" not in text and "MIXED STATE" in say(facts(["STOCK"] * 3, (0, 0)), left) and closing(facts(["STOCK"] * 3, (0, 0)), ["L19"], cam)[0] == "in place",
          "only the encoder side in place: called a mixed state, except after a run that applied nothing else")
    text = say(facts(["STOCK"] * 3, (6, 0), 6, 0))
    check("encoder side was not read" in text and "Nothing of" not in text and "MIXED" not in text, "the encoder side not read: neither called stock nor a mixed state")
    parts = {"a place of the sensor side at the camera's own value": whole(states=["TARGET", "STOCK", "TARGET"]), "one with a value of its own": whole(states=["TARGET", "TARGET", "OTHER"]),
             "a stored record at stock": whole(record="stock"), "the output size at stock": whole(size="STOCK"), "one place in libmpr.so": whole(enc=(1, 0)),
             "one place in av-cam.bin": whole(enc=(0, 1)), "one there with neither value": whole(neither=1), "the encoder side at stock": whole(enc=(6, 101)),
             "one place left of the camera core, the encoder side there": facts(["STOCK", "TARGET", "STOCK"], (0, 0))}
    for what, f in parts.items():
        state, words = closing(f, plan, cam)
        check(state == "partly" and "NOT EVERYTHING IS IN PLACE" in words[0] and DO_NOT_RECORD in words and "NOT EVERYTHING that the newest saved run applied" in say(f) and DO_NOT_RECORD in say(f),
              "not everything in place (%s): it says so, names the place and asks for a cold boot" % what)
    gaps = {"a place of the sensor side": whole(states=["TARGET", "TARGET", "NOT READ"]), "the output size": whole(size="NOT READ"), "a stored record": whole(record="not read"),
            "one place in libmpr.so": whole(all_lm=5), "one in av-cam.bin": whole(all_av=100), "all of av-cam.bin": whole(all_av=0), "all of the encoder side": whole(all_lm=0, all_av=0)}
    unmapped = whole()
    unmapped["libmpr_sites"][3] = "lm 0x3  NOT MAPPED"
    unmapped["steps_held"], unmapped["loose_places"] = steps_held(unmapped, {}, cam)
    for what, f in dict(gaps, **{"a place in libmpr.so that is not mapped": unmapped}).items():
        state, words = closing(f, plan, cam)
        check(state == "not known" and "could not be read" in words[0] and "Do not record yet" in words[1] and "NOT KNOWN whether everything" in say(f) and "Everything that" not in say(f),
              "one read and the rest not (%s): not known, never called in place" % what)
    filled = whole(record="other")
    check(closing(filled, plan, cam)[0] == "partly" and "(L5) 3 of 4" in say(filled) and "stored record 0x8c0" in say(filled) and verdict(facts(["STOCK"] * 3, record="other"), cam) == "stock",
          "a stored record with values that are nobody's: not in place for the step that writes it, and no news on a camera at stock")
    by_itself = "applied without the ratio"
    f, more, gap = whole(record=by_itself), whole(record=by_itself, size="STOCK"), whole(record=by_itself, size="NOT READ")
    state, words = closing(f, plan, cam)
    check(state == "worked out again" and "(L5) 3 of 4 places" in words[0] and words[1:] == cam.rebuilt_words and all(x in say(f) and x in say(f, None) for x in cam.rebuilt_words)
          and "NOT EVERYTHING that the newest saved run applied" in say(f) and "There in part only: sensor side (L5) 3 of 4" in say(f, None)
          and not any(DO_NOT_RECORD in x or "Holding something else" in x for x in (" ".join(words), say(f), say(f, None))),
          "a stored record that the camera has worked out again by itself, and nothing else missing: it says why, and what to do so that it lasts")
    check(all(closing(x, plan, cam)[0] == "partly" and DO_NOT_RECORD in closing(x, plan, cam)[1] and DO_NOT_RECORD in say(x) and cam.rebuilt_words[0] not in say(x) for x in (more, gap)),
          "the same with another place at stock or not read: the ordinary text")
    none = SimpleNamespace(**dict(vars(cam), designs=lambda k: None))
    f = whole(cam=none)
    check(f["steps_held"] is None and closing(f, plan, none)[0] == "not known" and "unpack the kit again" in closing(f, plan, none)[1][0] and verdict(f, none) == "not known"
          and "unpack the kit again" in "\n".join(lines(f, none, applied, now)), "without the kit's design files nothing is called in place")
    text = say(parts["a place of the sensor side at the camera's own value"], None)
    check("In place, every place of each step that this looks at: output size (L16) 1 of 1 places, encoder side (L19) 107 of 107." in text and "There in part only: sensor side (L5) 3 of 4 places." in text
          and "Holding something else: cell1." in text and text.count(DO_NOT_RECORD) == 1 and "neither" not in text, "no saved run, and a step that is there in part: it is named, with the place that is wrong")
    text = say(facts(["ODD", "ODD", "STOCK"]), None)
    check("2 places hold neither the camera's own value nor one of this kit's: cell0, cell1." in text and "The encoder side: stock." in text and DO_NOT_RECORD in text
          and verdict(facts(["ODD", "ODD", "STOCK"]), cam) == "partly", "values that are not this kit's: named, with what to do")
    text = say(facts(["STOCK"] * 3, neither=3, enc=(6, 98)), None)
    check("A MIXED STATE" in text and "3 of 107 places hold neither" in text and closing(facts(["STOCK"] * 3, neither=3, enc=(6, 98)), plan, cam)[0] == "encoder only", "values that are not this kit's on the encoder side: said so")
    if cam.others:
        rows, theirs_all = newest(run([step("check"), step(cam.others[0])], "another form")), facts(["OTHER"] * 3)
        text = say(theirs_all)
        check("NOT EVERYTHING" in text and "Also in place: " in text and "(%s) 3 of 3 places." % cam.others[0] in text and "in part" not in text,
              "another state than the one of the newest saved run: both are named")
        check("Everything that the newest saved run applied is in place" in say(theirs_all, rows) and "3 of 3 places" in say(theirs_all, rows) and "The encoder side: stock." in say(theirs_all, rows)
              and closing(theirs_all, cam.others[:1], cam)[0] == "in place" and closing(facts(["OTHER", "OTHER", "TARGET"]), cam.others[:1], cam)[0] == "partly",
              "a step that writes other values at the same places is compared with its own")
    f = facts(["STOCK", "STOCK", "NOT READ"])
    text = say(f)
    check(site_counts(f) == (3, 3) and "1 place on the %s could not be read" % cam.core in text and "all 3 places" in text and "neither" not in text
          and "were not read" in say(facts(["NOT READ"] * 3, size="NOT READ")), "a place that could not be read is not counted, and the text says how many there are")
    mixed = facts(["STOCK"] * 3, (0, 0))
    check([verdict(x, cam) for x in (facts(["STOCK"] * 3), mixed, whole(), parts["the output size at stock"], facts(["TARGET", "STOCK", "STOCK"]), facts(["STOCK"] * 3, (6, 0), 6, 0),
                                     gaps["a place of the sensor side"], facts(["NOT READ"] * 3, size="NOT READ"))]
          == ["stock", "encoder only", "in place", "mixed", "partly", "not known", "not known", "not known"],
          "the verdict from the places alone: stock, encoder only, in place (each step that is there is there in full), mixed, partly, or not known")
    f, size = whole(size="STOCK"), whole(enc=(6, 101))
    sensor = dict(applied, what="screen", steps=["L5"])
    check(closing(f, ["L5"], cam)[0] == "mixed" and "the sensor side and the encoder side without the output size" in closing(f, ["L5"], cam)[1][0] and DO_NOT_RECORD in closing(f, ["L5"], cam)[1]
          and "A MIXED STATE: the sensor side and the encoder side without the output size." in say(f, None) and "A MIXED STATE" in say(f, sensor) and "Everything that the newest" in say(f, sensor)
          and say(f, None).count(DO_NOT_RECORD) == 1 and "the sensor side and the output size without the encoder side" in say(size, None)
          and verdict(facts(["TARGET"] * 3, record="applied"), cam) == "in place" and "MIXED" not in say(facts(["TARGET"] * 3, record="applied"), None),
          "a run whose own places are all there, but the output size or the encoder side stands without the rest: a mixed state, not one to record in")
    ends = [closing(x, plan, cam) for x in (whole(), facts(["STOCK"] * 3), mixed)]
    check([x[0] for x in ends] == ["in place", "gone", "encoder only"] and "still in place" in ends[0][1][0] and "NOT IN PLACE ANY MORE" in ends[1][1][0] and "the %s is not" % cam.core in ends[2][1][0]
          and "is an ordinary one" in done_means(plan, cam)[2] and "screen step is gone" in done_means(plan, cam, True)[1] and "clip" not in done_means(["L19"], cam)[2]
          and ("goes to sleep" in done_means(plan, cam)[0]) == cam.switch_clears_log, "the closing session: everything in place, gone, or a mixed state; and what DONE is worth")
    if cam.elsewhere:
        unseen = cam.elsewhere[:1]
        check(closing(whole(), unseen, cam)[0] == "not looked at" and "does not look at" in closing(whole(), unseen, cam)[1][0] and "this step is gone" in done_means(unseen, cam)[1]
              and closing(whole(), plan + list(unseen), cam)[0] == "in place" and cam.elsewhere_words in closing(whole(), plan + list(unseen), cam)[1][1],
              "the closing session after steps whose places a dump does not look at: it says so")
    blocks = [bool(block(SimpleNamespace(step=x), facts(["STOCK"]), cam, SimpleNamespace(is_dir=lambda: False))) for x in ("check", "L5", "dump", None)]
    check(blocks == [False, False, True, True], "the block: not in the check that starts an apply's one session, but in every other check and dump")
    check([restarted(facts(["STOCK"], kept_log=kept_log(log(*x), cam))) for x in ((start,), (start, again), (start, crash(1, 1), again), (start, crash(1, 1), again, again))] == [False, False, True, False]
          and not restarted(facts(["STOCK"])), "a restart by itself is claimed only when every start that found the log has a crash record before it")
    return done


def read_out(steps, cam, places, change=None, system="ntsc", words=None, again=()):
    """The part of a dump about the places, in the helper's own form, of a camera that holds these steps; made from the design files. places: what a
    check looks at on the camera core, [{"name", "address", "length"}]; change: {the name of a place: the state that it is to read instead};
    words: {address: bytes} that something else has written since; again: the modes whose stored records the camera has worked out again since."""
    change, out = change or {}, ["== coprocessor sites"]
    every = [k for k in cam.steps if k not in cam.elsewhere and not undoes(cam.steps[k][2])]

    def piece(step, key, at, n):
        for q in cam.designs(step).get("patches") or cam.designs(step).get("sites") or ():
            if "binary" not in q:
                a, b = int(q.get("addr") or q["ram_address"], 16), bytes.fromhex(q[key])
                if a <= at and at + n <= a + len(b):
                    return b[at - a:at - a + n]

    first = lambda ks, key, at, n: next((b for b in (piece(k, key, at, n) for k in ks) if b is not None), None)
    for x in places:
        name, at, n = x["name"], int(x["address"], 16), int(x["length"])
        if name.startswith("stored_record_"):
            mode = name[len("stored_record_"):]
            rec = lambda k, key: bytes.fromhex(cam.designs(k)["stored_records"][mode][system][key])
            holder, known = next((k for k in steps if k in cam.records), None), next(k for k in cam.records if k not in cam.others)
            old, new = rec(known, "stock"), rec(known, "design")
            now = rec(holder, "design") if holder else old
            if mode in again and holder in cam.rebuilt:                                         # like the records of the step that leaves them so on purpose
                now = rec(next(k for k, word in cam.records.items() if word == cam.rebuilt[holder]), "design")
            nominal = system == "ntsc"                                                       # the helper knows the records of the NTSC system
        else:
            old, new, now = first(every, "old", at, n) or bytes(n), first([k for k in every if k not in cam.others], "new", at, n), first(steps, "new", at, n)
            now, nominal = (words or {}).get(at, old if now is None else now), True
        state = change.get(name) or ("STOCK" if now == old and nominal else "TARGET" if now == new and nominal else "OTHER")
        now = {"STOCK": old, "OTHER": bytes(b ^ 0xA5 for b in old) if name in change else now}.get(state, now)
        text = "" if state == "NOT READ" else " bytes %s" % (now.hex() if n <= LONG else "differing from stock %d" % sum(a != b for a, b in zip(now, old)))
        out.append("site %s 0x%x len %d%s  %s" % (name, at, n, text, state))
        if state == "OTHER" and n > LONG:
            out.append("other %s %s" % (name, now.hex()))
    encoder = [writes(cam.designs(read_as(k, cam))) for k in every if k.endswith("19")]
    holds = [writes(cam.designs(read_as(k, cam))) for k in steps if k.endswith("19")]
    for o in sorted(set().union(*(lm for _, lm, _ in encoder))):
        state = change.get("libmpr.so 0x%x" % o) or ("TARGET" if any(o in lm for _, lm, _ in holds) else "STOCK")
        out.append("lm 0x%x  NOT MAPPED" % o if state == "NOT READ" else "lm 0x%x at 0x7f0000 bytes 00  %s" % (o, state))
    for i in range(max(av for _, _, av in encoder)):
        state = change.get("av-cam.bin", "") if not i else ""
        out += [] if state == "NOT READ" else ["av 0x%x bytes 00  %s" % (i, state or ("TARGET" if holds else "STOCK"))]
    return "\n".join(out + ["== summary", "VERDICT made up", "== done", ""])


def body_selftest(cam, places, read):
    """The same rules on this body's own places: read-outs of cameras in states of this kit go through the runner's own reader (read: text -> facts)."""
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    every = [k for k in cam.steps if k not in cam.elsewhere and not undoes(cam.steps[k][2])]
    check(all(cam.designs(k) for k in every), "the design files of the %d steps that a check and a dump can tell are beside the tools" % len(every))
    look = lambda steps, **kw: read(read_out(steps, cam, places, **kw))
    f = look([])
    check(verdict(f, cam) == "stock" and not found(f["steps_held"]) and not f["loose_places"], "this body's places: a stock camera holds none of the kit's steps")
    for system in ("ntsc", "pal"):
        for k in every:
            f = look([k], system=system)
            check(found(f["steps_held"]) == [read_as(k, cam)] and agreement(f, [k], cam)[0] == "in place" and not f["loose_places"], "this body's places (%s): %s alone is read as that step, in full" % (system, k))
    whole = [k for k in every if k not in cam.others and k != "N19" and k not in cam.wider]
    f = look(whole)
    count = sum(f["steps_held"][k]["places"] for k in whole)
    check(closing(f, whole, cam)[0] == verdict(f, cam) == "in place" and all(f["steps_held"][k]["ours"] == f["steps_held"][k]["places"] for k in whole),
          "this body's places: a camera that holds %s has all %d of their places" % (" ".join(whole), count))
    names = [x["name"] for x in places if any(look([k], change={x["name"]: "NOT READ"})["steps_held"][k]["not read"] for k in whole)] + ["libmpr.so 0x%x" % min(
        writes(cam.designs("L19"))[1]), "av-cam.bin"]
    for state, answer in (("STOCK", "partly"), ("OTHER", "partly"), ("NOT READ", "not known")):
        wrong = [x for x in names if closing(look(whole, change={x: state}), whole, cam)[0] != answer]
        check(not wrong, "this body's places: any one of the %d on the camera core (or of the encoder side) at %s makes it \"%s\"%s" % (len(names) - 2, state, answer, " %s" % wrong if wrong else ""))
    modes = [x["name"][len("stored_record_"):] for x in places if x["name"].startswith("stored_record_")]
    for k in cam.rebuilt:
        run = [k if x in cam.rebuilt else x for x in whole]
        saved = {"steps": run, "what": "apply", "started_utc": None}
        for system in ("ntsc", "pal"):
            f = look(run, system=system, again=modes)
            (state, said), block_, alone = closing(f, run, cam), places_in_words(f, cam, saved, None), places_in_words(f, cam, None, None)
            check(state == "worked out again" and said[1:] == tuple(cam.rebuilt_words) and all(x in block_ and x in alone for x in cam.rebuilt_words)
                  and not any(DO_NOT_RECORD in x or any("Holding something else" in y for y in x) for x in (said, block_, alone)),
                  "this body's places (%s): %s after the camera has worked its %d stored records out again: said so, with what to do" % (system, k, len(modes)))
        other = next(x for x in names if not x.startswith("stored_record_"))
        rest = [closing(look(run, again=modes[:-1]), run, cam), closing(look(run, again=modes, change={other: "STOCK"}), run, cam), closing(look(run, again=modes, change={"stored_record_" + modes[0]: "OTHER"}), run, cam)]
        check([x[0] for x in rest] == ["partly"] * 3 and all(DO_NOT_RECORD in x[1] for x in rest),
              "this body's places: %s with only some of them worked out again, or with something else wrong as well: the ordinary text" % k)
    text = read_out(whole, cam, places).split("\n")
    cut = [closing(read("\n".join(text[:n] + [ln for ln in text if not ln.startswith(("site ", "other "))])), whole, cam)[0] for n in range(1, 1 + len(places), 4)]
    check(set(cut) == {"not known"}, "this body's places: a list that breaks off (a page that could not be read) is never called in place")
    check(closing(look([k for k in whole if k.endswith("19")]), whole, cam)[0] == "encoder only" and closing(look([k for k in whole if not k.endswith("19")]), whole, cam)[0] == "partly"
          and closing(f, [k for k in cam.others[:1]], cam)[0] != "in place", "this body's places: one side without the other, or another state than the one applied, is not in place")
    for k, inner in cam.wider.items():
        run, of = [k if x == inner else x for x in whole], lambda n: {(q["binary"], q["va"] if "va" in q else q["file_off"]): q["new"] for q in cam.designs(n)["patches"]}
        f, ours, theirs = look(run), of(k), of(inner)
        text, line = " ".join(places_in_words(f, cam, {"steps": run, "what": "apply", "started_utc": None}, None)), "%s writes %d more places" % (k, len(ours) - len(theirs))
        check(all(ours.get(at) == new for at, new in theirs.items()) and len(ours) > len(theirs) and closing(f, run, cam)[0] == verdict(f, cam) == "in place" and line in " ".join(closing(f, run, cam)[1])
              and line in text and "NOT EVERYTHING" not in text and "cannot tell" not in text and closing(look(run, change={"av-cam.bin": "STOCK"}), run, cam)[0] == "partly",
              "this body's places: %s contains %s, with the same bytes; in its place everything is in place, and the text names the %d places that are not looked at" % (k, inner, len(ours) - len(theirs)))
    if cam.preview:
        states, run = cam.preview(), [k for k in whole if k not in cam.preview_steps[1:]]
        check(list(states) == ["3:2", "2:1", "2.25:1", "2.4:1"], "the C3 preview's four states are read from its design file")
        saved = {"steps": run, "what": "apply", "started_utc": None}
        for state, w in states.items():
            f = look(run, words=w)
            text, block_ = " ".join(closing(f, run, cam)[1]), " ".join(places_in_words(f, cam, saved, None))
            check(preview_state(f, cam) == state and closing(f, run, cam)[0] == verdict(f, cam) == "in place" and "NOT EVERYTHING" not in block_ and "Also in place" not in block_
                  and ("preview is at" in text) == ("preview is at" in block_) == (state != "3:2") and (state == "3:2" or "preview is at %s" % state in text),
                  "this body's places: with the C3 preview at %s everything is still in place%s" % (state, "" if state == "3:2" else ", and the lines say where the preview is"))
        a, b = list(states.values())[1:3]
        ours = sorted(x["address"] for x in places if int(x["address"], 16) in a and a[int(x["address"], 16)] != b[int(x["address"], 16)])
        half = {**a, **{int(x, 16): b[int(x, 16)] for x in ours[::2]}}
        one = next(x["name"] for x in places if x["address"] == ours[0])
        check(len(ours) > 2 and closing(look(run, words=half), run, cam)[0] == "partly" and closing(look(run, words=a, change={one: "NOT READ"}), run, cam)[0] != "in place"
              and closing(look([k for k in run if k not in cam.preview_steps]), run, cam)[0] == "partly",
              "this body's places: a mix of two preview states, a screen word that was not read, or a stock screen is not in place")
    return done
