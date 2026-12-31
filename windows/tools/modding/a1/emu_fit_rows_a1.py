# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 II 4.00 and A1 4.00: which rows of the open gate's picture the last scaler takes, and what shape the recording gets (2026-12-31).

  C:\\Python313\\python.exe -B build\\emu_fit_rows_a1.py [a1m2_400 | a1_400]          (needs Unicorn and capstone; default: every body whose set-up emulator is here)

Why. The last scaler makes the recorded picture. Which part of the first scaler's picture it takes is worked out by the camera's resize calculation (A1 II
0xbced5c, A1 0xa2795e) from the movie's shape, 16:9, and from the shape of a pixel. That comes from four bytes of the mode's stored drive-parameter record, +4..+7:
the horizontal step (numerator, denominator), then the vertical one. The stock 4K record says 2/1 and 2/1. With it a picture of 4320 x 2880 is taller than 16:9, and the
calculation takes its middle 2,430 rows. With 27/16 for the vertical step, 2,880 rows count as 2,430: it takes them all. The output size (3840 x 2560) is set elsewhere and is the same
in both cases, so 2,430 rows stretched to 2,560 give the normal 16:9 framing with everything in it 1.185 times too tall.

What is run, for each design: the camera's resize set-up, which hands on the sizes (build/emu_rcinput_a1m2.py, build/emu_rcinput_a1.py), then the calculation itself, on those sizes and
on the design's own record bytes, NTSC and PAL. "Worked out again" is the record of a PAL camera that entered Movie after the step had been written in Still: it calculates its records
once more, for 50 Hz, and its routine (A1 II 0x3d5418) always writes 1 as the denominators, so 27/16 becomes 2/1 again. A model of one calculation; nothing here reaches hardware.

