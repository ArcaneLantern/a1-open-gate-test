# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
r"""Design lcdcycle_a1_v1: the C3 de-squeeze preview cycle for the A1 4.00 (a1_400, ILCE-1). In movie mode C3 steps the rear-screen and
viewfinder preview 3:2 -> 2:1 (1.33x) -> 2.25:1 (1.5x) -> 2.4:1 (1.6x) -> 3:2 and keeps the focus frames. Notes: modding/A1_PORT_SCREEN.md.

It is the A7S III's lcdcycle_s3_v3 (v2 works on that camera, 2026-11-22; v3 = v2 + 2.25:1; the same routine runs on the FX3): the states
are pairs of the picture-ratio constants, because the A1's coprocessor holds the A7S III's VDF code byte for byte (build/build_lcd_a1.py)
and its panels are expected to be the A7S III's 4:3 ones. The panel-type byte is RAM (0x1585f60 rear, 0x1586090 viewfinder), not in the
files, so the routine is made right for a 3:2 rear panel as well, with the pieces of the A7 IV / A1 II routine (lcdcycle_a1m2_v1):
  line B   the constants 0x1e5a70 / 0x1e5a74: 2/3, 1/2, 4/9, 5/12 (stock 9/16 is a start state: a press goes to 3:2). THE STATE.
  line A   the fit word of a 16:9 picture on a 3:2 panel 0x1e5754: 0 (fill) in the 3:2 state, 3 (letterbox) in the others; best effort
           (a 4:3 panel never reads it)
  tables   the 16:9 entries of rows 0 (rear, 4:3 panel), 1 (rear, 3:2 panel) and 2 (viewfinder) of the three frame tables 0xd8b844,
           0xd8b8bc, 0xd8b934: nine entries, one of them (0xd8b8fc) across two 64-byte lines (both halves or neither); best effort

Where the pieces are in the 4.00 files (build/lcdcycle_c2/find_pieces.py a1_400, byte search; each is asserted below):
  hook      0x1b64aac presenter_controller_manager::process_input_event, `sub sp, sp, #0x480`; the event code at event+8 (`ldr w1, [x24, #8]`
            at 0x1b64bf4, x24 = x1), as on the A7 IV, A7S III and A1 II
  calls     dlsym .plt 0x1362720 (stub of the JUMP_SLOT of `dlsym`, GOT 0x509fb90); system-mode accessor 0x2438c0c (field +0xd500; A7 IV
            +0xd798: 27 of 30 votes by call position in 25 same-named callers); vdf_set_yuv_layout wrapper 0x2e9c480 (the A7 IV wrapper's
            code with lock id 0x1e instead of 0x21: the ids number the wrappers in order and this build has three fewer before it; the only
            caller of detail::vdf_set_yuv_layout 0x2ec6874, whose case 0 is the A7 IV's)
  trigger   EVENT_INPUT_KEY_TACT_CUSTOM3_ON 0x2150006 (name record 0x4d80348); ignored event EVENT_FUNC_CUSTOM_NOT_SET_ON 0x20f00bc (0x4d7f948)
  cave      AFTER THE FIRST SEGMENT, in its last page, as the A7S III's (whose routine runs on that camera): the r-x segment's file bytes
            end at 0x47aa784 and its last page at 0x47ab000. 0x47aa784-0x47aa890 is zero in the file (256 bytes from the 16-aligned
            0x47aa790: too few); from 0x47aa890 the page holds the first file bytes of the second segment (.init_array ...), which that
            segment maps at 0x47ba890 (address = file offset + 0x10000): nothing addresses them through the r-x mapping. The routine is
            placed from 0x47aa790 and runs past 0x47aa890; every chunk's old bytes are the file's, so the write level checks them all.
            NOT A WHOLLY ZERO CAVE: the firmware has none of the needed size at the segment's end.
  lines     build/lcdcycle_a1/pool.h, generated here from the 4.00 coprocessor image.

Unicorn: the stub and lcd_step run on the stock appFw bytes with Python stand-ins for dlsym, the three libsencore functions, the system
calls, the mode accessor and the layout call, against a model of the coprocessor lines.

  C:\Python313\python.exe -B build/build_lcdcycle_a1.py     writes build/lcdcycle_a1/pool.h, modding/designs/lcdcycle_a1_v1.json
                                                            and evidence/a1/screen/lcdcycle_a1_v1_emu.json
"""
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import capstone
import keystone
import unicorn as U
import unicorn.arm64_const as A

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import locate_file  # noqa: E402
import find_movw  # noqa: E402

BUILD = "a1_400"
SRC = ROOT / "build/lcdcycle_a1/step.c"
ZIG = [str(ROOT / "work/venv_zig/Scripts/python.exe"), "-m", "ziglang"]
B = 0x108000
APPFW_SHA = "?"                                          # filled by main() from the file; the design records it
CP_SHA = "5c8528f46f5a8aa49179089c82b5944ef6b260a859e30a93f53a9b46c4208b12"
HOOK1, HOOK1_OLD = 0x1B64AAC, "sub sp, sp, #0x480"
BACK1 = HOOK1 + 4
EVENT_READ = 0x1B64BF4                                   # `ldr w1, [x24, #8]`
SEG0_END, ZERO_END, CAVE, CAVE_END = 0x47AA784, 0x47AA890, 0x47AA790, 0x47AB000
SEG1_DELTA = 0x10000                                     # second segment: file offset = address - 0x10000 (0x47ba890 / 0x47aa890)
SYMS = {"appfw_dlsym": 0x1362720, "appfw_system_mode": 0x2438C0C, "appfw_vdf_layout": 0x2E9C480}
A7IV = {"hook": 0x1F06594, "appfw_dlsym": 0x17166A0, "appfw_system_mode": 0x28ECDF8, "appfw_vdf_layout": 0x35994DC}
VDF_DETAIL = 0x2EC6874                                   # infra_wrapper_bb::detail::vdf_set_yuv_layout (A7 IV 0x35bff9c, A7S III 0x35237b0)
LOCK, UNLOCK, LOCK_ID = 0x3026BA0, 0x3026C60, 0x1E
TRIGGER = 0x2150006                                      # C3 (EVENT_INPUT_KEY_TACT_CUSTOM3_ON)
NOOP = 0x20F00BC                                         # EVENT_FUNC_CUSTOM_NOT_SET_ON (0x20f00be on the A7 IV / A7S III, 0x20f00bc on the ZV-E1 / A1 II)
EVENT_RECORDS = {0x2150000: (0x4D802E8, "EVENT_INPUT_KEY_TACT_CUSTOM_ON"), 0x2150003: (0x4D80318, "EVENT_INPUT_KEY_TACT_CUSTOM2_ON"),
                 0x2150006: (0x4D80348, "EVENT_INPUT_KEY_TACT_CUSTOM3_ON"), 0x2150007: (0x4D80358, "EVENT_INPUT_KEY_TACT_CUSTOM3_OFF"),
                 0x2150008: (0x4D80368, "EVENT_INPUT_KEY_TACT_CUSTOM3_REPEAT"), 0x2150009: (0x4D80378, "EVENT_INPUT_KEY_TACT_CUSTOM5_ON"),
                 0x215000C: (0x4D803A8, "EVENT_INPUT_KEY_TACT_CUSTOM6_ON"), 0x20F00BC: (0x4D7F948, "EVENT_FUNC_CUSTOM_NOT_SET_ON")}
