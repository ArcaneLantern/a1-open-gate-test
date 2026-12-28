# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Did the camera restart by itself AFTER this kit wrote its steps? Read from the kernel log in a dump and this computer's saved sessions.

Why: the kernel log survives a restart and the power switch; only a pulled battery starts it anew. The kit used to call any restart in the log
"the camera restarted", so a test was blamed for the restart of an earlier run (issue 2 of the A1 repository, reported by moonlitkat-beep).

What the testers' logs show, on the A1 and on the A1 II:
  restart        "REMOTE Exception detected" (the coprocessor raised an exception) and "SMP: stopping secondary CPUs"; then "WARMBOOT" and
                 "klog: keep logging buffer", with the clock at about 2.7 seconds
  power switch   "CPU3: shutdown"; then "Enabling non-boot CPUs ...", with the clock at about 0.1 seconds: the camera was only suspended.
                 A sleep by itself (power saving) looks the same. The main processor's memory outlives both; the camera core starts from stock
  battery out    "WARMBOOT" and "klog: initialize logging buffer": nothing older is left
  USB session    one "usbg_ldisc_start" line for each service session, in the order of the saved session folders
The log is a ring: the 4 bytes "klog", the write offset, the wrap flag, then the text.

Two things tell when a restart happened. The newest line belongs to the dump's own session, so the running start, and every start before it
with only restarts in between, can be dated to about 2 seconds ("exact"). How long a camera stayed switched off is not in the log, so a start
before a power switch only gets its latest possible time; there the order of the USB sessions tells which start the steps were written in.
"""
import calendar
import re
import struct
import time

RUN = re.compile(rb"[\x20-\x7e\t]{4,}")
LINE = re.compile(r"^\[\s*(\d+\.\d+)\]\s?(.*)$")
SERVICE = "usbg_ldisc_start"
REASON = ("REMOTE Exception", "Kernel panic", "Internal error", "Oops", "watchdog", "Exception detected")
SLACK = 10                                    # seconds; a session's folder time and its line in the log agree to 1-3 in every saved log


def utc(stamp):
    """Epoch seconds of a session's started_utc (20261218T005715Z), or None."""
    try:
        return calendar.timegm(time.strptime(stamp, "%Y%m%dT%H%M%SZ"))
    except (TypeError, ValueError):
        return None


def clock(start):
    """A start's time for the report."""
    return time.strftime("%H:%M:%S UTC", time.gmtime(start["start"])) + ("" if start["exact"] else " or earlier")


# ------------------------------------------------------------------ the saved sessions

def put_backs_of(step):
    """The steps that put this one back: L5 -> L6, P16 -> P17, C19 -> C20. M20 puts back every version of the encoder step (L19, N19 without the header
    heights, M19 with 29.97p) and J20 both of the XAVC S-I step (I19, J19 with 29.97p); the older L20 puts back L19 and N19 only, I20 only I19. H20 puts
    back H19 (59.94p and 50p), and nothing else does."""
    return {x + str(int(step[1:]) + 1) for x in {"L19": "LM", "N19": "LM", "I19": "IJ"}.get(step, step[0])}


def is_put_back(step):
    return int(step[1:]) in (6, 17, 20)


def written_steps(results):
    """The write steps of one saved session that ran, in order. A step whose library was sent but gave no result may have written: it counts."""
    one = results.get("one_session")
    rows = [(s.get("step"), s.get("ok"), s.get("ct6")) for s in one.get("steps", [])] if one else \
           [(results.get("which"), (((results.get("ct6") or {}).get("result") or {}).get("s3") or {}).get("ok"), results.get("ct6"))]
    return [step for step, ok, ct6 in rows if step and re.match(r"^[A-Z]\d+$", step) and (ok or ((ct6 or {}).get("library_sent") and not ct6.get("result")))]


def last_write(saved):
    """The newest session that wrote steps no later session put back, or None. saved: [(started_utc, results)], newest first.
    sessions: how many service sessions this computer saved from that one on; all_sessions: how many it saved at all."""
    counted = [(stamp, r) for stamp, r in saved if "service_usb_id" in (r or {})]      # the others never reached service mode
    undone = set()
    for n, (stamp, results) in enumerate(counted, 1):
        steps = written_steps(results)
        for step in reversed(steps):
            if is_put_back(step):
                undone.add(step)
            elif not put_backs_of(step) & undone:
                return {"written_utc": stamp, "steps": steps, "sessions": n, "all_sessions": len(counted)}
    return None


# ------------------------------------------------------------------ the kernel log

def ordered(blob):
    """The log's text in the order it was written."""
    if blob[:4] != b"klog" or len(blob) < 12:
        return blob
    at, wrapped = struct.unpack_from("<2I", blob, 4)
    data = blob[12:]
    if at > len(data):
        return data
    return data[at:] + data[:at] if wrapped else data[:at]


