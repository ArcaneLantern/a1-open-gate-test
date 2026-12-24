# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 (ILCE-1) firmware 4.00: run one of the two READ-ONLY helper libraries, or one write step, and save what it reports.

  python a1_run.py check --dry-run | --selftest
  python a1_run.py dump  --dry-run | --selftest
  python a1_run.py check --go --firmware-shown 4.00
  python a1_run.py dump  --go --firmware-shown 4.00 [--clear-result SHA256]
  python a1_run.py <write step> --go --writes-memory --firmware-shown 4.00      (a1_apply.py runs these)

  check   identity of the camera's software and what every site of the open-gate designs holds now: READY / NOT READY
          (the screen step's words are reported as well, not counted: it is optional)
  dump    the same, plus kernel and memory facts, the coprocessor's logs and some of its tables (sensor registers and the window cells of
          the register matrix, stored records, the scaler's state, the memory manager's records, the display: panel type, fit word,
          frame tables, the C3 routine's ratio constants)

Both read-only libraries only read. Each creates one file, its result, on the camera's RAM disk; this script fetches it. The
library is written to the camera's service partition, loaded once, and deleted again in the same session.

The A1 counterpart of fx30_run.py (A1 port, 2026-11-26): this camera's libraries, pins and result reader. The A1's main-processor
software is the A7 IV's family; its image processor's sensor tables and picture records are the A1's (the same sensor). Its sensor sets
the vertical window by two register-matrix cells, which the open gate changes in the 4K sensor mode's column (modding/A1_PORT.md).
"""
import argparse
import json
import platform
import re
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "helper"))
sys.path.insert(0, str(HERE / "helper_a1"))
import ct1_common as c  # noqa: E402
import ct6_level1_run as R  # noqa: E402

FIRMWARE, MODEL, BUILD = "4.00", "ILCE-1", "a1_400"
S3 = HERE / "helper_a1"                      # this kit's folder (the name S3 is kept from s3_run.py)
PINS = {"check": ("libJit_a1_check.so", "ad878be25957d6cbd01c8a56b7f9bd60de3ccc4a826a8aa39b48d193476b5db7"),      # a1read_v1 (2026-11-28)
        "dump": ("libJit_a1_dump.so", "ae05d461e1c8e85741eef7635a48db7bb16dd3e3711ff986a699e9d8b300b51c")}       # + the two logs
LEVELS = {"check": 101, "dump": 102}              # numbers outside the A7 IV runner's own levels: none of its level-specific code runs
# THE WRITE STEPS. Each is one library built from the A7 IV helper's write code with this camera's tables (helper_a1/build_a1_write.sh).
# They change the running camera's memory until a cold boot. They are run through a1_apply.py, never by a launcher of the read-only kit.
WRITE_STEPS = {
    "L5": ("libJit_a1_L5.so", "04578a1bf1fb43bbf824c5f2d8acc5a922cfde74d1ef82207376c82bcbf1cac6",
           "apply the sensor-side design ogsq_a1_v1 (the 4K mode's 2x2-binned window made full height, 4320x2880, in modes 0x820/0x2820/0x8c0/0x28c0: "
           "3 register-matrix cells, 6 table spans, 4 picture records squeezed into the stock 4320x2430 front end, the 4 stored records with 27/32)"),
    "L6": ("libJit_a1_L6.so", "48d2539f386824d31da1d23088b9d2c8e1d2429b2b0df5b0070e08cbd7076d64", "put back the sensor-side design ogsq_a1_v1"),
    # R5/R6: the real-rows alternative (ogh2880_a1_v1): the same window, the first scaler keeps all 2,880 rows (4320x2880 front end) and the second
    # scaler makes 3840x2560 at 1.125 on both axes. Apply with --real-rows instead of L5; R6 puts it back (L6 refuses R5's records, and the reverse).
    "R5": ("libJit_a1_R5.so", "f9d078e58ff2ad53eaf244f3e1d9e2d54ed9c42f9f4847a44263c027fe2685da",
           "apply the sensor-side design ogh2880_a1_v1 (the same full-height window; the first scaler keeps every row: 4320x2880 front end)"),
    "R6": ("libJit_a1_R6.so", "8bb80111f6b8918789b5a788dd3d08d32a5b83b876c7b1f66feddb3857e56c2f", "put back the sensor-side design ogh2880_a1_v1"),
    # B5/B6 (kit v2, test0): fhband_a1_v1, the diagnostic: the sensor's window registers at full height and the read-out length, every
    # other table and both picture-record pairs stock (the first stage keeps its stock 2,446 rows and takes the first lines the sensor sends):
    # the framing moves up by ~9% if the sensor reads beyond its 16:9 band, and stays as stock if it does not.
    "B5": ("libJit_a1_B5.so", "5933c444e433df0d9aad1c3b600aa43216b40d64450a28873bf1e0bc2882f76d",
           "apply the diagnostic sensor step fhband_a1_v1 (the sensor window at full height, read-out length; everything else stock: test0)"),
    "B6": ("libJit_a1_B6.so", "96be9859688929745488dbd706f771c2ce34d0865f0e02533011f45e8edeba53", "put back the diagnostic sensor step fhband_a1_v1"),
    # T5/T6 (kit v3, test5): ogbb_a1_v1 = the full design's sensor side (window at full height, read-out, matrix cells) with the four picture
    # records taking the stock-size 2,446-row stage from active row 450 (first scaler 1:1): a normal 16:9 picture framed ~9% lower if the
    # sensor delivers the full height; a band at the bottom and a restart if only ~2,462 lines arrive.
    "T5": ("libJit_a1_T5.so", "5283b82cee6039bba3a175c981a1cf6d28cb1b8b2e6739ad571a44f1b60d2f66",
           "apply the diagnostic sensor step ogbb_a1_v1 (full-height sensor window, the stock-size picture taken from the bottom of the frame: test5)"),
    "T6": ("libJit_a1_T6.so", "cb706185ac8fa8e739f55adb31dbfa0935867c165c8df2ffa045d21d648b5530", "put back the diagnostic sensor step ogbb_a1_v1"),
    # THE LADDER (2026-11-29, after test5 restarted the camera every time): test5's design with the stage N active rows down instead of 450
    # (ogbb<N>_a1_v1, build/build_og_a1.py --bottom-rows N): the same 9 table sites and stored records, other picture records. a1_apply.py
    # ladder runs them from N = 0 upwards and stops at the first restart: rung 0 restarting means the full-height tables alone stall the
    # camera core; a later first restart measures how many rows below the stock band still arrive.
    "D5": ("libJit_a1_D5.so", "6cda5e621f77f882cdf9583c8677de35a23d9b1c8d07def78911d26f289488c5", "apply ladder rung 0 (ogbb0_a1_v1: full-height sensor tables, the stock-size picture 0 rows lower)"),
    "D6": ("libJit_a1_D6.so", "37bd0a19194f8ff1b19dc76de34d76e12006d458d2b5da0a4a03f45769c8e342", "put back ladder rung 0 (ogbb0_a1_v1)"),
    "E5": ("libJit_a1_E5.so", "d713ab193c5124513ca6f0f8d353f1034e3fbed9a30084aae007f9791d0bb75b", "apply ladder rung 16 (ogbb16_a1_v1: full-height sensor tables, the stock-size picture 16 rows lower)"),
    "E6": ("libJit_a1_E6.so", "eccb633a57ef8af7ee0241a6816f5a0dafca4344d682f96d37d48c525226f795", "put back ladder rung 16 (ogbb16_a1_v1)"),
    "G5": ("libJit_a1_G5.so", "4cc5955c1e93c7d400a899c9ec5c8adad76659c40526e5f76ddfb63af041872f", "apply ladder rung 32 (ogbb32_a1_v1: full-height sensor tables, the stock-size picture 32 rows lower)"),
    "G6": ("libJit_a1_G6.so", "e8ccfd4c3f76c4bc9bfa867fc16e274672977a67dca57199281826d4fd67dfcd", "put back ladder rung 32 (ogbb32_a1_v1)"),
    "H5": ("libJit_a1_H5.so", "4c2105dd722da52df648e828d92cf2f32e08fd3c1321bab158dbdab644a50708", "apply ladder rung 64 (ogbb64_a1_v1: full-height sensor tables, the stock-size picture 64 rows lower)"),
    "H6": ("libJit_a1_H6.so", "2f5003f135727828da2cfe3dcaad26dfc5423f484bd719c5d78c2393cca1f7e3", "put back ladder rung 64 (ogbb64_a1_v1)"),
    "J5": ("libJit_a1_J5.so", "8deab15b2bfa30a3418fc3561888877ca700e6649fd6c500a7d7fd7551cdeac8", "apply ladder rung 128 (ogbb128_a1_v1: full-height sensor tables, the stock-size picture 128 rows lower)"),
    "J6": ("libJit_a1_J6.so", "700707a45da1359cee797096b209949b75d0b4e1109453f3ac21ce1087f2bcf0", "put back ladder rung 128 (ogbb128_a1_v1)"),
    "K5": ("libJit_a1_K5.so", "63049e56088f2c2cbc63e8681294ead6d6bb5b978a62d63ade9b78ab79cdda74", "apply ladder rung 256 (ogbb256_a1_v1: full-height sensor tables, the stock-size picture 256 rows lower)"),
    "K6": ("libJit_a1_K6.so", "415bd79ae75cfcaab44d0805b1cece3412eb1cd06cf5dc55cd7a768f3685f3aa", "put back ladder rung 256 (ogbb256_a1_v1)"),
    "L16": ("libJit_a1_L16.so", "ece6a629f0ad7e8ad4523ed1f2b34f25a6f25f2a9dce394d1a5f7264d83c0951", "apply the output size outsz2560_a1_v1 (one word)"),
    "L17": ("libJit_a1_L17.so", "9a48fd4ae87c50e8c42346438ed04a4df994d443e75d7f1b38c4ba43cd3869b3", "put back the output size outsz2560_a1_v1"),
    # L19: the encoder side with the MP4 header heights (ogfile2560_hs_s_a1_v2: tkhd, stsd and Sony's PROF say 3840x2560). L20 puts back
    # either version. N19 = the same without the heights (apply --no-meta).
    "L19": ("libJit_a1_L19.so", "0bec97dfdc7cfa5608e9c40cd9300aba3e6d31e788f4e271ba4592cc2528f9ef", "apply the encoder-side design ogfile2560_hs_s_a1_v2 (101 + 4 sites, and the MP4 headers say 3840x2560: 2 more)"),
    "L20": ("libJit_a1_L20.so", "2dc3611195c79028fcd3aed3b70f5660912aeeedacfb99c860ab863caa3cce5b", "put back the encoder-side design ogfile2560_hs_s_a1_v2 (or v1)"),
    "N19": ("libJit_a1_N19.so", "bc1673bdf6f4ab47a74ecf8a35a6cdb07cf274685bf139801a849cdc97060ed2", "apply the encoder-side design ogfile2560_hs_s_a1_v1 (101 + 4 sites; the MP4 headers keep 3840x2160)"),
    # I19/I20: XAVC S-I 4K at 3840x2560 (ogfilesi2560_a1_v1, the FX3 kit's I step on the A1's tables): the last encoder step of the apply.
    "I19": ("libJit_a1_I19.so", "af1822df93b230a6a89405862c9079628a0356fa3b2c5315bd3a05be0d40419e", "apply XAVC S-I 4K at 3840x2560: ogfilesi2560_a1_v1 (the S-I encoder request, 4 descriptors and their profiles: 16 + 1 sites)"),
    "I20": ("libJit_a1_I20.so", "e79a014d65ee50fd6d241ac0aead0e3f70b167d9d08a32b121335942f384e0a5", "put back XAVC S-I 4K: ogfilesi2560_a1_v1"),
    # The rear-screen steps (optional, on top of the open-gate state): S = the level 16/17 code with the screen words, C = the C3 preview routine
    # in appFw.so (levels 19/20 with MP_LIB appFw.so: the routine in the tail of appFw's first segment's last page, then one branch to it).
    "S16": ("libJit_a1_S16.so", "164ec2f45744384e4316f35922f5a1186c4fe84b1706d14c8cab08a0af39ca55", "apply the screen words lcdratio32_a1_v1 (a 4:3 rear screen and viewfinder show the picture at 3:2: the two picture-ratio constants and the frame rectangles, 14 words)"),
    "S17": ("libJit_a1_S17.so", "de9f4b5e3b47fba65820660abe6dc7bb40fec32748885e7bcba1026949220c1a", "put back the screen words lcdratio32_a1_v1"),
    # W16/W17: the same for a 3:2 rear panel (lcdfill_a1_v1, the A7 IV's step). Only with --panel-3x2, i.e. only if a dump reads rear panel type 3.
    "W16": ("libJit_a1_W16.so", "d1c6d494801255e094b603d3594734a88f0bf7d14a109d447c6467a038083d4b", "apply the screen words lcdfill_a1_v1 (a 3:2 rear screen filled with the whole picture, and the focus-frame rectangles: 7 words)"),
    "W17": ("libJit_a1_W17.so", "fbfddabaf63d6cb1003e543a5981407d41aec95df07b229dcb81c21e7ab60be6", "put back the screen words lcdfill_a1_v1"),
    "C19": ("libJit_a1_C19.so", "0a2f5ca6eb6f8c121bceef33b0572ab8409caf861b67b41785d00942a3df1d95", "apply the C3 preview routine lcdcycle_a1_v1 (3:2, 2:1, 2.25:1, 2.4:1; code in appFw.so: the routine, then one branch to it)"),
    "C20": ("libJit_a1_C20.so", "b4e84002cbb78ce8401a97e45afd203051ef2e194f15da371b0aedd2e49b6199", "put back the C3 preview routine lcdcycle_a1_v1"),
}
PINS.update({k: v[:2] for k, v in WRITE_STEPS.items()})
LEVELS.update({k: {"L": 200, "S": 300, "C": 400, "N": 500, "I": 700, "R": 800, "W": 900, "B": 1000, "T": 1100,
                   "D": 1200, "E": 1300, "G": 1400, "H": 1500, "J": 1600, "K": 1700}[k[0]] + int(k[1:]) for k in WRITE_STEPS})
WHICH = "check"
DESIGN_MODES = ("0x820", "0x2820", "0x8c0", "0x28c0")

def write_result(data):
    """The facts of a write step's result (the A7 IV helper's report format)."""
    import hashlib
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    pick = lambda start: next((ln for ln in lines if ln.startswith(start)), None)
    outcome = ("UNDO INCOMPLETE" if pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE") else "DONE" if pick("DONE: ") else "NOTHING TO DO" if pick("NOTHING TO DO") else
               "NOT DONE (everything put back)" if pick("NOT DONE: ") else "NOTHING WRITTEN" if any("nothing is written" in ln for ln in lines) else "UNKNOWN")
    problems = [ln for ln in lines if ln.startswith("!!")]
    variant = pick("the stored records are the ")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "header_ok": lines[0].startswith("readcheck 1 level %s" % WHICH[1:]),
            "euid": "see the result", "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(problems),
            "complete": any(ln.startswith("== done") for ln in lines[-3:]),
            "s3": {"step": WHICH, "what": WRITE_STEPS[WHICH][2], "outcome": outcome, "ok": outcome in ("DONE", "NOTHING TO DO"),
                   "outcome_line": pick("DONE: ") or pick("NOTHING TO DO") or pick("NOT DONE: ") or pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE"),
                   "timing_variant": variant, "problem_lines": problems}}


def reference():
    return json.loads((S3 / "a1_reference.json").read_text(encoding="utf8"))


def expected():
    return json.loads((S3 / "a1_expected.json").read_text(encoding="utf8"))


# ------------------------------------------------------------ reading a result

LOG_BLOCK = re.compile(rb"^== (klog|camlog_last|camlog_first) at (0x[0-9a-f]+) raw (\d+) bytes follow\n", re.M)
LOG_WORDS = ("CamCore", "AIF", "S-Ele", "memsize", "force exception", "Lost CAMOUT", "Refresh ng")


def split_logs(data):
    """Kit v3: the dump's raw log blocks (the kernel log, the camera core's two log areas), cut out of the result by their byte
    counts; what is left is the text the rest of the reader parses, with one line in place of each block."""
    logs, out, pos = {}, [], 0
    while True:
        m = LOG_BLOCK.search(data, pos)
        if not m:
            break
        name, n = m.group(1).decode(), int(m.group(3))
        logs[name] = data[m.end():m.end() + n]
        out.append(data[pos:m.end()] + b"(%d raw bytes, saved as %s.bin)" % (len(logs[name]), name.encode()))
        pos = m.end() + n
    out.append(data[pos:])
    return logs, b"".join(out)


def log_lines(logs, limit=40):
    """The log lines that say why the camera core refreshed or restarted (CamCore, AIF, S-Ele, memsize ...): camera core first, then the
    kernel log; each line once, non-printing bytes dropped."""
    out = []
    for name in ("camlog_first", "camlog_last", "klog"):
        blob = logs.get(name, b"")
        for raw in re.split(rb"[\r\n\x00]+", blob):
            ln = "".join(ch for ch in raw.decode("utf8", "replace") if " " <= ch <= "~").strip()
            if ln and any(w in ln for w in LOG_WORDS):
                ln = "%s: %s" % (name, ln[:200])
                if ln not in out:
                    out.append(ln)
                if len(out) >= limit:
                    return out
    return out


# Restart detection (2026-11-29, after the first A1 run: test5 applied, the camera restarted by itself 27 s after leaving USB and the tester
# did not notice; evidence/a1/tester_2026-11-29/FINDINGS.md). Every A1 power-on, the cold boot included, restores a warm-boot snapshot
# ("WARMBOOT" in the kernel log), and LIRO restores the coprocessor's memory with it, so ANY restart puts the camera back to stock: a dump
# taken after one shows the stock state, not the patched one. What tells a restart apart (observed on the tester's camera):
#   kernel log   a cold boot starts it anew ("klog: initialize logging buffer"); a restart keeps it ("klog: keep logging buffer"), with the
#                reason before it ("REMOTE Exception detected": the coprocessor raised an exception)
#   coprocessor  its print log page 0xe0000 says "Initialize kprint log" after a cold boot and "Detect & keep kprint log" after an
#                exception, with the register dump, the task and the cause
CRASH_SITES = {0x42B1BA: "the firmware's own 'S-Ele Refresh ng force exception' (0x42b134): the image stage waited for a frame's rows "
                         "that never came, 11 times (counter 0x14cb508); the A1 II's first run ended the same way"}
KLOG_RUN = re.compile(rb"[\x20-\x7e\t]{4,}")
KLOG_TIME = re.compile(r"^\[\s*(\d+\.\d+)\]\s?(.*)$")
CRASH_WORDS = ("REMOTE Exception", "Kernel panic", "Internal error", "Oops", "watchdog", "Exception detected")


def text_runs(blob):
    return [m.group().decode("ascii").strip() for m in KLOG_RUN.finditer(blob)]


def restart_evidence(logs, pages):
    """Did the camera restart since its last cold boot? From the kernel log (dump only) and the coprocessor's print log pages.
    state: "restarted", "no restart" or "not known" (no kernel log: the read-only check does not copy it)."""
    out = {"state": "not known", "boots_in_kernel_log": 0, "restarts": 0, "events": [], "crash_lines": [], "coprocessor": None}
    klog = logs.get("klog")
    if klog:
        runs = text_runs(klog)
        for i, ln in enumerate(runs):
            m = KLOG_TIME.match(ln)
            t, msg = (float(m.group(1)), m.group(2)) if m else (None, ln)
            if msg.strip() == "WARMBOOT":
                kept = any("keep logging buffer" in x for x in runs[i + 1:i + 3])
                out["boots_in_kernel_log"] += 1
                out["restarts"] += kept
                out["events"].append("[%s] boot, %s" % ("%.1f" % t if t is not None else "?", "the log KEPT: a restart" if kept else "the log started anew: a cold boot"))
            elif any(w in msg for w in CRASH_WORDS):
                out["crash_lines"].append(ln[:160])
                out["events"].append("[%s] %s" % ("%.1f" % t if t is not None else "?", msg[:140]))
    kp = b"".join(blob for _, (name, blob) in sorted(pages.items()) if name == "kprint")
    if kp:
        runs = text_runs(kp)
        cp = {"kept_after_exception": any("Detect & keep kprint log" in x for x in runs), "records": []}
        for i, ln in enumerate(runs):
            if ln.startswith("[register dump]"):
                body = " ".join(runs[i + 1:i + 40])
                rec = {k: (re.search(p, body).group(1) if re.search(p, body) else None) for k, p in
                       (("pc", r"pc: (0x[0-9a-f]+)"), ("lr", r"lr: (0x[0-9a-f]+)"), ("task", r"Running Task: (\S+)"), ("cause", r"cause: ([^\[]+?)(?: translation| permission| alignment| \[|$| Detect)"),
                        ("dfar", r"DFAR: (0x[0-9a-f]+)"), ("r4", r"r4: (0x[0-9a-f]+)"))}
                if rec["pc"]:
                    rec["meaning"] = CRASH_SITES.get(int(rec["pc"], 16), "not a site this kit knows")
                cp["records"].append(rec)
        out["coprocessor"] = cp
    cp = out["coprocessor"] or {}
    if out["restarts"] or cp.get("kept_after_exception"):
        out["state"] = "restarted"
    elif out["boots_in_kernel_log"] and not out["crash_lines"] and not cp.get("records"):
        out["state"] = "no restart"
    return out


def restart_lines(r):
    """The report's lines about a restart, printed first: a dump after a restart shows the camera's stock state."""
    if r["state"] == "not known":
        return ["restart since the last cold boot: not known (only dump_info copies the logs that tell)"]
    if r["state"] == "no restart":
        return ["restart since the last cold boot: none (the kernel log has one boot, started anew; no coprocessor exception record)"]
    lines = ["!! THE CAMERA RESTARTED BY ITSELF since its last cold boot (%d restart(s) in the kernel log). A restart returns the A1 to stock:" % max(1, r["restarts"]),
             "!!   this dump shows the state AFTER the restart, not the patched state. The restart takes about 3 seconds and is easy to miss."]
    lines += ["  kernel log: " + e for e in r["events"]]
    for rec in (r["coprocessor"] or {}).get("records", []):
        lines.append("  coprocessor exception: task %s, %s, pc %s (lr %s, fault address %s)" % (rec["task"], (rec["cause"] or "?").strip(), rec["pc"], rec["lr"], rec["dfar"]))
        if rec.get("meaning"):
            lines.append("    pc %s = %s" % (rec["pc"], rec["meaning"]))
    if not r["crash_lines"] and not (r["coprocessor"] or {}).get("records"):
        lines.append("  no reason in the logs: the camera may also have been switched off and on")
    return lines


def check_result(data):
    """The facts of a result file. Keys the A7 IV runner prints, plus this helper's own under "s3"."""
    if WHICH in WRITE_STEPS:
        return write_result(data)
    raw_bytes = data
    logs, data = split_logs(data)
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    head = lines[0] if lines else ""
    count = lambda pat: sum(1 for ln in lines if re.search(pat, ln))
    verdict = next((ln for ln in lines if ln.startswith("VERDICT ")), "no verdict line")
    pages = {}
    for ln in lines:
        if ln.startswith("cppage "):
            _, name, addr, hx = ln.split(" ", 3)
            pages[int(addr, 16)] = (name, bytes.fromhex(hx.strip()))
    sites, other = [], {}
    for ln in lines:
        m = re.match(r"site (\S+) (0x[0-9a-f]+) len (\d+)(?: bytes (?:differing from stock )?(\S+))?  (STOCK|TARGET|OTHER.*|NOT READ)$", ln)
        if m:
            sites.append({"name": m.group(1), "address": m.group(2), "length": int(m.group(3)), "shown": m.group(4), "state": m.group(5)})
        m = re.match(r"other (\S+) ([0-9a-f]+)$", ln)
        if m:
            other[m.group(1)] = bytes.fromhex(m.group(2))
    s3 = {"header": head, "verdict": verdict, "ready": verdict.startswith("VERDICT READY"),
          "identity_same": count(r"SAME as the 4\.00 update$"), "identity_differs": count(r"DIFFERS from the 4\.00 update$"),
          "coprocessor_sites": sites, "libmpr_sites": [ln for ln in lines if ln.startswith("lm ")],
          "avcam_stock": count(r"^av .*  STOCK$"), "avcam_target": count(r"^av .*  TARGET$"), "avcam_other": count(r"^av .*  OTHER$"),
          "avcam_guards": [ln for ln in lines if ln.startswith("guard ")], "problem_lines": [ln for ln in lines if ln.startswith("!!")],
          "pages": len(pages)}
    s3["stored_records"] = stored_record_states(sites, other)
    cmd = re.search(r"== file /proc/cmdline\n(.*?)\n== end", text, re.S)
    ver = re.search(r"== file /proc/version\n(.*?)\n== end", text, re.S)
    s3["kernel_command_line"], s3["kernel_version"] = (cmd.group(1).strip() if cmd else None), (ver.group(1).strip() if ver else None)
    if pages:
        s3["decoded"] = decode_pages(pages)
    s3["logs"] = {k: len(v) for k, v in logs.items()}
    s3["log_headers"] = [ln for ln in lines if ln.startswith("camlog ")]
    s3["log_lines"] = log_lines(logs)
    s3["restart"] = restart_evidence(logs, pages)
    import hashlib
    return {"bytes": len(raw_bytes), "sha256": hashlib.sha256(raw_bytes).hexdigest(), "header_ok": head.startswith("a1read ") and "ILCE-1 4.00" in head,
            "euid": "not read", "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(s3["problem_lines"]), "complete": "== done" in lines[-3:],
            "s3": s3, "_pages": pages, "_logs": logs}