STEP_AT = CAVE + 0x50                                    # the one-trigger stub is 80 bytes
rect = lambda r: struct.unpack("<2I", struct.pack("<4H", *r))
RATIOS = [(2, 3), (1, 2), (4, 9), (5, 12), (9, 16)]      # the cycle, then the stock 16:9
NAMES = ["3:2", "2:1", "2.25:1", "2.4:1", "16:9 (stock)"]
LENS = ["normal lenses", "1.33x anamorphic", "1.5x anamorphic", "1.6x anamorphic", "the camera's own 4K standby picture"]
N = len(RATIOS) - 1                                      # states in the cycle; index N is the stock pair
STOCK = N
BWORDS = [(0x0E00F04F | n << 16, 0x2000BF08 | d << 16) for n, d in RATIOS]     # moveq.w lr, #n ; it eq + moveq r0, #d
FITS = (0, 3, 3, 3)                                      # line A in each state: 0 = fill (the 3:2 panel's 3:2), 3 = letterbox
# rows 0 and 2 (4:3 panels): the A7S III's lcdcycle_s3_v3 rectangles (3:2, 2:1 and 2.4:1 work on that camera); row 1 (a 3:2 panel): the
# A7 IV's (lcdcycle_v7 / lcdcycle_a1m2_v1; 3:2, 2:1 and 2.4:1 work on the A7 IV). Last: the stock entry.
RECT43_T = [(0, 26, 640, 428), (0, 80, 640, 320), (0, 98, 640, 284), (0, 107, 640, 266), (0, 60, 640, 360)]
RECT32_T = [(0, 0, 640, 480), (0, 60, 640, 360), (0, 80, 640, 320), (0, 90, 640, 300), (0, 38, 640, 404)]
RECTS = {0: [rect(r) for r in RECT43_T], 1: [rect(r) for r in RECT32_T], 2: [rect(r) for r in RECT43_T]}
FIT_FN, RATIO_FN = 0x1E5700, 0x1E5A3C                    # A7S III 0x1e4c28, 0x1e4f64 (identical)
FIT, CONST = FIT_FN + 0x54, RATIO_FN + 0x34
TABLES = (0xD8B844, 0xD8B8BC, 0xD8B934)                  # A7S III 0xd4d744, 0xd4d7bc, 0xd4d834 (AF window, its remote-send variant, tracking)
ENTRY_ROWS = [(t + 8 * (5 * row + 3), row) for t in TABLES for row in (0, 1, 2)]     # column 3 = a 16:9 picture
ENTRIES = [e for e, _ in ENTRY_ROWS]
NE = len(ENTRIES)
WIDGET_LOADS = (0x128644, 0x128E18, 0x12985A)
line_of = lambda a: a & ~63
CP = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
CP3 = locate_file.locate("a7s3_501", "cpapp-b.bin").read_bytes()
u32 = lambda a: struct.unpack_from("<I", CP, a - B)[0]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)


def table_lines():
    """One line per entry, or two for an entry that lies across two 64-byte lines. Guards: the words of the entries before and after
    that lie in the same line (four of them)."""
    out = []
    for k, (e, row) in enumerate(ENTRY_ROWS):
        base = (e - line_of(e)) // 4
        if base == 15:                                   # x, y in the last word of a line; w, h in the first word of the next
            out.append(("T%da" % k, e, (-4, -3, -2, -1), [(r[0],) for r in RECTS[row]], STOCK, k))
            out.append(("T%db" % k, e + 4, (1, 2, 3, 4), [(r[1],) for r in RECTS[row]], STOCK, k))
            continue
        g = [x for x in (-2, -1, 2, 3) if 0 <= base + x < 16]
        for x in (-3, 4, -4, 5):                         # an entry near a line's edge: take the next words inward instead
            if len(g) < 4 and 0 <= base + x < 16:
                g.append(x)
        out.append(("T%d" % k, e, tuple(sorted(g)), RECTS[row], STOCK, k))
    return out


# name, address of the first site word, guards (word index from it, inside its 64-byte line), candidates, the candidate the stock image
# holds, the frame entry it belongs to (None for the picture lines)
LINES = [("B", CONST, (-1, 2, 3), BWORDS, STOCK, None),                    # as lcdcycle_s3_v3
         ("A", FIT, (-3, -2, -1, 1), [(f,) for f in FITS], 1, None)] + table_lines()     # A as lcdcycle_a1m2_v1: `it lo; movlo r0,#3`, `bx lr; nop`, the table words
SITE_WORDS = {a + 4 * i for _, a, _, cands, _, _ in LINES for i in range(len(cands[0]))}
GUARD_WORDS = [a + 4 * g for _, a, guards, _, _, _ in LINES for g in guards]
LINE_SET = sorted({line_of(a) for _, a, _, _, _, _ in LINES})
SPLIT = [k for k, e in enumerate(ENTRIES) if line_of(e) != line_of(e + 4)]


