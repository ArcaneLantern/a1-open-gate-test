# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00: run the resize set-up 0x43d85c alone and show the sizes it hands on (A1 port, 2026-11-28).

  C:\\Python313\\python.exe -B build\\emu_rcinput_a1.py [--save]

Why. On the A1 II (and the FX2) the resize set-up has an override step: when view byte +5 is set it calls 0xbceed4, which stores
output / (1 - margin), capped at the crop, as the first-scaler size the second scaler is told to expect (build/emu_rcinput_a1m2.py,
finding F1019). THE A1 HAS NO SUCH STEP:
  - its resize set-up is 0x43d85c = the A7 IV's 0x4455a4 (match_seed 90 votes; diff_consts 327 of 356 instructions aligned; the A7S III's
    0x42674c aligns 314 of 360), not the A1 II's 0x521438 (match_thumb: no hit); one caller, 0x44205c (r0 = the object 0x125e8e0,
    r1 = the context 0x124f808 + 0x1884 = the view 0x125108c);
  - F1019's scan for the override's arithmetic (rsb #0x10000 followed by two udiv) finds 0xbd3a62 in fx2_101, 0xbceefc in a1m2_400 and
    nothing in a1_400 (nor a7iv_602, a7s3_501); the calls of 0x43d85c are 0x42befc, 0x895772, 0x8958b2, 0x8957b4 (a block run only when
    context byte +0xc1c bits 3-4 are set), the log print 0xa2d2a8 and the three record readers 0x6cccca / 0x6ccf8e / 0x6cd0aa.
So there is no fehold_a1_v1: the word it would change does not exist on this body.

What the A1's form has instead (0x43db62..0x43dc24, the A7 IV's 0x4458aa.. and the A7S III's, instruction for instruction): after the
records' first-scaler size is read into view +0x3c/+0x3e, WHEN REQUEST +0x1c IS NOT 0 the OUTPUT size (view +0x48/+0x4a, from the movie
size table) is limited to it: width = min(output, first-scaler width) & 0xffe0, height = min(output, first-scaler height) (request +0x18
set; else the first-scaler size is first scaled by two small ratio tables indexed by request +0xe8 and +0x7c). Request +0x1c = 1 or 2
is the path that takes the table's class 0 second entry (0x43d8b8..0x43d902: the stills live view sizes); with +0x1c = 0 the limit is
skipped (0x43db66 beq 0x43dc28). On the A7S III and FX3, which have this same form, a 3840 x 2560 output over a 4240 x 2392 first-scaler
picture records and plays (true 3840x2560 files, 2026-11-23/24): the 4K movie request does not take the limit there.