def record_state(mode, rec):
    """What one stored record holds at the design's offsets: stock, applied (L5) or applied real rows (R5), and in which timing variant
    (NTSC 60 Hz / PAL 50 Hz)."""
    ref = reference()
    for label, sr in (("applied", ref["stored_records_design"][mode]), ("applied real rows", ref["stored_records_design_real_rows"][mode])):
        offs = [int(x, 16) for x in sr["offsets_that_differ"]]
        got = bytes(rec[k] for k in offs)
        for v in ("ntsc", "pal"):
            for what, key in (("stock", "stock"), (label, "design")):
                if got == bytes(bytes.fromhex(sr[v][key])[k] for k in offs):
                    return f"{what} ({v.upper()})"
    return "other"


def stored_record_states(sites, other):
    out = {}
    for s in sites:
        if not s["name"].startswith("stored_record_"):
            continue
        mode = s["name"][len("stored_record_"):]
        if s["state"] in ("STOCK", "TARGET"):
            out[mode] = "stock (NTSC)" if s["state"] == "STOCK" else "applied (NTSC)"
        elif s["name"] in other:
            out[mode] = record_state(mode, other[s["name"]])
        else:
            out[mode] = "not read"
    return out


def decode_pages(pages):
    """What the dump's coprocessor pages say, set against the firmware file's tables."""
    ref, out = reference(), {}

    def mem(addr, n):
        b = bytearray()
        while n:
            page = pages.get(addr & ~0xFFF)
            if page is None:
                return None
            take = min(n, 4096 - (addr & 0xFFF))
            b += page[1][addr & 0xFFF:(addr & 0xFFF) + take]
            addr, n = addr + take, n - take
        return bytes(b)

    # the sensor register shadow against each column of the register matrix (28 columns; the open gate changes three cells of column 2, the
    # column of the four 4K modes, in place: start block 6 -> 1, half-height 25 -> 30, register +0x90 58 -> 63)
    rows = [(a, bytes.fromhex(h)) for a, h in ref["matrix"]]
    ncol = ref["matrix_columns"]
    shadow = [(a, mem(a, 1)) for a, _ in rows]
    if all(v is not None for _, v in shadow):
        score = [sum(1 for (a, cols), (_, v) in zip(rows, shadow) if cols[k] == v[0]) for k in range(ncol)]
        best = max(range(ncol), key=lambda k: score[k])
        users = [ref["mode_ids"][i] for i, col in enumerate(ref["column_map"]) if col == best]
        out["sensor_registers"] = {"rows": len(rows), "rows_equal_per_column": score, "closest_column": best, "modes_using_it": users,
                                   "columns_with_the_same_score": [k for k in range(ncol) if score[k] == score[best]],
                                   "rows_differing_from_it": [[i, hex(a), cols[best], v[0]] for i, ((a, cols), (_, v)) in enumerate(zip(rows, shadow)) if cols[best] != v[0]][:64]}
        cells = {}
        for name, c in ref["window_cells"].items():
            a = rows[c["row"]][0]
            cells[name] = {"shadow": shadow[c["row"]][1][0], "stock": c["stock"], "open_gate": c["open_gate"]}
        out["sensor_window_registers_now"] = cells
    m0 = int(ref["matrix_address"], 16)
    got = mem(m0, ref["matrix_row_bytes"] * len(rows)) if (m0 & ~0xFFF) in pages else None
    if got is not None:
        want = b"".join(struct.pack("<I", a) + cols for a, cols in rows)
        out["matrix_equals_file"] = got == want
        col2 = {name: got[ref["matrix_row_bytes"] * c["row"] + 4 + ref["open_gate_column"]] for name, c in ref["window_cells"].items()}
        state = "stock" if all(col2[n] == c["stock"] for n, c in ref["window_cells"].items()) else \
            "open gate" if all(col2[n] == c["open_gate"] for n, c in ref["window_cells"].items()) else "other"
        out["matrix_column_2_window_cells"] = dict(col2, state=state)
    # the stored drive-parameter records against the emulated ones, and the window the four design modes' records program
    r0, size = int(ref["records_address"], 16), ref["record_size"]
    recs, window = {}, {}
    wo = {k: int(v, 16) for k, v in ref["window"]["record_offsets"].items()}
    for i, mid in enumerate(ref["mode_ids"]):
        b = mem(r0 + i * size, size)
        if b is None:
            continue
        emu = bytes.fromhex(ref["emulated_stock_records"][mid])
        diff = [o for o in range(size) if b[o] != emu[o]]
        recs[mid] = {"index": i, "all_zero": not any(b), "bytes_differing_from_emulation": len(diff), "offsets": [hex(o) for o in diff[:48]], "record": b.hex()}
        if mid in DESIGN_MODES:
            u = lambda k: struct.unpack_from("<H", b, wo[k])[0]
            s = wo["sampling_ratio"]
            window[mid] = {"state": record_state(mid, b), "height": u("height"), "pdaf_rows": u("pdaf_rows"), "band_row": u("band"),
                           "lc": [u("lc4"), u("lc6")], "readout_line_periods": u("readout_length"), "sampling_ratio": [b[s], b[s + 1], b[s + 2], b[s + 3]]}
    out["stored_records"] = recs
    out["design_mode_windows"] = window
    t = mem(int(ref["size_table_address"], 16), 128)
    if t is not None:
        out["size_table"] = [list(struct.unpack_from("<HHI", t, 8 * k)) for k in range(16)]
    # the resize set-up's view (context 0x124f808 + 0x1884 = 0x125108c, 0x54 bytes; set-up 0x43d85c, caller 0x44205c): first-scaler size
    # +0x3c (what the second scaler is told it gets), output +0x48, drive mode +0x4c (emulated: build/emu_rcinput_a1.py). The A1 has no
    # override flag and no margin table (modding/A1_PORT_DMM_SIZE.md).
    v = mem(0x125108C, 0x54)
    if v is not None:
        hh = lambda o: list(struct.unpack_from("<HH", v, o))
        out["resize_view"] = {"first_scaler": hh(0x3C), "output": hh(0x48), "mode": hex(struct.unpack_from("<I", v, 0x4C)[0]), "raw": v.hex()}
    se = mem(0x14CB508, 8)
    if se is not None:
        out["s_ele_counters"] = list(struct.unpack("<2I", se))
    # The resize state pages (0x14cb000, 0x14cc000: where the S-Ele state sits) and the view page: searched for known sizes.
    st, seen = {}, {}
    pairs = {(4320, 2880), (4320, 2430), (4332, 2896), (4332, 2446), (4320, 2442), (4320, 2446), (3840, 2560), (3840, 2160), (2204, 2442), (2204, 2446),
             (2204, 2896), (2172, 2442), (1920, 1080)}
    for addr, (name, blob) in sorted(pages.items()):
        if name not in ("view", "resizestate"):
            continue
        for o in range(0, 4096 - 3, 2):
            p = struct.unpack_from("<HH", blob, o)
            if p in pairs:
                seen.setdefault("%dx%d" % p, []).append(hex(addr + o))
    st["where_sizes_occur"] = {k: v[:40] for k, v in sorted(seen.items())}
    if any(n in ("view", "resizestate") for n, _ in pages.values()):
        out["scaler_state"] = st
    # The display (modding/A1_PORT_SCREEN.md): panel-type bytes rear 0x1585f60 and viewfinder 0x1586090 (2 = 4:3 expected on both); the
    # fit word of a 16:9 picture on a 3:2 panel 0x1e5754 (3 letterbox stock, 0 fill with W16); the frame tables' 16:9 entries; the two
    # picture-ratio constants S16 and the C3 routine write (0x1e5a70 / 0x1e5a74: stock 9/16, 3:2 = 2/3).
    disp = {}
    types = mem(int(ref["panel_type"]["rear"], 16), 1), mem(int(ref["panel_type"]["evf"], 16), 1)
    if None not in types:
        name = {1: "16:9", 2: "4:3", 3: "3:2"}
        disp["panel_types"] = {"rear": types[0][0], "rear_aspect": name.get(types[0][0], "unknown"), "evf": types[1][0], "evf_aspect": name.get(types[1][0], "unknown")}
    fit = mem(0x1E5754, 4)
    if fit is not None:
        v = struct.unpack_from("<I", fit)[0]
        disp["fit_16x9_on_3x2_panel"] = {"word": v, "state": {3: "letterbox (stock)", 0: "fill (W16 applied)"}.get(v, "other")}
    rc = mem(0x1E5A70, 8)
    if rc is not None:
        n_, d_ = struct.unpack("<2I", rc)
        disp["c3_ratio_constants"] = "%d/%d (%s)" % (n_, d_, {(9, 16): "stock 16:9", (2, 3): "3:2", (1, 2): "2:1", (4, 9): "2.25:1", (5, 12): "2.4:1"}.get((n_, d_), "other"))
    rws = {}
    for w in ref["screen_words"]:
        a = int(w["address"], 16)
        b = mem(a, 4)
        if b is not None:
            rws[w["address"]] = "stock" if b.hex() == w["stock"] else "applied" if b.hex() == w["new"] else "other " + b.hex()
    if rws:
        disp["screen_words"] = {"stock": sum(v == "stock" for v in rws.values()), "new": sum(v == "applied" for v in rws.values()),
                                "other": sum(v.startswith("other") for v in rws.values()), "each": rws}
    if disp:
        out["display"] = disp
    return out


