# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Write a1_expected.h for a1read.c from the A1 4.00 files and the port designs (A1 port, 2026-11-26).

  C:\\Python313\\python.exe -B gen_a1.py

helper_fx30/gen_fx30.py with this build's files, designs and addresses (modding/A1_PORT.md, evidence/a1/helper_constants.json). Everything
the helper compares against is taken here from the extracted 4.00 update and from modding/designs/{ogsq_a1_v5, outsz2560_a1_v1,
ogfile2560_hs_s_a1_v2, lcdfill_a1_v1}.json. The helper holds no other constant about the camera except the addresses listed at the top of
this file.
  - The sensor design's 18 table/record/matrix sites are hard sites (stock or target, counted). The real-rows alternative (ogh2880_a1_v6)
    has the same table and matrix bytes and other picture-record bytes: its picture records read OTHER here (R5's own result says what it wrote).
    Test 7 (fhband_a1_v4) writes four of the eight matrix cells, two of them with another value: while it is applied those read OTHER and
    the verdict is NOT READY, as it should be (put test 7 back, or battery out, before the full apply).
  - The four stored drive-parameter records are soft sites: the camera computes them at start-up (NTSC or PAL table) and keeps run-time
    bytes in them, so they need not equal the emulated ones; the check prints their bytes and the PC reads the design offsets.
  - The output-size words are soft (zero until a movie mode has run), the screen words soft (the screen step is optional).
  - The XAVC S-I step (I19), the further places of the 29.97p and 59.94p steps (M19, J19, H19) and the C3 routine (C19, in appFw.so) are not listed:
    their own libraries check and report their sites. The sample of four encoder descriptors is taken from those that no step writes.
Also writes a1_expected.json (what the PC checks against) and a1_reference.json (what the PC needs to read a dump). Read-only on the inputs.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EX = ROOT / "work/extracted/a1_400/0700_part_image/dev"
DES = ROOT / "modding/designs"
sys.path.insert(0, str(ROOT / "build"))

BASE = 0x108000
LABEL = "a1read_v6"                                   # v1: the A1 II's a1m2read_v3 on the A1's addresses (the two logs in the dump build); v2 (kit 0.8): the picture window's five matrix cells; v3 (kit 0.10): the v3 designs; v4 (kit 0.11): the v4 designs; v5 (kit 0.12): the v5 designs; v6 (kit 0.14): the sample of four encoder descriptors is one that no step of the kit writes (10 to 13, was 0 to 3)
CP_LO, CP_HI = 0xC0000, 0x2200000                     # coprocessor addresses a read may have: its logs, image and RAM tables (stored records end 0x20dea6c)
AVCAM_PHYS, AVCAM_RESERVE = 0x401000000, "@0x401000000"   # kemco: memrsv=0x01000000@0x401000000:ex, as the A7 IV
ID_FILES = {"/libmpr.so": "nflasha15/lib/libmpr.so", "/libsencore.so": "nflasha15/lib/libsencore.so", "/libJiritsu.so": "nflasha15/lib/libJiritsu.so"}
# four 4 KB pages of coprocessor CODE that no design touches: a low code page, the record selector's (0x256ce4), the drive-parameter
# calculator's (0x348c24) and the drive-parameter table map (constructor caller 0x8976de); each differs from every other build on disk
ID_PAGES = (0x128000, 0x256000, 0x348000, 0x897000)
# The A1 sensor's register matrix: 100 rows of 32 bytes (the register shadow's address, then one byte per column, 28 columns) and a
# zero row, then the column map (44 words, one per drive mode). Shadow addresses 0x10af464..0x10af8e0.
MATRIX, MATRIX_ROWS, MROW, COLMAP, IDS, NMODES = 0xFC60D0, 100, 32, 0xFC6D70, 0xCA6B8C, 44
RECS, REC = 0x20DAE9C, 0x15C
SIZE_TABLE = 0x14B7714
DESIGNS = ("ogsq_a1_v5", "outsz2560_a1_v1", "ogfile2560_hs_s_a1_v2", "lcdratio32_a1_v1", "ogh2880_a1_v6", "lcdfill_a1_v1")
STEPS_NOT_LISTED = ("ogfile2560_hs_s_a1_v3", "ogfilesi2560_a1_v2", "ogfile2560r60_a1_v1")      # M19, J19 (I19's places are J19's) and H19
UNIT, DESC, DSIZE, CLIP, NDESC = 0x38FB98, 0x38FC38, 0x90, 0x38DDEC, 689    # build_ogfile (a1_400; A1_PORT_ENCODER.md)
PANEL_REAR, PANEL_EVF = 0x1585F60, 0x1586090          # rear panel type byte and the viewfinder's (2 = 4:3 expected on both; A1_PORT_SCREEN.md)
# The pages the dump reads beyond the display pages (taken from the screen designs' sites and guards below, one page each):
DUMP_FIXED = (("shadow", 0x10AF000, 1), ("matrix", 0xFC6000, 1), ("sizetable", 0x14B7000, 1), ("records", 0x20DA000, 5),
              ("kprint", 0xE0000, 32), ("bootlog", 0xC0000, 8), ("dmmrecs", 0x2082000, 1), ("sensorobject", 0x1339000, 1),
              # the resize set-up's view (context 0x124f808 + 0x1884 = 0x125108c, 0x54 bytes: first-scaler size +0x3c, output +0x48,
              # mode +0x4c; set-up 0x43d85c, caller 0x44205c) and the S-Ele state (counters 0x14cb508 / 0x14cb50c): A1_PORT_DMM_SIZE.md
              ("view", 0x1251000, 1), ("resizestate", 0x14CB000, 2),
              # the panel records: rear panel type byte 0x1585f60, viewfinder 0x1586090 (build/build_lcd_a1.py)
              ("paneltype", 0x1585000, 2))


# The sensor cells of the 4K modes' matrix column (column 2): the picture window's own registers (0x001f/0x0020 start, 0x0021/0x0022 rows / 4,
# 0x0039 on or off) and the three of the autofocus rows. Name -> matrix row; the values come from the image and the designs.
OPEN_GATE_COLUMN = 2
WINDOW_CELLS = (("picture_on", 13), ("picture_start_lo", 3), ("picture_start_hi", 4), ("picture_rows4_lo", 5), ("picture_rows4_hi", 6),
                ("autofocus_start", 8), ("autofocus_half_height", 9), ("autofocus_reg_0x5d", 18))
TEST7 = "fhband_a1_v4"
STOCK_RATIO = "ogbb_a1_v6"                           # its stored records = the open gate's without the vertical step 27/16 (+6, +7)


def c_bytes(b):
    return "{" + ",".join(str(x) for x in b) + "}"


def design(n):
    return json.loads((DES / f"{n}.json").read_text(encoding="utf8"))


def site_name(p):
    n = p["note"]
    if p["kind"] == "R":
        side = "left" if n.startswith("left") else "right"
        return ("record_28c0_" if "0x2820" in n.split(":")[0] else "record_8c0_") + side
    for k, v in (("crop", "crop"), ("stream-0", "window"), ("stream-1", "pdaf"), ("LC", "lc"), ("read-out", "readout"), ("geometry", "geometry"),
                 ("register matrix row 3 ", "matrix_win_start_lo"), ("register matrix row 4 ", "matrix_win_start_hi"),
                 ("register matrix row 5 ", "matrix_win_rows_lo"), ("register matrix row 6 ", "matrix_win_rows_hi"),
                 ("register matrix row 13 ", "matrix_win_on"), ("register matrix row 8 ", "matrix_start"),
                 ("register matrix row 9 ", "matrix_half"), ("register matrix row 18 ", "matrix_r90")):
        if n.startswith(k):
            return v
    raise SystemExit("site without a name: " + n[:60])


def main():
    cp = (EX / "nflasha8/cpapp-b.bin").read_bytes()
    av = (EX / "nflasha3/av-cam.bin").read_bytes()
    lm = (EX / "nflasha15/lib/libmpr.so").read_bytes()
    og, oz, fl, sc, rr, s32 = (design(n) for n in DESIGNS)
    sha_cp = hashlib.sha256(cp).hexdigest()
    assert og["artifact_sha256"] == sha_cp == rr["artifact_sha256"] and og["build"] == "a1_400"
    assert og["stored_records"] == rr["stored_records"]                       # the real rows since v6: both forms have the vertical step 27/16
    assert fl["artifact_sha256"] == {"libmpr.so": hashlib.sha256(lm).hexdigest(), "av-cam.bin": hashlib.sha256(av).hexdigest()}
    # the real-rows alternative has the same table and matrix sites (S) as the default, only other record bytes (R)
    assert [(p["addr"], p["old"], p["new"]) for p in og["patches"] if p["kind"] == "S"] == [(p["addr"], p["old"], p["new"]) for p in rr["patches"] if p["kind"] == "S"]
    out, blobs = [], []

    def blob(b):
        blobs.append(f"static const unsigned char B{len(blobs)}[] = {c_bytes(b)};")
        return f"B{len(blobs) - 1}"

    out.append(f'#define A1_LABEL "{LABEL}"\n#define CP_LO {CP_LO:#x}U\n#define CP_HI {CP_HI:#x}U\n#define AVCAM_PHYS {AVCAM_PHYS:#x}UL\n'
               f'#define AVCAM_RESERVE "{AVCAM_RESERVE}"')
    out.append("struct id_file { const char *name; unsigned char sha256[32]; };\nstruct id_page { unsigned int address; unsigned char sha256[32]; };\n"
               "struct cp_site { const char *name; unsigned int address, length; const unsigned char *stock, *target; int soft;\n"
               "                 const unsigned short *doff; const unsigned char *dval; unsigned int ndiff; };   /* target = stock + these, when target is null */\n"
               "struct mp_site { unsigned long offset; unsigned int length; const unsigned char *stock, *target; };\n"
               "struct av_guard { const char *name; unsigned long offset; unsigned int length; unsigned char sha256[32]; };\n"
               "struct dump_range { const char *name; unsigned int address, pages; };")
    rows = [f'    {{"{n}", {c_bytes(hashlib.sha256((EX / p).read_bytes()).digest())}}},' for n, p in ID_FILES.items()]
    out.append("static const struct id_file id_files[] = {\n" + "\n".join(rows) + "\n};")
    # ---- coprocessor sites
    sites = []
    for p in sorted(og["patches"], key=lambda p: int(p["addr"], 16)):
        a, old, new = int(p["addr"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
        assert cp[a - BASE:a - BASE + len(old)] == old and len(old) == len(new)
        sites.append((site_name(p), a, old, new, 0))
    assert len({s[0] for s in sites}) == len(sites) == 18
    ids = list(struct.unpack_from("<%dI" % NMODES, cp, IDS - BASE))
    for m, sr in og["stored_records"].items():            # soft: computed at start-up, run-time bytes; the PC reads the design offsets
        assert sr["index"] == ids.index(int(m, 16))
        sites.append((f"stored_record_{m}", RECS + sr["index"] * REC, bytes.fromhex(sr["ntsc"]["stock"]), bytes.fromhex(sr["ntsc"]["design"]), 1))
    for s in oz["sites"]:                                 # soft: the size table is zero until a movie mode has run
        sites.append(("outsize", int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"]), 1))
    for k, g in enumerate(oz["guards"]):
        sites.append((f"outsize_guard{k}", int(g["ram_address"], 16), bytes.fromhex(g["bytes"]), None, 1))
    for k, s in enumerate(sc["sites"]):                   # soft: the screen step is optional (apply --no-screen); reported, not counted
        a, old = int(s["ram_address"], 16), bytes.fromhex(s["old"])
        if BASE <= a < BASE + len(cp):
            assert cp[a - BASE:a - BASE + 4] == old
        sites.append((f"screen{k}", a, old, bytes.fromhex(s["new"]), 1))
    for k, s in enumerate(s32["sites"]):                  # soft: the 3:2-panel words (W16, only if the rear panel reads type 3)
        a, old = int(s["ram_address"], 16), bytes.fromhex(s["old"])
        if BASE <= a < BASE + len(cp):
            assert cp[a - BASE:a - BASE + 4] == old
        if not any(a == int(x["ram_address"], 16) for x in sc["sites"]):
            sites.append((f"screen32_{k}", a, old, bytes.fromhex(s["new"]), 1))
    pages = {x & ~0xFFF for _, a, o, _, _ in sites for x in (a, a + len(o) - 1) if a < BASE + len(cp)}
    assert not any(p in pages for p in ID_PAGES), "an identity page holds a design site"
    rows = [f"    {{{a:#x}, {c_bytes(hashlib.sha256(cp[a - BASE:a - BASE + 4096]).digest())}}}," for a in ID_PAGES]
    out.append("static const struct id_page id_pages[] = {\n" + "\n".join(rows) + "\n};")
    rows = []
    for name, a, old, new, soft in sites:
        assert CP_LO <= a and a + len(old) <= CP_HI and len(old) <= 3072
        if new is not None and len(old) > 64:              # a long site: its target as the stock bytes with a list of changed bytes (a1read.c same_patched)
            ks = [k for k in range(len(old)) if old[k] != new[k]]
            blobs.append("static const unsigned short D%d[] = {%s};" % (len(blobs), ",".join(str(k) for k in ks)))
            doff = "D%d" % (len(blobs) - 1)
            rows.append(f'    {{"{name}", {a:#x}, {len(old)}, {blob(old)}, 0, {soft}, {doff}, {blob(bytes(new[k] for k in ks))}, {len(ks)}}},')
        else:
            rows.append(f'    {{"{name}", {a:#x}, {len(old)}, {blob(old)}, {blob(new) if new is not None else "0"}, {soft}, 0, 0, 0}},')
    out.append("static const struct cp_site cp_sites[] = {\n" + "\n".join(rows) + "\n};")
    # ---- main-processor sites: the encoder side (hard)
    lmr, avr, av_hi = [], [], 0
    for p in fl["patches"]:
        o, old, new = int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])
        src = lm if p["binary"] == "libmpr.so" else av
        assert src[o:o + len(old)] == old
        (lmr if p["binary"] == "libmpr.so" else avr).append(f"    {{{o:#x}UL, {len(old)}, {blob(old)}, {blob(new)}}},")
        if p["binary"] == "av-cam.bin":
            av_hi = max(av_hi, o + len(old))
    out.append("static const struct mp_site lm_sites[] = {\n" + "\n".join(lmr) + "\n};")
    out.append("static const struct mp_site av_sites[] = {\n" + "\n".join(avr) + "\n};")
    spans = [(int(p["file_off"], 16), len(p["old"]) // 2) for p in fl["patches"] if p["binary"] == "av-cam.bin"]
    written = spans + [(int(p["file_off"], 16), len(p["old"]) // 2) for n in STEPS_NOT_LISTED for p in design(n)["patches"] if p["binary"] == "av-cam.bin"]
    free = lambda k: all(DESC + DSIZE * (k + 4) <= so or so + sn <= DESC + DSIZE * k for so, sn in written)
    d0 = next(k for k in range(NDESC - 4) if free(k))
    guards = (("unit_rows_0_2", UNIT, 0x30), ("clip_rows_2_7", CLIP + 0x20, 0x60), (f"descriptors_{d0}_{d0 + 3}", DESC + DSIZE * d0, 4 * DSIZE))
    rows = []
    for name, o, n in guards:
        assert all(o + n <= so or so + sn <= o for so, sn in spans), name
        rows.append(f'    {{"{name}", {o:#x}UL, {n}, {c_bytes(hashlib.sha256(av[o:o + n]).digest())}}},')
        av_hi = max(av_hi, o + n)
    out.append("static const struct av_guard av_guards[] = {\n" + "\n".join(rows) + "\n};")
    av_lo = min([so for so, _ in spans] + [o for _, o, _ in guards]) & ~0xFFF
    out.append(f"#define AV_LO {av_lo:#x}UL\n#define AV_HI {av_hi:#x}UL")
    # the dump's display pages: every page holding a screen site or guard
    disp_pages = sorted({int(x["ram_address"], 16) & ~0xFFF for x in sc["sites"] + sc["guards"] + s32["sites"] + s32["guards"]})
    dump_ranges = list(DUMP_FIXED) + [(f"display{k}", p, 1) for k, p in enumerate(disp_pages) if not any(a <= p < a + 4096 * n for _, a, n in DUMP_FIXED)]
    rows = [f'    {{"{n}", {a:#x}, {k}}},' for n, a, k in dump_ranges]
    assert all(CP_LO <= a and a + 4096 * k <= CP_HI for _, a, k in dump_ranges)
    starts = sorted((a, a + 4096 * k) for _, a, k in dump_ranges)
    assert all(e <= s for (_, e), (s, _) in zip(starts, starts[1:])), "two dump ranges overlap"
    out.append("#if DUMP\nstatic const struct dump_range dump_ranges[] = {\n" + "\n".join(rows) + "\n};\n#endif")
    text = ("/* Generated by gen_a1.py from the A1 4.00 files and the port designs. Do not edit. */\n#ifndef DUMP\n#define DUMP 0\n#endif\n"
            + "\n".join(blobs) + "\n" + "\n".join(out) + "\n")
    (HERE / "a1_expected.h").write_text(text, encoding="utf8", newline="\n")
    facts = {"label": LABEL, "cp_lo": CP_LO, "cp_hi": CP_HI, "avcam_phys": AVCAM_PHYS, "avcam_reserve": AVCAM_RESERVE,
             "id_files": {n: hashlib.sha256((EX / p).read_bytes()).hexdigest() for n, p in ID_FILES.items()},
             "id_pages": {hex(a): hashlib.sha256(cp[a - BASE:a - BASE + 4096]).hexdigest() for a in ID_PAGES},
             "cp_sites": [{"name": n, "address": hex(a), "length": len(o), "soft": s} for n, a, o, _, s in sites],
             "lm_sites": len(lmr), "av_sites": len(avr), "av_guards": [g[0] for g in guards], "dump_ranges": [[n, hex(a), k] for n, a, k in dump_ranges],
             "designs": {d["design"]: hashlib.sha256((DES / (d["design"] + ".json")).read_bytes()).hexdigest() for d in (og, oz, fl, sc, rr)}}
    (HERE / "a1_expected.json").write_text(json.dumps(facts, indent=1) + "\n", encoding="utf8", newline="\n")
    # ---- what the PC needs to read a dump without the firmware files
    matrix = []
    for k in range(MATRIX_ROWS):
        a = struct.unpack_from("<I", cp, MATRIX - BASE + MROW * k)[0]
        assert 0x10AF000 <= a < 0x10B0000
        matrix.append([a, cp[MATRIX - BASE + MROW * k + 4:MATRIX - BASE + MROW * k + MROW].hex()])
    assert not any(cp[MATRIX - BASE + MROW * MATRIX_ROWS:MATRIX - BASE + MROW * (MATRIX_ROWS + 1)]) and MATRIX + MROW * (MATRIX_ROWS + 1) == COLMAP
    shadow0 = min(a for a, _ in matrix)
    emu = json.loads((ROOT / "evidence/a1/drvparam_stock_a1_400.json").read_text(encoding="utf8"))["modes"]
    # each cell's value in the image, with the open gate (L5, R5, T5) and with test 7 (P16)
    cell_at = lambda row: MATRIX + MROW * row + 4 + OPEN_GATE_COLUMN
    og_new = {int(p["addr"], 16): bytes.fromhex(p["new"])[0] for p in og["patches"] if len(p["new"]) == 2}
    t7_new = {int(s["ram_address"], 16) + k: v for s in design(TEST7)["sites"] for k, v in enumerate(bytes.fromhex(s["new"]))}
    cells = {n: {"row": r, "shadow_offset": hex(matrix[r][0] - shadow0), "stock": cp[cell_at(r) - BASE], "open_gate": og_new[cell_at(r)],
                 "test7": t7_new.get(cell_at(r), cp[cell_at(r) - BASE])} for n, r in WINDOW_CELLS}
    assert {cell_at(r) for _, r in WINDOW_CELLS} == set(og_new)
    ref = {"about": "A1 4.00 reference data for reading an a1read dump; from cpapp-b.bin and build/emu_drvparam.py a1_400", "matrix_address": hex(MATRIX),
           "matrix_row_bytes": MROW, "matrix_columns": 28, "matrix": matrix, "column_map": list(struct.unpack_from("<%dI" % NMODES, cp, COLMAP - BASE)),
           "mode_ids": [hex(x) for x in ids], "records_address": hex(RECS), "record_size": REC, "shadow_first": hex(shadow0),
           "emulated_stock_records": {m: v["record"] for m, v in emu.items()}, "size_table_address": hex(SIZE_TABLE),
           "stored_records_design": og["stored_records"], "stored_records_design_stock_ratio": design(STOCK_RATIO)["stored_records"], "open_gate_column": OPEN_GATE_COLUMN,
           "window_cells": cells,
           "window": {"stock_height": 2430, "design_height": og["summary"]["window"][1],
                      "record_offsets": {"height": "0x62", "pdaf_rows": "0x88", "lc4": "0xf2", "band": "0xfe", "readout_length": "0x13e",
                                         "lc6": "0x156", "sampling_ratio": "0x4"}},
           "screen_words": [{"address": s["ram_address"], "stock": s["old"], "new": s["new"], "note": s.get("note", "")} for s in sc["sites"]],
           "screen_design": sc["design"],
           "panel_type": {"rear": hex(PANEL_REAR), "evf": hex(PANEL_EVF), "codes": {"1": "16:9", "2": "4:3", "3": "3:2"}},
           "c3_ratio_constants": {"addresses": ["0x1e5a70", "0x1e5a74"], "note": "the letterbox constants the C3 routine writes per state (A1_PORT_SCREEN.md)"},
           "fit_words": {"panel_4x3": "0x1e5750", "panel_3x2": "0x1e5754"},
           "ram": {"view": "0x125108c (first-scaler size +0x3c, output +0x48, mode +0x4c)", "s_ele_counters": "0x14cb508 / 0x14cb50c",
                   "sensor_object": "0x13399e0", "drive_parameter_pointer": "control +0x684"}}
    assert len(ref["emulated_stock_records"]) == NMODES
    (HERE / "a1_reference.json").write_text(json.dumps(ref) + "\n", encoding="utf8", newline="\n")
    print(f"a1_expected.h: {len(sites)} coprocessor sites ({len(sc['sites'])} of the screen, 4 stored records), "
          f"{len(lmr)} libmpr sites, {len(avr)} av-cam sites, {len(dump_ranges)} dump ranges, {len(text)} bytes of header")


if __name__ == "__main__":
    main()