def log_lines(blob):
    """[(kernel time, text)] of every dated line."""
    out = []
    for m in RUN.finditer(ordered(blob)):
        k = LINE.match(m.group().decode("ascii").strip())
        if k:
            out.append((float(k.group(1)), k.group(2)))
    return out


def starts(blob, read_at):
    """Every start of the camera in the log, oldest first: kind ("battery out", "restart", "power switch", or "log begins here" for a log that
    does not go back to its first start), the kernel time of its last line, its date, the kernel times of its USB service sessions, and for a
    restart the lines that say why (they end the start before it)."""
    groups = []
    for t, text in log_lines(blob):
        if not groups or t < groups[-1][-1][0] - 0.5:         # the clock went back: a new start (lines of two processors differ by far less)
            groups.append([])
        groups[-1].append((t, text))
    out = []
    for k, g in enumerate(groups):
        head = " ".join(text for _, text in g[:12])
        kind = ("battery out" if "klog: initialize logging buffer" in head else "restart" if "klog: keep logging buffer" in head else
                "power switch" if "Enabling non-boot CPUs" in head else "log begins here" if not k else "a start of an unknown kind")
        before = groups[k - 1] if k else []
        why = ["[%.1f] %s" % (t, text[:140]) for t, text in before if before[-1][0] - t < 5 and any(w in text for w in REASON)] if kind == "restart" else []
        out.append({"kind": kind, "ran": g[-1][0], "start": None, "exact": False, "sessions": [t for t, text in g if SERVICE in text], "reason": why})
    end, exact = read_at, True
    for b in reversed(out):
        b["start"], b["exact"] = end - b["ran"], exact
        end, exact = b["start"], exact and b["kind"] == "restart"      # a restart follows at once; a switched-off camera may have been off for hours
    return out


def writing_start(boots, written, sessions, all_sessions):
    """The index of the start the steps were written in; -1 if the whole log is newer than the steps; None if the log cannot tell.
    sessions, all_sessions: last_write()'s counts, plus this dump."""
    marks = [(k, t) for k, b in enumerate(boots) for t in b["sessions"]]
    dated = [(abs(boots[k]["start"] + t - written), k) for k, t in marks if boots[k]["exact"]]
    if dated and min(dated)[0] <= SLACK:
        return min(dated)[1]
    if boots[-1]["start"] <= written:                          # running since before the steps
        return len(boots) - 1
    if len(marks) <= all_sessions:                             # every session in the log is one of this computer's: their order tells
        return marks[-sessions][0] if len(marks) >= sessions else -1
    if all(b["exact"] for b in boots):                         # another computer or a phone was connected as well: only the dates are left
        return max([k for k, b in enumerate(boots) if b["start"] <= written], default=-1)
    return None


# ------------------------------------------------------------------ the verdict

def verdict(blob, read_utc, write, left, exception=()):
    """What happened since the steps were written. blob: the kernel log or b""; read_utc: the dump's started_utc; write: last_write() of the
    sessions saved before it; left: whether the dump finds any value of this kit on the camera core (None: that could not be read); exception: text
    lines about the coprocessor's own record of its last exception (it has no time, so it only adds detail).
    state: "no restart" (at least one value is still there; whether all of them are is for what_it_says.py), "restarted", "switched off" (or asleep),
    "battery out", "gone" (not there, though the camera did not start again), "not applied" (this computer wrote no steps that should still be
    there) or "not known"."""
    read_at = utc(read_utc)
    boots = starts(blob, read_at) if blob and read_at is not None else []
    restarts = [k for k, b in enumerate(boots) if b["kind"] == "restart"]
    written = utc(write["written_utc"]) if write else None
    k = writing_start(boots, written, write["sessions"] + 1, write["all_sessions"] + 1) if boots and written is not None else None
    later = [n for n in restarts if k is not None and n > k]
    out = {"state": "not known", "written_utc": write["written_utc"] if write else None, "steps": write["steps"] if write else [], "starts": boots,
           "restart": None, "older_restarts": [n for n in restarts if k is not None and n <= k], "restarts": restarts,
           "switched_since": k is not None and any(b["kind"] == "power switch" for b in boots[k + 1:]), "exception": list(exception),
           "unread": left is None}
    if left:                                                   # a start puts the whole camera core back to stock: these values have not seen one
        out["state"] = "no restart"
    elif written is None:
        out["state"] = "not applied"
    elif k is None:
        sure = [n for n in restarts if boots[n]["exact"] and boots[n]["start"] > written + SLACK]
        if sure:
            out.update(state="restarted", restart=sure[0])
    elif k == -1 and boots[0]["kind"] == "battery out":        # what happened before the battery was out is no longer in the log
        out["state"] = "battery out"
    elif later:
        out.update(state="restarted", restart=later[0])
    elif k >= 0 and (left is False or k < len(boots) - 1):
        out["state"] = "gone" if k == len(boots) - 1 else "switched off"
    return out