# ------------------------------------------------------------ the A7 IV runner, pointed at this camera

def known_answer(session, camera):
    want = (S3 / "DeviceInfo.xml").read_bytes()
    there, data = R.read(camera, R.KNOWN_PATH)
    if not there or data != want:
        raise c.StopTest("DeviceInfo.xml is not the file of the 4.00 update (%s); nothing else is sent"
                         % ("the camera returned no file" if not there else "%d bytes, SHA-256 %s" % (len(data), c.sha256(data)[:16])))
    session.say("Known-answer read: DeviceInfo.xml equals the 4.00 file (the A7 IV, A1 and others have the same file: the helper itself checks which camera this is)")


def run_helper(data):
    """What loading the uploaded bytes gives on a model A1: the real AArch64 code in Unicorn if it is installed, else a canned text."""
    if WHICH in WRITE_STEPS:                        # the write libraries are emulated by helper_a1/emu_a1_write.py; here only the session flow is simulated
        text = "readcheck 1 level %s\neuid 0\n== level %s\nDONE: every site holds the target bytes (canned)\n== done, bytes written before this line: 0\n" % (WHICH[1:], WHICH[1:])
        return text.encode(), "canned"
    try:
        import emu_a1
    except Exception:
        text = "a1read a1read_v1 %s for ILCE-1 4.00; read-only\n== file /proc/version\nLinux (simulated)\n\n== end 18 bytes\n== summary\nVERDICT READY (canned)\n== done\n" % WHICH
        return text.encode(), "canned"
    r, text = emu_a1.run(bytes(data))
    if r.bad:
        raise AssertionError("the emulated helper stopped: %s" % r.bad)
    return r.writes.get(emu_a1.E.RESULT, b""), "emulated"           # the bytes as written (kit v3: the dump holds raw logs)


