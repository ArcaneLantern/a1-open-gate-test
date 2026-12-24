# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Emulate the A1 4.00 (a1_400) screen layout pieces, stock and with lcdratio32_a1_v1 and / or lcdfill_a1_v1 applied, and in each state of
the C3 cycle lcdcycle_a1_v1, in Unicorn on the A1's own code.

  C:\\Python313\\python.exe -B build\\emu_lcd_a1.py [--save]          (--save writes evidence/a1/screen/lcd_a1_v1_emu.json)

Functions run (cpapp-b.bin 4.00, loaded at 0x108000), each called the way the automatic layout 0x1e5b40 calls it:
  0x1e5700  fit mode (panel code, picture aspect code)                                    (the A7 IV's 0x1e4b78 / A7S III's 0x1e4c28, byte for byte)
  0x1e5a3c  picture ratio: (_, w | h << 16, panel code, aspect, [fit, flags, out])        -> out = x, y, w, h    (the A7S III's 0x1e4f64, byte for byte)
  0x1e6390  panel code (output, device): output 1 = rear (type byte 0x1585f60), 2 = viewfinder (0x1586090); run with each type value
  0x128530  frame check of cpActAfWindow (the focus frames), the A1 II's form: output kind 0x5aa68e (2 -> the viewfinder's row 2, 8 -> a
            second selector, else the rear output), the live-view rectangle 0x59bc32 (y0, y1, x0, x1 and the output size; anything but 1 =
            accept), for the rear output the panel query 0x59beb2 (0 -> row 0, else row 1, except an 800 x 600 output with the query 1,
            which is accepted at once); model aspect at +0x1e58 -> column through 0xb7d460; 640 x 480 grid, tolerance 5