The zoom settings that the calculation reads get the values that mean "one". Where a tester's dump is here, the camera's own result is compared: word for word, or by its shape alone where
SteadyShot had cut the picture as well.
"""
import json
import struct
import sys
from pathlib import Path

import capstone
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
from unicorn import arm_const as A

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import locate_file  # noqa: E402

BASE, MAP_LO, MAP_HI = 0x108000, 0x100000, 0x2800000
STACK_TOP, INP, PRM, OUTB, AUX, RET, SCRATCH = 0x2700000, 0x2710000, 0x2710100, 0x2710200, 0x2710400, 0x2720000, 0x2730000
# entry: the calculation; call: where CalcRC calls it; settings: the resize module's settings; get: the message box it asks (stubbed); result: where the camera keeps the ten result words;
# out: where the set-up's view has the output size
BODY = {"a1m2_400": dict(tag="a1m2", entry=0xBCED5C, call=0x5221CC, settings=0x1950B14, get=0x5B5AD0, result=0x1950578, out=0x40),
        "a1_400": dict(tag="a1", entry=0xA2795E, call=0x43E376, settings=0x14CD428, get=0x4C3D28, result=0x14CCC10, out=0x48)}
SETTINGS = ((0x10, b"\x20"), (0x18, b"\x00\x01"), (0x1A, b"\x00\x01"))       # offsets into the settings: the zoom flag, the horizontal and the vertical zoom (0x100 = one)
# the calculation's input for the 4K request (20 words; the sizes and the record bytes are filled in below) and the start of its parameter block (0xb0 bytes; 16:9 at +0x30, +0x32)
INPUT = [2, 1, 1, 1, 1, 4336, 2438, 3840, 2160, 2176, 2438, 2160, 2438, 7008, 3942, 4240, 2832, 4240, 2832, 2]
PARAM = bytes.fromhex("0000000000000000000000000000000000000000000000000100000000000000000000000000000000000000010000001000090001000000") + bytes(0xB0 - 56)
STOCK_STEP = (2, 1, 2, 1)
# testers' dumps, taken in Movie at 4K: the page that holds the result words, and what the camera had
PAL = "evidence/a1m2/tester_2026-12-31_kit56_pal/unpacked/camera_private/%s_a1m2_dump/cp_resizestate_01950000.bin"
DUMPS = {"a1m2_400": ((PAL % "CT6_20261230T234133Z", "ogsq, records worked out again"), (PAL % "CT6_20261231T030735Z", "ogsq with SteadyShot's cut"),
                      (PAL % "CT6_20261231T032017Z", "ogsq, records worked out again, with SteadyShot's cut"), (PAL % "CT6_20261231T032757Z", "ogsq with SteadyShot's cut, once more")),
         "a1_400": (("evidence/a1/tester_2026-12-28_kit013/unpacked/windows/camera_private/CT6_20261228T002408Z_a1_dump/cp_resizestate_014cc000.bin", "ogsq"),)}


def calculate(build, stage, step, front, out):
    """The camera's own calculation. stage: columns and rows before the first scaler; step: record bytes +4..+7; front: the first scaler's picture; out: the output size.
    Returns the ten result words: the start and the size of the part it takes, whole pixels then 1/4096."""
    c, img = BODY[build], locate_file.locate(build, "cpapp-b.bin").read_bytes()
    i = next(capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB).disasm(img[c["call"] - BASE:c["call"] - BASE + 4], c["call"]))
    assert (i.mnemonic, i.op_str) == ("bl", "#" + hex(c["entry"])), (build, i.mnemonic, i.op_str)
    uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_A15)
    uc.mem_map(MAP_LO, MAP_HI - MAP_LO)
    uc.mem_write(BASE, img)
    for off, data in SETTINGS:
        uc.mem_write(c["settings"] + off, data)
    uc.reg_write(A.UC_ARM_REG_C1_C0_2, uc.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))
    uc.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
    w = list(INPUT)
    w[1:5] = step[1], step[3], step[0], step[2]
    w[5:15] = *front, *out, front[0] // 2 + 16, front[1], front[0] // 2, front[1], *stage
    uc.mem_write(INP, struct.pack("<20I", *w))
    uc.mem_write(PRM, PARAM)
    left = []

    def on_code(u, at, size, _):
        if at == RET:
            u.emu_stop()
        elif at == c["get"] or not BASE <= at < BASE + len(img):
            if at == c["get"]:
                u.mem_write(u.reg_read(A.UC_ARM_REG_R1), struct.pack("<I", SCRATCH))
            else:
                left.append(hex(at))
            u.reg_write(A.UC_ARM_REG_R0, 0)
            u.reg_write(A.UC_ARM_REG_PC, u.reg_read(A.UC_ARM_REG_LR))
    uc.hook_add(UC_HOOK_CODE, on_code)
    uc.hook_add(UC_HOOK_MEM_UNMAPPED, lambda u, kind, at, size, value, _: left.append("unmapped " + hex(at)) or False)
    for reg, v in ((A.UC_ARM_REG_R0, INP), (A.UC_ARM_REG_R1, PRM), (A.UC_ARM_REG_R2, OUTB), (A.UC_ARM_REG_R3, AUX), (A.UC_ARM_REG_SP, STACK_TOP - 0x800), (A.UC_ARM_REG_LR, RET | 1)):
        uc.reg_write(reg, v)
    uc.emu_start(c["entry"] | 1, RET, count=20_000_000)
    assert not left, (build, left)
    return struct.unpack_from("<10H", uc.mem_read(OUTB, 0x40))


def part(words):
    """(start x, start y), (width, height) in pixels of the first scaler's picture."""
    r = words
    return (r[2] + r[6] / 4096, r[3] + r[7] / 4096), (r[4] + r[8] / 4096, r[5] + r[9] / 4096)


def shape(words, crop, front, out):
    """The rows of the sensor picture that the taken part covers, and how much too tall the recording is (1 = right)."""
    _, (w, h) = part(words)
    rows = h * crop[1] / front[1]
    return rows, (out[1] / rows) / (out[0] / (w * crop[0] / front[0]))


def picture(build, setup, designs, step):
    """One state of the camera: rows of the sensor picture taken, rows there are, how much too tall the recording is (1 = right), and the calculation's words."""
    v = bytes.fromhex(setup.run(designs)["view"])
    size = lambda o: struct.unpack_from("<HH", v, o)
    crop, front, out = size(0x38), size(0x3C), size(BODY[build]["out"])          # the picture before the first scaler, the one behind it, the output
    words = calculate(build, crop, step, front, out)
    rows, tall = shape(words, crop, front, out)
    return {"picture": crop, "front": front, "output": out, "rows": rows, "tall": tall, "words": words}


