# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00 and A1 II 4.00, test 7: the sensor's picture window switched on and MOVED to the top of the sensor, not made taller (2026-12-24).

  C:\\Python313\\python.exe -B build\\build_a1_window.py [--out DIR]      writes modding/designs/fhband_a1_v2.json and fhband_a1m2_v2.json

Why: the full open gate (build_og_a1.py, build_og_a1m2.py, v2) rests on the picture's own window registers (build/a1_rows.py), which the 4K sensor
mode leaves switched off. This design checks just those registers, with nothing else changed and with exactly the stock number of rows:
  on 0 -> 1, start 382 -> 83 (active row 0), rows / 4 1714 -> 613 (4 x 613 = the stock 2,450 rows + 2)
so no stage of the camera core can wait for a row that does not come: 263 + 12 + 2,450 = 2,725 rows, as stock.
  - the framing moves UP by about 220 binned rows, 9 % of the picture height: the window registers work in the 4K mode. Go on to the full height.
  - the picture is exactly as stock: the switch is not obeyed in this mode. The full-height design would restart the camera; do not run it.
  - a restart, or a broken picture: the sensor sends something else with the switch on; the dump and the pictures say what.
Autofocus stays on its stock rows, so it looks at another part of the frame than the picture shows: focus by hand for the comparison.

The design is five table words (levels 16/17 of the helper): the first four column bytes of matrix rows 3, 4, 5, 6 and 13, of which only column
2's byte changes (the four FF 4K modes' column; no other mode uses it). The guards are each row's own register pointer, the column bytes after the
word, the column map entries of the four modes, and the three autofocus cells (they must be stock: another sensor step has to be put back first).
fhband v1 (test 0) moved the autofocus rows by mistake: a tester measured a shift of 0.7 %. Nothing here has run on a camera.
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTDIR = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "modding/designs"
sys.argv = [sys.argv[0]]                                # the builders below read their own options at import
sys.path.insert(0, str(ROOT / "build"))
import a1_rows as R  # noqa: E402
import build_og_a1 as A1  # noqa: E402
import build_og_a1m2 as M2  # noqa: E402

STOCK_ROWS = (2, 8, 2430, 8, 2)                         # stream-0 [11] .. [15] of the 4K modes
START, ROWS4 = 91 - 2 * STOCK_ROWS[0] - 4, (sum(STOCK_ROWS) + 2) // 4      # the rules of a1_rows.py for active row 0, and the stock row count
BODIES = ((A1, "fhband_a1_v2", "ILCE-1 (A1), firmware 4.00", "A1", "cd02b02f599e9b6ff5e94c16bd30fbfc"),        # the build id is printed by the
          (M2, "fhband_a1m2_v2", "ILCE-1M2 (A1 II), firmware 4.00", "A1 II", "87f9e3a5600caa03345e025268eb1d68"))   # kit's library, compared by its runner


def build(G, name, camera, short, build_id):
    assert (START, ROWS4) == (83, 613)
    idx, _, mrows = G.check_sensor_facts()
    assert tuple(G.row(G.S0, idx[0])[11:16]) == STOCK_ROWS
    _, shadow = G.matrix_rows()
    at = lambda off: G.MATRIX + G.MROW * mrows[off]
    sites, guards = [], []
    for off, (o, nv) in sorted(G.window_edits(START, ROWS4).items()):
        if o == nv:
            continue
        a = at(off) + 4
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
    rows, stock = R.require(G, new_sites, G.MODES, name), R.rows_of(G, [])
    same = ("sent", "tables_count", "picture_stage_waits_for", "autofocus_stage_waits_for", "autofocus_rows")
    assert all(rows[k] == stock[k] for k in same) and rows["sent"] == 2725 and rows["shared_interface_differs"] == [], rows
    shift = (G.row(G.CROP, idx[0])[3] - STOCK_ROWS[0]) / STOCK_ROWS[2]      # stock active row 222; the new one lies 2 rows below active row 0
    lo = min(at(o) for o in mrows)
    out = {"design": name, "build_id": build_id, "build": G.BUILD, "camera": camera,
           "title": f"{short} test 7: the picture window of the 4K sensor mode switched on and moved to the top of the sensor, same number of rows as stock",
           "kind": "ram_words", "artifact": "cpapp-b.bin, its loaded image in coprocessor RAM: the words are in the file, the change is made in RAM only",
           "artifact_sha256": G.SHA, "generated_by": "build/build_a1_window.py",
           "status": "built from the firmware files; the rows were counted with build/a1_rows.py; never run on a camera",
           "table": f"sensor register matrix {G.MATRIX:#x} (32-byte rows: register pointer, one byte per column), column 2 = the four FF 4K modes",
           "summary": {"words": len(sites), "guards": len(guards), "window": {"on": [0, 1], "start": [382, START], "rows_div_4": [1714, ROWS4]},
                       "rows_per_frame": {k: rows[k] for k in same}, "expected": {
                           "window registers obeyed": f"a normal 16:9 picture whose framing is moved UP by about {100 * shift:.0f} % of the picture height",
                           "window registers not obeyed": "a picture exactly like stock: do not go on to the full height",
                           "restart": "the sensor sends something else with the window on: the dump says what"}},
           "sites": sites, "guards": guards,
           "word_regions": {"FIT": [hex(lo), hex(lo + G.MROW * 24)], "FRAMES": [], "guard_only": [[hex(G.COLMAP), hex(G.COLMAP + 4 * G.NMODES)]],
                            "note": "for a helper header in the gen_*_write.py form: sites only in the register matrix's first 24 rows, guards also in the column map"},
           "precondition": "written in USB Mass Storage, before the camera enters Movie; every other sensor step put back first",
           "restore": "write the old words back, or take the battery out",
           "not_shown": ["that the 4K sensor mode obeys the window registers (no stock 4K mode switches them on)", "anything on a camera"]}
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    print(name, out["summary"]["window"], "| rows", out["summary"]["rows_per_frame"], "| framing up %.2f %%" % (100 * shift))
    for s in sites:
        print("  ", s["ram_address"], s["old"], "->", s["new"], s["note"])


if __name__ == "__main__":
    for body in BODIES:
        build(*body)