def letterbox(width, height, n, d):
    """What the picture-ratio function (0x1e5a3c, fit 3) gives a 16:9 picture on a panel of this size: (y, h). Checked against the
    function itself by build/emu_lcd_a1.py."""
    w = width + d if (n, d) == (2, 3) else width                   # its 3:2 case adds the denominator to the width first
    h = (((w << 8) // d) * n >> 8) & 0xFFFE
    return (max(height - h, 0) // 2, min(h, height))


def pool():
    """The POOL words and DESC rows of step.c, from the 4.00 image. Equal runs of words are stored once."""
    words, rows, at = [], [], {}

    def put(seq):
        seq = tuple(seq)
        if seq not in at:
            at[seq] = len(words)
            words.extend(seq)
        return at[seq]

    assert len(set(GUARD_WORDS)) == len(GUARD_WORDS) and not set(GUARD_WORDS) & SITE_WORDS, "a guard word is a site word or another line's guard"
    assert len(SPLIT) == 1 and ENTRIES[SPLIT[0]] == 0xD8B8FC, SPLIT
    for name, addr, guards, cands, stock, _ in LINES:
        base, nw = (addr - line_of(addr)) // 4, len(cands[0])
        assert addr % 4 == 0 and base + nw <= 16 and len(guards) >= 3 and all(0 <= base + g < 16 and not 0 <= g < nw for g in guards), name
        assert tuple(u32(addr + 4 * i) for i in range(nw)) == cands[stock], "%s: the stock image does not hold candidate %d" % (name, stock)
        assert name == "A" or len({tuple(c) for c in cands}) == len(cands), "%s: two candidates are equal" % name   # A: the three letterbox states share 3
        g_at = put(x for g in guards for x in (g & 0xFFFFFFFF, u32(addr + 4 * g)))
        c_at = put(x for cnd in cands for x in cnd)
        rows.append((name, line_of(addr), base, len(guards), len(cands), nw, g_at, c_at))
    assert len(words) < 256
    return words, rows


def pool_h(words, rows):
    out = ["/* Generated by build/build_lcdcycle_a1.py from cpapp-b.bin 4.00 (ILCE-1). Do not edit. */",
           "/* Guards are {word index from the first site word, value} pairs; candidates follow in the order 3:2, 2:1, 2.25:1, 2.4:1 (and stock: constants, tables). */",
           "static const u32 POOL[] = {"]
    for k in range(0, len(words), 8):
        out.append("    " + ", ".join("0x%08xu" % w for w in words[k:k + 8]) + ",     /* %d */" % k)
    out += ["};", "static const struct desc DESC[%d] = {" % len(rows)]
    for name, line, base, ng, ncand, nw, g, c in rows:
        out.append("    { 0x%x, %d, %d, %d, %d, %d, %d },      /* %s: first site word 0x%x */" % (line, base, ng, ncand, nw, g, c, name, line + 4 * base))
    names = [r[0] for r in rows]
    sa = "T%da" % SPLIT[0]
    assert names.index("T%db" % SPLIT[0]) == names.index(sa) + 1
    out += ["};", "enum { D_A = %d, D_B = %d, D_T0 = %d, D_SPLIT = %d, D_TLAST = %d };"
            % (names.index("A"), names.index("B"), names.index("T0"), names.index(sa), len(rows) - 1)]
    return "\n".join(out) + "\n"


def stub_asm(step):
    return f"""
    ldr w16, [x1, #8]
    movz w17, #{TRIGGER & 0xFFFF}
    movk w17, #{TRIGGER >> 16}, lsl #16
    cmp w16, w17
    b.ne s_out
    stp x29, x30, [sp, #-64]!
    mov x29, sp
    stp x0, x1, [sp, #16]
    stp x2, x3, [sp, #32]
    bl {step:#x}
    mov w16, w0
    ldp x2, x3, [sp, #32]
    ldp x0, x1, [sp, #16]
    cbz w16, s_pop
    movz w17, #{NOOP & 0xFFFF}
    movk w17, #{NOOP >> 16}, lsl #16
    str w17, [x1, #8]
s_pop:
    ldp x29, x30, [sp], #64
s_out:
    sub sp, sp, #0x480
    b {BACK1:#x}
"""


def compile_step():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "link.ld").write_text("".join("%s = %#x;\n" % kv for kv in SYMS.items())
                                    + "ENTRY(lcd_step)\nSECTIONS {\n  . = %#x;\n  .text : { *(.text.lcd_step) *(.text*) *(.rodata*) }\n"
                                    "  /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) *(.data*) *(.bss*) *(.got*) }\n}\n" % STEP_AT, encoding="ascii")
        elf, obj = td / "step.elf", td / "step.o"
        cflags = ["-target", "aarch64-linux-gnu", "-Oz", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-fPIE", "-fno-plt",
                  "-ffixed-x18", "-mgeneral-regs-only", "-fno-asynchronous-unwind-tables", "-ffunction-sections", "-Wall", "-Wextra", "-Werror"]
        subprocess.run(ZIG + ["cc"] + cflags + ["-c", str(SRC), "-o", str(obj)], check=True)
        subprocess.run(ZIG + ["cc", "-target", "aarch64-linux-gnu", "-nostdlib", "-static", "-Wl,-T," + str(td / "link.ld")] + [str(obj), "-o", str(elf)], check=True)
        from elftools.elf.elffile import ELFFile
        e = ELFFile(io.BytesIO(elf.read_bytes()))
        text = e.get_section_by_name(".text")
        assert text["sh_addr"] == STEP_AT
        assert not [s.name for s in e.iter_sections() if s.name.startswith(".rela") or s.name in (".got", ".data", ".bss", ".dynamic")], "the routine must have no data or relocations"
        sym = {s.name: s["st_value"] for s in e.get_section_by_name(".symtab").iter_symbols()}
        assert sym["lcd_step"] == STEP_AT
        return text.data()


def build():
    ks = keystone.Ks(keystone.KS_ARCH_ARM64, keystone.KS_MODE_LITTLE_ENDIAN)
    stub = bytes(ks.asm(stub_asm(STEP_AT), CAVE)[0])
    assert len(stub) <= STEP_AT - CAVE, len(stub)
    step = compile_step()
    code = stub.ljust(STEP_AT - CAVE, b"\0") + step
    code = code.ljust((len(code) + 15) & ~15, b"\0")       # whole 16-byte chunks: past the zero bytes every chunk byte must be the routine's
    assert CAVE + len(code) <= CAVE_END, "the routine is %d bytes, %d available" % (len(code), CAVE_END - CAVE)
    hook = bytes(ks.asm("b %#x" % CAVE, HOOK1)[0])
    old = bytes(ks.asm(HOOK1_OLD, HOOK1)[0])
    return code, stub, step, old, hook


# ---------------------------------------------------------------------------------------------------------------- checks of the 4.00 files
def dis(img, a, n):
    return [("%s %s" % (i.mnemonic, i.op_str)).strip() for i in MD.disasm(img[a:a + 4 * n], a)]


def masked(img, a, n):
    return [i.mnemonic + " " + ("T" if i.mnemonic in ("b", "bl") else i.op_str) for i in MD.disasm(img[a:a + 4 * n], a)]


def elf_facts(img):
    from elftools.elf.elffile import ELFFile
    e = ELFFile(io.BytesIO(img))
    load = [s for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]
    dyn = {t.entry.d_tag: t.entry.d_val for t in e.get_section_by_name(".dynamic").iter_tags()}
    dynsym, rela, plt = e.get_section_by_name(".dynsym"), e.get_section_by_name(".rela.plt"), e.get_section_by_name(".plt")
    got = [r["r_offset"] for r in rela.iter_relocations() if dynsym.get_symbol(r["r_info_sym"]).name == "dlsym"]
    text = e.get_section_by_name(".text")
    secs = {s.name: (s["sh_addr"], s["sh_offset"], s["sh_size"]) for s in e.iter_sections() if s["sh_addr"]}
    return load, dyn, got, (plt["sh_addr"], plt["sh_size"]), (text["sh_addr"], text["sh_size"]), secs


def bl_sites(img, lo, hi, target):
    """Every `bl target` in [lo, hi)."""
    out = []
    for k, (w,) in enumerate(struct.iter_unpack("<I", img[lo:hi])):
        if w >> 26 == 0x25:
            a = lo + 4 * k
            off = w & 0x3FFFFFF
            if a + 4 * (off - (1 << 26) if off >> 25 else off) == target:
                out.append(a)
    return out


def check_files(img, img4):
    """Assert every appFw.so and cpapp-b.bin fact the design relies on. Returns notes for the design record."""
    facts = {}
    assert hashlib.sha256(CP).hexdigest() == CP_SHA and len(img) == 87727872
    # the hook: process_input_event's first instruction, the 0x178-byte copy of the event from x1, the event code at +8
    sub480 = bytes(keystone.Ks(keystone.KS_ARCH_ARM64, keystone.KS_MODE_LITTLE_ENDIAN).asm(HOOK1_OLD, HOOK1)[0])
    assert img[HOOK1:HOOK1 + 4] == img4[A7IV["hook"]:A7IV["hook"] + 4] == sub480, "the hooked instruction is not `sub sp, sp, #0x480`"
    want = ["sub sp, sp, #0x480", "stp x29, x30, [sp, #-0x60]!", "mov x29, sp", "stp x19, x20, [sp, #0x10]", "add x20, x29, #0x1f0",
            "stp x27, x28, [sp, #0x50]", "mov x27, x0", "mov x0, x20", "stp x21, x22, [sp, #0x20]", "uxtb w21, w2", "mov x2, #0x178",
            "stp x23, x24, [sp, #0x30]", "mov x24, x1", "stp x25, x26, [sp, #0x40]", "uxtb w25, w3", "str xzr, [x29, #0x1e8]"]
    assert dis(img, HOOK1, 16) == want, "process_input_event does not start as expected"
    assert dis(img, HOOK1 + 0x44, 1) == ["ldr w0, [x29, #0x1f0]"] and dis(img, EVENT_READ, 2) == ["ldr w1, [x24, #8]", "ldr w0, [x29, #0x1f8]"], "the event code is not at +8"
    name = b"presenter_controller_manager::process_input_event(const ds_event&, bool, bool)"
    assert img.count(name + b"\0") == 1
    # dlsym: the .plt stub of the JUMP_SLOT relocation of `dlsym`
    load, dyn, got, (plt0, pltn), (text0, textn), secs = elf_facts(img)
    assert len(got) == 1
    p = SYMS["appfw_dlsym"]
    ins = list(MD.disasm(img[p:p + 16], p))
    page, lo = int(ins[0].op_str.split("#")[1], 16), int(ins[1].op_str.split("#")[1].rstrip("]"), 16)
    assert plt0 <= p < plt0 + pltn and ins[0].mnemonic == "adrp" and ins[1].mnemonic == "ldr" and ins[3].op_str == "x17" and page + lo == got[0], "not the .plt stub of dlsym"
    facts["dlsym_got"] = hex(got[0])
    # libsencore.so of this build exports the three names the routine asks dlsym for
    from elftools.elf.elffile import ELFFile
    sen = ELFFile(io.BytesIO(locate_file.locate(BUILD, "libsencore.so").read_bytes()))
    exported = {s.name for s in sen.get_section_by_name(".dynsym").iter_symbols() if s["st_shndx"] != "SHN_UNDEF"}
    assert {"_Z9dmm_allocjPj", "_Z8dmm_freej", "sen_dma_transfer"} <= exported, "libsencore.so does not export the three functions"
    # the system-mode accessor: the A7 IV's code with another field offset (27 of 30 votes by call position, find_pieces.py); two of its
    # call sites, each in the same-named function as an A7 IV call, the value read the same way
    m = SYMS["appfw_system_mode"]
    acc = dis(img, m, 5)
    assert acc[0].startswith("adrp x0, #") and acc[1] == "mov x1, #0xd500" and acc[2].startswith("add x0, x0, #") and acc[3:] == ["add x0, x0, x1", "ret"], acc
    assert masked(img4, A7IV["appfw_system_mode"], 5)[3:] == ["add x0, x0, x1", "ret "] and dis(img4, A7IV["appfw_system_mode"], 2)[1] == "mov x1, #0xd798"
    # mp_remote_send_decider::monitoring_delivering_status_update() (A7 IV call 0x183d87c) and model_api::detail::rec_stop_movie() (0x26efe0c)
    assert dis(img, 0x14FD7F0, 2) == ["bl #0x2438c0c", "ldr w26, [x0]"] and dis(img4, 0x183D87C, 2) == ["bl #0x28ecdf8", "ldr w26, [x0]"]
    assert dis(img, 0x22AE7F0, 2) == ["bl #0x2438c0c", "ldr w21, [x0]"] and dis(img4, 0x26EFE0C, 2) == ["bl #0x28ecdf8", "ldr w21, [x0]"]
    facts["system_mode_field"] = "+0xd500 (A7 IV +0xd798, A7S III +0xd798, A1 II +0xd508)"
    # the layout wrapper: the A7 IV wrapper's 16 instructions with branch targets masked and the lock id 0x1e for 0x21; the only caller of
    # detail::vdf_set_yuv_layout in .text; lock and unlock are the functions its neighbours call
    w = SYMS["appfw_vdf_layout"]
    assert masked(img, w, 16) == [x.replace("#0x21", "#%#x" % LOCK_ID) for x in masked(img4, A7IV["appfw_vdf_layout"], 16)]
    assert dis(img, w + 0x1C, 1) == ["bl #%#x" % LOCK] and dis(img, w + 0x28, 1) == ["bl #%#x" % VDF_DETAIL] and dis(img, w + 0x3C, 1) == ["b #%#x" % UNLOCK]
    assert bl_sites(img, text0, text0 + textn, VDF_DETAIL) == [w + 0x28], "detail::vdf_set_yuv_layout has another caller"
    for nb, lid in ((w - 0x40, LOCK_ID - 1), (w + 0x40, LOCK_ID + 1)):           # the wrappers before and after: the next lock ids, the same lock functions
        assert dis(img, nb + 0x18, 2) == ["mov w1, #%#x" % lid, "bl #%#x" % LOCK] and dis(img, nb + 0x3C, 1) == ["b #%#x" % UNLOCK], hex(nb)
    assert img.count(b"void infra_wrapper_bb::detail::vdf_set_yuv_layout(const infra_wrapper_bb::vdf_set_yuv_layout_in_t&, infra_wrapper_bb::vdf_set_yuv_layout_out_t&)\0") == 1
    # its case 0 (in[0] == 0): the switch on in[0] through a table of u16 offsets; case 0 fills the fixed 640x480 layout message and the
    # common tail sends command 0x92840747, as the A7 IV's does
    assert dis(img, VDF_DETAIL + 0x30, 1) == ["ldr w2, [x19]"] and dis(img, VDF_DETAIL + 0x40, 1) == ["cmp w2, #3"]
    assert dis(img, VDF_DETAIL + 0x48, 1) == ["mov w0, #0x14c"]
    assert dis(img, VDF_DETAIL + 0x64, 7) == ["adrp x1, #0x42e2000", "mov w0, #1", "add x1, x1, #0x7c", "ldrh w1, [x1, w2, uxtw #1]", "adr x2, #0x2ec68f4",
                                              "add x1, x2, w1, sxth #2", "br x1"]
    case0 = 0x2EC68F4 + 4 * struct.unpack_from("<h", img, 0x42E207C)[0]
    assert case0 == 0x2EC70CC and dis(img, case0, 11) == ["strb w0, [x29, #0x91]", "mov w1, #7", "strb w0, [x29, #0x92]", "mov w0, #0x280", "strb w1, [x29, #0x90]",
                                                          "strh w0, [x29, #0x98]", "mov w0, #0x1e0", "strh w0, [x29, #0x9a]", "mov w0, #3",
                                                          "strb w0, [x29, #0xa8]", "b #0x2ec6bf8"]
    assert dis(img, 0x2EC6C38, 1) == ["mov w0, #0x747"] and dis(img, 0x2EC6C44, 1) == ["movk w0, #0x9284, lsl #16"]
    # the event ids: name records {u32 id, u32 length with NUL, u64 name}; C1 / C2 / C3 / C5 / C6 as on the A7 IV; no CUSTOM4 event
    for ev, (va, nm) in EVENT_RECORDS.items():
        i, n, s = struct.unpack_from("<IIQ", img, va - SEG1_DELTA)
        assert (i, n) == (ev, len(nm) + 1) and img[s:s + n] == nm.encode() + b"\0" and img.count(nm.encode() + b"\0") == 1, nm
    assert b"EVENT_INPUT_KEY_TACT_CUSTOM4_ON\0" not in img, "a CUSTOM4 event exists: check which raw event the C3 key sends"
    # the cave: the tail of the first (r-x) segment's last page, as the A7S III's: zero up to the second segment's first file byte, then
    # that segment's first file bytes (addressed by the program only at their own address, file offset + 0x10000)
    seg0, seg1 = load[0], load[1]
    assert seg0["p_offset"] == 0 and seg0["p_vaddr"] == 0 and seg0["p_flags"] == 5 and seg0["p_filesz"] == seg0["p_memsz"] == SEG0_END
    assert CAVE == (SEG0_END + 15) & ~15 and CAVE_END == (SEG0_END + 0xFFF) & ~0xFFF
    assert seg1["p_offset"] == ZERO_END and seg1["p_vaddr"] == ZERO_END + SEG1_DELTA and seg1["p_flags"] == 6 and seg1["p_align"] == 0x10000
    assert not any(img[SEG0_END:ZERO_END]), "the bytes between the two segments are not zero"
    assert secs[".init_array"][:2] == (ZERO_END + SEG1_DELTA, ZERO_END) and secs[".eh_frame"][0] + secs[".eh_frame"][2] == SEG0_END
    assert all(a + n <= SEG0_END or a >= ZERO_END + SEG1_DELTA for a, _, n in secs.values()), "a section is addressed inside the cave's page tail"
    assert "DT_TEXTREL" not in dyn and not (dyn.get("DT_FLAGS", 0) & 4), "text relocations: the loader would write the text segment"
    facts.update(first_segment_end=hex(SEG0_END), zero_bytes_end=hex(ZERO_END), tail_cave_bytes=CAVE_END - CAVE, mapping_bytes=hex(CAVE_END),
                 second_segment_file_offset=hex(seg1["p_offset"]), second_segment_address=hex(seg1["p_vaddr"]))
    # the hook branch and every call reach
    assert abs(CAVE - HOOK1) < 1 << 27 and all(abs(v - CAVE) < 1 << 27 for v in SYMS.values())
    # coprocessor: the fit-mode function, the picture-ratio function and the frame tables are the A7S III's (build/build_lcd_a1.py asserts more)
    assert CP[FIT_FN - B:FIT_FN - B + 0x94] == CP3[0x1E4C28 - B:0x1E4C28 - B + 0x94] and CP.count(CP[FIT_FN - B:FIT_FN - B + 0x50]) == 1
    assert u32(FIT) == 3 and u32(FIT - 4) == 3, "a 16:9 picture is not letterboxed on 4:3 and 3:2 panels in the stock table"
    assert CP[RATIO_FN - B:RATIO_FN - B + 0x114] == CP3[0x1E4F64 - B:0x1E4F64 - B + 0x114], "the picture-ratio function is not the A7S III's"
    assert (u32(CONST), u32(CONST + 4)) == BWORDS[STOCK] and CP.count(bytes.fromhex("4ff0090e08bf1020")) == 1
    for t, t3 in zip(TABLES, (0xD4D744, 0xD4D7BC, 0xD4D834)):
        assert CP[t - B:t - B + 0x78] == CP3[t3 - B:t3 - B + 0x78]
    assert all(CP.count(CP[t - B:t - B + 0x78]) == 3 for t in TABLES)        # the three tables are equal and nowhere else
    for e, row in ENTRY_ROWS:
        assert (u32(e), u32(e + 4)) == RECTS[row][STOCK], hex(e)
    assert sorted(c for v, c, _ in find_movw.pairs(CP, TABLES[0], TABLES[2] + 0x78)) == list(WIDGET_LOADS)
    facts["frame_widget_table_loads"] = [hex(a) for a in WIDGET_LOADS]
    # the rectangles of rows 0 / 2 against what the function gives on 800x600 (and 640x480), of row 1 on 720x480 and 1024x682
    for k, (n, d) in enumerate(RATIOS):
        for (w, h), want in (((800, 600), RECT43_T[k]), ((640, 480), RECT43_T[k]), ((720, 480), RECT32_T[k]), ((1024, 682), RECT32_T[k])):
            if want is RECT32_T[k] and k == 0:
                continue                                  # a 3:2 panel's 3:2 state is the fill word, not the constants
            y, hh = letterbox(w, h, n, d)
            got = (0, y * 480 / h, 640, hh * 480 / h)
            assert all(abs(a - b) <= 2.5 for a, b in zip(got, want)), ((n, d), (w, h), got, want)
    return facts


# ---------------------------------------------------------------------------------------------------------------------------- emulation
class Emu:
    MAPVA = 0x62000000

    def __init__(self, img, code, cp, sysmode, fail=None):
        self.mu = mu = U.Uc(U.UC_ARCH_ARM64, U.UC_MODE_ARM)
        for a in sorted({HOOK1 & ~0xFFF, CAVE & ~0xFFF} | {v & ~0xFFF for v in SYMS.values()}):     # only the pages the test touches
            mu.mem_map(a, 0x1000)
            mu.mem_write(a, img[a:a + 0x1000])
        mu.mem_write(CAVE, code)
        mu.mem_map(0x60000000, 0x10000)                       # the model's system mode
        mu.mem_write(0x60000000, struct.pack("<I", sysmode))
        mu.mem_map(0x61000000, 0x1000)
        mu.mem_map(self.MAPVA, 0x2000)
        mu.mem_map(0x70000000, 0x100000)
        self.cp = {k: bytearray(v) for k, v in cp.items()}
        self.phys, self.calls, self.fail, self.fds, self.maps = 0x4C0001000, [], fail or {}, set(), []
        mu.hook_add(U.UC_HOOK_CODE, self.code_hook)
        mu.hook_add(U.UC_HOOK_INTR, self.svc)

    def r(self, n):
        return self.mu.reg_read(getattr(A, "UC_ARM64_REG_X%d" % n))

    def ret(self, v=None):
        if v is not None:
            self.mu.reg_write(A.UC_ARM64_REG_X0, v & 0xFFFFFFFFFFFFFFFF)
        self.mu.reg_write(A.UC_ARM64_REG_PC, self.r(30))

    def cstr(self, a):
        b = bytes(self.mu.mem_read(a, 64))
        return b[:b.index(0)].decode()

    def code_hook(self, mu, addr, size, _):
        if addr == SYMS["appfw_dlsym"]:
            name = self.cstr(self.r(1))
            want = {"_Z9dmm_allocjPj": 0x61000000, "_Z8dmm_freej": 0x61000010, "sen_dma_transfer": 0x61000020}
            self.calls.append(("dlsym", self.r(0), name))
            self.ret(0 if self.fail.get("dlsym") == name else want.get(name, 0))
        elif addr == SYMS["appfw_system_mode"]:
            self.calls.append(("mode",))
            self.ret(0x60000000)
        elif addr == SYMS["appfw_vdf_layout"]:
            self.calls.append(("layout", bytes(mu.mem_read(self.r(0), 48)), bytes(mu.mem_read(self.r(1), 16))))
            self.ret()
        elif addr == 0x61000000:
            self.calls.append(("alloc", self.r(0)))
            mu.mem_write(self.r(1), struct.pack("<I", 0x77))
            self.ret(0 if self.fail.get("alloc") else self.phys)
        elif addr == 0x61000010:
            self.calls.append(("free", self.r(0)))
            self.ret(0)
        elif addr == 0x61000020:
            d, src, dst, n = self.r(0) & 0xFFFFFFFF, self.r(1), self.r(2), self.r(3) & 0xFFFFFFFF
            self.calls.append(("xfer", d, src, dst, n))
            if self.fail.get("xfer") == (d, src if d == 0 else dst):
                return self.ret(1)
            va = lambda phys: self.MAPVA + (phys & 0xFFF)
            if d == 0:
                assert dst == self.phys and n == 64 and src in self.cp, "a read that is not one listed 64-byte line: %#x" % src
                if not self.fail.get("noread"):
                    mu.mem_write(va(dst), bytes(self.cp[src]))
            else:
                assert src == self.phys and n == 64 and dst in self.cp, "a write that is not one listed 64-byte line: %#x" % dst
                if not self.fail.get("lost"):
                    self.cp[dst][:] = bytes(mu.mem_read(va(src), 64))
            self.ret(0)

    def svc(self, mu, intno, _):
        n = self.r(8)
        if n == 56:
            self.calls.append(("openat", self.cstr(self.r(1)), hex(self.r(2))))
            self.fds.add(9)
            mu.reg_write(A.UC_ARM64_REG_X0, 9)
        elif n == 222:
            self.calls.append(("mmap", self.r(1), self.r(2), self.r(3), self.r(4), self.r(5)))
            assert self.r(5) == self.phys & ~0xFFF and self.r(4) == 9
            self.maps.append(self.MAPVA)
            mu.reg_write(A.UC_ARM64_REG_X0, self.MAPVA)
        elif n == 215:
            self.calls.append(("munmap", self.r(0)))
            self.maps.remove(self.r(0))
            mu.reg_write(A.UC_ARM64_REG_X0, 0)
        elif n == 57:
            self.calls.append(("close", self.r(0)))
            self.fds.discard(self.r(0))
            mu.reg_write(A.UC_ARM64_REG_X0, 0)
        else:
            raise AssertionError("unexpected system call %d" % n)

    def press(self, event=TRIGGER):
        mu = self.mu
        sp, ev = 0x70080000, 0x70010000
        mu.mem_write(ev, struct.pack("<III", 0, 0, event))
        regs = {0: 0x1111, 1: ev, 2: 0x2222, 3: 0x3333, 19: 0x1919, 20: 0x2020, 21: 0x2121, 22: 0x2222, 23: 0x2323, 24: 0x2424, 25: 0x2525,
                26: 0x2626, 27: 0x2727, 28: 0x2828, 29: 0x2929, 30: 0x3030}
        for k, v in regs.items():
            mu.reg_write(getattr(A, "UC_ARM64_REG_X%d" % k), v)
        mu.reg_write(A.UC_ARM64_REG_SP, sp)
        mu.emu_start(HOOK1, BACK1, count=80000)
        got = {k: self.r(k) for k in regs}
        return (mu.reg_read(A.UC_ARM64_REG_PC) == BACK1 and mu.reg_read(A.UC_ARM64_REG_SP) == sp - 0x480 and got == regs,
                struct.unpack("<I", mu.mem_read(ev + 8, 4))[0])

    def word(self, addr):
        return struct.unpack_from("<I", self.cp[line_of(addr)], addr - line_of(addr))[0]

    def picture(self):
        """Index of the state the constants are in (0..3 the cycle, 4 stock), or the raw words."""
        w = (self.word(CONST), self.word(CONST + 4))
        return BWORDS.index(w) if w in BWORDS else w

    def fit(self):
        return self.word(FIT)

    def entries(self):
        return [(self.word(a), self.word(a + 4)) for a in ENTRIES]

    def n(self, kind, direction=None):
        return sum(1 for c in self.calls if c[0] == kind and (direction is None or c[1] == direction))


def want_entries(k):
    """The nine entries in state k (4 = stock)."""
    return [RECTS[row][k] for _, row in ENTRY_ROWS]


def cp_model(bstate=0, fit=None, rects=None):
    """The coprocessor lines from the 4.00 image with the constants, the 3:2 panel's fit word and the nine table entries set. The default
    is state `bstate` with everything in step (bstate 4 = the stock image); rects: one candidate index per entry."""
    cp = {ln: bytearray(CP[ln - B:ln - B + 64]) for ln in LINE_SET}
    put = lambda a, v: struct.pack_into("<I", cp[line_of(a)], a - line_of(a), v)
    put(CONST, BWORDS[bstate][0]), put(CONST + 4, BWORDS[bstate][1])
    put(FIT, (FITS + (3,))[bstate] if fit is None else fit)
    for (a, row), k in zip(ENTRY_ROWS, rects if rects is not None else [bstate] * NE):
        put(a, RECTS[row][k][0]), put(a + 4, RECTS[row][k][1])
    return cp


def rest_same(e):
    """Every byte of the lines that is not a site word still holds the image's value."""
    for line, b in e.cp.items():
        for off in range(0, 64, 4):
            if line + off not in SITE_WORDS and bytes(b[off:off + 4]) != CP[line + off - B:line + off - B + 4]:
                return False
    return True


def tests(img, code, hook):
    out, fails = [], []

    def case(label, cond, detail=None):
        out.append({"case": label, "ok": bool(cond), **({"detail": detail} if detail else {})})
        if not cond:
            fails.append(label)

    img = bytearray(img)
    img[HOOK1:HOOK1 + 4] = hook
    img = bytes(img)
    new = lambda cp=None, mode=3, fail=None: Emu(img, code, cp or cp_model(), mode, fail)
    released = lambda f: not f.maps and not f.fds and f.n("alloc") == f.n("free")
    bline, aline = line_of(CONST), line_of(FIT)
    order = " -> ".join(NAMES[(k + 1) % N] for k in range(N + 1))
    in_line = lambda ln: [k for k, e in enumerate(ENTRIES) if ln in (line_of(e), line_of(e + 4))]
    sp = SPLIT[0]

    e = new()                                                 # the state of both word steps (lcdratio32_a1_v1 + lcdfill_a1_v1): 3:2 everywhere
    seq = []
    for k in range(N + 1):
        okregs, ev = e.press()
        seq.append((okregs, hex(ev), e.picture(), e.entries(), e.n("layout"), rest_same(e), e.fit()))
    case("%d C3 presses in movie mode from 3:2 step %s: the constants as designed, one layout call each, event swallowed" % (N + 1, order),
         all(s[0] and s[1] == hex(NOOP) and s[2] == (k + 1) % N and s[4] == k + 1 for k, s in enumerate(seq)), [list(map(str, s)) for s in seq])
    case("the same presses: the nine table entries (rows 0, 1, 2 of three tables; one across two lines) hold the rectangle of each state, the 3:2 panel's "
         "fit word is 0 in 3:2 and 3 in the others, and no other byte of the lines changes",
         all(s[3] == want_entries((k + 1) % N) and s[5] and s[6] == FITS[(k + 1) % N] for k, s in enumerate(seq)))
    case("the 2.25:1 state: constants `moveq.w lr,#4` / `it eq; moveq r0,#9` (height = width x 4/9), rectangles (0, 98, 640, 284) on a 4:3 and (0, 80, 640, 320) on a 3:2 panel",
         seq[1][2] == 2 and seq[1][3] == want_entries(2) and RECT43_T[2] == (0, 98, 640, 284) and RECT32_T[2] == (0, 80, 640, 320) and BWORDS[2] == (0x0E04F04F, 0x2009BF08))
    case("every buffer unmapped, every descriptor closed, every buffer freed, /dev/mem opened O_RDWR|O_SYNC",
         released(e) and e.n("alloc") == N + 1 and all(c[2] == "0x101002" and c[1] == "/dev/mem" for c in e.calls if c[0] == "openat"))
    case("the layout request is case 0 (in and out all zero)", all(c[1] == bytes(48) and c[2] == bytes(16) for c in e.calls if c[0] == "layout"))
    case("dlsym is asked for the three libsencore names with RTLD_DEFAULT",
         {(c[1], c[2]) for c in e.calls if c[0] == "dlsym"} == {(0, "_Z9dmm_allocjPj"), (0, "_Z8dmm_freej"), (0, "sen_dma_transfer")})
    case("every transfer is one of the %d listed 64-byte lines (the model refuses any other), and each of them is written" % len(LINE_SET),
         e.n("xfer") > 0 and {c[3] for c in e.calls if c[0] == "xfer" and c[1] == 1} == set(LINE_SET), {"transfers_per_press": e.n("xfer") // (N + 1)})
    f = new(cp_model(bstate=STOCK))                           # the stock image: no screen step applied
    okregs, ev = f.press()
    case("from the stock image (9/16, fit word 3, stock tables): one press goes to 3:2: constants 2/3, fit word 0, all nine entries, one layout call",
         okregs and ev == NOOP and f.picture() == 0 and f.fit() == 0 and f.entries() == want_entries(0) and f.n("layout") == 1 and rest_same(f))
    f = new(cp_model(bstate=0, fit=3, rects=[0 if row != 1 else STOCK for _, row in ENTRY_ROWS]))      # lcdratio32_a1_v1 alone
    okregs, ev = f.press()
    case("after lcdratio32_a1_v1 alone (constants 2/3, rows 0 and 2 at 3:2; fit word and row 1 stock): one press goes to 2:1 with everything in step",
         okregs and f.picture() == 1 and f.fit() == 3 and f.entries() == want_entries(1) and f.n("layout") == 1 and rest_same(f))
    f = new(cp_model(bstate=STOCK, fit=0, rects=[STOCK if row != 1 else 0 for _, row in ENTRY_ROWS]))  # lcdfill_a1_v1 alone
    okregs, ev = f.press()
    case("after lcdfill_a1_v1 alone (fit word 0, row 1 at the whole panel; constants and rows 0 and 2 stock): one press goes to 3:2 with everything in step",
         okregs and f.picture() == 0 and f.fit() == 0 and f.entries() == want_entries(0) and f.n("layout") == 1 and rest_same(f))
    for k in range(N):                                         # any start state: the state is read from the coprocessor
        f = new(cp_model(bstate=k))
        okregs, ev = f.press()
        nx = (k + 1) % N
        case("starting in state %s: one press goes to %s" % (NAMES[k], NAMES[nx]),
             okregs and f.picture() == nx and f.fit() == FITS[nx] and f.entries() == want_entries(nx) and rest_same(f))
    for label, mode in (("stills (2)", 2), ("playback (4)", 4), ("mode 0", 0), ("mode 1", 1)):
        f = new(mode=mode)
        okregs, ev = f.press()
        case("C3 in %s: event untouched, only the mode read, nothing else called, nothing read or written" % label,
             okregs and ev == TRIGGER and [c[0] for c in f.calls] == ["mode"] and f.picture() == 0 and f.entries() == want_entries(0))
    for ev_id in (0x2150000, 0x2150001, 0x2150002, 0x2150003, 0x2150004, 0x2150005, 0x2150007, 0x2150008, 0x2150009, 0x215000C, 0x2150106,
                  0x3150006, 0x216003E, 0x20F00BE, NOOP, 0):
        f = new()
        okregs, ev = f.press(ev_id)
        case("event %#x in movie mode: untouched, nothing called" % ev_id, okregs and ev == ev_id and not f.calls)
    for label, fail in (("dlsym finds no sen_dma_transfer", {"dlsym": "sen_dma_transfer"}), ("dlsym finds no dmm_alloc", {"dlsym": "_Z9dmm_allocjPj"}),
                        ("dmm_alloc fails", {"alloc": 1}),
                        ("the read of the constants' line fails", {"xfer": (0, bline)}), ("the write of the constants' line fails", {"xfer": (1, bline)}),
                        ("a write is lost (read-back differs)", {"lost": 1}), ("a read moves nothing (the fill stays)", {"noread": 1})):
        f = new(fail=fail)
        okregs, ev = f.press()
        freed = f.n("free") == (0 if fail.get("alloc") or fail.get("dlsym") else 1)      # a buffer that was never given is not freed
        case(label + ": swallowed, picture unchanged, fit word and tables unchanged, no layout call, everything released",
             okregs and ev == NOOP and f.picture() == 0 and f.fit() == 0 and f.entries() == want_entries(0) and not f.n("layout") and not f.maps and not f.fds and freed)
    for g in LINES[0][2]:
        cp = cp_model()
        a = CONST + 4 * g
        cp[line_of(a)][a - line_of(a)] ^= 1
        f = new(cp)
        before = {k: bytes(v) for k, v in f.cp.items()}
        okregs, ev = f.press()
        case("the guard word %+d beside the constants not as expected: nothing written anywhere, no layout call" % g,
             okregs and ev == NOOP and {k: bytes(v) for k, v in f.cp.items()} == before and not f.n("xfer", 1) and not f.n("layout"))
    cp = cp_model()
    struct.pack_into("<I", cp[bline], CONST - bline, 0x0E07F04F)       # a numerator that is none of the listed pairs
    f = new(cp)
    okregs, ev = f.press()
    case("constants that are none of the %d known pairs: nothing written, no layout call" % (N + 1), okregs and ev == NOOP and not f.n("xfer", 1) and not f.n("layout"))
    # line A (the 3:2 panel's fit word) is best effort: the picture and the tables do not wait for it
    for g in LINES[1][2]:
        cp = cp_model()
        a = FIT + 4 * g
        cp[line_of(a)][a - line_of(a)] ^= 1
        f = new(cp)
        okregs, ev = f.press()
        case("the guard word %+d beside the fit word not as expected: the fit word is left alone, constants and all nine entries written, one layout call" % g,
             okregs and ev == NOOP and f.picture() == 1 and f.fit() == 0 and f.entries() == want_entries(1) and f.n("layout") == 1
             and not any(c[0] == "xfer" and c[1] == 1 and c[3] == aline for c in f.calls))
    f = new(cp_model(fit=2))
    okregs, ev = f.press()
    case("a fit word that is neither 0 nor 3: left alone, constants and all nine entries written, one layout call",
         okregs and f.picture() == 1 and f.fit() == 2 and f.entries() == want_entries(1) and f.n("layout") == 1)
    for label, fail in (("the read of the fit word's line fails", {"xfer": (0, aline)}), ("the write of the fit word's line fails", {"xfer": (1, aline)})):
        f = new(fail=fail)
        okregs, ev = f.press()
        case(label + ": the fit word unchanged, constants and all nine entries written, one layout call, everything released",
             okregs and f.picture() == 1 and f.fit() == 0 and f.entries() == want_entries(1) and f.n("layout") == 1 and released(f) and f.n("alloc") == 1)
    for k in range(N):                                         # fit word and constants disagreeing at the start: the constants are the state
        f = new(cp_model(bstate=k, fit=3 - FITS[k]))
        okregs, ev = f.press()
        nx = (k + 1) % N
        case("constants of state %s with the other fit word (%d): one press goes to %s with the fit word put right (%d)" % (NAMES[k], 3 - FITS[k], NAMES[nx], FITS[nx]),
             okregs and f.picture() == nx and f.fit() == FITS[nx] and f.entries() == want_entries(nx))
    f = new(cp_model(bstate=0, rects=[STOCK] * NE))            # the constants at 3:2 but the tables stock
    okregs, ev = f.press()
    case("with the 3:2 constants but stock tables: one press writes the 2:1 rectangles into all nine", okregs and f.picture() == 1 and f.entries() == want_entries(1) and rest_same(f))
    f = new(cp_model(bstate=1, rects=[3, 3, 0, 1, 2, STOCK, 0, 2, 3]))   # entries left in other states: any known rectangle is accepted
    okregs, ev = f.press()
    case("table entries holding other known rectangles: one press from 2:1 writes the 2.25:1 rectangles into all nine", okregs and f.picture() == 2 and f.entries() == want_entries(2))
    bad, ng = [], 0
    for name, addr, guards, _, _, idx in LINES[2:]:
        for g in guards:
            ng += 1
            cp = cp_model()
            a = addr + 4 * g
            cp[line_of(a)][a - line_of(a)] ^= 1
            f = new(cp)
            okregs, ev = f.press()
            ent, w0, w1 = f.entries(), want_entries(0), want_entries(1)
            if not (okregs and f.picture() == 1 and f.fit() == 3 and ent[idx] == w0[idx] and all(v == w1[j] for j, v in enumerate(ent) if j != idx) and f.n("layout") == 1):
                bad.append("%s %+d" % (name, g))
    case("a guard of any one table line not as expected (%d cases, both halves of the split entry among them): that entry untouched (both halves), the other "
         "eight written, picture changed, one layout call" % ng, not bad, bad or None)
    for idx, off, label in [(k, 2, "%d (y)" % k) for k in range(NE)] + [(sp, 6, "%d (h, the second half of the split entry)" % sp)]:
        cp = cp_model()
        a = ENTRIES[idx] + off
        cp[line_of(a)][a - line_of(a)] = 77                   # an entry that is none of the known rectangles
        f = new(cp)
        was = (f.word(ENTRIES[idx]), f.word(ENTRIES[idx] + 4))
        okregs, ev = f.press()
        w1 = want_entries(1)
        case("table entry %s holds no known rectangle: that entry is left alone (both halves), the rest as designed" % label,
             okregs and f.picture() == 1 and f.entries()[idx] == was and all(v == w1[j] for j, v in enumerate(f.entries()) if j != idx) and f.n("layout") == 1)
    for ln in sorted({line_of(a) for _, a, _, _, _, i in LINES[2:]}):
        f = new(fail={"xfer": (0, ln)})
        okregs, ev = f.press()
        w0, w1 = want_entries(0), want_entries(1)
        case("the read of table line %#x fails: picture changed and layout requested all the same, its entr%s %s unchanged (both halves of a split one), the others "
             "written, everything released" % (ln, "y" if len(in_line(ln)) == 1 else "ies", in_line(ln)),
             okregs and f.picture() == 1 and f.entries() == [w0[j] if j in in_line(ln) else w1[j] for j in range(NE)] and f.n("layout") == 1 and released(f) and f.n("alloc") == 1)
    for ln in sorted({line_of(a) for _, a, _, _, _, i in LINES[2:]}):
        f = new(fail={"xfer": (1, ln)})
        okregs, ev = f.press()
        w0, w1 = want_entries(0), want_entries(1)
        want = [w0[j] if j in in_line(ln) else w1[j] for j in range(NE)]
        half = ln == line_of(ENTRIES[sp] + 4)
        if half:                                              # the one window that is not all-or-nothing (as lcdcycle_s3_v1, lcdcycle_a1m2_v1)
            want[sp] = (w1[sp][0], w0[sp][1])
        case("the write of table line %#x fails: picture changed, layout requested, its entr%s %s unchanged%s, the others written, everything released"
             % (ln, "y" if len(in_line(ln)) == 1 else "ies", in_line(ln),
                " except the split entry, whose first half was already written (x, y new; w, h old): its frames hidden in that state, the next press repairs it" if half else ""),
             okregs and f.picture() == 1 and f.entries() == want and f.n("layout") == 1 and released(f))
    f = new(fail={"xfer": (1, line_of(ENTRIES[sp] + 4))})
    f.press()
    f.fail = {}
    okregs, ev = f.press()
    case("after that half-written split entry, the next press repairs it (each half holds a known value, and the two halves are matched one by one)",
         okregs and f.picture() == 2 and f.entries() == want_entries(2))
    return out, fails


def main():
    img = locate_file.locate(BUILD, "appFw.so").read_bytes()
    img4 = locate_file.locate("a7iv_602", "appFw.so").read_bytes()
    facts = check_files(img, img4)
    words, rows = pool()
    (SRC.parent / "pool.h").write_text(pool_h(words, rows), encoding="utf8", newline="\n")
    code, stub, step, old, hook = build()
    assert img[HOOK1:HOOK1 + 4] == old
    res, fails = tests(img, code, hook)
    for r in res:
        print(("PASS  " if r["ok"] else "FAIL  ") + r["case"])
    if fails:
        raise SystemExit("%d emulated case(s) failed" % len(fails))
    patches = []
    for k in range(0, len(code), 16):
        chunk, was = code[k:k + 16], img[CAVE + k:CAVE + k + 16]
        assert len(chunk) == 16 and CAVE + k >= SEG0_END
        if chunk == was:                                        # padding over bytes that are already zero
            continue
        zero = CAVE + k + 16 <= ZERO_END
        assert not zero or not any(was)
        patches.append({"binary": "appFw.so", "kind": "cave", "file_off": hex(CAVE + k), "va": hex(CAVE + k), "old": was.hex(), "new": chunk.hex(), "code": True,
                        "note": "cave bytes %#x-%#x%s" % (CAVE + k, CAVE + k + len(chunk), " (zero in the file)" if zero else
                                                          " (past the zero bytes: the old bytes are the page's copy of the second segment's first file bytes)")})
    patches.append({"binary": "appFw.so", "kind": "hook", "file_off": hex(HOOK1), "va": hex(HOOK1), "old": old.hex(), "new": hook.hex(), "code": True,
                    "note": "process_input_event: `%s` -> `b %#x` (the stub does it)" % (HOOK1_OLD, CAVE)})
    lb = lambda w, h, k: letterbox(w, h, *RATIOS[k])
    design = {"design": "lcdcycle_a1_v1",
              "title": "A1 4.00: C3 steps the rear-screen and viewfinder preview 3:2 -> 2:1 -> 2.25:1 -> 2.4:1 in movie mode and keeps the focus frames: the "
                       "picture-ratio constants, the 3:2 panel's fit word and the frame widgets' expected rectangle, written from appFw",
              "generated_by": "build/build_lcdcycle_a1.py", "library": "appFw.so", "artifact_sha256": {"appFw.so": hashlib.sha256(img).hexdigest()},
              "coprocessor_image_sha256": hashlib.sha256(CP).hexdigest(), "build": BUILD,
              "ported_from": "lcdcycle_s3_v3 (A7S III 5.01; v2 works on that camera, 2026-11-22; the same routine works on the FX3): states = the picture-ratio "
                             "constants. Added for a 3:2 rear panel, from lcdcycle_a1m2_v1 / lcdcycle_v7 (A7 IV; works there, F969): the fit word line and the "
                             "tables' row 1, with the split-entry rule of lcdcycle_s3_v1",
              "write_order": "the patches in the listed order to apply (cave, then the hook); the reverse order to put back",
              "trigger": hex(TRIGGER), "triggers": {hex(TRIGGER): "EVENT_INPUT_KEY_TACT_CUSTOM3_ON (C3, as on the A7 IV / A7S III)"},
              "ignored_event": hex(NOOP), "calls": {k: hex(v) for k, v in SYMS.items()},
              "cave": {"from": hex(CAVE), "bytes": len(code), "zero_bytes_end": hex(ZERO_END), "page_end": hex(CAVE_END), "inside_zero_bytes": CAVE + len(code) <= ZERO_END,
                       "region": "first segment's last page, after the segment's file bytes", "region_end": hex(CAVE_END),
                       "segment_end": facts["first_segment_end"], "mapping_bytes": facts["mapping_bytes"], "available_bytes": facts["tail_cave_bytes"],
                       "second_segment_file_offset": facts["second_segment_file_offset"], "second_segment_address": facts["second_segment_address"],
                       "old_bytes": "zero up to %#x (the gap between the two segments in the file); from there the file bytes of the second segment's start "
                                    "(.init_array ...), which the program addresses only at file offset + 0x10000 through that segment's own rw mapping. The same "
                                    "kind of cave as the A7S III's lcdcycle_s3 (runs on that camera), not a wholly zero one" % ZERO_END,
                       "mapping": "PT_LOAD 0: offset 0, address 0, file size = memory size %#x, r-x, so the loader maps the file's pages 0..%#x there; "
                                  "inferred from the ELF header (on the A7S III the tester's dump showed the r-xp mapping of the same layout ending at the page "
                                  "end). Not seen on an A1" % (SEG0_END, CAVE_END)},
              "step_routine": "build/lcdcycle_a1/step.c at %#x (%d bytes)" % (STEP_AT, len(step)), "stub_bytes": len(stub),
              "lines": [{"name": n, "line": hex(l), "first_site_word": hex(l + 4 * b), "words": nw, "guards": ng, "candidates": nc} for n, l, b, ng, nc, nw, _, _ in rows],
              "cycle": NAMES[:N],
              "states": {NAMES[k]: {"for": LENS[k], "height": "width x %d/%d" % RATIOS[k], "constants": [hex(x) for x in BWORDS[k]],
                                    "fit_word_3x2_panel": hex((FITS + (3,))[k]),
                                    "frame_rectangle": list(RECT43_T[k]), "frame_rectangle_3x2_panel": list(RECT32_T[k]),
                                    "on_an_800x600_panel": "%d rows from row %d, %.3f : 1" % (lb(800, 600, k)[1], lb(800, 600, k)[0], 800 / lb(800, 600, k)[1])}
                         for k in range(N + 1)},
              "frame_rectangles": {"entries": [hex(a) for a in ENTRIES], "rows": [row for _, row in ENTRY_ROWS],
                                   "note": "{x, y, w, h} u16 in a 640x480 grid, column 3 (16:9 picture) of the three tables; rows 0 (rear output, 4:3 panel) and 2 "
                                           "(viewfinder) take frame_rectangle, row 1 (rear output, 3:2 panel) frame_rectangle_3x2_panel; the widgets accept 5 units "
                                           "either way. The entry 0xd8b8fc (row 1 of the second table) lies across two 64-byte lines: both halves or neither. "
                                           "build/emu_lcd_a1.py runs the A1's own picture-ratio function with each state's words and its frame check 0x128530 "
                                           "against these entries"},
              "checked_in_files": {"system_mode_field": facts["system_mode_field"], "dlsym_got": facts["dlsym_got"], "frame_widget_table_loads": facts["frame_widget_table_loads"],
                                   "event_read": hex(EVENT_READ), "vdf_layout_lock_id": hex(LOCK_ID), "vdf_layout_detail": hex(VDF_DETAIL),
                                   "event_records": {hex(k): [hex(v[0]), v[1]] for k, v in EVENT_RECORDS.items()}},
              "goes_with": ["an A1 open-gate state whose live view is a 16:9 frame holding the whole 3:2 area (as the A7S III's)",
                            "lcdratio32_a1_v1 and / or lcdfill_a1_v1 (they set the 3:2 state without a press; without them the first press does)"],
              "not_checked": ["on a camera: nothing of this design has run on an A1",
                              "that the key labelled C3 sends 0x2150006 (the name record and id are the A7 IV's and the A7S III's, where C3 = 0x2150006 was seen on "
                              "the cameras; the A1's table has CUSTOM, CUSTOM2, CUSTOM3, CUSTOM5 and CUSTOM6 and the body has C1-C4)",
                              "that system mode 3 is movie on this camera (the accessor is found by call position; its field offset differs from the A7 IV's)",
                              "that dlsym(RTLD_DEFAULT) finds libsencore's three functions in im.elf (the names are exported by this build's libsencore.so)",
                              "that the r-x mapping of appFw.so holds the cave's page whole on an A1 (ELF header; seen on the A7S III)",
                              "the panel-type bytes 0x1585f60 / 0x1586090 and which table row the rear panel's widgets use (all three rows are kept in step)",
                              "the remote-send (0x128d50) and tracking (0x1296f8) widgets' checks were not emulated (same tables and rectangles)",
                              "that the picture-ratio flag (bit 0 of its fourth argument; 1 selects 100/235) is 0 in the open-gate state, as on the A7S III",
                              "the time a press takes: %d coprocessor transfers of 64 bytes (lcdcycle_s3_v3: 22)" % next(c["detail"]["transfers_per_press"] for c in res if c.get("detail") and "transfers_per_press" in c["detail"])],
              "note": "put back (level 20) removes the code; the coprocessor words stay in the state last chosen until the camera clears its RAM. In movie mode the "
                      "C3 key's assigned function no longer runs (the press is turned into the ignored event EVENT_FUNC_CUSTOM_NOT_SET_ON); in stills and "
                      "playback C3 is normal. C3's release and repeat events (0x2150007 / 0x2150008) are not touched",
              "patches": patches}
    out = ROOT / "modding/designs/lcdcycle_a1_v1.json"
    out.write_text(json.dumps(design, indent=1) + "\n", encoding="utf8", newline="\n")
    (ROOT / "evidence/a1/screen").mkdir(parents=True, exist_ok=True)
    (ROOT / "evidence/a1/screen/lcdcycle_a1_v1_emu.json").write_text(json.dumps({"generated_by": "build/build_lcdcycle_a1.py", "cases": res, "cave_bytes": len(code),
                                                                                 "appFw_sha256": hashlib.sha256(img).hexdigest(), "cpapp_sha256": hashlib.sha256(CP).hexdigest()},
                                                                                indent=1) + "\n", encoding="utf8", newline="\n")
    print("cave %d bytes from %#x (stub %d, lcd_step %d at %#x); ends at %#x of %#x, zero bytes end at %#x; %d patch entries; %d cases pass; design sha256 %s"
          % (len(code), CAVE, len(stub), len(step), STEP_AT, CAVE + len(code), CAVE_END, ZERO_END, len(patches), len(res), hashlib.sha256(out.read_bytes()).hexdigest()))
    for k in range(N + 1):
        y, h = lb(800, 600, k)
        print("   %-13s width x %d/%d: on 800x600, rows %d to %d (%d high) = %.3f : 1   frame rectangles %s (4:3) %s (3:2)" % (NAMES[k], *RATIOS[k], y, y + h, h, 800 / h, RECT43_T[k], RECT32_T[k]))


if __name__ == "__main__":
    main()
