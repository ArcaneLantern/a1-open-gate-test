# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00 and A1 II 4.00, test 7: the sensor's picture window switched on and MOVED towards the top of the sensor, not made taller (2026-12-24).

  C:\\Python313\\python.exe -B build\\build_a1_window.py [--out DIR]      writes modding/designs/fhband_a1_v4.json and fhband_a1m2_v4.json
  --v2, --v3  the designs of 2026-12-24 and 12-25 (fhband_a1_v2, fhband_a1m2_v2, ..), byte for byte

Why: the full open gate (build_og_a1.py, build_og_a1m2.py, from v2 on) rests on the picture's own window registers (build/a1_rows.py), which the 4K sensor
mode leaves switched off. This design checks just those registers, with nothing else changed and with exactly the stock number of rows:
  on 0 -> 1, start 382 -> 287 (240 sensor rows above the 4K modes' own band), rows / 4 1714 -> 613 (4 x 613 = the stock 2,450 rows + 2)
so no stage of the camera core can wait for a row that does not come: 263 + 12 + 2,450 = 2,725 rows, as stock.
  - the framing moves UP by 120 binned rows, 5 % of the picture height, and the picture is clean: the window registers work in the 4K mode, and the
    maps of the autofocus pixels' rows are understood.
  - bands across the picture: the maps are not all of it.
  - the picture is exactly as stock: the switch is not obeyed in this mode.
  - a restart, or a broken picture: the sensor sends something else with the switch on; the dump and the pictures say what.
Autofocus stays on its stock rows, so it looks at another part of the frame than the picture shows: focus by hand for the comparison.

The design is four table words (levels 16/17 of the helper): the first four column bytes of matrix rows 3, 5, 6 and 13, of which only column
2's byte changes (the four FF 4K modes' column; no other mode uses it); row 4, the start's high bits, keeps its value and is a guard. The guards are each row's own register pointer, the column bytes after the
word, the column map entries of the four modes, and the three autofocus cells (they must be stock: another sensor step has to be put back first).
fhband v1 (test 0) moved the autofocus rows by mistake: a tester measured a shift of 0.7 %.
fhband v2 (start 83) RAN on an A1 II (kit 5.0, its issue 4, 2026-12-25): no restart, the framing seemed to move, but a strong blue cast and a fine pattern of
horizontal bands that repeats every 8 sensor rows. 83 is 4 rows off the 8-row step the sensor takes its start on (build/a1_rows.py). v3 starts at 79.
fhband v3 (start 79) RAN on an A1 II (kit 5.2, its issue 4, 2026-12-26): the framing moved up by 9.26 % (224 rows = 9.22 %), the blue cast and the 8-row
bands were gone, but bands every 30 binned rows stayed. They are the design's own: the camera corrects the rows of the sensor's autofocus pixels by a map that
repeats every 30 rows and starts at the row in the picture record, and this design leaves that row stock. 224 is no multiple of 30. v4 moves the window by
120 rows, so the map meets the right rows again, and stays on the 8-row and the 16-row step. v4 has not run on a camera.
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "modding/designs"
V2, V3 = "--v2" in sys.argv, "--v3" in sys.argv
VER = 2 if V2 else 3 if V3 else 4
sys.argv = [sys.argv[0]]                                # the builders below read their own options at import
sys.path.insert(0, str(ROOT / "build"))
import a1_rows as R  # noqa: E402
import build_og_a1 as A1  # noqa: E402
import build_og_a1m2 as M2  # noqa: E402

STOCK_ROWS = (2, 8, 2430, 8, 2)                         # stream-0 [11] .. [15] of the 4K modes
BAND_START, UP = 527, 120                               # the 4K modes' own fixed band starts there (a1_rows.check_stock); v4 moves the picture up by 120 rows
START, ROWS4 = {2: 83, 3: 79, 4: BAND_START - 2 * UP}[VER], (sum(STOCK_ROWS) + 2) // 4      # v3: the start of the full-height designs of that day; the stock row count
# the build id is printed by the kit's library, compared by its runner
BODIES = ((A1, f"fhband_a1_v{VER}", "ILCE-1 (A1), firmware 4.00", "A1",
           {2: "cd02b02f599e9b6ff5e94c16bd30fbfc", 3: "8c2c983cff3b9a97135b9e7ff8e64dda", 4: "063d87d3f859ca23b05d8a6434b68782"}[VER]),
          (M2, f"fhband_a1m2_v{VER}", "ILCE-1M2 (A1 II), firmware 4.00", "A1 II",
           {2: "87f9e3a5600caa03345e025268eb1d68", 3: "f7646ed5926ed7c41b39d8f922888386", 4: "6ed9b0a4b6baa71a29127b9647d35336"}[VER]))