def describe(v, camera):
    """The report's lines, the most important first."""
    s, boots = v["state"], v["starts"]
    if s == "no restart":
        lines = ["restart since the steps were applied: none. The %s still holds values of theirs, and a restart puts all of them back to stock" % camera,
                 "  (whether every place still holds its value: see WHAT THIS SAYS at the end)"]
        if v["switched_since"]:
            lines.append("  (the camera was switched off and on, or went to sleep, after they were applied, and that did not remove them)")
    elif s == "restarted":
        b = boots[v["restart"]]
        when = "at about %s, %d seconds after the USB session that wrote them began" % (clock(b), max(0, b["start"] - utc(v["written_utc"]))) if b["exact"] else "at %s" % clock(b)
        lines = ["!! THE CAMERA RESTARTED BY ITSELF after the steps were applied: %s." % when,
                 "!!   A restart returns the %s to stock, so this dump shows the stock state. It takes about 3 seconds and is easy to miss." % camera]
        lines += ["  kernel log: " + x for x in b["reason"]] + ["  " + x for x in v["exception"]]
        if any(x["kind"] == "power switch" for x in boots[v["restart"] + 1:]):
            lines.append("  (the camera was also switched off and on, or went to sleep, after that)")
    elif s == "switched off":
        lines = ["the steps are no longer on the camera core: the camera was switched off, or went to sleep by itself (power saving), after they were",
                 "  applied. The kernel log does not tell the two apart. It shows no restart since then"]
    elif s == "battery out":
        lines = ["the steps are no longer in the camera's memory: the battery was out after they were applied. That also starts the kernel log anew, so",
                 "  whether the camera restarted by itself before that is not known"]
    elif s == "gone":
        lines = ["the steps are not in the camera's memory, though the camera has not started again since they were written (put back by another kit or app?)"]
    elif s == "not applied":
        lines = ["restart: this computer has no saved session whose steps should still be applied, so there is nothing to compare"]
    else:
        lines = ["restart since the steps were applied: not known (%s)" %
                 ("only dump_info copies the kernel log that tells" if not boots else "the places on the camera core could not be read" if v.get("unread") else
                  "the kernel log does not say which start they were written in")]
    old = v["older_restarts"]
    if old:
        lines.append("  %d older restart(s) in the kernel log, the newest at %s: from an earlier run, not from this one" % (len(old), clock(boots[old[-1]])))
    elif v["restarts"] and s in ("not applied", "battery out", "not known"):
        lines.append("  the kernel log holds %d restart(s) of the camera by itself, the newest at %s" % (len(v["restarts"]), clock(boots[v["restarts"][-1]])))
    return lines


# ------------------------------------------------------------------ offline checks

def _log(*parts):
    """A kernel log in the camera's form. parts: "battery", "restart", "switch" (a new start) or seconds (a USB service session at that time)."""
    text, last = [], 0.0
    for p in parts:
        if p == "battery":
            text += ["[    2.700000] WARMBOOT", "[    2.700100] klog: initialize logging buffer: 0x40000@0x400040000, magic wrong"]
        elif p == "restart":
            text += ["[%12.6f] REMOTE Exception detected:irq93 remote_mode=2" % (last + 20), "[%12.6f] SMP: stopping secondary CPUs" % (last + 20.1),
                     "[    2.700000] WARMBOOT", "[    2.700100] klog: keep logging buffer: 0x40000@0x400040000, magic wrong nbit: 0"]
        elif p == "switch":
            text += ["[%12.6f] CPU3: shutdown" % (last + 5), "[    0.108000] Enabling non-boot CPUs ..."]
        else:
            text.append("[%12.6f] [usbter usbg_ldisc_start][148]err=0" % p)
        last = float(p) if not isinstance(p, str) else 2.7
    data = b"\n".join(t.encode() for t in text) + b"\n"
    return b"klog" + struct.pack("<2I", len(data), 0) + data + b"\x00" * 64