def make_sim(lib, files=None, fault=None):
    sim = _make_sim(lib, files, fault)
    if "/usr/share/pmbp/DeviceInfo.xml" not in (files or {}):
        sim.fs["/usr/share/pmbp/DeviceInfo.xml"] = (S3 / "DeviceInfo.xml").read_bytes()
    return sim


def use(which):
    """Point the runner's module state at one of this camera's libraries."""
    global WHICH
    WHICH = which
    name, sha = PINS[which]
    if not (S3 / name).is_file():
        raise SystemExit("%s is not in this kit%s. Nothing was sent." % (name, " (the write steps are not published yet)" if which in WRITE_STEPS else ""))
    R.LEVEL, R.DESIGN, R.LIB, R.LIB_SHA256 = LEVELS[which], "og4k_data_v1", S3 / name, sha
    R.check_result, R.known_answer, R.run_helper, R.make_sim = check_result, known_answer, run_helper, make_sim
    c.EXPECTED_FIRMWARE = FIRMWARE
    return R.library()


_make_sim = R.make_sim


def selftest(lib):
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    W, D = "SET_FILE2", "FILE_DELETE2"
    s, sim, stopped = R.simulate(lib, R.body_run)
    r = s.results.get("ct6", {})
    check(not stopped and not sim.unexpected and R.sent(s).count(W) == 1 and R.sent(s).count(D) == 1, "normal run: one write, one delete, nothing off the list")
    check(R.sent(s).index(D) < len(R.sent(s)) - 2 and R.sent(s)[-1] == "GET_FILE2", "normal run: the delete comes before the result is read")
    check(R.LIB_PATH.decode() not in sim.fs and sim.loads == 1, "normal run: the library was loaded once and is gone afterwards")
    f = r.get("result", {}).get("s3", {})
    if WHICH in WRITE_STEPS:
        check(f.get("ok") and r["result"]["header_ok"], "normal run: the step's result is read as DONE")
    else:
        check(f.get("ready") and not f.get("identity_differs"), "normal run: the %s helper reports a stock 4.00 camera as READY" % sim.how)
    if sim.how == "emulated":
        check(len(f["coprocessor_sites"]) == len(expected()["cp_sites"]) == 41 and f["avcam_stock"] == 101 and len(f["libmpr_sites"]) == expected()["lm_sites"] == 6,
              "normal run: every coprocessor site (41), 6 libmpr (4 rows, 2 MP4 header heights) and 101 av-cam sites are reported")
        check(f.get("stored_records") == {m: "stock (NTSC)" for m in DESIGN_MODES}, "normal run: the four stored records read as stock (NTSC)")
        if WHICH == "dump":
            d = f.get("decoded", {})
            check(d.get("matrix_equals_file") and len(d.get("stored_records", {})) == 44 and d.get("size_table"), "dump: the pages decode (matrix, 44 records, size table)")
            check(d.get("matrix_column_2_window_cells", {}).get("state") == "stock", "dump: the register matrix's column 2 holds the stock 16:9 window cells")
            check(all(v["height"] == 2430 and v["band_row"] == 222 and v["state"] == "stock (NTSC)" for v in d.get("design_mode_windows", {}).values())
                  and len(d.get("design_mode_windows", {})) == 4, "dump: the four design modes' records program the stock 4320x2430 window, band row 222")
            dp = d.get("display", {})
            check(dp.get("fit_16x9_on_3x2_panel", {}).get("state") == "letterbox (stock)" and dp.get("screen_words", {}).get("stock") == 14
                  and "panel_types" in dp and "c3_ratio_constants" in dp,
                  "dump: the display pages decode (fit word, the 14 screen words, panel types, the picture-ratio constants)")
            lg = r.get("result", {}).get("_logs", {})
            check(f.get("logs") == {"klog": 0x40000, "camlog_last": 0x2000, "camlog_first": 0xA020} and len(lg.get("klog", b"")) == 0x40000
                  and len(f.get("log_headers", [])) == 3 and all("as expected" in ln for ln in f["log_headers"])
                  and any("CamCore: AIF0 out[3840x2560] > memsize[3840x2462]" in ln for ln in f.get("log_lines", []))
                  and f["log_lines"][0].startswith("camlog_first: "),
                  "dump (kit v3): the kernel log and the camera core's two log areas are cut out by their byte counts, the CamCore lines found")
            check(f.get("restart", {}).get("state") != "restarted", "dump: the emulated camera's logs are not read as a restart")
    # restart detection, on log text in the form the tester's A1 wrote it (2026-11-29): a cold boot, a restart after a coprocessor exception
    cold = b"\x00\x00[    0.107833] WARMBOOT\x00\x00[    0.108047] klog: initialize logging buffer: 0x40000@0x400040000, magic wrong\x00[  560.6] dwc3 connect\x00"
    crash = (cold + b"\x00[  268.713186] REMOTE Exception detected:irq93 remote_mode=2\x00[  268.713248] remote_intr tmonitor_stop\x00"
             b"[    2.732939] WARMBOOT\x00[    2.733155] klog: keep logging buffer: 0x40000@0x400040000, magic wrong nbit: 0\x00")
    kp_cold = b"GOLK\x00Initialize kprint log @ 0x000E0000\x00FirmVer: 39185_14\x00"
    kp_crash = (b"GOLK\x00Initialize kprint log @ 0x000E0000\x00[register dump]\x00r0: 0x00000000  r1: 0x014cb50c\x00"
                b"r4: 0x0125e8e0  r5: 0x014cb508\x00ip: 0x00e8d5c6  sp: 0x02c37f18  lr: 0x0042b1ad  pc: 0x0042b1ba\x00"
                b"Running Task: CAM_VD_SEQUENCE (tid:0x00000094)\x00[Exception Syndrome]\x00cause: 4(data abort)\x00"
                b"translation fault, page (DFSR: 0x00000807, DFAR: 0x00000000)\x00Detect & keep kprint log @ 0x000E0000\x00")
    r = restart_evidence({"klog": cold}, {0xE0000: ("kprint", kp_cold)})
    check(r["state"] == "no restart" and r["boots_in_kernel_log"] == 1, "restart check: a cold boot's logs read as no restart")
    r = restart_evidence({"klog": crash}, {0xE0000: ("kprint", kp_crash)})
    rec = (r["coprocessor"] or {}).get("records", [{}])[0]
    check(r["state"] == "restarted" and r["restarts"] == 1 and r["crash_lines"] and rec.get("pc") == "0x0042b1ba"
          and rec.get("task") == "CAM_VD_SEQUENCE" and "S-Ele Refresh ng" in rec.get("meaning", "")
          and restart_lines(r)[0].startswith("!! THE CAMERA RESTARTED"),
          "restart check: a kept kernel log after 'REMOTE Exception' and the coprocessor's exception record read as a restart, with its cause")
    check(restart_evidence({"klog": crash}, {})["state"] == "restarted" and restart_evidence({}, {0xE0000: ("kprint", kp_crash)})["state"] == "restarted",
          "restart check: either log alone is enough to see the restart")
    check(restart_evidence({}, {})["state"] == "not known", "restart check: without the logs (the read-only check) it says not known")
    s, sim, stopped = R.simulate(lib, R.body_run, files={R.LIB_PATH.decode(): b"someone else's"})
    check(stopped and W not in R.sent(s) and D not in R.sent(s), "a foreign libJit.so on the camera: stops, nothing written, nothing deleted")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp_wbshd/readcheck_result.txt": b"old"})
    check(stopped and W not in R.sent(s), "a result already on the RAM disk: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp/jbusy": b""})
    check(stopped and W not in R.sent(s), "/tmp/jbusy present: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/usr/share/pmbp/DeviceInfo.xml": b"<other camera/>"})
    check(stopped and len(R.sent(s)) == 2, "another DeviceInfo.xml: stops after the known-answer read")
    s, sim, stopped = R.simulate(lib, R.body_run, fault="load")
    check(stopped and R.sent(s).count(D) == 1 and R.LIB_PATH.decode() not in sim.fs, "a camera that cannot load the library: it is still deleted")
    check(len(R.refusals(lib)) == 15, "the guard refuses the 15 listed packets (changed library, other paths, backup, flash and debug writes ...)")
    return done