def build(G, name, camera, short, build_id):
    assert ROWS4 == 613 and (V2 or V3 and START == 79 or START == 287)
    idx, _, mrows = G.check_sensor_facts()
    assert tuple(G.row(G.S0, idx[0])[11:16]) == STOCK_ROWS
    _, shadow = G.matrix_rows()
    at = lambda off: G.MATRIX + G.MROW * mrows[off]
    sites, guards = [], []
    for off, (o, nv) in sorted(G.window_edits(START, ROWS4).items()):
        a = at(off) + 4
        if o == nv:                                         # v4: the start's high bits stay; the cell must be stock all the same
            assert G.rd(a, 4)[G.MCOL] == o
            guards.append({"ram_address": hex(at(off)), "bytes": G.rd(at(off), 16).hex(), "note": f"matrix row {mrows[off]}: its register pointer and columns 0 to 11, "
                           f"among them column 2 ({G.CELL_NAMES[off]}, {o}: the design keeps it)"})
            continue
        old = G.rd(a, 4)
        assert old[G.MCOL] == o and struct.unpack("<I", G.rd(at(off), 4))[0] == shadow + off
        new = bytes(nv if k == G.MCOL else b for k, b in enumerate(old))
        reg = struct.unpack_from("<H", G.X, shadow + off - 2 - G.B)[0]
        sites.append({"ram_address": hex(a), "old": old.hex(), "new": new.hex(),
                      "note": f"register matrix row {mrows[off]} (sensor register {reg:#06x}, shadow +{off:#x}), columns 0 to 3: column 2 {o} -> {nv} ({G.CELL_NAMES[off]})"})
        guards.append({"ram_address": hex(at(off)), "bytes": G.rd(at(off), 4).hex(), "note": f"matrix row {mrows[off]}: its register pointer"})
        guards.append({"ram_address": hex(a + 4), "bytes": G.rd(a + 4, 16).hex(), "note": f"matrix row {mrows[off]}: columns 4 to 19"})
    guards.append({"ram_address": hex(G.COLMAP + 4 * idx[0]), "bytes": G.rd(G.COLMAP + 4 * idx[0], 16).hex(), "note": "column map: the four FF 4K modes use column 2"})
    for off in G.AF_EDITS:
        guards.append({"ram_address": hex(at(off) + 4), "bytes": G.rd(at(off) + 4, 4).hex(),
                       "note": f"matrix row {mrows[off]} (shadow +{off:#x}), columns 0 to 3: the autofocus rows' cell must be stock"})
    guards.sort(key=lambda g: int(g["ram_address"], 16))
    new_sites = [(int(s["ram_address"], 16), bytes.fromhex(s["new"])) for s in sites]
    rows, stock = R.require(G, new_sites, G.MODES, name, old=VER < 4), R.rows_of(G, [])
    same = ("sent", "tables_count", "picture_stage_waits_for", "autofocus_stage_waits_for", "autofocus_rows")
    assert all(rows[k] == stock[k] for k in same) and rows["sent"] == 2725 and rows["shared_interface_differs"] == [], rows
    shift = (G.row(G.LC, idx[0])[4] - (START + 4 + 2 * STOCK_ROWS[0])) / 2 / STOCK_ROWS[2]      # the stage's first row: stock LC [4] 535, now start + 4 + lead
    assert VER < 4 or (rows["autofocus_map_off"] == -UP and abs(shift * STOCK_ROWS[2] - UP) < 1e-9), (rows, shift)
    lo = min(at(o) for o in mrows)
    out = {"design": name, "build_id": build_id, "build": G.BUILD, "camera": camera,
           "title": f"{short} test 7: the picture window of the 4K sensor mode switched on and moved " + (
               "to the top of the sensor, same number of rows as stock" if VER < 4 else f"up by {UP} rows of the picture, same number of rows as stock"),
           "kind": "ram_words", "artifact": "cpapp-b.bin, its loaded image in coprocessor RAM: the words are in the file, the change is made in RAM only",
           "artifact_sha256": G.SHA, "generated_by": "build/build_a1_window.py",
           "status": "built from the firmware files; the rows were counted with build/a1_rows.py; never run on a camera",
           "table": f"sensor register matrix {G.MATRIX:#x} (32-byte rows: register pointer, one byte per column), column 2 = the four FF 4K modes",
           "summary": {"words": len(sites), "guards": len(guards), "window": {"on": [0, 1], "start": [382, START], "rows_div_4": [1714, ROWS4]},
                       "rows_per_frame": {k: rows[k] for k in same}, "expected": {
                           "window registers obeyed": f"a normal 16:9 picture whose framing is moved UP by about {100 * shift:.0f} % of the picture height",
                           "window registers not obeyed": "a picture exactly like stock: do not go on to the full height" if VER < 4 else "a picture exactly like stock",
                           "restart": "the sensor sends something else with the window on: the dump says what",
                           **({} if V2 else {"blue cast or bands": "the start row is not the whole cause: do not go on to the full height"} if V3 else
                              {"bands every 30 rows": "the maps of the autofocus pixels' rows do not work as a1_rows.py reads them"})}},
           "sites": sites, "guards": guards,
           "word_regions": {"FIT": [hex(lo), hex(lo + G.MROW * 24)], "FRAMES": [], "guard_only": [[hex(G.COLMAP), hex(G.COLMAP + 4 * G.NMODES)]],
                            "note": "for a helper header in the gen_*_write.py form: sites only in the register matrix's first 24 rows, guards also in the column map"},
           "precondition": "written in USB Mass Storage, before the camera enters Movie; every other sensor step put back first",
           "restore": "write the old words back, or take the battery out",
           "not_shown": ["a clean picture: v3, moved by 224 rows, ran on an A1 II with bands every 30 rows; that a multiple of 30 rows is free of them is worked out "
                         "from the maps in the firmware file, not seen on a camera", "anything else on a camera"] if VER == 4 else
                        ["that the 4K sensor mode obeys the window registers (no stock 4K mode switches them on)", "anything on a camera"] if V2 else
                        ["a clean picture: the start row is worked out from Sony's own tables and code, not seen on a camera (v2, start 83, ran on an A1 II with a "
                         "blue cast and bands)", "anything else on a camera"]}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    print(name, out["summary"]["window"], "| rows", out["summary"]["rows_per_frame"], "| framing up %.2f %%" % (100 * shift))
    for s in sites:
        print("  ", s["ram_address"], s["old"], "->", s["new"], s["note"])


if __name__ == "__main__":
    for body in BODIES:
        build(*body)