Panels: 800 x 600 (4:3, panel code 0, frame row 0: the expected rear panel, 1,440,000 dots), 2048 x 1536 and 1600 x 1200 (4:3, the
viewfinder's row 2; 9,437,184 dots = 2048 x 1536 x 3), and 720 x 480 / 1024 x 682 (3:2, panel code 1, row 1: the other case).
Picture aspect 2 (16:9) is the open-gate live view. Every expected value is asserted. Read-only apart from the evidence file.
"""
import json
import struct
import sys
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED
from unicorn import arm_const as A

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import locate_file  # noqa: E402

B = 0x108000
IMG = locate_file.locate("a1_400", "cpapp-b.bin").read_bytes()
D = {n: json.loads((ROOT / ("modding/designs/%s.json" % n)).read_text(encoding="utf8")) for n in ("lcdratio32_a1_v1", "lcdfill_a1_v1", "lcdcycle_a1_v1")}
RET, STK, OBJ = 0x2810000, 0x2700000, 0x2840000
FIT_FN, RATIO_FN, PANEL_FN, CHECK = 0x1E5700, 0x1E5A3C, 0x1E6390, 0x128530
FIT32, CONST = 0x1E5754, 0x1E5A70
TYPE_REAR, TYPE_EVF = 0x1585F60, 0x1586090
# name: width, height, panel code, output kind for the frame check (1 rear, 2 viewfinder), panel query, table row
PANELS = {"4:3 800x600 rear": (800, 600, 0, 1, 0, 0), "4:3 2048x1536 viewfinder": (2048, 1536, 0, 2, 0, 2), "4:3 1600x1200 viewfinder": (1600, 1200, 0, 2, 0, 2),
          "3:2 720x480 rear": (720, 480, 1, 1, 1, 1), "3:2 1024x682 rear": (1024, 682, 1, 1, 1, 1)}
VARIANTS = {"stock": (), "lcdratio32": ("lcdratio32_a1_v1",), "lcdfill": ("lcdfill_a1_v1",), "both": ("lcdratio32_a1_v1", "lcdfill_a1_v1")}


class Cp:
    def __init__(self, designs=()):
        img = bytearray(IMG)
        for n in designs:
            for s in D[n]["sites"]:
                a = int(s["ram_address"], 16)
                assert img[a - B:a - B + 4] == bytes.fromhex(s["old"])
                img[a - B:a - B + 4] = bytes.fromhex(s["new"])
        for n in designs:
            for g in D[n]["guards"]:
                a = int(g["ram_address"], 16)
                assert img[a - B:a - B + len(g["bytes"]) // 2] == bytes.fromhex(g["bytes"]), "a design changes another's guard"
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        try:
            uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_A15)
        except Exception:
            pass
        uc.mem_map(0x100000, 0x2800000)                                  # the image, its RAM, and the harness's stack/objects up to 0x2900000
        uc.mem_write(B, bytes(img))
        uc.reg_write(A.UC_ARM_REG_C1_C0_2, uc.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))
        uc.reg_write(A.UC_ARM_REG_FPEXC, 0x40000000)
        self.stubs, self.log = {}, []
        uc.hook_add(UC_HOOK_MEM_UNMAPPED, lambda u, acc, addr, sz, v, _: self.log.append(f"unmapped {addr:#x} pc={u.reg_read(A.UC_ARM_REG_PC):#x}") or False)

    def stub(self, addr, fn):
        if addr not in self.stubs:
            self.uc.hook_add(UC_HOOK_CODE, lambda u, ad, sz, _: self._run_stub(ad), begin=addr, end=addr)
        self.stubs[addr] = fn

    def _run_stub(self, addr):
        u = self.uc
        r0 = self.stubs[addr](u)
        if r0 is not None:
            u.reg_write(A.UC_ARM_REG_R0, r0 & 0xFFFFFFFF)
        u.reg_write(A.UC_ARM_REG_PC, u.reg_read(A.UC_ARM_REG_LR))

    def call(self, fn, regs, stack=()):
        u = self.uc
        sp = STK - 0x800
        for i, v in enumerate(stack):
            u.mem_write(sp + 4 * i, struct.pack("<I", v & 0xFFFFFFFF))
        for r, v in zip((A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3), regs):
            u.reg_write(r, v & 0xFFFFFFFF)
        u.reg_write(A.UC_ARM_REG_SP, sp)
        u.reg_write(A.UC_ARM_REG_LR, RET | 1)
        u.emu_start(fn | 1, RET, count=200000)
        assert not self.log, self.log
        return u.reg_read(A.UC_ARM_REG_R0)

    def fit(self, panel, aspect):
        return self.call(FIT_FN, (panel, aspect))

    def ratio(self, w, h, panel, aspect, flags=0):
        out = OBJ + 0x8000
        self.uc.mem_write(out, bytes(8))
        self.call(RATIO_FN, (0, w | h << 16, panel, aspect), (self.fit(panel, aspect), flags, out))
        return list(struct.unpack("<4H", bytes(self.uc.mem_read(out, 8))))

    def panel_code(self, output, type_byte):
        self.uc.mem_write(TYPE_REAR, bytes([type_byte]))
        self.uc.mem_write(TYPE_EVF, bytes([type_byte]))
        return self.call(PANEL_FN, (output, 0))

    def set_state(self, state):
        """Write the words lcdcycle_a1_v1 writes for one of its states."""
        st = D["lcdcycle_a1_v1"]["states"][state]
        self.uc.mem_write(CONST, struct.pack("<2I", *(int(x, 16) for x in st["constants"])))
        self.uc.mem_write(FIT32, struct.pack("<I", int(st["fit_word_3x2_panel"], 16)))
        fr = D["lcdcycle_a1_v1"]["frame_rectangles"]
        for e, row in zip(fr["entries"], fr["rows"]):
            self.uc.mem_write(int(e, 16), struct.pack("<4H", *(st["frame_rectangle_3x2_panel"] if row == 1 else st["frame_rectangle"])))

    def frame_check(self, live, out_w, out_h, kind=1, panel_q=0, model_aspect=4, lv_ok=1):
        m = OBJ + 0x10000
        u = self.uc
        u.mem_write(m, bytes(0x3000))
        u.mem_write(m + 0x1E58, struct.pack("<I", model_aspect))
        x, y, w, h = live

        def lv(uc):
            sp = uc.reg_read(A.UC_ARM_REG_SP)
            p_h = struct.unpack("<I", bytes(uc.mem_read(sp, 4)))[0]
            uc.mem_write(uc.reg_read(A.UC_ARM_REG_R1), struct.pack("<4i", y, y + h, x, x + w))
            uc.mem_write(uc.reg_read(A.UC_ARM_REG_R3), struct.pack("<H", out_w))
            uc.mem_write(p_h, struct.pack("<H", out_h))
            return lv_ok
        self.stub(0x5AA68E, lambda uc: kind)
        self.stub(0x59BC32, lv)
        self.stub(0x59BEB2, lambda uc: panel_q)
        return self.call(CHECK, (m,))


def run():
    cps = {v: Cp(d) for v, d in VARIANTS.items()}
    st = cps["stock"]
    res = {"designs": {n: d["artifact_sha256"] if isinstance(d["artifact_sha256"], str) else d["coprocessor_image_sha256"] for n, d in D.items()}, "cases": []}
    case = lambda **k: res["cases"].append(k)
    # ---- panel code from the type byte: 2 -> 0 (4:3), 3 -> 1 (3:2), 1 -> 2 (16:9), for the rear output; the viewfinder's getter counts 2 or more as 2
    pc = {t: st.panel_code(1, t) for t in (1, 2, 3)}
    assert pc == {1: 2, 2: 0, 3: 1}, pc
    pe = {t: st.panel_code(2, t) for t in (1, 2, 3)}
    assert pe == {1: 2, 2: 0, 3: 0}, pe
    case(what="panel code 0x1e6390 from the type byte", rear_output={str(k): v for k, v in pc.items()}, viewfinder_output={str(k): v for k, v in pe.items()},
         note="0 = 4:3, 1 = 3:2, 2 = 16:9; the viewfinder's getter turns every type above 1 into 2, so the viewfinder is 4:3 or 16:9, never 3:2")
    # ---- fit mode of a 16:9 picture
    for pcode, name in ((0, "4:3"), (1, "3:2")):
        r = {v: cps[v].fit(pcode, 2) for v in VARIANTS}
        assert r == ({"stock": 3, "lcdratio32": 3, "lcdfill": 3, "both": 3} if pcode == 0 else {"stock": 3, "lcdratio32": 3, "lcdfill": 0, "both": 0}), r
        case(what="fit mode, 16:9 picture", panel=name, **r)
    assert all(cps[v].fit(p, a) == st.fit(p, a) for v in VARIANTS for p in range(6) for a in (0, 1, 3, 5)) and all(cps[v].fit(p, 2) == st.fit(p, 2) for v in VARIANTS for p in (2, 3, 4, 5))
    case(what="fit mode, every other panel/picture code pair", stock_equals_patched=True)
    # ---- the live view: the picture-ratio function with the fit word in force
    views = {}
    for name, (w, h, pcode, kind, q, row) in PANELS.items():
        r = {v: cps[v].ratio(w, h, pcode, 2) for v in VARIANTS}
        views[name] = r
        s = r["stock"]
        assert s[0] == 0 and s[2] == w and abs(s[3] - w * 9 / 16) <= 4 and abs(2 * s[1] + s[3] - h) <= 4, (name, s)
        if pcode == 0:                                                    # 4:3: the constants decide; lcdfill's word is not read
            p = r["lcdratio32"]
            assert r["lcdfill"] == s and r["both"] == p and p[0] == 0 and p[2] == w and abs(p[2] / p[3] - 1.5) < 0.01 and abs(2 * p[1] + p[3] - h) <= 2, (name, r)
        else:                                                             # 3:2: the fill word gives the whole panel; so do the 2/3 constants alone
            assert r["lcdfill"] == r["both"] == [0, 0, w, h], (name, r)
            assert r["lcdratio32"] == [0, 0, w, h], (name, r)
        for asp in (0, 1, 3, 5):
            assert all(cps[v].ratio(w, h, pcode, asp) == st.ratio(w, h, pcode, asp) for v in VARIANTS), (name, asp)
        case(what="live view, 16:9 picture (the open-gate frame); other picture codes 0, 1, 3, 5 unchanged", panel=name, **r,
             shown_aspect={v: round(x[2] / x[3], 4) for v, x in r.items()})
    assert views["4:3 800x600 rear"]["stock"] == [0, 75, 800, 450] and views["4:3 800x600 rear"]["lcdratio32"] == [0, 33, 800, 534]
    # ---- the frame check 0x128530
    for name, (w, h, pcode, kind, q, row) in PANELS.items():
        s_live = views[name]["stock"]
        right = "lcdratio32" if pcode == 0 else "lcdfill"                 # the design that sets this row
        p_live = views[name][right]
        r = {"stock_tables_stock_view": st.frame_check(s_live, w, h, kind, q), "patched_tables_patched_view": cps[right].frame_check(p_live, w, h, kind, q),
             "stock_tables_patched_view": st.frame_check(p_live, w, h, kind, q), "patched_tables_stock_view": cps[right].frame_check(s_live, w, h, kind, q),
             "both_designs_patched_view": cps["both"].frame_check(views[name]["both"], w, h, kind, q)}
        assert r == {"stock_tables_stock_view": 1, "patched_tables_patched_view": 1, "stock_tables_patched_view": 0, "patched_tables_stock_view": 0,
                     "both_designs_patched_view": 1}, (name, r)
        case(what="frame check 0x128530 (focus frames), table row %d" % row, panel=name, design=right, **r)
    # the 2/3 constants alone on a 3:2 panel fill it, but row 1 is lcdfill's: without it the frames are hidden there
    w, h, pcode, kind, q, row = PANELS["3:2 720x480 rear"]
    r = cps["lcdratio32"].frame_check(views["3:2 720x480 rear"]["lcdratio32"], w, h, kind, q)
    assert r == 0
    case(what="frame check, 3:2 rear panel with lcdratio32_a1_v1 alone: the picture fills the panel but row 1 is stock, frames hidden (lcdfill_a1_v1 or one C3 round sets it)", result=r)
    # ---- the C3 cycle's states (lcdcycle_a1_v1): the function with each state's words, and the check against the routine's entries
    cyc = {}
    target = {"3:2": 1.5, "2:1": 2.0, "2.25:1": 2.25, "2.4:1": 2.4}
    for label in D["lcdcycle_a1_v1"]["cycle"]:
        for name, (w, h, pcode, kind, q, row) in PANELS.items():
            for start in ("stock", "both"):                               # the routine's words on the stock image and on both word steps: the same result
                c = Cp(VARIANTS[start])
                c.set_state(label)
                live = c.ratio(w, h, pcode, 2)
                ok_ = c.frame_check(live, w, h, kind, q)
                assert ok_ == 1 and abs(live[2] / live[3] / target[label] - 1) < 0.012 and live[0] == 0 and live[2] == w and abs(2 * live[1] + live[3] - h) <= 2, (label, name, live)
            cyc["%s on %s" % (label, name)] = {"live_view": live, "shown_ratio": round(live[2] / live[3], 4), "accepted": ok_}
    case(what="the C3 cycle's states: the A1's picture-ratio function with the routine's words gives each shape on every panel, and the frame check passes "
              "against the routine's table entries (rows 0, 1 and 2)", results=cyc)
    # a state's entry must be that state's: the 2:1 view against the 2.4:1 entries is refused
    c = Cp(())
    c.set_state("2.4:1")
    w, h, pcode, kind, q, row = PANELS["4:3 800x600 rear"]
    r = c.frame_check([0, 100, 800, 400], w, h, kind, q)
    assert r == 0
    case(what="frame check, 800 x 600: the 2:1 view against the 2.4:1 entries is refused (the entries must follow the state)", result=r)
    # the A1's own short cut: an 800 x 600 rear output with the panel query 1 is accepted whatever the rectangle
    r8 = st.frame_check((0, 0, 1, 1), 800, 600, 1, 1)
    assert r8 == 1
    case(what="frame check, 800 x 600 rear output, panel query 1: accepted at once (the A1 II form's short cut)", result=r8)
    # output kind 8 (the second selector): rows 0 / 1 by the panel query, no short cut
    r = {"query0_row0": cps["lcdratio32"].frame_check(views["4:3 800x600 rear"]["lcdratio32"], 800, 600, 8, 0),
         "query1_row1": cps["lcdfill"].frame_check([0, 0, 720, 480], 720, 480, 8, 1)}
    assert r == {"query0_row0": 1, "query1_row1": 1}, r
    case(what="frame check, output kind 8: row 0 or 1 by the panel query", **r)
    # the flag (bit 0 of the 4th argument) selects 100/235 instead of the constants: not used in the open-gate state (assumed, as on the A7S III)
    fl = {v: cps[v].ratio(800, 600, 0, 2, flags=1) for v in ("stock", "lcdratio32")}
    assert fl["stock"] == fl["lcdratio32"] and abs(fl["stock"][2] / fl["stock"][3] - 2.35) < 0.02, fl
    case(what="picture ratio with the flag set (100/235): the constants are not used, stock and patched alike", **fl)
    return res


if __name__ == "__main__":
    res = run()
    for c in res["cases"]:
        print(json.dumps(c))
    print(f"{len(res['cases'])} cases as expected")
    if "--save" in sys.argv:
        out = ROOT / "evidence" / "a1" / "screen" / "lcd_a1_v1_emu.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf8", newline="\n")
        print("wrote", out)