def view_plausible(rv):
    """The resize view's words are judged only when they are those of a 4K movie mode: drive mode 0x820/0x2820/0x8c0/0x28c0, an output
    of 3840x2160, 3840x2430 or 3840x2560 and a first-scaler size of a 4K stage."""
    return (rv["mode"] in DESIGN_MODES and tuple(rv["output"]) in ((3840, 2160), (3840, 2430), (3840, 2560))
            and 1920 <= rv["first_scaler"][0] <= 4332 and 1080 <= rv["first_scaler"][1] <= 3000)


def report(session, facts, which):
    f = facts["s3"]
    if which in WRITE_STEPS:
        lines = ["A1 4.00 step %s: %s" % (which, f["what"]), "OUTCOME: %s" % f["outcome"], str(f["outcome_line"])]
        if f.get("timing_variant"):
            lines.append(f["timing_variant"])
        lines += ["  " + ln for ln in f["problem_lines"]]
        session.save_bytes("a1_report.txt", ("\n".join(lines) + "\n").encode())
        for ln in lines:
            session.say(ln)
        return
    lines = ["A1 4.00 %s, %s" % (which, time.strftime("%Y-%m-%d %H:%M:%S")), f["header"], f["verdict"]]
    rl = restart_lines(f["restart"]) if f.get("restart") else []
    lines += rl
    if f.get("logs") or f.get("log_headers"):           # kit v3 (dump): what the camera core and the kernel printed, first
        lines.append("logs copied: %s" % (", ".join("%s %d bytes" % kv for kv in f.get("logs", {}).items()) or "none"))
        lines += ["  " + ln for ln in f.get("log_headers", [])]
        lines += (["log lines (CamCore / AIF / S-Ele / memsize ...), camera core first:"] + ["  " + ln for ln in f["log_lines"]]
                  if f.get("log_lines") else ["log lines: none with CamCore / AIF / S-Ele / memsize"])
    lines += ["identity: %d same, %d differ" % (f["identity_same"], f["identity_differs"]),
              "kernel: %s" % f["kernel_version"], "command line: %s" % f["kernel_command_line"]]
    for s in f["coprocessor_sites"]:
        lines.append("  coprocessor %-22s %s len %-4d %s%s" % (s["name"], s["address"], s["length"], s["state"], "" if s["shown"] is None else "  (" + s["shown"] + ")"))
    lines.append("stored records of the four open-gate modes: " + ", ".join("%s %s" % kv for kv in f.get("stored_records", {}).items()))
    lines += ["  " + ln for ln in f["libmpr_sites"]] + ["  " + ln for ln in f["avcam_guards"]]
    lines.append("  av-cam.bin sites: %d stock, %d target, %d other" % (f["avcam_stock"], f["avcam_target"], f["avcam_other"]))
    lines += ["problem lines:"] + ["  " + ln for ln in f["problem_lines"]] if f["problem_lines"] else ["no problem lines"]
    d = f.get("decoded")
    if d:
        sr = d.get("sensor_registers")
        if sr:
            lines.append("sensor register shadow: closest matrix column %d (%d of %d rows equal; columns with the same score %s; modes %s)"
                         % (sr["closest_column"], sr["rows_equal_per_column"][sr["closest_column"]], sr["rows"], sr["columns_with_the_same_score"], ", ".join(sr["modes_using_it"])))
        lines.append("register matrix equals the file: %s" % d.get("matrix_equals_file"))
        mc = d.get("matrix_column_2_window_cells")
        if mc:
            lines.append("register matrix column 2 (the 4K modes' sensor settings): start block %s, half-height %s, register +0x90 %s -> %s"
                         % (mc["start_block"], mc["half_height"], mc["reg_0x90"], mc["state"]))
        sw = d.get("sensor_window_registers_now")
        if sw:
            lines.append("sensor register shadow now: " + ", ".join("%s %d (stock %d, open gate %d)" % (k, v["shadow"], v["stock"], v["open_gate"]) for k, v in sw.items()))
        zero = [m for m, v in d.get("stored_records", {}).items() if v["all_zero"]]
        same = [m for m, v in d.get("stored_records", {}).items() if not v["bytes_differing_from_emulation"]]
        lines.append("stored drive-parameter records: %d read, %d equal to the emulated ones, %d all zero" % (len(d.get("stored_records", {})), len(same), len(zero)))
        for m, v in d.get("design_mode_windows", {}).items():
            lines.append("  mode %s: %s; window %d rows, band row %d, %d phase-detect rows, LC %s, read-out %d line periods, sampling %s"
                         % (m, v["state"], v["height"], v["band_row"], v["pdaf_rows"], v["lc"], v["readout_line_periods"], v["sampling_ratio"]))
        if d.get("size_table"):
            lines.append("movie size table: " + "; ".join("%dx%d id %#x" % tuple(r) for r in d["size_table"]))
        rv = d.get("resize_view")
        if rv and not view_plausible(rv):              # in stills (or any state but a 4K movie mode) these words are something else
            lines.append("resize view 0x125108c: not in the 4K movie state (mode %s, first-scaler size %dx%d, output %dx%d): not judged"
                         % (rv["mode"], *rv["first_scaler"], *rv["output"]))
        elif rv:
            st = {s["name"]: s["state"] for s in f["coprocessor_sites"]}
            rec = st.get("record_8c0_left", "")
            mat = st.get("matrix_half", "")
            if rec.startswith("TARGET") or rec.startswith("STOCK"):
                deliver = [4320, 2430]                 # stock and ogsq_a1_v1: the first scaler gives 4320 x 2430
            elif rec.startswith("OTHER") and mat.startswith("TARGET"):
                deliver = [4320, 2880]                 # ogh2880_a1_v1 (real rows): 4320 x 2880
            else:
                deliver = None
            agree = deliver is not None and rv["first_scaler"] == deliver
            lines.append("resize view 0x125108c: first-scaler size %dx%d, output %dx%d, mode %s" % (*rv["first_scaler"], *rv["output"], rv["mode"]))
            lines.append("  the picture records deliver %s: %s" % ("%dx%d" % tuple(deliver) if deliver else "(unknown records)",
                         "the view AGREES" if agree else "the view DIFFERS (the second scaler would wait for rows that do not come)" if deliver else "not compared"))
            if rv["output"] == [3840, 2430]:
                lines.append("  OUTPUT LIMITED to the first-scaler height (2430): the A1's resize set-up took its limit branch (request +0x1c not 0); "
                             "the file would be 3840x2430 picture rows: report this, and try the real-rows form")
        if d.get("s_ele_counters"):
            lines.append("S-Ele refresh counters (0x14cb508, 0x14cb50c): %d, %d (the forced restart comes at 11)" % tuple(d["s_ele_counters"]))
        ss = d.get("scaler_state")
        if ss:
            lines.append("resize state and view pages (known sizes found):")
            for k, v in ss.get("where_sizes_occur", {}).items():
                lines.append("  %s at %s%s" % (k, ", ".join(v[:10]), " ..." if len(v) > 10 else ""))
        dp = d.get("display")
        if dp:
            lines.append("display (what the screen and C3 steps change):")
            if "panel_types" in dp:
                t = dp["panel_types"]
                lines.append("  panel types: rear %d (%s), viewfinder %d (%s)" % (t["rear"], t["rear_aspect"], t["evf"], t["evf_aspect"]))
            if "fit_16x9_on_3x2_panel" in dp:
                lines.append("  fit word of a 16:9 picture on a 3:2 panel (acts only if the rear panel is type 3): %(word)d, %(state)s" % dp["fit_16x9_on_3x2_panel"])
            if "c3_ratio_constants" in dp:
                lines.append("  picture-ratio constants (0x1e5a70, what S16 and C3 set): %s" % dp["c3_ratio_constants"])
            if "screen_words" in dp:
                lines.append("  screen step words: %(stock)d stock, %(new)d applied, %(other)d other" % dp["screen_words"])
    session.save_bytes("a1_report.txt", ("\n".join(lines) + "\n").encode())
    for ln in lines[:8 + len(rl) + len(f.get("log_headers", [])) + len(f.get("log_lines", []))] + lines[-6:]:
        session.say(ln)


