# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00 (a1_400) coprocessor RAM words of the open-gate kit's memory/size side (A1 port, 2026-11-28).

  C:/Python313/python.exe -B build/build_ram_words_a1.py
        writes modding/designs/outsz2560_a1_v1.json (+ _pokes_ram.txt), evidence/a1/dmm/raw_write_buffer_a1.json and
        evidence/a1/dmm/size_table_a1.json
  C:/Python313/python.exe -B build/build_ram_words_a1.py --dmmwb ROWS --pitch BYTES [--name dmmwb_a1_v1] [--write] [--force]
        a taller movie raw write buffer (memory id 0x43e) for a first stage of ROWS rows of BYTES per line: checked in the A1's own DMM
        allocator; writes modding/designs/<name>.json only with --write. Refuses when the stock unit already holds the stage (not needed)
        unless --force, and when the size does not fit the layouts in place.
  C:/Python313/python.exe -B build/build_ram_words_a1.py --fehold
        prints why there is no fehold_a1_v1 (the code it would change is not in this build) and writes nothing.

A parameterised copy of build/build_ram_words_a1m2.py. The A1's code on this side is NOT the A1 II's generation: every address below was
found by matching the A7S III's / A7 IV's functions (the older generation the A1 belongs to) and then read on the A1's own image.

1. Output size `outsz2560_a1_v1` (the A7 IV's working outsz2560_v1; closest relative: the A7S III's outsz2560_s3_v1, RAM 0x13ec2e4):
  - The movie size table is filled at run time by 0x4224d4 = the A7S III's 0x40af34 relinked (match_thumb exact, one hit; match_seed 130
    votes; diff_consts 290 of 294 aligned: relocated targets, base 0x13ec260 -> 0x14b76c8, and `movs r0, #1` where the A7S III has #0 at
    0x42252a), 904 bytes to the next function 0x42285c. The A1 II's 0x501834 (the FX2's form) has no counterpart here (match_thumb: no
    hit; match_seed: 3 votes). build/emu_size_table.py a1_400 runs it alone: table at base + 0x4c = 0x14b7714, its 16 entries equal the
    A7S III's (asserted): 7680 x 4320 class with memory ids 0x49e / 0x43f, 3840 x 2160 entries 0x43e / 0x2d9 at 0x14b7744 / 0x14b774c.
  - The reader is the resize set-up 0x43d85c (= A7 IV 0x4455a4, match_seed 90 votes, diff_consts 327 of 356 aligned; one caller,
    0x44205c): its tbh at 0x43d922 on the request's size class [r6 + 0x74] (bound 12) loads base + 0x84 = 0x14b774c in case 3. Decoded
    from the file below; cases 1..11 pick the same entries as the A7S III's switch (0x426812) and the A7 IV's (0x44566a).
  - The output buffer of that entry, memory id 0x2d9, is 11 units of 13,271,040 bytes on the A1 (as the A1 II; 9 on the A7 IV); a
    3840 x 2560 picture at format code 2 (x 1.25 bytes per pixel, read on the A7 IV camera; the A1's picture-bytes function 0x43cb10 =
    A7 IV 0x444814, match_thumb exact) is 12,288,000 bytes. At code 3 it would be 14,745,600 and would not fit.
  Guards: the entry before (3840, 2160, memory id 0x43e) and this entry's memory id (0x2d9). Old/new/guard bytes equal the A7 IV's,
  A7S III's and A1 II's designs (asserted).

