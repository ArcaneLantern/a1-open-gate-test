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
    repeats every 4 rows of the picture = 8 rows of the sensor. The v3 designs start at 79, which is also right in groups of 16. Test 7 v3 ran on an
    A1 II (kit 5.2, 2026-12-26): the strong cast and the 8-row pattern were gone.

Where the autofocus pixels are (2026-12-26): in fixed rows of the sensor, the same ones in every 60 physical rows. The camera corrects them by maps.
  - every movie picture record points to up to three maps (+0x948, +0x94c, +0x950: one bit per row, lowest bit first; +0x958 = their length in 32-bit
    words; the loader is at A1 II 0x7def90) and says at +0x95e which sensor row the stage's first row is. In all six stock settings that is the real one.
  - where the picture lies elsewhere the camera corrects the wrong rows, and the real autofocus rows stay dark in blue: bands every 60 physical rows (30
    rows of the 4K picture). A clip of fhband_a1m2_v1, which delays the picture by 20 rows, has its blue dips on rows 9 to 11 and 14 to 16 of
    every 30 sensor rows; the third map marks 9, 10, 15, 16. Test 7 v3 moves the picture by 224 rows and leaves the records alone: bands too.
  - so a design writes the row it uses into +0x95e (the full-height designs do), or moves the picture by a multiple of 30 rows (test 7 v4: 120).

Record fields that follow a row count (2026-12-26): 268 16-bit fields of a picture-record pair follow one of the frame's row counts by the same rule in
all six stock settings. The v2 and v3 designs left 16 of them at the stock margin above the picture (8 rows, where their frames have 6 and 4).
The pair for RAW output over HDMI (modes 0x2820 and 0x28c0) leaves 302 fields empty in stock where the 4K pair holds a value (90 of the 268 among them), and
they must stay empty. v1 to v3 wrote row counts into 98 of them (the full open gate) or 8 (the bottom band, whose v4 is right). The mode swap fills them all.

Which columns a half of the picture hands on (2027-01-02): a picture is worked on in two halves, a left and a right record. Each half hands its columns on from number +0x55e to
number +0x562, and every stage behind it waits for +0x62e + 1 = +0x6b0 of them: +0x562 - +0x55e + 1 = +0x62e + 1 = +0x6b0 in all movie records of both bodies (check_stock).
  - so +0x55e is a COLUMN: 0 in the left half, 16 or 32 in the right one, the overlap of the two. The builders took it for the stage's first ROW rounded up to 16, because the four
    records they fit their rules on obey that by chance, and moved it with the stage. Modes 0x7e0 and 0xaa0 both start on row 18 and have 32 and 16
  - the right half then hands on fewer columns than are waited for, no picture is ever finished, and the camera core restarts itself: 832 of 1,280 in the bottom band up to v5
    (test 5), 1,264 of 1,280 in ogsq and ogh2880 v3 and v4, whose stage starts on row 18. ogsq v2 and v5 start on the stock row 14, so the wrong rule gave the right 16
  - this is what was left open on 2026-12-26: ogsq_a1m2_v4 obeyed every rule about rows and RESTARTED an A1 II, twice (kit 5.3), where v2 had recorded (kit 5.0) and v5 records
    (kit 5.4). Every design with this fault that ran restarted its camera; none has run yet with the value put right, so a run is still the proof
v5 is v2 with the window's start on 87 and nothing else. It keeps the stock 8 in the 16 margin fields where its frame has 6 (stock_margin below), and its window lies inside the rows
Sony's own full-height modes read, 82 .. 5,889 (inside below: a precaution, not a proven rule: test 7 v3 ran with its window on 79 and the stock height).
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
       "ogm2_a1m2_v2": False, "fhband_a1m2_v3": True, "ogsq_a1m2_v4": False, "ogsq_a1_v1": False, "ogbb0_a1_v1": True, "ogbb16_a1_v1": False,
       "ogsq_a1m2_v5": True, "ogsq_a1_v5": True, "ogh2880_a1_v5": True, "ogh2880_a1_v6": True, "ogbb_a1_v1": False}