def selftest():
    """[(passed, what)] on logs in the form the testers' cameras wrote them. The dump is read at 01:00:00."""
    read = "20261218T010000Z"
    at = lambda s: time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(utc(read) + s))
    w = lambda s, sessions=1, total=None: {"written_utc": at(s), "steps": ["L5"], "sessions": sessions, "all_sessions": total or sessions}
    v = lambda log, write, there=False: verdict(log, read, write, there)
    out = []

    def check(ok, what):
        out.append((bool(ok), "restart check: " + what))
    r = v(_log("battery", 100, 160), w(-60), True)
    check(r["state"] == "no restart" and "none" in describe(r, "A1")[0] and "WHAT THIS SAYS" in describe(r, "A1")[1], "values of the steps still there after a cold boot: no restart")
    r = v(_log("battery", 100, "restart", 30), w(-50))         # written 20 s before the restart, the dump 30 s after it
    check(r["state"] == "restarted" and r["restart"] == 1 and "20 seconds after the USB session" in describe(r, "A1")[0] and "REMOTE Exception" in describe(r, "A1")[2],
          "a restart after the steps is found, with its time and its reason")
    r = v(_log("battery", 100, "restart", 30, "switch", 40, 47), w(-7, 1, 3), True)
    check(r["state"] == "no restart" and r["older_restarts"] == [1] and "earlier run" in describe(r, "A1")[2],
          "a restart from an earlier run, then the power switch, then steps that stay in memory: not blamed on them")
    r = v(_log("battery", 100, "restart", 30, "switch", 40), w(-3000, 2))      # the steps at 100, a session at 30, this dump at 40
    check(r["state"] == "restarted" and "or earlier" in describe(r, "A1")[0], "a restart after the steps is found through a later power switch (by the order of the sessions)")
    r = v(_log("battery", 100, "restart", 30, "switch", 40), w(-3000, 1, 2))   # the steps at 30
    check(r["state"] == "switched off" and r["older_restarts"] == [1] and "went to sleep" in describe(r, "A1")[0], "steps written after the restart, then the power switch or a sleep: no restart since then")
    gone, unread = v(_log("battery", 100, 160), w(-60)), v(_log("battery", 100, 160), w(-60), None)
    check(gone["state"] == "gone" and unread["state"] == "not known" and "could not be read" in describe(unread, "A1")[0], "no new start in the log: gone if the places read as stock, not known if they could not be read")
    r = v(_log("battery", 40), w(-3000, 1))
    check(r["state"] == "battery out", "the battery was out after the steps: the log cannot tell")
    r = v(_log("battery", 100, "restart", 20, "switch", 40), w(-3000, 1, 1))
    check(r["state"] == "not known" and r["restarts"] == [1], "sessions of another computer in the log: not known, the restart is only listed")
    r = v(b"", w(-60))
    check(r["state"] == "not known" and "only dump_info" in describe(r, "A1")[0], "without the kernel log (the read-only check): not known")
    r = v(_log("battery", 100, "restart", 30), None)
    check(r["state"] == "not applied" and len(describe(r, "A1")) == 2, "no steps on record: nothing to compare, the restart is only listed")
    ses = lambda step, ok=True: {"service_usb_id": "x", "which": step, "ct6": {"library_sent": True, "result": {"s3": {"ok": ok}}}}
    one = {"service_usb_id": "x", "one_session": {"steps": [{"step": s, "ok": True} for s in ("check", "L5", "L16", "C19")]}}
    lw = last_write([("t3", ses("dump")), ("t2", one), ("t1", ses("T5"))])
    check(lw and lw["written_utc"] == "t2" and lw["steps"] == ["L5", "L16", "C19"] and (lw["sessions"], lw["all_sessions"]) == (2, 3), "the newest session that wrote steps is found")
    lw = last_write([("t3", ses("T6")), ("t2", {"which": "dump"}), ("t1", ses("T5"))])
    check(lw is None, "steps that were put back do not count, nor does a session that never reached the camera")
    run = lambda *steps: {"service_usb_id": "x", "one_session": {"steps": [{"step": s, "ok": True} for s in steps]}}
    after = lambda back, *steps: last_write([("t2", run(*back)), ("t1", run(*steps))])
    kit, older = ("C20", "S17", "H20", "J20", "M20", "L17", "L6"), ("C20", "S17", "I20", "L20", "L17", "L6")
    check(not any(after(kit, "check", "L5", "L16", a, b, "S16", "C19") for a in ("L19", "N19", "M19") for b in ("I19", "J19")) and not after(older, "L5", "L16", "N19", "I19", "S16", "C19")
          and after(older, "L5", "L16", "M19")["written_utc"] == "t1" and after(older, "J19") and after(("M20",), "I19") and after(("M20",), "L5"),
          "the put back's encoder steps, M20 and J20, count for every version that an apply can have written; the older L20 and I20 not for the ones with 29.97p")
    check(not after(kit, "check", "L5", "L16", "M19", "J19", "H19", "S16", "C19") and after(tuple(x for x in kit if x != "H20"), "L5", "L16", "M19", "J19", "H19")["steps"][-1] == "H19",
          "the step for 59.94p and 50p counts as put back after H20 only")
    return out