2. Movie raw write buffer (memory id 0x43e, DMM key 0x57f): NOT a size problem for the full-height 2x2 stage, at any line the port can
   have.
  - A1 units: SIX of 26,214,400 bytes (25 MiB; the A1 II has seven of 21,410,048), in two layouts of a 106,954,752-byte parent (key
    0x38): group 0x89 (two 0x635 of 13,271,040 + three 0x57f) and group 0x8b (three 0x57f + 0x6b3 of 19,009,536), both limit 1. The 8K
    buffer id 0x49e (key 0x616) is two units of 42,440,704 = 8704 x 4876 in group 0x8a (8K records 0xbfb814 / 0xbfc3cc: stage 4876
    rows, half width 4364).
  - The refusal check is the A7 IV's: port set-up 0x24c784 (= A1 II 0x26b9a0, match_thumb exact, 112 votes; text 'CamCore: AIF%d
    out[0x%x] > memsize[0x%x]' at 0xe04a61), out = ((skip + 1) x (rows - 1) + 1) x line bytes, refused when out > the extent; called
    only by the wrapper 0x6d5dae (= A7 IV 0x6cef98, match_thumb exact), which takes the line bytes from 0x24ca60(format, width): format
    0 and 8 and 13..16 x 2, 1..3 x 0.5, 4..6 x 1, 7 x 1.5 (width rounded up to 16), 9 x 2.5, 10 x 3, 11 and 12 x 4; formats 0x10 and 6
    pack two lines. The raw format of the 4K records was not traced (as on the A1 II); the stock stage itself rules out more than
    2 bytes per pixel (2446 rows x 4332 x 2.5 = 26,490,180 > the unit).
  - The record selector (build/emu_record_selector.py a1_400) gives 0x8c0 and 0x820 the pair 0xbfe6f4 / 0xbff2ac and 0x28c0 / 0x2820
    the pair 0xc0b9e4 / 0xc0c59c: stage 2446 rows (active 2430), half width 2220, the A1 II's values.
  - The design's first stage is 4332 x 2896 rows. Bytes: 4,320 per line (read-out width) 12,510,720; 4,440 (2 x half, the A7 IV rule
    and the line the A1 II analysis used) 12,858,240; 2 bytes per pixel of 4332: 25,090,944; 2 bytes per pixel of the 4,440 line:
    25,716,480; the view's stage memory width 4352 (0x6ccf8e: 4352 x 2446 stock, 4332 active): 12,603,392, at 2 bytes per pixel
    25,206,784. All <= 26,214,400: the stock unit holds the stage even at 2 bytes per pixel (3,025 rows of 8,664 bytes; the A1 II's
    21,410,048-byte unit holds only 2,471 such rows, candidate (c) of modding/A1M2_PORT.md section 6). No DMM step on this body.
    (The 8K stage, 8640 x 4876 in the same view block, sits in a 42,440,704-byte unit: about 1 byte per pixel there.)
  - `--dmmwb ROWS --pitch BYTES` is kept for a design with a longer line; the largest unit both layouts still take in place is computed
    from the layouts (group 0x89: 2 x 13,271,040 + 3 x S <= 106,954,752; group 0x8b: 3 x S + 19,009,536 <= 106,954,752).

3. fehold: the A1 II's fehold_a1m2_v1 changes a branch over the override call 0xbceed4 in its resize set-up 0x521438. The A1's resize
   set-up 0x43d85c has no such call (see build/emu_rcinput_a1.py): there is no fehold_a1_v1.
Design only; nothing has run on an A1.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import emu_dmm_server as E  # noqa: E402
import emu_size_table  # noqa: E402
import find_movw  # noqa: E402
import locate_file  # noqa: E402
import parse_dmmcfg as P  # noqa: E402

B = 0x108000
BUILD, NAME = "a1_400", "outsz2560_a1_v1"
IMG = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
SHA = hashlib.sha256(IMG).hexdigest()
SETUP, SETUP_BYTES, TABLE_BASE, TABLE_OFF = emu_size_table.CONSTS[BUILD]
RESIZE_SETUP, RESIZE_CALLER = 0x43D85C, 0x44205C
# (switch address of the tbh, its bound, the base register value, the offset case 3 loads)
READERS = {"a1_400": (0x43D922, 0xC, 0x14B76C8, 0x84), "a7s3_501": (0x426812, 0xC, 0x13EC260, 0x84), "a7iv_602": (0x44566A, 0xC, 0x143C734, 0x88)}
KEY, PARENT, OUT_ID, RAW_ID = 0x57F, 0x38, 0x2D9, 0x43E
RAW_GROUPS = (0x89, 0x8B)
RAW_LAYOUT = [0x89] * 3 + [0x8B] * 3
STOCK_UNIT = 26214400
STAGE_W, STAGE_ROWS = 4332, 2896                     # the sensor design's first stage (build/build_og_a1.py: 4332 x 2896, crop 4320 x 2880)
STAGE_MEM_W = 4352                                   # the stage's width as the view block of 0x6ccf8e gives it (4352 x 2446 stock, 4332 active)
EVID = ROOT / "evidence/a1/dmm"
MD = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)


def image(build):
    return IMG if build == BUILD else locate_file.locate(build, "cpapp-b.bin").read_bytes()


def case_load(build, case):
    """Decode the reader's tbh switch from the file: the address it jumps to for `case`, and the base and offset that case loads
    (None for a case that loads nothing from the table: the error case 0 and the cases past the last size class)."""
    sw, bound, base, _ = READERS[build]
    img = image(build)
    pre = list(MD.disasm(img[sw - 4 - B:sw + 4 - B], sw - 4))          # cmp r0, #bound (16-bit); bhi (16-bit); tbh
    assert [i.mnemonic for i in pre] == ["cmp", "bhi", "tbh"] and pre[0].op_str.endswith("#%#x" % bound), pre
    entries = struct.unpack_from("<%dH" % (bound + 1), img, sw + 4 - B)
    target = sw + 4 + 2 * entries[case]
    ins = list(MD.disasm(img[target - B:target + 12 - B], target))[:3]
    if [i.mnemonic for i in ins][:2] != ["movw", "movt"] or not ins[2].mnemonic.startswith("ldr"):
        return target, None, None
    lo, hi = int(ins[0].op_str.split("#")[1], 0), int(ins[1].op_str.split("#")[1], 0)
    if (hi << 16 | lo) != base:
        return target, None, None
    return target, base, int(ins[2].op_str.split("#")[1].rstrip("]"), 0)