def body(build, setup):
    tag, checks, seen = BODY[build]["tag"], [], {}
    design = lambda n: json.loads((ROOT / "modding/designs" / (n + ".json")).read_text(encoding="utf8"))
    size_step = "outsz2560_%s_v1" % tag

    def steps(name):
        """The record bytes +4..+7 that a design leaves: the same in all four modes, NTSC and PAL."""
        got = {tuple(bytes.fromhex(r[v]["design"])[4:8]) for r in design(name)["stored_records"].values() for v in ("ntsc", "pal")}
        assert len(got) == 1, (name, got)
        return got.pop()
    cases = [("stock", (), STOCK_STEP)]
    for label, name, size in (("ogsq", "ogsq_%s_v5" % tag, True), ("real rows v5", "ogh2880_%s_v5" % tag, True), ("real rows v6", "ogh2880_%s_v6" % tag, True), ("bottom band (test 5)", "ogbb_%s_v5" % tag, False)):
        if not (ROOT / "modding/designs" / (name + ".json")).is_file():
            continue                                       # a kit holds the current design files only
        designs, step = (name,) + ((size_step,) if size else ()), steps(name)
        cases.append((label, designs, step))
        if step != STOCK_STEP:
            cases.append((label + ", records worked out again", designs, STOCK_STEP))
    print(build)
    for label, designs, step in cases:
        r = seen[label] = picture(build, setup, designs, step)
        (x, y), (w, h) = part(r["words"])
        print("   %-46s vertical step %d/%d: takes %.1f x %.1f from (%.1f, %.1f) of %d x %d = %d of %d rows, for %d x %d; %s"
              % (label, *step[2:], w, h, x, y, *r["front"], round(r["rows"]), r["picture"][1], *r["output"], "the right shape" if abs(r["tall"] - 1) < 0.002 else "%.3f times too tall" % r["tall"]))

    def check(name, ok):
        checks.append(bool(ok))
        print("   %s  %s" % ("PASS" if ok else "FAIL", name))
    whole = lambda r: round(r["rows"]) == r["picture"][1] and abs(r["tall"] - 1) < 0.002
    stretched = lambda r: round(r["rows"]) == 2430 and r["picture"][1] == 2880 and abs(r["tall"] - 32 / 27) < 0.002
    check("stock and test 5: all 2,430 rows, the right shape", all(whole(seen[k]) and seen[k]["picture"][1] == 2430 for k in ("stock", "bottom band (test 5)") if k in seen))
    check("the open gate (ogsq, and the real rows since v6): all 2,880 rows, the right shape", all(whole(seen[k]) and seen[k]["picture"][1] == 2880 for k in ("ogsq", "real rows v6") if k in seen))
    check("records worked out again by a PAL camera, and the real rows up to v5: the middle 2,430 rows, 1.185 times too tall", all(stretched(r) for k, r in seen.items() if "again" in k or k == "real rows v5"))
    for path, state in DUMPS[build]:
        page = ROOT / path
        if page.is_file():
            r = struct.unpack_from("<10H", page.read_bytes(), BODY[build]["result"] & 0xFFF)
            got = r[0:4] + r[6:8] + r[4:6] + r[8:10]       # the camera keeps the fractions of the start before the size
            if state in seen:
                check("a camera's own numbers in this state (%s) are these: %s" % (state, "start %s, size %s" % part(got)), got == tuple(seen[state]["words"]))
            else:
                again = "worked out again" in state           # with SteadyShot's cut on top the size differs, the shape does not
                g = seen["ogsq, records worked out again" if again else "ogsq"]
                rows, tall = shape(got, g["picture"], g["front"], g["output"])
                check("a camera's own numbers (%s): %s, %s (%.4f)" % (state, "start %.1f x %.1f, size %.1f x %.1f" % (*part(got)[0], *part(got)[1]), "1.185 times too tall" if again else "the right shape", tall),
                      abs(tall - (32 / 27 if again else 1)) < 0.002 and rows < g["rows"])
    return all(checks)


def main():
    want, ok, ran = sys.argv[1:2], True, 0
    sys.argv = sys.argv[:1]
    for build, c in BODY.items():
        if (want and build not in want) or not (ROOT / "build" / ("emu_rcinput_%s.py" % c["tag"])).is_file():
            continue
        ok, ran = body(build, __import__("emu_rcinput_" + c["tag"])) and ok, ran + 1
    print("every check passes" if ok and ran else "!! NOT EVERYTHING IS RIGHT")
    return 0 if ok and ran else 1


if __name__ == "__main__":
    sys.exit(main())