def last_saved_sha():
    """The SHA-256 of the result the newest saved session of this kit fetched, or None."""
    root = c.PRIVATE_ROOT
    if not root.is_dir():
        return None
    for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True):
        try:
            return json.loads((folder / "manifest.json").read_text(encoding="utf8"))["results"]["ct6"]["result"]["sha256"]
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", choices=sorted(PINS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--remove-only", action="store_true")
    ap.add_argument("--clear-result", metavar="SHA256", help="first delete the result file of an earlier run from the RAM disk, only if its SHA-256 is this")
    ap.add_argument("--firmware-shown")
    ap.add_argument("--writes-memory", action="store_true", help="needed for a write step (L5, L6, R5, R6, B5, B6, T5, T6, L16, L17, S16, S17, W16, W17, L19, L20, N19, I19, I20, S16, S17, C19, C20): it changes the running camera's memory")
    a = ap.parse_args()
    if a.which in WRITE_STEPS and a.go and not (a.dry_run or a.selftest) and not a.writes_memory:
        raise SystemExit("%s is a write step: %s. It needs --writes-memory as well. Use a1_apply.py. Nothing was sent." % (a.which, WRITE_STEPS[a.which][2]))
    lib = use(a.which)
    if a.dry_run or a.selftest:
        if a.selftest:                              # --dry-run and --selftest win over --go (the launchers always pass --go): nothing is sent
            for line in selftest(lib):
                print("PASS  " + line)
            print("all checks passed; nothing was sent to any device")
        else:
            print("\n".join(R.dry_run_lines(lib)))
        return
    if not a.go or a.firmware_shown != FIRMWARE:
        raise SystemExit("A live run needs --go and --firmware-shown %s (the version the camera's menu shows). Nothing was sent." % FIRMWARE)
    R.refusals(lib)
    selftest(lib)                                   # the flow must pass on the simulated camera on the day, before the real one
    import ct1_stage2_service as service
    R.CLEAR_SHA = a.clear_result or last_saved_sha()
    body = R.body_remove_only if a.remove_only else R.body_run
    with c.Session("remove_only" if a.remove_only else "a1_%s" % a.which, test="CT6") as session:
        session.results.update(firmware_shown_on_camera=a.firmware_shown, model=MODEL, which=a.which, library_sha256=PINS[a.which][1],
                               pc={"platform": platform.platform(), "python": sys.version.split()[0]})
        inner = service.connect(session)
        try:
            R.service_session(session, inner, lambda cam: body(session, cam, lib), lib)
            facts = session.results.get("ct6", {}).get("result")
            if facts and not a.remove_only:
                pages = facts.pop("_pages", {})
                for addr, (name, blob) in sorted(pages.items()):
                    session.save_bytes("cp_%s_%08x.bin" % (name, addr), blob)
                for name, blob in sorted(facts.pop("_logs", {}).items()):          # kit v3: klog.bin, camlog_first.bin, camlog_last.bin
                    session.save_bytes("%s.bin" % name, blob)
                report(session, facts, a.which)
        finally:
            time.sleep(3)
            c.print_pnp(session, "after the stop request")
            out = session.results.get("ct6", {})
            print("Library sent: %s. On the camera now: %s." % (
                "yes" if out.get("library_sent") else "no",
                {False: "no (confirmed)", True: "YES", None: "not sent" if not out.get("library_sent") and not a.remove_only else "UNKNOWN"}[out.get("library_on_camera_after")]))
            if a.which in WRITE_STEPS:
                print("This was a WRITE step. A cold boot (battery out for 10 seconds) undoes everything written. On the A1 the power switch very likely does too (every power-on restores a boot snapshot): keep the camera on between steps.")
            else:
                print("Nothing on the camera was changed. Unplug and replug the USB cable before another run; a cold boot (battery out) clears the result file.")


if __name__ == "__main__":
    main()