def loads_of(base, off):
    """Every MOVW/MOVT build of `base` in the image followed within eight instructions by a load at [reg, #off]."""
    hits = []
    names = {"r9": "sb", "r10": "sl", "r11": "fp", "r12": "ip", "r13": "sp", "r14": "lr"}
    for val, addr, reg in find_movw.pairs(IMG, base, base + 1, code_end=B + len(IMG)):
        reg = str(reg)
        reg = names.get(reg, reg) if reg.startswith("r") else names.get("r%d" % int(reg), "r%d" % int(reg))
        for i in list(MD.disasm(IMG[addr - B:addr + 32 - B], addr))[:8]:
            if i.mnemonic.startswith("ldr") and i.op_str.endswith("[%s, #%#x]" % (reg, off)):
                hits.append(hex(i.address))
    return sorted(set(hits))


def code_facts():
    """What the header says about the code, asserted on the A1's image."""
    t = lambda a, n: [(i.address, i.mnemonic, i.op_str) for i in MD.disasm(IMG[a - B:a - B + n], a)]
    assert t(SETUP, 2)[0][1] == "push" and t(SETUP + SETUP_BYTES, 2)[0][1] == "push", "the size-table set-up's bounds"
    assert t(RESIZE_SETUP, 2)[0][1] == "push"
    assert t(0x43D91C, 10) == [(0x43D91C, "ldr", "r0, [r6, #0x74]"), (0x43D91E, "cmp", "r0, #0xc"), (0x43D920, "bhi", "#0x43d980"),
                               (0x43D922, "tbh", "[pc, r0, lsl #1]")], "the reader's switch"
    c = t(0x44204A, 22)
    assert [(m, o) for _, m, o in c] == [("movw", "r4, #0xe8e0"), ("movw", "r0, #0x1884"), ("movt", "r4, #0x125"), ("add.w", "r1, sl, r0"),
                                         ("mov", "r0, r4"), ("bl", "#0x43d85c")], c
    assert IMG[0xE04A61 - B:].startswith(b"CamCore: AIF%d out[0x%x] > memsize[0x%x]")
    assert t(0x6D5E02, 4)[0][1:] == ("bl", "#0x24c784") and t(0x6D5DC2, 4)[0][1:] == ("bl", "#0x24ca60")
    # line bytes by format: the tbb table of 0x24ca60 (17 cases), decoded to bytes per pixel x 2
    assert t(0x24CA68, 8)[:3] == [(0x24CA68, "cmp", "r1, #0x10"), (0x24CA6A, "bhi", "#0x24ca90"), (0x24CA6C, "tbb", "[pc, r1]")]
    kinds = {0x24CA82: 4, 0x24CA86: 1, 0x24CAB4: 2, 0x24CA98: 3, 0x24CAA8: 5, 0x24CAB0: 6, 0x24CA8C: 8}
    half = [kinds[0x24CA70 + 2 * b] for b in IMG[0x24CA70 - B:0x24CA70 - B + 17]]
    assert half == [4, 1, 1, 1, 2, 2, 2, 3, 4, 5, 6, 8, 8, 4, 4, 4, 4], half
    return half


