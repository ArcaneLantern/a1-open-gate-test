# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00 (a1_400) and A1 II 4.00 (a1m2_400): how many rows the sensor sends per frame, and how many the camera core waits for (2026-12-24).

  C:\\Python313\\python.exe -B build\\a1_rows.py            stock facts of both bodies, then one line per sensor design

A stage that waits for rows that never come is what restarts these cameras ("S-Ele Refresh ng force exception", A1 pc 0x42b1ba, A1 II pc
0x509c76). The builders (build_og_a1.py, build_og_a1m2.py, *_band.py, build_og_a1m2_m2.py) refuse a design that waits for more than it gets.

What a frame is made of (the A9 III's row counting, work/a9m3_startset/START_SETS.md section 5, holds on these bodies):
  rows 0 .. P-1            autofocus rows, P = stream-1 [9] + [13] + [15]
  rows P .. P+S-1          picture rows, S = stream-0 [10] + ... + [15]: 12 or 24 black rows, lead rows [11], the stage's rows, trailing rows [15]

What the sensor sends (register matrix: the slot at shadow +o holds the value of the register whose number lies at +o - 2):
  autofocus rows           slots +0x20 (reg 0x0029, start s), +0x24 (0x002a, half-height n), +0x90 (0x005d): [13] = k x n + c per sensor mode
  picture rows             THEIR OWN WINDOW: slot +0x38 (reg 0x0039) on / off; +0x0c / +0x10 (0x001f / 0x0020) start A, low byte / high bits;
                           +0x14 / +0x18 (0x0021 / 0x0022) rows B, low byte / high bits
    - on:  the rows from A on. In every cropped movie column (sensor modes 0x12, 0x14, 0x17) 4 x B = rows sent + 2 (rows sent = stream-0 [11] +
           ... + [15]); in modes 0x14 and 0x17 A = LC [4] - binning x stream-0 [11] - 4, exactly, in all four columns.
    - off: the mode's own fixed band (the 16:9 band in the 4K modes, whose A and B cells hold the dummies 382 / 1714).
  Up to 2026-12-23 the designs took the first three slots for the picture's window. They are the autofocus rows' only: the picture kept its
  16:9 band and the full-height tables waited for rows that never came.

What waits: the picture stage (record +0x2a0 = its last row) and the autofocus stage (layout +0xb4 = its last row). The rule gives every camera
result of the window and autofocus designs so far: see RAN below. Nothing is written or sent to a camera.

Where the picture window may start (2026-12-25, after kit 5.0 ran on an A1 II): in steps of 8 physical rows, counted from the mode's own band.
  - every stock window of a movie sensor mode starts on the same place in a group of 8 rows as that mode's fixed band: 7 mod 8 in modes 0x14 and
    0x17 (799, 1343, 975, 1335; the bands 527 and 519), 5 mod 8 in mode 0x12 (1341; the band 541). The three starts of the 4K sensor mode 0x14
    (527, 799, 1343) are even the same place in a group of 16 rows
  - the focus magnifier, the only code that moves the window, rounds its position down to 8 rows (A1 0x348b0c clears the low three bits; A1 II
    0x3d4b64 divides by the step at object +0x6a6, which 0xa0d792 sets to 8)
  - the designs of 2026-12-24 (v2) start at 83, 3 mod 8. On the camera they recorded without a restart, with a strong blue cast and a pattern that
    repeats every 4 rows of the picture = 8 rows of the sensor. The v3 designs start at 79, which is also right in groups of 16.
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLOT_ON, SLOT_A, SLOT_B = 0x38, (0x0C, 0x10), (0x14, 0x18)
SLOT_S, SLOT_N, SLOT_N33 = 0x20, 0x24, 0x90
BINNING = {0x12: 1, 0x14: 2, 0x17: 3}                  # the movie sensor modes: physical rows per row sent
AF_ROWS = {0x12: (4, 14), 0x14: (4, 14), 0x17: (4, 28), 0x02: (2, 14), 0x04: (2, 14), 0x06: (2, 14), 0x21: (2, -1)}   # stream-1 [13] = k x n + c
# autofocus layouts (ZafSgcTable) by drive mode: the 4K modes' and 0x5020's; the A1 has one per mode, the A1 II two (0x2b0 bytes each)
LAYOUTS = {"a1m2_400": {"4K": (0xE18E14, 0xE190C4), 0x5020: (0xE1B914, 0xE1BBC4), "size": 0x2B0},
           "a1_400": {"4K": (0xC21E54,), 0x5020: (0xC23444,), "size": 0x270}}
LAY_LAST, LAY_INDEX = 0xB4, 0x64                        # last row the autofocus stage waits for; which input interface it uses
SHARED = ((0x274, 0x88, 17), (0x2B8, 0xCC, 7), (0x2D4, 0xE8, 7))      # record offset, layout offset, 32-bit words: the shared input interface
STEP, PHASE = 8, {0x12: 5, 0x14: 7, 0x17: 7}            # the picture window's start, physical rows: PHASE mod STEP per movie sensor mode
MAGNIFIER = {"a1_400": ((0x348B0C, "22f00700"),),       # bic r0, r2, #7
             "a1m2_400": ((0xA0D70C, "4ff0080e"), (0xA0D792, "84f8a6e6"),                    # mov lr, #8 / strb lr, [r4, #0x6a6]
                          (0x3D4B64, "94f8a606"), (0x3D4B6C, "91fbf0f1"), (0x3D4B70, "01fb00f5"))}      # ldrb r0 / sdiv r1, r1, r0 / mul r5, r1, r0
# what ran on a camera (evidence/a1/tester_*, evidence/a1m2/tester_*): design -> True = ran, False = restarted
RAN = {"fhband_a1m2_v1": True, "ogsq_a1m2_v1": False, "ogbb_a1m2_v1": False, "ogm2_a1m2_v1": False, "fhband_a1m2_v2": True, "ogsq_a1m2_v2": True,
       "ogm2_a1m2_v2": False, "ogsq_a1_v1": False, "ogbb0_a1_v1": True, "ogbb16_a1_v1": False}
CLEAN = {"fhband_a1m2_v1": True, "ogbb0_a1_v1": True, "fhband_a1m2_v2": False, "ogsq_a1m2_v2": False}       # False = blue cast and bands
OTHER_FAULT = {"ogm2_a1m2_v2"}                          # restarted although no stage waits for a missing row: the mode swap has another fault


class Image:
    """The camera core's image with patches laid over it: rd(address, n), u16(address)."""

    def __init__(self, G, sites=()):
        self.G, self.x = G, bytearray(G.X)
        for a, b in sites:
            assert 0 <= a - G.B and a - G.B + len(b) <= len(self.x), hex(a)
            self.x[a - G.B:a - G.B + len(b)] = b

    def rd(self, a, n):
        return bytes(self.x[a - self.G.B:a - self.G.B + n])

    def u16(self, a):
        return struct.unpack_from("<H", self.x, a - self.G.B)[0]

    def row(self, tbl, i):
        return list(struct.unpack_from("<%dH" % (tbl[1] // 2), self.x, tbl[0] - self.G.B + tbl[1] * i))

    def column(self, i):
        return struct.unpack_from("<I", self.x, self.G.COLMAP - self.G.B + 4 * i)[0]

    def cell(self, off, c):
        rows, _ = self.G.matrix_rows()
        return self.x[self.G.MATRIX - self.G.B + self.G.MROW * rows[off] + 4 + c]

    def window(self, c):
        """The column's sensor mode, picture window (on, A, B) and autofocus cells."""
        ce = lambda o: self.cell(o, c)
        return {"mode": ce(0), "on": ce(SLOT_ON), "A": ce(SLOT_A[0]) | (ce(SLOT_A[1]) & 0x3F) << 8, "B": ce(SLOT_B[0]) | (ce(SLOT_B[1]) & 0x3F) << 8,
                "s": ce(SLOT_S), "n": ce(SLOT_N), "n33": ce(SLOT_N33)}


def design_sites(name):
    d = json.loads((ROOT / "modding/designs" / f"{name}.json").read_text(encoding="utf8"))
    if d.get("kind") == "ram_words":
        return [(int(s["ram_address"], 16), bytes.fromhex(s["new"])) for s in d["sites"]]
    return [(int(p["addr"], 16), bytes.fromhex(p["new"])) for p in d["patches"]]


def check_stock(G):
    """The rules above on the stock image. Returns the number of columns / records they were checked on."""
    im = Image(G)
    ids = G.ids()
    seen, on_b, on_a, af = {}, 0, 0, 0
    for i, m in enumerate(ids):
        c = im.column(i)
        w, s0, s1, lc = im.window(c), im.row(G.S0, i), im.row(G.S1, i), im.row(G.LC, i)
        sent = sum(s0[11:16])
        if w["mode"] in AF_ROWS:
            k, c0 = AF_ROWS[w["mode"]]
            assert s1[13] == k * w["n"] + c0, (hex(m), s1[13], w)
            af += c not in seen
        if w["on"] and w["mode"] in BINNING:
            assert w["on"] == 1 and 4 * w["B"] == sent + 2, (hex(m), w, sent)
            on_b += c not in seen
            if w["mode"] in (0x14, 0x17):
                assert w["A"] == lc[4] - BINNING[w["mode"]] * s0[11] - 4, (hex(m), w, lc[4], s0[11])
                on_a += c not in seen
        if not w["on"]:
            assert (w["A"], w["B"]) == (382, 1714), (hex(m), w)
        seen[c] = w
    assert (on_b, on_a) == (5, 4), (on_b, on_a)
    starts, gap = {}, {}                                # where the window and the fixed band start, per movie sensor mode
    for on in (1, 0):
        for i, m in enumerate(ids):
            w, s0, lc = seen[im.column(i)], im.row(G.S0, i), im.row(G.LC, i)
            if w["mode"] in PHASE and w["on"] == on:
                first = lc[4] - BINNING[w["mode"]] * s0[11]                                 # the first row sent
                a = w["A"] if on else first - gap[w["mode"]]
                assert gap.setdefault(w["mode"], first - a) == first - a, (hex(m), first, a)
                starts.setdefault(w["mode"], set()).add(a)
    assert all(a % STEP == PHASE[k] for k, v in starts.items() for a in v) and set(starts) == set(PHASE), starts
    for a, code in MAGNIFIER[G.BUILD]:
        assert im.rd(a, len(code) // 2).hex() == code, hex(a)
    k4 = im.window(G.MCOL)
    assert k4 == {"mode": 0x14, "on": 0, "A": 382, "B": 1714, "s": 6, "n": 25, "n33": 58}, k4
    # the records and layouts of the movie pairs count in these rows
    recs = 0
    for fam in list(G.FAMILY.values()) + list(G.OTHER.values()):
        at, m = fam
        i = ids.index(m)
        s0, s1 = im.row(G.S0, i), im.row(G.S1, i)
        P, S = s1[9] + s1[13] + s1[15], sum(s0[10:16])
        for a in at.values():
            assert tuple(im.u16(a + o) for o in (0x290, 0x2A0, 0x2B4, 0x2B6)) == (P, P + S - 1, s1[9], P + s0[10] + s0[11]), (hex(m), hex(a))
            recs += 1
    lay = LAYOUTS[G.BUILD]
    for a in lay["4K"]:
        for pair in G.PAIRS.values():
            assert interface_differs(im, pair["L"], a) == [], hex(a)
        assert im.u16(a + LAY_INDEX) == 0
    return {"columns with a picture window that obey 4B = rows + 2": on_b, "of them A = LC[4] - binning x lead - 4": on_a,
            "columns whose autofocus rows follow n": af, "movie records that count in these rows": recs,
            "window and band starts on the 8-row step": sum(len(v) for v in starts.values())}


def interface_differs(im, rec, lay):
    """The shared input interface's 16-bit words that a picture record and an autofocus layout set differently: (record offset, record, layout)."""
    out = []
    for ro, lo, n in SHARED:
        for k in range(2 * n):
            a, b = im.u16(rec + ro + 2 * k), im.u16(lay + lo + 2 * k)
            if a != b:
                out.append((ro + 2 * k, a, b))
    return out


def rows_of(G, sites, mode=0x8C0):
    """Rows sent and rows waited for, per frame, in one of the 4K modes with `sites` [(address, bytes)] laid over the image."""
    im = Image(G, sites)
    i = G.ids().index(mode)
    c = im.column(i)
    w, s0, s1 = im.window(c), im.row(G.S0, i), im.row(G.S1, i)
    k, c0 = AF_ROWS[w["mode"]]
    af = s1[9] + k * w["n"] + c0 + s1[15]                                                   # the sensor's own count, from n
    if w["on"]:
        assert w["mode"] == 0x14, w                                                         # 4 B - 2 is known for the movie modes only
        pic = 4 * w["B"] - 2
    else:                                                                                   # the fixed band of that column in the stock tables
        stock = Image(G)
        users = [j for j in range(G.NMODES) if stock.column(j) == c]
        bands = {tuple(stock.row(G.S0, j)[10:16]) for j in users}
        assert len(bands) == 1, bands
        pic = sum(bands.pop()[1:])
    pair = next(p for p, modes in G.USES.items() if mode in modes)
    recs = [G.PAIRS[pair][h] for h in "LR"]
    lays = LAYOUTS[G.BUILD]["4K"]
    out = {"window": w, "autofocus_rows": af, "sent": af + s0[10] + pic, "tables_count": s1[9] + s1[13] + s1[15] + sum(s0[10:16]),
           "picture_stage_waits_for": max(im.u16(r + 0x2A0) for r in recs) + 1, "autofocus_stage_waits_for": max(im.u16(a + LAY_LAST) for a in lays) + 1,
           "autofocus_rows_in_record": im.u16(recs[0] + 0x290), "picture_starts_at": im.u16(recs[0] + 0x2B6),
           "picture_rows_start_at": af + s0[10], "shared_interface_differs": interface_differs(im, recs[0], lays[0])}
    if w["on"]:
        out["window_start_off_step"] = (w["A"] - PHASE[w["mode"]]) % STEP
    assert len({im.u16(r + 0x290) for r in recs}) == len({im.u16(r + 0x2B6) for r in recs}) == 1
    return out


def faults(r):
    out = []
    for who, key in (("the picture stage", "picture_stage_waits_for"), ("the autofocus stage", "autofocus_stage_waits_for")):
        if r[key] > r["sent"]:
            out.append(f"{who} waits for {r[key]} rows, the sensor sends {r['sent']}")
    return out


def picture_faults(r):
    k = r.get("window_start_off_step", 0)
    return [f"the picture window starts at {r['window']['A']}, {k} rows off the sensor's {STEP}-row step: blue cast and bands"] if k else []


def require(G, sites, modes, label="", old=False):
    """For the builders: no stage may wait for a row the sensor does not send, and the picture window starts on the sensor's 8-row step, in every
    one of the modes. old = a design of 2026-12-24, rebuilt as it was (its start is off the step). Returns one mode's rows."""
    r = None
    for m in modes:
        r = rows_of(G, sites, m)
        assert not faults(r), (label, hex(m), faults(r))
        assert old or not picture_faults(r), (label, hex(m), picture_faults(r))
    return r


def main():
    sys.argv = [sys.argv[0]]
    sys.path.insert(0, str(ROOT / "build"))
    import build_og_a1 as A1
    import build_og_a1m2 as M2
    ok = True
    for G, tag in ((A1, "_a1_v"), (M2, "_a1m2_v")):
        print(f"{G.BUILD}: stock tables agree with the rules:", check_stock(G))
        st = rows_of(G, [])
        print("   stock 4K: %d rows sent, picture stage waits for %d, autofocus stage for %d" % (st["sent"], st["picture_stage_waits_for"], st["autofocus_stage_waits_for"]))
        for f in sorted((ROOT / "modding/designs").glob("*.json")):
            if tag not in f.stem or not f.stem.startswith(("fhband", "og")) or f.stem.startswith(("ogfile", "ogfilesi")):
                continue
            r = rows_of(G, design_sites(f.stem))
            bad, blue = faults(r), picture_faults(r)
            seen, clean = RAN.get(f.stem), CLEAN.get(f.stem)
            good = seen is None or f.stem in OTHER_FAULT or (seen == (not bad) and (clean is None or clean == (not blue)))
            agree = "" if seen is None else "   | camera: " + ("ran" if seen else "restarted") + ("" if clean is None else ", clean picture" if clean else ", blue cast and bands")
            agree += "" if seen is None else " (another fault than missing rows)" if f.stem in OTHER_FAULT else " = as the rules say" if good else "  !! THE RULES SAY OTHERWISE"
            ok &= good
            print("   %-20s sent %4d  picture stage %4d  autofocus stage %4d  -> %s%s"
                  % (f.stem, r["sent"], r["picture_stage_waits_for"], r["autofocus_stage_waits_for"], "; ".join(bad + blue) or "no stage waits for a missing row", agree))
    print("every camera result agrees with the rules" if ok else "!! A CAMERA RESULT DISAGREES WITH THE RULES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