# False = bands or a colour cast: fhband v1 every 30 rows (measured in the clip of 2026-11-26), ogbb0 "faint interlaced-looking lines" in live view
# (2026-11-30), v2 every 4 rows with a strong blue cast, fhband v3 every 30 rows
CLEAN = {"fhband_a1m2_v1": False, "ogbb0_a1_v1": False, "fhband_a1m2_v2": False, "ogsq_a1m2_v2": False, "fhband_a1m2_v3": False,
         "ogsq_a1m2_v5": True, "ogsq_a1_v5": True, "ogh2880_a1_v5": True, "ogh2880_a1_v6": True}
MAPS, MAP_WORDS, MAP_ROW, MAP_PERIOD = (0x948, 0x94C, 0x950), 0x958, 0x95E, 60           # the autofocus pixels' rows; the period in physical rows
RECORD, RULE_FIELDS = 0xBB8, 268                        # a picture record's length; its pair's fields that follow a row count in all six stock settings
COL_FIRST, COL_LAST, COL_LAST_OUT, COL_OUT = 0x55E, 0x562, 0x62E, 0x6B0                  # of a half: the first and the last column it hands on; the last one and how many are waited for
OTHER_FAULT = {"ogm2_a1m2_v2"}                          # restarted although no stage waits for a missing row or column: the mode swap has another fault, not known
FULL_HEIGHT = {0x5000: 6, 0x5020: 3, 0xA000: 1}         # Sony's modes that read the whole height: physical rows per row sent
SONY_ROWS = (82, 5889)                                  # the first and the last physical row any of them sends (check_stock)
MARGIN_FIELDS = (0x036, 0x05A, 0x072, 0x0BA, 0x0D2, 0x0EA, 0x10A, 0x122)                 # of each half: the margin above the picture that v2, v3 and v5 leave at the stock 8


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
    sent = []
    for m, b in FULL_HEIGHT.items():
        s0, first = im.row(G.S0, ids.index(m)), im.row(G.LC, ids.index(m))[4]
        sent += [first - b * s0[11], first - b * s0[11] + b * sum(s0[11:16]) - 1]
    assert (min(sent), max(sent)) == SONY_ROWS, sent
    for a, code in MAGNIFIER[G.BUILD]:
        assert im.rd(a, len(code) // 2).hex() == code, hex(a)
    k4 = im.window(G.MCOL)
    assert k4 == {"mode": 0x14, "on": 0, "A": 382, "B": 1714, "s": 6, "n": 25, "n33": 58}, k4
    # the records and layouts of the movie pairs count in these rows
    recs = maps = 0
    for fam in list(G.FAMILY.values()) + list(G.OTHER.values()):
        at, m = fam
        i = ids.index(m)
        s0, s1 = im.row(G.S0, i), im.row(G.S1, i)
        P, S = s1[9] + s1[13] + s1[15], sum(s0[10:16])
        period = MAP_PERIOD // BINNING[im.window(im.column(i))["mode"]]
        for a in at.values():
            assert tuple(im.u16(a + o) for o in (0x290, 0x2A0, 0x2B4, 0x2B6)) == (P, P + S - 1, s1[9], P + s0[10] + s0[11]), (hex(m), hex(a))
            recs += 1
            assert im.u16(a + MAP_ROW) == im.row(G.CROP, i)[3], (hex(m), hex(a))            # the stage's first row, as the crop table has it
            for rows in map_rows(im, a):
                assert all(x + period in rows for x in rows if x + 2 * period <= max(rows)), (hex(m), hex(a))
                maps += 1
    assert len(row_field_rules(G)) == RULE_FIELDS
    halves = {a for r in G.S.records(G.BUILD)[0].values() if len(r) >= 2 and r[0] != r[1] for a in r[:2] if im.u16(a + COL_OUT)}      # stills and the RAW pair leave +0x6b0 empty
    for a in halves:
        assert columns(im, a) == im.u16(a + COL_LAST_OUT) + 1 == im.u16(a + COL_OUT), hex(a)
    lay = LAYOUTS[G.BUILD]
    for a in lay["4K"]:
        for pair in G.PAIRS.values():
            assert interface_differs(im, pair["L"], a) == [], hex(a)
        assert im.u16(a + LAY_INDEX) == 0
    return {"columns with a picture window that obey 4B = rows + 2": on_b, "of them A = LC[4] - binning x lead - 4": on_a,
            "columns whose autofocus rows follow n": af, "movie records that count in these rows": recs,
            "maps of the autofocus pixels' rows with a period of 60 sensor rows": maps, "record fields that follow a row count": RULE_FIELDS,
            "halves of a picture that hand on every column the next stages wait for": len(halves),
            "window and band starts on the 8-row step": sum(len(v) for v in starts.values())}


def columns(im, rec):
    """How many columns a half of the picture hands on."""
    return im.u16(rec + COL_LAST) - im.u16(rec + COL_FIRST) + 1


def column_faults(G, sites):
    """The halves that hand on another number of columns than every stage behind them waits for. The pair for RAW output over HDMI names no number: it is held against the stock one."""
    im, stock, out = Image(G, sites), Image(G), []
    for p, pair in G.PAIRS.items():
        for h, a in pair.items():
            named = im.u16(a + COL_LAST_OUT) or im.u16(a + COL_OUT)
            want = {im.u16(a + COL_LAST_OUT) + 1, im.u16(a + COL_OUT)} if named else {columns(stock, a)}
            if want != {columns(im, a)}:
                out.append("the %s half (modes %s) hands on %d of %s columns" % ({"L": "left", "R": "right"}[h], ", ".join(hex(m) for m in G.USES[p]), columns(im, a), " / ".join(map(str, sorted(want)))))
    return out


def interface_differs(im, rec, lay):
    """The shared input interface's 16-bit words that a picture record and an autofocus layout set differently: (record offset, record, layout)."""
    out = []
    for ro, lo, n in SHARED:
        for k in range(2 * n):
            a, b = im.u16(rec + ro + 2 * k), im.u16(lay + lo + 2 * k)
            if a != b:
                out.append((ro + 2 * k, a, b))
    return out


def map_rows(im, rec):
    """The rows each of a picture record's maps of the autofocus pixels marks (sets; a map without a marked row is left out)."""
    out = []
    for o in MAPS:
        a = struct.unpack("<I", im.rd(rec + o, 4))[0]
        words = struct.unpack("<%dI" % im.u16(rec + MAP_WORDS), im.rd(a, 4 * im.u16(rec + MAP_WORDS))) if a else ()
        out.append({32 * k + b for k, w in enumerate(words) for b in range(32) if w >> b & 1})
    return [s for s in out if s]


def frame_facts(im, mode, rows=None):
    """The row counts of a mode's frame that a record field may follow alone (heights are left out: a squeezed picture changes how those relate). rows = those of stage_rows."""
    i = im.G.ids().index(mode)
    s0, s1 = im.row(im.G.S0, i), im.row(im.G.S1, i)
    P, (black, lead, above, active, below, trail) = s1[9] + s1[13] + s1[15], rows or s0[10:16]
    return {"lead": lead, "trail": trail, "margin above": above, "margin below": below, "lead + margin": lead + above, "margin + trail": below + trail,
            "lead + trail": lead + trail, "both margins": above + below, "black + lead": black + lead, "autofocus + black + lead": P + black + lead,
            "sent": lead + above + active + below + trail, "black + sent": black + lead + above + active + below + trail, "stage rows to the last active one": above + active,
            "last stage row": above + active + below - 1, "first active": black + lead + above, "autofocus": P}


def stage_rows(im, mode, pair):
    """The frame as stream-0 would tell it if the records' stage were its own: (black, lead, above, active, below, trailing rows). For a stage of the stock size further down in a taller
    frame (the bottom band); None for anything else."""
    i = im.G.ids().index(mode)
    s0, s1, own = im.row(im.G.S0, i), im.row(im.G.S1, i), Image(im.G).row(im.G.S0, i)
    size, first = sum(own[12:15]), {im.u16(a + 0x2B6) for a in pair.values()}
    lead = min(first) - (s1[9] + s1[13] + s1[15]) - s0[10]
    trail = sum(s0[11:16]) - lead - size
    if len(first) > 1 or {im.u16(a + 0x0E) for a in pair.values()} != {size} or sum(s0[12:15]) <= size or lead < 0 or trail < 0:
        return None
    return (s0[10], lead, *own[12:15], trail)


_RULES = {}


def row_field_rules(G):
    """{(half, offset): [(fact, factor, constant)]}: the record fields that follow a row count by one rule in all six stock movie settings."""
    if G.BUILD not in _RULES:
        im, found = Image(G), {}
        fam = list(G.FAMILY.values())
        pairs = fam + list(G.OTHER.values())
        facts = [frame_facts(im, m) for _, m in pairs]
        usable = [k for k in facts[0] if len({f[k] for f in facts[:len(fam)]}) > 1]
        for h in "LR":
            for o in range(0, RECORD, 2):
                v = [im.u16(at[h] + o) for at, _ in pairs]
                if len(set(v[:len(fam)])) == 1:
                    continue
                for k in usable:
                    for q in (1, 2, 4, 8, 16, 32, 64):                                       # quarters: factors 1/4 to 16
                        c = {4 * x - q * f[k] for x, f in zip(v, facts)}
                        if len(c) == 1:
                            found.setdefault((h, o), []).append((k, q, c.pop()))
        _RULES[G.BUILD] = found
    return _RULES[G.BUILD]


def leftovers(G, sites, mode=0x8C0):
    """Record fields that do not hold what the design's own frame asks for, or the stage's place in it for the bottom band: [(half, offset, value, [wanted])]. None for the mode swap and
    for a stage that is neither the frame's nor of the stock size."""
    im = Image(G, sites)
    f = frame_facts(im, mode)
    pair = G.PAIRS[next(p for p, modes in G.USES.items() if mode in modes)]
    if im.window(im.column(G.ids().index(mode)))["mode"] != 0x14:
        return None
    if any(im.u16(a + 0x2B6) != f["autofocus + black + lead"] for a in pair.values()):
        own = stage_rows(im, mode, pair)
        if own is None:
            return None
        f = frame_facts(im, mode, own)
    out, stock = [], Image(G)
    f0 = frame_facts(stock, mode)
    for (h, o), rules in sorted(row_field_rules(G).items()):
        v, want, own = im.u16(pair[h] + o), sorted({(q * f[k] + c) / 4 for k, q, c in rules}), stock.u16(pair[h] + o)
        if own not in {(q * f0[k] + c) / 4 for k, q, c in rules}:                            # the RAW-output pair leaves it empty
            assert own == 0, (h, hex(o), own)
            want = [0]
        if v not in want:
            out.append((h, o, v, want))
    return out


def filled(G, sites):
    """Fields that the pair for RAW output over HDMI leaves empty where the 4K pair holds a value, and that the design fills: [(half, offset, value)]."""
    im, stock = Image(G, sites), Image(G)
    four_k, raw = (G.PAIRS[next(p for p, modes in G.USES.items() if m in modes)] for m in (0x8C0, 0x2820))
    assert four_k != raw
    return [(h, o, im.u16(raw[h] + o)) for h in "LR" for o in range(0, RECORD, 2) if stock.u16(four_k[h] + o) and not stock.u16(raw[h] + o) and im.u16(raw[h] + o)]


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
    if w["mode"] in BINNING:                            # the sensor row the stage really starts on, against the one its record names for the maps
        stock, b = Image(G), BINNING[w["mode"]]
        j = next(j for j in range(G.NMODES) if stock.column(j) == c)
        lc, lead = stock.row(G.LC, j)[4], stock.row(G.S0, j)[11]
        first = w["A"] + 4 if w["on"] else lc - b * lead                                    # physical; as in check_stock
        base = lc - b * stock.row(G.CROP, j)[3]
        off, rest = divmod(first - base + b * (out["picture_starts_at"] - out["picture_rows_start_at"]) - b * im.u16(recs[0] + MAP_ROW), b)
        assert rest == 0
        out["autofocus_map_off"], out["autofocus_map_period"] = off, MAP_PERIOD // b
    assert len({im.u16(r + 0x290) for r in recs}) == len({im.u16(r + 0x2B6) for r in recs}) == 1
    return out


def faults(r):
    out = []
    for who, key in (("the picture stage", "picture_stage_waits_for"), ("the autofocus stage", "autofocus_stage_waits_for")):
        if r[key] > r["sent"]:
            out.append(f"{who} waits for {r[key]} rows, the sensor sends {r['sent']}")
    return out


def picture_faults(r):
    k, off = r.get("window_start_off_step", 0), r.get("autofocus_map_off", 0)
    out = [f"the picture window starts at {r['window']['A']}, {k} rows off the sensor's {STEP}-row step: blue cast and bands"] if k else []
    if off % r.get("autofocus_map_period", 1):
        out.append(f"the picture lies {off} rows from where its record places it: bands every {r['autofocus_map_period']} rows")
    return out


def outside(r):
    """Where the picture window leaves the rows that Sony's own full-height modes read (nobody has shown that this is a fault)."""
    w = r["window"]
    if not w["on"]:
        return []
    last = w["A"] + 2 * 4 * w["B"] - 1                                                      # 4 B rows of 2 physical ones: rows sent + 2
    return [f"the picture window covers physical rows {w['A']} to {last}, Sony's own modes {SONY_ROWS[0]} to {SONY_ROWS[1]}"] if w["A"] < SONY_ROWS[0] or last > SONY_ROWS[1] else []


def only_stock_margin(G, left):
    """True if the leftover fields are just the 16 (or, in the RAW pair, those of them it uses) for the margin above the picture, at the stock 8."""
    return bool(left) and all(o in MARGIN_FIELDS and v == 8 for _, o, v, _ in left)


def require(G, sites, modes, label="", old=False, raw_pair=True, stock_margin=False, inside=False, all_columns=True):
    """For the builders, in every one of the modes: no stage may wait for a row the sensor does not send; the picture window starts on the sensor's 8-row
    step; the picture lies where its record places it on the maps of the autofocus pixels; no record field keeps another frame's row count; and the pair
    for RAW output over HDMI keeps its empty fields (raw_pair=False: not asked, for the mode swap, which fills them all). old = a design of 2026-12-24 or
    12-25, rebuilt as it was (only the first of these). stock_margin = v5 and v6, which keep the stock margin in the 16 fields v2 kept it in, and there only.
    inside = the window must lie in the rows Sony's own modes read. all_columns = each half of the picture hands on every column the stages behind it wait for (False only to
    rebuild a design from before 2027-01-02 as it was). Returns one mode's rows."""
    r = None
    assert not all_columns or not column_faults(G, sites), (label, column_faults(G, sites))
    for m in modes:
        r = rows_of(G, sites, m)
        assert not faults(r), (label, hex(m), faults(r))
        assert old or not picture_faults(r), (label, hex(m), picture_faults(r))
        left = leftovers(G, sites, m)
        assert old or not left or (stock_margin and only_stock_margin(G, left)), (label, hex(m), [(h, hex(o), v, want) for h, o, v, want in left])
        assert not stock_margin or (m not in G.USES["A"]) or len(left) == 2 * len(MARGIN_FIELDS), (label, hex(m), len(left))
        assert not inside or not outside(r), (label, hex(m), outside(r))
    assert old or not raw_pair or not filled(G, sites), (label, "the RAW pair's empty fields", [(h, hex(o), v) for h, o, v in filled(G, sites)][:12])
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
            r, short = rows_of(G, design_sites(f.stem)), column_faults(G, design_sites(f.stem))
            bad, blue, left, full = faults(r) + short[:1], picture_faults(r), leftovers(G, design_sites(f.stem)), filled(G, design_sites(f.stem))
            seen, clean = RAN.get(f.stem), CLEAN.get(f.stem)
            good = seen is None or f.stem in OTHER_FAULT or (seen == (not bad) and (clean is None or clean == (not blue)))
            agree = "" if seen is None else "   | camera: " + ("ran" if seen else "restarted") + ("" if clean is None else ", clean picture" if clean else ", bands or a colour cast")
            agree += "" if seen is None else " (another fault than missing rows or columns)" if f.stem in OTHER_FAULT else " = as the rules say" if good else "  !! THE RULES SAY OTHERWISE"
            ok &= good
            blue = blue + outside(r)
            left_text = [] if not left else ["%d margin fields kept at the stock 8 on purpose, as in v2" % len(left)] if f.stem.endswith(("_v5", "_v6")) and only_stock_margin(G, left) else \
                        ["%d record fields with another frame's row count" % len(left)]
            print("   %-20s sent %4d  picture stage %4d  autofocus stage %4d  -> %s%s"
                  % (f.stem, r["sent"], r["picture_stage_waits_for"], r["autofocus_stage_waits_for"], "; ".join(bad + blue + left_text
                                                                                                             + (["%d empty RAW fields filled" % len(full)] if full else [])) or "right", agree))
    print("every camera result agrees with the rules" if ok else "!! A CAMERA RESULT DISAGREES WITH THE RULES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