def outsz():
    half_bytes = code_facts()
    t, rows, writes = emu_size_table.table(BUILD)
    t_s, rows_s, _ = emu_size_table.table("a7s3_501")
    assert t == TABLE_BASE + TABLE_OFF == 0x14B7714 and rows == rows_s, "the A1's table differs from the A7S III's"
    assert rows[6] == (3840, 2160, RAW_ID) and rows[7] == (3840, 2160, OUT_ID)
    site = t + 8 * 7
    tgt, base, off = case_load(BUILD, 3)
    tgt_s, base_s, off_s = case_load("a7s3_501", 3)
    tgt_7, base_7, off_7 = case_load("a7iv_602", 3)
    t_7 = emu_size_table.table("a7iv_602")[0]
    assert base + off == site and base_s + off_s == 0x13EC2E4 == t_s + 8 * 7 and base_7 + off_7 == 0x143C7BC == t_7 + 8 * 7, "case 3 does not load the second 3840 x 2160 entry"
    others = {c: case_load(BUILD, c)[2] for c in range(13)}
    others_s = {c: case_load("a7s3_501", c)[2] for c in range(13)}
    others_7 = {c: case_load("a7iv_602", c)[2] for c in range(13)}
    live = [c for c in range(13) if others[c] is not None]
    assert live == [c for c in range(13) if others_s[c] is not None] == [c for c in range(13) if others_7[c] is not None] and 3 in live
    assert all(base + others[c] - t == base_s + others_s[c] - t_s == base_7 + others_7[c] - t_7 for c in live), "the switches pick different entries"
    readers = loads_of(base, off)
    assert hex(tgt + 8) in readers, readers
    cfg = P.Config(P.find_file(BUILD), BUILD)
    out_units = sorted(u["size"] for k in cfg.id_rows[OUT_ID]["keys"] for u in cfg.units_by_key[k])
    assert out_units == [13271040] * 11 and 3840 * 2560 * 5 // 4 <= out_units[0] < 3840 * 2560 * 3 // 2
    refs = {n: json.loads((ROOT / f"modding/designs/{n}.json").read_text(encoding="utf8")) for n in ("outsz2560_v1", "outsz2560_s3_v1", "outsz2560_a1m2_v1")}
    ref = refs["outsz2560_v1"]
    sites = [{"ram_address": hex(site), "old": struct.pack("<HH", 3840, 2160).hex(), "new": struct.pack("<HH", 3840, 2560).hex(),
              "note": "the second 3840x2160 entry (output width and height; size class 3, as on the A7 IV and A7S III) "
                      "[A7 IV 0x143c7bc, A7S III 0x13ec2e4, A1 II 0x19384d0]"}]
    guards = [{"ram_address": hex(site - 8), "bytes": struct.pack("<HHI", 3840, 2160, RAW_ID).hex(),
               "note": "the entry before: 3840, 2160, memory id 0x43e [A7 IV 0x143c7b4, A7S III 0x13ec2dc, A1 II 0x19384c8]"},
              {"ram_address": hex(site + 4), "bytes": struct.pack("<I", OUT_ID).hex(), "note": "this entry's memory id, 0x2d9 [A7 IV 0x143c7c0, A7S III 0x13ec2e8, A1 II 0x19384d4]"}]
    for r in refs.values():
        for mine, theirs in ((sites, r["sites"]), (guards, r["guards"])):
            assert [(x.get("old"), x.get("new"), x.get("bytes")) for x in mine] == [(x.get("old"), x.get("new"), x.get("bytes")) for x in theirs]
    res = {"design": NAME, "build": BUILD, "camera": "ILCE-1 (A1), firmware 4.00",
           "title": "Output size of the stock 4K size class: 3840x2160 to 3840x2560, in the coprocessor's movie size table (RAM) (A1 4.00 port)",
           "kind": "ram_words", "artifact": "cpapp-b.bin, RAM only: these bytes are not in the file",
           "emulated_image_sha256": SHA,
           "generated_by": "build/build_ram_words_a1.py", "ported_from": {"design": "outsz2560_v1", "build": "a7iv_602", "also_as": "outsz2560_s3_v1 (a7s3_501, the same set-up function relinked), outsz2560_a1m2_v1 (a1m2_400, another form of the set-up)"},
           "status": "addresses from emulating and reading the A1's own code; never read or written on an A1. The same word change (outsz2560_v1) "
                     "works on the A7 IV (requests 26 to 29, F688, F698, F700) and, as outsz2560_s3_v1, on the A7S III and FX3 (the A1's set-up "
                     "and reader are those bodies' functions relinked)",
           "table": f"movie size table {t:#x} (base {base:#x} + {TABLE_OFF:#x}; {SETUP:#x} fills it; the reader {RESIZE_SETUP:#x}, tbh {READERS[BUILD][0]:#x} case 3, loads base + {off:#x} = {site:#x})",
           "summary": dict(ref["summary"], goes_with=["the A1 sensor-side design (ogsq_a1_v1 or ogh2880_a1_v1)", "the A1 encoder-side design (3840 x 2560)"]),
           "emulated": {"function": hex(SETUP), "bytes": SETUP_BYTES, "base": hex(base), "table": hex(t), "stores_into_block": len(writes),
                        "entries_equal_a7s3_501": True, "entries": [[w, h, hex(m)] for w, h, m in rows],
                        "reader": {"function": hex(RESIZE_SETUP), "caller": hex(RESIZE_CALLER), "switch": hex(READERS[BUILD][0]), "case_3_code": hex(tgt), "case_3_loads": hex(base + off),
                                   "cases_that_load_an_entry": live, "their_entry_offsets": [hex(base + others[c] - t) for c in live],
                                   "a7s3_501_switch": hex(READERS["a7s3_501"][0]), "a7s3_501_case_3_loads": hex(base_s + off_s),
                                   "a7iv_602_switch": hex(READERS["a7iv_602"][0]), "a7iv_602_case_3_loads": hex(base_7 + off_7),
                                   "every_load_of_base_plus_0x84": readers},
                        "output_buffer_id_0x2d9_units": out_units},
           "sites": sites, "guards": guards,
           "precondition": "a movie mode has run its size set-up (on the A7S III the table is zero before, and the guards then refuse); write it with "
                           "the camera in stills, as on the A7 IV",
           "restore": "write the old word back, or cold boot (the set-up fills the table again)",
           "checked_against": ["build/emu_size_table.py a1_400 (the A1's set-up run alone; entries equal the A7S III's)",
                               "the tbh switches of the A1 (0x43d922), A7S III (0x426812) and A7 IV (0x44566a) readers, decoded from the files: every case that loads an entry picks the same one",
                               "the A1's DmmCfg.bin: id 0x2d9 = 11 x 13,271,040 bytes",
                               "build/emu_rcinput_a1.py (the reader run alone: output 3840x2560 with this word; first-scaler size always the records')"],
           "not_shown": ["anything on an A1",
                         "the A1's format code in 4K (2 on the A7 IV camera, request 25; at code 3 a 3840x2560 picture would need 14,745,600 bytes, "
                         "more than the 13,271,040-byte unit)",
                         "what the table holds on a camera: the emulation runs the set-up with zeroed state (on the A7S III camera class 0 held 2048x1364, "
                         "the stills live view, and classes 1 to 7 were as emulated)",
                         "that the 4K movie request has +0x1c = 0 on the A1: for other values the reader limits the output to the first-scaler size "
                         "(3840x2430 with the squeeze design; build/emu_rcinput_a1.py). The A7S III and FX3, same code, record 3840x2560 over a "
                         "2,392-row first-scaler picture"]}
    dd = ROOT / "modding/designs"
    (dd / f"{NAME}.json").write_text(json.dumps(res, indent=1) + "\n", encoding="utf8", newline="\n")
    (dd / f"{NAME}_pokes_ram.txt").write_text("".join(f"{x['ram_address']} {x['new']}\n" for x in sites), encoding="utf8", newline="\n")
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "size_table_a1.json").write_text(json.dumps(
        {"about": "The A1 4.00 movie size table as its set-up 0x4224d4 leaves it when run alone with zeroed state (build/emu_size_table.py a1_400; "
                  "build/build_ram_words_a1.py). Emulated; nothing was read on an A1.",
         "function": hex(SETUP), "bytes": SETUP_BYTES, "base": hex(base), "table": hex(t), "stores_into_block": len(writes),
         "entries": [{"address": hex(t + 8 * k), "class": k // 2, "entry": k % 2, "width": w, "height": h, "memory_id": hex(m)} for k, (w, h, m) in enumerate(rows)],
         "equal_to_a7s3_501": True, "site": sites[0], "guards": guards,
         "line_bytes_by_format_0x24ca60_x2": half_bytes}, indent=1) + "\n", encoding="utf8", newline="\n")
    print(f"{NAME}: site {site:#x} {sites[0]['old']} -> {sites[0]['new']}; guards {[g['ram_address'] for g in guards]}; table {t:#x} = A7S III's; "
          f"reader case 3 at {tgt:#x} loads {base + off:#x} (A7S III {base_s + off_s:#x}); loads of base+{off:#x}: {readers}")
    return res


# ------------------------------------------------------------------ the raw write buffer

def raw_units(cfg):
    us = [u for u in cfg.units_by_key[KEY]]
    assert sorted(u["group"]["gid"] for u in us) == RAW_LAYOUT and all(u["size"] == STOCK_UNIT for u in us)
    return us


def max_in_place(cfg):
    """The largest unit size (multiple of 128) for which both layouts still fit their parent, from the layouts' own arithmetic."""
    parent = min(cfg.parent_sizes(PARENT))
    best = None
    for s in range(STOCK_UNIT, parent, 128):
        ok = True
        for g in (g for g in cfg.groups if g["gid"] in RAW_GROUPS):
            run = 0
            for u in g["units"]:
                a = cfg.align(u["type"])
                run = ((run + a - 1) & -a if a else run) + (s if u["key"] == KEY else u["size"])
            ok &= run <= parent
        if not ok:
            break
        best = s
    return best, parent


def server(cfg, size=None):
    s = E.Server(cfg.data, cfg)
    assert s.init() == 0 and s.cur == len(cfg.data) and not s.fatal
    words = []
    if size:
        for gid in RAW_GROUPS:
            words += s.set_size(KEY, gid, size)
    return s, words


def opens_check(cfg, size):
    """Six opens of 0x43e, then 0x4b8 and 0x614, a seventh 0x43e, then free everything: the A1's own allocator."""
    s, words = server(cfg, size)
    n = len(RAW_LAYOUT)
    out = [s.open(RAW_ID) for _ in range(n)] + [s.open(0x4B8), s.open(0x614), s.open(RAW_ID)]
    want = size or STOCK_UNIT
    assert all(o["ok"] and [x["size"] for x in o["extents"]] == [want] for o in out[:n]), "an open of 0x43e did not return the expected size"
    assert out[n]["ok"] and out[n]["extents"][0]["size"] == 13271040 and out[n + 1]["ok"] and out[n + 1]["extents"][0]["size"] == 19009536, "0x4b8 / 0x614 no longer open"
    assert not out[n + 2]["ok"], "a seventh write buffer was expected to be refused"
    spans = sorted((int(x["address"], 16), int(x["address"], 16) + x["size"]) for o in out if o["ok"] for x in o["extents"])
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "opened units overlap"
    bases = sorted(cfg.bases(PARENT))
    parent = min(cfg.parent_sizes(PARENT))
    assert all(any(b <= lo and hi <= b + parent for b in bases) for lo, hi in spans), "a unit lies outside its parent"
    frees = [s.free(k) for k in range(n + 2)]
    assert all(f["ok"] for f in frees) and not s.fatal
    assert not [o for o in s.objects() if o["in_use"]], "something stayed in use after the frees"
    return {"opens_of_0x43e": [o["extents"][0] for o in out[:n]], "open_0x4b8": out[n]["extents"], "open_0x614": out[n + 1]["extents"],
            "seventh_open_of_0x43e": out[n + 2]["result"], "all_inside_a_parent_and_disjoint": True, "all_freed": True}, words


def raw_report(cfg):
    half_bytes = code_facts()
    us = raw_units(cfg)
    s_max, parent = max_in_place(cfg)
    stock = opens_check(cfg, None)[0]
    rec = {}
    for name, pair in (("0x8c0 / 0x820", (0xBFE6F4, 0xBFF2AC)), ("0x28c0 / 0x2820", (0xC0B9E4, 0xC0C59C)), ("0x2c0 / 0x280 (8K)", (0xBFB814, 0xBFC3CC))):
        vals = {struct.unpack_from("<HHH", IMG, a - B + o)[0] for a in pair for o in (0xE,)}, {struct.unpack_from("<H", IMG, a - B + 0x16)[0] for a in pair}, {struct.unpack_from("<H", IMG, a - B + 0x20)[0] for a in pair}
        assert all(len(v) == 1 for v in vals)
        rec[name] = {"pair": [hex(a) for a in pair], "stage_rows": vals[0].pop(), "active_rows": vals[1].pop(), "half_width": vals[2].pop()}
    assert (rec["0x8c0 / 0x820"]["stage_rows"], rec["0x8c0 / 0x820"]["half_width"]) == (2446, 2220) == (rec["0x28c0 / 0x2820"]["stage_rows"], rec["0x28c0 / 0x2820"]["half_width"])
    eight = sorted(u["size"] for k in cfg.id_rows[0x49E]["keys"] for u in cfg.units_by_key[k])
    assert eight == [42440704] * 2 == [8704 * rec["0x2c0 / 0x280 (8K)"]["stage_rows"]] * 2
    half = rec["0x8c0 / 0x820"]["half_width"]
    lines = {"read-out width 4320, 1 byte per pixel (the A1 II 8K rule)": 4320,
             "2 x half 2220 = 4440 (the A7 IV rule; the line the A1 II analysis used)": 2 * half,
             "stage width 4332, 1.5 bytes per pixel (format 7: width rounded up to 16)": ((STAGE_W + 15) & ~15) * 3 // 2,
             "stage memory width 4352, 1 byte per pixel (the width the resize set-up's view carries for the stage: build/emu_rcinput_a1.py)": STAGE_MEM_W,
             "stage width 4332, 2 bytes per pixel (formats 0, 8, 13..16)": 2 * STAGE_W,
             "stage memory width 4352, 2 bytes per pixel": 2 * STAGE_MEM_W,
             "2 x half 4440, 2 bytes per pixel": 4 * half}
    cap = {k: {"line_bytes": v, "stage_bytes_2896_rows": v * STAGE_ROWS, "fits_the_stock_unit": v * STAGE_ROWS <= STOCK_UNIT,
               "rows_in_a_stock_unit": STOCK_UNIT // v, "spare_rows": STOCK_UNIT // v - STAGE_ROWS} for k, v in lines.items()}
    assert all(c["fits_the_stock_unit"] for c in cap.values())
    stock_at_2p5 = 2446 * STAGE_W * 5 // 2
    assert stock_at_2p5 > STOCK_UNIT
    a1m2_unit = 21410048
    rep = {"about": "The A1 4.00 movie raw write buffer (memory id 0x43e) against the full-height 2x2 first stage of 4332 x 2896 rows (A1 port, "
                    "build/build_ram_words_a1.py; see its header). Static plus the DMM server's own code in Unicorn.",
           "units": {"id": "0x43e", "key": hex(KEY), "size": STOCK_UNIT, "count": len(us), "parent_key": hex(PARENT), "parent_size": parent,
                     "layouts": {"0x89": "two 0x635 (id 0x4b8, 13,271,040 each) + three 0x57f, limit 1", "0x8b": "three 0x57f + 0x6b3 (id 0x614, 19,009,536), limit 1"},
                     "records_file_offsets": [hex(u["at"]) for u in us], "records_ram": [hex(cfg.ram("unit_records", u["seq"] * 0x14)) for u in us],
                     "size_fields_ram": [hex(cfg.ram("unit_records", u["seq"] * 0x14) + 12) for u in us]},
           "eight_k_buffer": {"id": "0x49e", "key": "0x616", "units": "2 x 42,440,704 = 8704 x 4876 (the 8K stage rows), group 0x8a"},
           "refusal_check": {"port_setup": "0x24c784 (= A1 II 0x26b9a0, match_thumb exact)", "text": "0xe04a61 'CamCore: AIF%d out[0x%x] > memsize[0x%x]'",
                             "rule": "out = ((skip + 1) x (rows - 1) + 1) x line bytes > extent size -> refused, logged, no error", "wrapper": "0x6d5dae (only caller, at 0x6d5e02; = A7 IV 0x6cef98)",
                             "line_bytes": "0x24ca60(format, width); bytes per pixel x 2 by format 0..16: " + str(half_bytes) + "; formats 0x10 and 6 pack two lines",
                             "raw_format_of_the_4k_records": "not traced; the stock stage rules out more than 2 bytes per pixel "
                                                             f"(2446 x 4332 x 2.5 = {stock_at_2p5:,} > {STOCK_UNIT:,})"},
           "records": rec, "stage": {"width": STAGE_W, "rows": STAGE_ROWS, "source": "build/build_og_a1.py (ogsq_a1_v1 / ogh2880_a1_v1: first stage 4332 x 2896, crop 4320 x 2880)"},
           "capacity": cap, "largest_in_place_unit": s_max,
           "a1m2_400_for_comparison": {"unit": a1m2_unit, "rows_at_2_bytes_per_pixel_of_4332": a1m2_unit // (2 * STAGE_W), "holds_2896_rows_at_2_bytes_per_pixel": a1m2_unit >= 2 * STAGE_W * STAGE_ROWS},
           "verdict": f"no DMM step: the stock {STOCK_UNIT:,}-byte unit holds the 4332 x 2896 stage at every line the port can have, up to 2 bytes per pixel "
                      f"({2 * STAGE_W * STAGE_ROWS:,} bytes; at the 4,440-byte line {2 * half * STAGE_ROWS:,})",
           "stock_allocator_run": stock}
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "raw_write_buffer_a1.json").write_text(json.dumps(rep, indent=1) + "\n", encoding="utf8", newline="\n")
    print(f"raw write buffer: {len(us)} x {STOCK_UNIT:,} (key 0x57f, groups 0x89/0x8b of parent 0x38 {parent:,}); largest in-place unit {s_max:,}")
    for k, v in cap.items():
        print(f"  {k}: {v['line_bytes']} B/line, stage {v['stage_bytes_2896_rows']:,} B, {v['rows_in_a_stock_unit']} rows in a stock unit ({v['spare_rows']} spare)")
    print("  " + rep["verdict"])
    print("  stock allocator: 6 opens of 0x43e ok, seventh:", stock["seventh_open_of_0x43e"])
    return rep


def dmmwb(cfg, rows, pitch, name, write, force):
    size = (pitch * rows + 127) & ~127
    s_max, parent = max_in_place(cfg)
    if size <= STOCK_UNIT and not force:
        raise SystemExit(f"not needed: {rows} rows x {pitch} bytes = {pitch * rows:,} fits the stock unit of {STOCK_UNIT:,} (--force to build anyway)")
    if size > s_max:
        raise SystemExit(f"{size:,} bytes does not fit the layouts in place (largest {s_max:,}); a larger buffer needs another layout")
    run, words = opens_check(cfg, size)
    us = raw_units(cfg)
    sites = []
    for u in us:
        a = cfg.ram("unit_records", u["seq"] * 0x14) + 12
        sites.append({"ram_address": hex(a), "what": f"size of a key {KEY:#x} record of group {u['group']['gid']:#x}", "file_offset_of_the_same_field": hex(u["at"] + 12),
                      "old": struct.pack("<I", u["size"]).hex(), "new": struct.pack("<I", size).hex(), "old_value": u["size"], "new_value": size})
    assert sorted(w["ram_address"] for w in words) == sorted(st["ram_address"] for st in sites), "the harness wrote other words than the design's"
    design = {"design": name, "build": BUILD,
              "title": f"Memory-only DMM change: the movie raw write buffer (memory id 0x43e) grows from {STOCK_UNIT:,} to {size:,} bytes ({rows} rows of {pitch} bytes) (A1 4.00)",
              "artifact": "coprocessor RAM (the DMM server's copy of /cp/DmmCfg.bin); no file is changed",
              "generated_by": f"build/build_ram_words_a1.py --dmmwb {rows} --pitch {pitch} --name {name}",
              "summary": {"sites": len(sites), "bytes": 4 * len(sites), "rows": rows, "line_bytes": pitch, "unit_size": size, "stock_unit_size": STOCK_UNIT,
                          "parent_key": hex(PARENT), "parent_size": parent, "largest_in_place_unit": s_max,
                          "cache_lines_64": sorted({hex(int(st["ram_address"], 16) & ~63) for st in sites})},
              "precondition": "no unit object of key 0x57f, 0x635 or 0x6b3 exists when the words are written (every 0x38 parent undivided): "
                              "an existing division keeps its old units",
              "restore": "write the old words back while the same precondition holds, or cold boot",
              "checked_in_the_firmware_allocator": dict(run, tool="build/emu_dmm_server.py --build a1_400 (the A1's own DMM code)"),
              "not_shown": ["anything on an A1", "the line bytes of the stage on a camera"],
              "sites": sites}
    print(f"{name}: {len(sites)} sites, unit {size:,} bytes ({rows} rows x {pitch}); largest in place {s_max:,}; allocator: 6 opens ok, seventh {run['seventh_open_of_0x43e']}")
    if write:
        d = ROOT / "modding/designs"
        (d / f"{name}.json").write_text(json.dumps(design, indent=1) + "\n", encoding="utf8", newline="\n")
        (d / f"{name}_pokes_ram.txt").write_text("".join(f"{st['ram_address']} {st['new']}\n" for st in sites), encoding="ascii", newline="\n")
        print(f"wrote modding/designs/{name}.json")
    return design


def fehold():
    """There is no fehold_a1_v1. The A1 II's fehold_a1m2_v1 turns `beq` into `b` over the call of its override 0xbceed4 in the resize
    set-up 0x521438. Asserted here on the A1's image: the resize set-up 0x43d85c calls only 0x42befc, 0x895772, 0x8958b2, 0x8957b4, the
    print 0xa2d2a8 and the record readers 0x6cccca / 0x6ccf8e / 0x6cd0aa, and nowhere in the image is the override's arithmetic
    (rsb #0x10000 followed by two udiv; F1019 (5))."""
    calls = sorted({i.op_str for i in MD.disasm(IMG[RESIZE_SETUP - B:0x43DC78 - B], RESIZE_SETUP) if i.mnemonic == "bl"})
    assert calls == ["#0x42befc", "#0x6cccca", "#0x6ccf8e", "#0x6cd0aa", "#0x895772", "#0x8957b4", "#0x8958b2", "#0xa2d2a8"], calls
    hits = []
    for off in range(0, len(IMG) - 4, 2):
        if (IMG[off] | IMG[off + 1] << 8) & 0xFBE0 != 0xF1C0:
            continue
        ins = list(MD.disasm(IMG[off:off + 44], B + off))
        if ins and ins[0].mnemonic.startswith("rsb") and ins[0].op_str.endswith("#0x10000") and sum(1 for i in ins if i.mnemonic == "udiv") >= 2:
            hits.append(hex(B + off))
    assert not hits, hits
    print("no fehold_a1_v1: the A1's resize set-up 0x43d85c has no override call (its calls: %s) and the image has no 'rsb #0x10000 + two udiv' "
          "sequence (FX2 0xbd3a62, A1 II 0xbceefc). Nothing written." % ", ".join(c[1:] for c in calls))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fehold", action="store_true", help="show that fehold has no counterpart on the A1 (writes nothing)")
    ap.add_argument("--dmmwb", type=int, metavar="ROWS")
    ap.add_argument("--pitch", type=int, default=4440)
    ap.add_argument("--name", default="dmmwb_a1_v1")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.fehold:
        fehold()
        return
    E.use_build(BUILD)
    cfg = P.Config(P.find_file(BUILD), BUILD)
    if a.dmmwb:
        dmmwb(cfg, a.dmmwb, a.pitch, a.name, a.write, a.force)
        return
    outsz()
    raw_report(cfg)


if __name__ == "__main__":
    main()