What is run: the function itself on the A1's image, RAM zero but for the movie size table (build/emu_size_table.py a1_400) and the
request block (P = context + 0x20 because context +0x768 is set; drive mode 0x8c0 at +0; +0x14 = 1 (else the view is marked idle);
size class 3 at +0x74; +0x1c = 0 (the movie request) or 3 with +0x18 = 1 (the limited kind)). Sizes only: nothing reaches hardware.
"""
import json
import struct
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn import arm_const as A

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import emu_size_table  # noqa: E402
import locate_file  # noqa: E402

BUILD, B = "a1_400", 0x108000
IMG = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
SETUP, RECORD_SIZE, PRINT = 0x43D85C, 0x6CCCCA, 0xA2D2A8
OBJECT, CONTEXT, VIEW_OFF = 0x125E8E0, 0x124F808, 0x1884      # what the caller 0x44205c passes (0x44204a..0x44205a; sl = 0x124f808 from 0x440db0)
H = 0x30000000                                      # harness block, outside the firmware's RAM
OBJ, OBJ2, CTX, VIEW, OUT, STACK, RET = H, H + 0x1000, H + 0x10000, H + 0x20000, H + 0x21000, H + 0x80000, H + 0x90000
DES = ROOT / "modding/designs"
V = next((v for v in ("v1", "v2", "v3", "v4") if "--" + v in sys.argv), "v5")     # the sensor designs' version: v2 = the picture window's own registers (2026-12-24),
                                                    # v3 = its start on the sensor's 8-row step (12-25), v4 = the margin right in every record field (12-26),
                                                    # v5 = v2 with its start on the 8-row step (12-26)
SQ, RR = f"ogsq_a1_{V}", "ogh2880_a1_" + ("v6" if V == "v5" else V)       # the real rows' newest version is v6 = v5 with the vertical step 27/16 in the stored records (12-31)
SENSOR = (SQ, RR)           # the sensor-side designs of the A1 kit (another builder's: build/build_og_a1.py)


def design_writes(name):
    d = json.loads((DES / f"{name}.json").read_text(encoding="utf8"))
    assert d["build"] == BUILD
    if d.get("kind") == "ram_words":
        return [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in d["sites"]]
    return [(int(p["addr"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])) for p in d["patches"]]


def machine(designs):
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.mem_map(0x100000, 0x2500000)
    uc.mem_map(H, 0x100000)
    uc.mem_write(B, IMG)
    t, rows, _ = emu_size_table.table(BUILD)
    assert t == 0x14B7714 and rows[7] == (3840, 2160, 0x2D9), (hex(t), rows)
    uc.mem_write(t, b"".join(struct.pack("<HHI", *r) for r in rows))
    for name in designs:
        for addr, old, new in design_writes(name):
            if old and any(old) and len(old) == len(new):       # stored-record sites (run-time RAM, zero here) are not checked against the image
                got = bytes(uc.mem_read(addr, len(old)))
                assert got == old or not any(got), (name, hex(addr))
            uc.mem_write(addr, new)
    calls = {"print": 0, "outside": []}

    def hook(uc_, address, size, _):
        calls["print"] += 1
        uc_.reg_write(A.UC_ARM_REG_PC, uc_.reg_read(A.UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, hook, begin=PRINT, end=PRINT)
    return uc, calls


def call(uc, addr, r0, r1=0, r2=0, r3=0, stack=()):
    sp = STACK - 0x100
    uc.mem_write(sp, b"".join(struct.pack("<I", x) for x in stack))
    for reg, v in ((A.UC_ARM_REG_R0, r0), (A.UC_ARM_REG_R1, r1), (A.UC_ARM_REG_R2, r2), (A.UC_ARM_REG_R3, r3),
                   (A.UC_ARM_REG_SP, sp), (A.UC_ARM_REG_LR, RET | 1)):
        uc.reg_write(reg, v)
    uc.emu_start(addr | 1, RET, count=400000)
    assert uc.reg_read(A.UC_ARM_REG_PC) == RET, hex(uc.reg_read(A.UC_ARM_REG_PC))


def run(designs, kind=0, mode=0x8C0):
    uc, calls = machine(designs)
    p = CTX + 0x20
    uc.mem_write(OBJ + 0xC, struct.pack("<I", CTX))
    uc.mem_write(OBJ + 0x34, struct.pack("<I", OBJ2))
    uc.mem_write(CTX + 0x768, struct.pack("<I", 1))   # P = context + 0x20, view +1 = 0
    for off, v in ((0x00, mode),       # drive mode (view +0x4c)
                   (0x14, 1),          # with +0 != 1: the view is live (view +0 = 1)
                   (0x18, 1),          # read only when +0x1c != 0: the limit takes the first-scaler size as it is
                   (0x1C, kind),       # 0 = no limit; 1, 2 = the stills live view sizes; other = the output limited to the first-scaler size
                   (0x74, 3)):         # size class 3: base + 0x84 = 0x14b774c
        uc.mem_write(p + off, struct.pack("<I", v))
    call(uc, SETUP, OBJ, VIEW)
    view = bytes(uc.mem_read(VIEW, 0x54))
    call(uc, RECORD_SIZE, mode, 0, 0, 0, stack=(OUT, OUT + 8, OUT + 16))
    rec = struct.unpack("<HH", uc.mem_read(OUT, 4))
    u = lambda o: struct.unpack_from("<HH", view, o)
    return {"designs": list(designs), "request_kind_0x1c": kind, "mode": hex(mode), "view": view.hex(), "flags_0_2_5": [view[0], view[2], view[5]],
            "first_stage": list(u(0x14)), "first_scaler_in_view": list(u(0x3C)), "view_0x40": list(u(0x40)), "view_0x44": list(u(0x44)),
            "first_scaler_by_records": list(rec), "output": list(u(0x48)), "view_mode": hex(struct.unpack_from("<I", view, 0x4C)[0]),
            "log_prints": calls["print"], "sizes_agree": list(u(0x3C)) == list(rec)}


def main():
    have = [n for n in SENSOR if (DES / f"{n}.json").exists()]
    outsz = "outsz2560_a1_v1"
    assert (DES / f"{outsz}.json").exists(), "run build/build_ram_words_a1.py first"
    cases = {}
    for kind in (0, 3):
        k = "movie request (+0x1c = 0)" if kind == 0 else "limited kind (+0x1c = 3)"
        cases[f"stock, {k}"] = ((), kind)
        cases[f"outsz, {k}"] = ((outsz,), kind)
        for n in have:
            cases[f"{n}, {k}"] = ((n,), kind)
            cases[f"{n} + outsz, {k}"] = ((n, outsz), kind)
    res = {k: run(*v) for k, v in cases.items()}
    for mode in (0x820, 0x2820, 0x28C0):
        res[f"stock, movie request, mode {mode:#x}"] = run((), 0, mode)
        if SQ in have:
            res[f"{SQ} + outsz, movie request, mode {mode:#x}"] = run((SQ, outsz), 0, mode)
    for k, r in res.items():
        print("%-58s first scaler %dx%d (records %dx%d, %s); output %dx%d; stage %dx%d; flags %s; prints %d"
              % (k, *r["first_scaler_in_view"], *r["first_scaler_by_records"], "agree" if r["sizes_agree"] else "DIFFER", *r["output"], *r["first_stage"],
                 r["flags_0_2_5"], r["log_prints"]))
    checks = []

    def check(name, ok):
        checks.append((name, bool(ok)))
        print("  %s  %s" % ("PASS" if ok else "FAIL", name))
    m, lim = "movie request (+0x1c = 0)", "limited kind (+0x1c = 3)"
    check("stock: first scaler 4320x2430 in the view and by the records, output 3840x2160, in all four 4K modes",
          all(r["first_scaler_in_view"] == [4320, 2430] and r["sizes_agree"] and r["output"] == [3840, 2160]
              for k, r in res.items() if k.startswith("stock, movie request")))
    check("the view's first-scaler size is the records' in every case (nothing on the A1 overrides it)", all(r["sizes_agree"] for r in res.values()))
    check("outsz2560_a1_v1 alone, movie request: output 3840x2560, first scaler 4320x2430 unchanged",
          res[f"outsz, {m}"]["output"] == [3840, 2560] and res[f"outsz, {m}"]["first_scaler_in_view"] == [4320, 2430])
    check("limited kind, stock: output 3840x2160 kept (the first-scaler picture is larger)", res[f"stock, {lim}"]["output"] == [3840, 2160])
    check("limited kind, outsz alone: the output height is cut to the first scaler's 2430 rows", res[f"outsz, {lim}"]["output"] == [3840, 2430])
    if SQ in have:
        check(SQ + " + outsz, movie request: records still give 4320x2430 (the squeeze), output 3840x2560, in all four 4K modes",
              all(r["first_scaler_in_view"] == [4320, 2430] and r["output"] == [3840, 2560] for k, r in res.items() if k.startswith(SQ + " + outsz, movie request")))
        check(SQ + " + outsz, limited kind: output cut to 3840x2430", res[f"{SQ} + outsz, {lim}"]["output"] == [3840, 2430])
    if RR in have:
        check(RR + " + outsz: records give 4320x2880 and the output stays 3840x2560 in both request kinds",
              all(res[f"{RR} + outsz, {k}"]["first_scaler_in_view"] == [4320, 2880] and res[f"{RR} + outsz, {k}"]["output"] == [3840, 2560] for k in (m, lim)))
    check("no case reaches a log print", all(r["log_prints"] == 0 for r in res.values()))
    verdict = {"override_step_exists": False, "fehold_design": "none (no such code on the A1)",
               "sensor_designs_run": have,
               "movie_request_output_with_outsz": res[f"outsz, {m}"]["output"],
               "limited_kind_output_with_outsz_over_a_2430_row_first_scaler": res[f"outsz, {lim}"]["output"],
               "meaning": "the first-scaler size the second scaler is told is always the records'; the squeeze design cannot be overridden. The only size the "
                          "set-up can change is the OUTPUT, and only for requests whose +0x1c is not 0 (not the 4K movie request on the A7S III / FX3, where "
                          "the same code records 3840x2560 over a 2,392-row first-scaler picture)"}
    print("verdict:", json.dumps(verdict))
    ok = all(v for _, v in checks)
    print("%d of %d checks pass" % (sum(v for _, v in checks), len(checks)))
    if "--save" in sys.argv:
        out = {"about": "A1 4.00, 0x43d85c (resize set-up, the A7 IV's 0x4455a4 form) run alone: the first-scaler size and the output size the view hands "
                        "on, against the size the mode's records give (build/emu_rcinput_a1.py). Sizes only; nothing here reaches hardware.",
               "addresses": {"resize_setup": hex(SETUP), "caller": "0x44205c", "object_r0": hex(OBJECT), "context": hex(CONTEXT),
                             "view": hex(CONTEXT + VIEW_OFF), "view_first_scaler_size": hex(CONTEXT + VIEW_OFF + 0x3C),
                             "view_output_size": hex(CONTEXT + VIEW_OFF + 0x48), "view_drive_mode": hex(CONTEXT + VIEW_OFF + 0x4C),
                             "record_size_reader": hex(RECORD_SIZE), "log_print": hex(PRINT)},
               "verdict": verdict, "cases": res, "checks": [{"check": n, "pass": v} for n, v in checks]}
        (ROOT / ("evidence/a1/rcinput_emu_a1%s.json" % ("" if V == "v1" else "_" + V))).write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
