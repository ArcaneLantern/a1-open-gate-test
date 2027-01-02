# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 4.00 (a1_400) open gate, sensor and first-stage side: designs ogsq_a1_v1 / ogh2880_a1_v1 / ogbb_a1_v1 (A1 port, 2026-11-28).

  C:\\Python313\\python.exe -B build\\build_og_a1.py [--real-rows | --bottom-band] [--check]

The A1 II builder (build/build_og_a1m2.py, modding/A1M2_PORT.md section 2) on the A1's own image: the A1 carries the same sensor and its
tables are byte-identical to the A1 II's (crop, stream-0, stream-1, LC, read-out, timing, the 100-row register matrix, the column map; the
same 44 drive modes), at other addresses, and its picture records differ from the A1 II's in 16 / 19 bytes each. Every fact is asserted on
the A1 image below. A1 addresses: mode ids 0xca6b8c, matrix 0xfc60d0 (column map 0xfc6d70), geometry 0xc4c4f8, crop 0xca6c3c, stream-0
0xda5c48, stream-1 0xda6368, LC 0xda6a88, read-out 0xca8854, record selector 0x256ce4, 4K pairs A 0xbfe6f4 / 0xbff2ac (0x820, 0x8c0) and
B 0xc0b9e4 / 0xc0c59c (0x2820, 0x28c0). The stored drive-parameter record is the older 0x15c-byte one (calculator 0x348c24).

The design (unchanged from the A1 II's): the four FF 4K modes keep their sensor mode 0x14 (2x2 binning) and line timing; the sensor's own
vertical window registers (matrix column 2, shadow +0x20 6 -> 1, +0x24 25 -> 30, +0x90 58 -> 63) go to full height, so the modes read
4320 x 2880 (3:2). Default: the first scaler squeezes 2880 rows into the stock 4320 x 2430 front end (stored record +6/+7 = 27/16 over
+4/+5 = 2/1); --real-rows keeps every row; --bottom-band is the diagnostic (stock-size stage taken from active row 450).
Writes modding/designs/<name>.json and evidence/a1/sensor/*.json. Nothing is written to a firmware file or sent to a camera.

Version 2 (2026-12-24): the register-matrix rows above set the AUTOFOCUS rows only. The picture has its own window (on / off, start, rows),
switched off in the 4K modes, so v1's sensor kept sending the 16:9 band while its tables waited for 2,912 rows: that is why v1 restarted both
bodies (build/a1_rows.py). v2 sets that window too and gives the frame the 2x2 crop modes' margins: 12 black rows, 2 lead, 6 + 2880 + 6, 0
trailing = 2,906 rows, first stage 4332 x 2892.

Version 3 (2026-12-25): kit 5.0 RAN on an A1 II (its issue 4): v2 records 3840 x 2560 without a restart, with a strong blue cast and
bands that repeat every 8 sensor rows. v2's window starts at row 83; the sensor takes its start only on every eighth row, 7 mod 8 in this sensor
mode (build/a1_rows.py has the proof in Sony's own tables and code). v3 starts at 79, 15 mod 16 like the three stock starts of this mode, with the
exact frame of the 2x2 crop mode 0x7e0: 12 black rows, 6 lead, 4 + 2880 + 4, 0 trailing = the 2,906 rows of v2, so B, the read-out length and every
row count stay the ones that ran. The first stage is 4332 x 2888 and starts 2 binned rows further down (crop [3] and geometry 2, LC [4] 95). The
2,880 picture rows are the same sensor rows as in v2. Margins of 4 rows squeezed to 2 record on the FX30 and the ZV-E10 II. v3 has not run on a camera.

Version 4 (2026-12-26): as v3, with 16 more fields of each picture-record pair right. 22 fields of a pair hold the margin above the picture
(stream-0 [12]) in all six stock settings; the row model had no term for that margin alone, so v2 and v3 left 16 of them at the stock 8 while their frames
have 6 and 4. a1_rows.py now checks every record field that follows a row count, and that the picture lies where its record places it on the maps of
the autofocus pixels' rows (test 7 v3 did not, and had bands every 30 rows). --bottom-band keeps the stock stage and its margin
of 8 rows, so it never had that fault.
The second record pair (modes 0x2820 and 0x28c0, the camera's RAW output over HDMI) leaves 49 of the row fields of each record empty in stock, with
everything around them: v1 to v3 added the row difference to those zeros (442 where 0 belongs), and --bottom-band wrote 1,224 into 4 of them. In v4 they stay empty.

Version 5 (2026-12-26, the default): v4 RESTARTED an A1 II twice (kit 5.3, its issue 4), and v2 had recorded on the same camera. v3 and v4 changed the start row,
the margins and (v4) 16 record fields at once, so which of them did it is not known. v5 goes back to v2 and changes one thing: the window starts at 87, not 83, which is
on the sensor's 8-row step. The places that name that row follow it: crop [3] and geometry 2, LC [4] 95, record +0x95e and the band rows. The frame is v2's: 12
black rows, 2 lead, 6 + 2880 + 6, 0 trailing; first stage 4332 x 2892 with 4 rows to spare above and below the picture behind the first scaler, as in stock. The window
covers physical rows 87 .. 5,878, inside the rows Sony's own full-height modes read (82 .. 5,889; v4 started at 79). The 16 fields for the margin above the
picture stay at the stock 8, as in v2: a later version may correct them, one step at a time. The RAW-over-HDMI pair keeps its empty fields empty, as in v4.
87 is on the 8-row step; the three stock starts of this sensor mode also agree in steps of 16 (15 mod 16, 87 is 7). What v2 recorded repeats every 8 sensor rows, so 8 should
do. If v5 shows a pattern that repeats every 16 sensor rows, the start to try next is 95 (rows 95 .. 5,886). v5 records clean clips on both bodies
(A1 II since 26 December 2026, A1 since 28 December).

Version 6 (2026-12-31, only with --real-rows, and the default there): the real rows of v1 to v5 kept the stock vertical sampling ratio, 2/1, in the stored records. The camera's
resize calculation (A1 II 0xbced5c, A1 0xa2795e) works out from that ratio how many rows make a 16:9 picture: with 2/1 it takes the middle 4320 x 2430 of the 4320 x 2880 front
end and makes 2,560 rows of them, so a clip has the normal 16:9 framing and everything in it is 1.185 times too tall (build/emu_fit_rows_a1.py). v5's one recording (6 seconds on an A1,
30 December 2026) was judged by its bands, its colours and the seam only. v6 is v5 with the squeezed form's ratio, 27/16 over 2/1: the calculation then takes all 2,880 rows, in
the right shape. Its stored records are those of ogsq v5, its tables and picture records those of ogh2880 v5. It ran on an A1 on 31 December 2026: 11 seconds at 23.98p, the right shape.

The bottom band's version 6 (2027-01-02, the default with --bottom-band): v1 to v5 took field +0x55e of the right picture record for a ROW. It is a COLUMN, the first one that half of the picture hands
on: 16 in the 4K modes. The row model had "first row of the stage, rounded up to 16" for it, which the family's four pairs obey by chance; with the stage 444 rows further down it wrote 464, and the
right half handed on 832 of the 1,280 columns that every stage behind it waits for. Such a picture is never finished, and the camera restarts itself (build/a1_rows.py, column_faults). v6 is v5 with
the stock column, and nothing else. It has not run on a camera. For the designs of today every row rule, the rounded ones too, now has to hold in every movie mode of the camera: no rule for +0x55e does, so
it stays stock, and +0x698, +0xa48, +0xae8, +0xb88 are half the stage's rows rounded UP to 8 (the same numbers in every design so far). ogsq v3 and v4 and ogh2880 v3 and v4, whose stage starts on row 18, had
the same fault (1,264 of 1,280): that is why v4 restarted an A1 II. ogsq v5 and ogh2880 v5 and v6 start on the stock row, where the wrong rule gave the right 16: they stay byte for byte as they are.
  --v1, --v2, --v3, --v4  the old designs, byte for byte; --v5 with --real-rows or --bottom-band those (--v1 also for --bottom-rows N)     --out DIR   write the design and its evidence there instead
"""
import hashlib
import json
import struct
import sys
from fractions import Fraction as Fr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
import locate_file  # noqa: E402
import build_fhstage as F  # noqa: E402
import build_fhnative as N  # noqa: E402
import lint_split_record as LINT  # noqa: E402
import emu_drvparam as E  # noqa: E402
import emu_record_selector as S  # noqa: E402
import a1_rows as R  # noqa: E402

B, SIZE = 0x108000, F.SIZE
BUILD = "a1_400"
REAL = "--real-rows" in sys.argv                     # variant: the first scaler keeps every row (the A7 IV's ogh2560_v1 form)
BOTTOM = "--bottom-band" in sys.argv                  # diagnostic (the A7 IV's fhs3958b, F664/F665): full-height sensor frame and tables,
                                                      # stock-size first stage taken from the BOTTOM of the frame, everything after stock
# --bottom-rows N (the ladder, 2026-11-29): the bottom-band diagnostic with the stage N active rows down instead of 450; design ogbb<N>_a1_v1.
# N = 450 is test5's ogbb_a1_v1 itself (unchanged). The ladder measures how far below the stock band rows still arrive.
LADDER = int(sys.argv[sys.argv.index("--bottom-rows") + 1]) if "--bottom-rows" in sys.argv else None
BOTTOM = BOTTOM or LADDER is not None
V1 = "--v1" in sys.argv                               # the designs of 2026-11-28 to 12-23, byte for byte (they restart the camera: a1_rows.py)
V2 = "--v2" in sys.argv                               # the designs of 2026-12-24, byte for byte (blue cast and bands on the A1 II: a1_rows.py)
V3 = "--v3" in sys.argv                               # the designs of 2026-12-25, byte for byte (16 record fields with the stock margin: a1_rows.py)
V4 = "--v4" in sys.argv                               # the designs of 2026-12-26, byte for byte (kit 5.3 / 0.11; they restart the camera, cause not known)
V5 = "--v5" in sys.argv                               # as built on 2026-12-26, byte for byte: --real-rows (1.185 times too tall), --bottom-band (its right half hands on 832 of 1,280 columns)
VER = 1 if V1 else 2 if V2 else 3 if V3 else 4 if V4 else 6 if (REAL or BOTTOM) and not V5 else 5
OLD = V1 or V2 or V3 or V4 or V5                      # the old designs keep the row rules they were built with
OUTDIR = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None         # write the design and its evidence there
assert V1 or LADDER is None, "the ladder's rungs are v1 designs: add --v1"
BOTTOM_ROWS = LADDER if LADDER is not None else (450 if V1 else 444)      # the stage starts so many rows below its stock place; from v2
assert 0 <= BOTTOM_ROWS <= 450, BOTTOM_ROWS                              # on its last row is the last one sent
if V1:
    NAME = ("ogbb_a1_v1" if BOTTOM_ROWS == 450 else "ogbb%d_a1_v1" % BOTTOM_ROWS) if BOTTOM else "ogh2880_a1_v1" if REAL else "ogsq_a1_v1"
else:
    NAME = ("ogbb_a1" if BOTTOM else "ogh2880_a1" if REAL else "ogsq_a1") + "_v%d" % VER
BUILD_IDS = {"ogbb_a1_v6": "64fdbee5d668891f2df8e3148889b708",
             "ogh2880_a1_v6": "db05182560cce22905d0e68d598ea7e4",
             "ogsq_a1_v5": "6c2685449da33981b50a127941d4cd51", "ogh2880_a1_v5": "d6643e155754303282cb3d6781ee162b",
             "ogbb_a1_v5": "dae5995b1417a1423377a6c87ce8aea3",
             "ogsq_a1_v4": "3125a0b06cdaa1360977488906c5c335", "ogh2880_a1_v4": "a0cd29627a08643294b071a2c6c219a5",
             "ogsq_a1_v3": "89d114f53e0886a99a8570de983fcb7d", "ogh2880_a1_v3": "9f0ae32c949d62ac26e72a95a176f230",
             "ogbb_a1_v4": "df9c71cd3c12c8d6c2836ba10fc38b31", "ogbb_a1_v3": "9031e1771ccc52de94d975fcbe04c891",
             "ogsq_a1_v2": "964be7445534e8a8da7caea3791e46ad", "ogh2880_a1_v2": "3e2bbe2b9839fc0c35d82f9f37efeb5a",
             "ogbb_a1_v2": "32864844450e7dc8efb5620880c70c58"}                     # printed by the kit's library, compared by its runner
TITLES = {
    "squeeze": "A1 open gate, sensor side: 4320 x 2880 (3:2, 2x2 binned, full height by the sensor's own picture window) in modes 0x820/0x2820/0x8c0/"
               "0x28c0, first stage 4332 x " + str(2888 if VER in (3, 4) else 2892) + " squeezed into the stock 4320 x 2430 front end, vertical sampling ratio 27/32",
    "real": "A1 open gate, sensor side: 4320 x 2880 (3:2, 2x2 binned, full height by the sensor's own picture window) in modes 0x820/0x2820/0x8c0/"
            "0x28c0, first stage 4332 x " + str(2888 if VER in (3, 4) else 2892) + ", every row kept by the first scaler (4320 x 2880 front end)"
            + (", vertical sampling ratio 27/32" if VER == 6 else ""),
    "bottom": "A1 diagnostic: the sensor sends the full height (its own picture window), the stage keeps its stock size and is taken " + str(BOTTOM_ROWS) + " rows further "
              "down: a normal 16:9 picture whose framing moves DOWN by about 9 % of the picture height"}
WHY3 = ("v2's picture window starts at physical row 83, 4 rows off the step the sensor takes its start on (7 mod 8 in this sensor mode). On an A1 II (kit "
        "5.0) it recorded 3840 x 2560 without a restart, with a strong blue cast and bands that repeat every 8 sensor rows; the window test with the same "
        "start showed the same (build/a1_rows.py)")
WHY4 = ("v3 leaves the stock margin above the picture, 8 rows, in 16 fields of each picture-record pair; its frame has 4 (build/a1_rows.py, row_field_rules). What that "
        "does to the picture is not known: v3 never ran at full height. v3 also wrote into 49 row fields of each record of the second pair (modes 0x2820 and 0x28c0, RAW "
        "output over HDMI) that the camera leaves empty")
if BOTTOM:
    WHY4 = ("v3 wrote a row count, 1,224, into 4 fields of each record of the second pair (modes 0x2820 and 0x28c0, RAW output over HDMI) that the camera leaves empty. "
            "Everything else is v3's")
WHY5 = ("v4 restarted an A1 II twice (kit 5.3) where v2 had recorded (kit 5.0). v4 differs from v2 in the start row, the margins and 16 record fields, so which of them did it is "
        "not known. v5 is v2 with only the window's start row changed, 83 -> 87 (on the sensor's 8-row step), and the places that name that row")
WHY6 = ("v1 to v5 kept the stock vertical sampling ratio, 2/1, in the stored records: the camera's resize calculation then takes the middle 4320 x 2430 of the 4320 x 2880 front end and makes "
        "2,560 rows of them, so the clip has the normal 16:9 framing and is 1.185 times too tall (build/emu_fit_rows_a1.py). v6 is v5 with 27/16 over 2/1, as in the squeezed form")
NOT_SHOWN6 = ["that it runs: ogh2880 v5, the same but for the ratio, recorded 6 seconds on an A1 (30 December 2026), and ogsq v5, which has these stored records, records on both bodies; the two "
              "together have not run on a camera",
              "what the stock margin (8 rows) in 16 fields of each picture-record pair does; this frame has 6 (left as in v2 on purpose, build/a1_rows.py)",
              "autofocus at full height (the autofocus layouts stay stock, as on the bodies whose open gate works)", "anything else on a camera"]
if BOTTOM:
    WHY6 = ("v1 to v5 took field +0x55e of the right picture record for a row and moved it with the stage, 16 -> 464. It is a column, the first one that half of the picture hands on: 832 of 1,280 columns were "
            "left, so the picture is never finished and the camera restarts itself (build/a1_rows.py, column_faults). v6 is v5 with the stock column, 16, in the two right records and nothing else")
    NOT_SHOWN6 = ["that it runs: v1 restarted both bodies (it also waited for rows that never came), v2 to v5 were never run, and no design has run yet with the right half's first column put right",
                  "that the clip is framed about 9 % of the picture's height lower, as the stage's place says",
                  "autofocus (the autofocus layouts stay stock, as on the bodies whose open gate works)", "anything else on a camera"]
NOT_SHOWN5 = ["that it runs: v2, the same but for the start row, recorded on an A1 II, but this design has not run on a camera",
              "a clean picture: v2's blue cast and bands every 8 sensor rows are put down to its start row; test 7 v3, on the 8-row step, had neither, at the stock height",
              "that a step of 8 rows is enough: the three stock starts of this sensor mode also agree in steps of 16, and 87 does not (what v2 recorded repeats every 8 rows)",
              "what the stock margin (8 rows) in 16 fields of each picture-record pair does; this frame has 6 (left as in v2 on purpose, build/a1_rows.py)",
              "the resize fit with 27/16 over 2/1 on the A1 (the A1 II recorded with it)" if BUILD == "a1_400" else
              "that the frames are free of stretch and shift (v2's recording was judged by its bands only)",
              "autofocus at full height (the autofocus layouts stay stock, as on the bodies whose open gate works)", "anything else on a camera"]
NOT_SHOWN4 = ["a clean picture at full height: v2 recorded it with a blue cast and bands every 8 sensor rows (its start row); test 7 v3, with the corrected start "
              "row, showed only the bands that come from leaving the records at the stock row, which this design does not",
              "the resize fit with 27/16 over 2/1 on the A1 (the A1 II recorded with it)" if BUILD == "a1_400" else
              "that the frames are free of stretch and shift (v2's recording was judged by its bands only)",
              "autofocus at full height (the autofocus layouts stay stock, as on the bodies whose open gate works)", "anything else on a camera"]
NOT_SHOWN3 = ["a clean picture: the start row is worked out from Sony's own tables and code, not seen on a camera; the test with the window moved but not "
              "taller, fhband v3, shows it first", "the resize fit with 27/16 over 2/1 on the A1 (the A1 II recorded with it)" if BUILD == "a1_400" else
              "that the frames are free of stretch and shift (v2's recording was judged by its bands only)",
              "autofocus at full height (the autofocus layouts stay stock, as on the bodies whose open gate works)", "anything else on a camera"]
X = locate_file.locate(BUILD, "cpapp-b.bin").read_bytes()
A = locate_file.locate("a7iv_602", "cpapp-b.bin").read_bytes()
SHA = hashlib.sha256(X).hexdigest()
IDS, NMODES = 0xCA6B8C, 44
REC = 0x15C                                           # stored drive-parameter record (0x89956e mov.w r6, #0x15c)
MODES = (0x820, 0x2820, 0x8C0, 0x28C0)
COLMAP, MATRIX, MROW, MCOL = 0xFC6D70, 0xFC60D0, 32, 2
GEO = 0xC4C4F8                                         # 12-byte rows: u32 mode id, u16 x3, u16 band row
CROP, S0, S1, LC, RO = (0xCA6C3C, 20), (0xDA5C48, 38), (0xDA6368, 38), (0xDA6A88, 14), (0xCA8854, 44)
PAIRS = {"A": {"L": 0xBFE6F4, "R": 0xBFF2AC}, "B": {"L": 0xC0B9E4, "R": 0xC0C59C}}
USES = {"A": (0x820, 0x8C0), "B": (0x2820, 0x28C0)}
# the 2x2-binned family the row model is fitted on: pair -> a mode that uses it (its table rows give the geometry)
FAMILY = {"A": ({"L": 0xBFE6F4, "R": 0xBFF2AC}, 0x8C0), "crop": ({"L": 0xBFCF84, "R": 0xBFDB3C}, 0x7E0),
          "s35a": ({"L": 0xC0A274, "R": 0xC0AE2C}, 0xB21), "s35b": ({"L": 0xC07394, "R": 0xC07F4C}, 0xAE1)}
# other families: only for the rules in H and the window row (their phase-detect layout and constants differ)
OTHER = {"full-res S35": ({"L": 0xBFFE64, "R": 0xC00A1C}, 0x821), "3x3": ({"L": 0xC08B04, "R": 0xC096BC}, 0xB20)}
AF_EDITS = {0x20: (6, 1), 0x24: (0x19, 0x1E), 0x90: (0x3A, 0x3F)}     # the AUTOFOCUS rows' cells, shadow offset: (stock, full height)
NEW_H = 2880
# v2: the PICTURE's own window (build/a1_rows.py). Rows sent after the 12 black ones = stream-0 [11]..[15]: lead, margin, active, margin, trail,
# with the margins of the 2x2 crop column 6 (0xb21: 2, 6, .., 6, 0). Start A = LC [4] - 2 x lead - 4 = 91 - 4 - 4, B = (rows + 2) / 4: the rules
# of all four cropped columns of sensor modes 0x14 and 0x17. The stage then has 2,892 rows = 5,784 physical ones, as in every full-height mode.
# v3: the start on the sensor's 8-row step (79, not 83), with the frame of the 2x2 crop mode 0x7e0 (6, 4, .., 4, 0). The stage's first row is binned
# row BAND = 2, counted from physical row 91 as crop [3] does in every stock mode, so LC [4] = 91 + 2 x BAND = 95; 2,888 stage rows. The window covers
# physical rows 79 .. 5,870; its first 4 are never sent, and Sony's full-height live-view modes send rows from 82 on and up to 5,889.
# v5 and v6: the frame of v2 with the start on the 8-row step (87): the stage's first row is binned row 2, LC [4] = 95; the window covers rows 87 .. 5,878.
ROWS = {1: (2, 8, NEW_H, 8, 2), 3: (6, 4, NEW_H, 4, 0), 4: (6, 4, NEW_H, 4, 0)}.get(VER, (2, 6, NEW_H, 6, 0))
BAND = 2 if VER >= 3 else 0
LC4 = 91 + 2 * BAND
STAGE_H = ROWS[1] + ROWS[2] + ROWS[3]
WIN_A, WIN_B = LC4 - 2 * ROWS[0] - 4, (sum(ROWS) + 2) // 4


def window_edits(a, b):
    """The five cells of the picture window, shadow offset: (stock 4K, new): on, start A, rows / 4 B (each as low byte, high bits)."""
    return {0x0C: (382 & 0xFF, a & 0xFF), 0x10: (382 >> 8, a >> 8), 0x14: (1714 & 0xFF, b & 0xFF), 0x18: (1714 >> 8, b >> 8), 0x38: (0, 1)}


MATRIX_EDITS = AF_EDITS if V1 else {**AF_EDITS, **window_edits(WIN_A, WIN_B)}
CELL_NAMES = {0x20: "window start block", 0x24: "window half-height n", 0x90: "33 + n"} if V1 else {
    0x20: "autofocus rows: start block", 0x24: "autofocus rows: half-height n", 0x90: "autofocus rows: 33 + n", 0x0C: "picture window: start, low byte",
    0x10: "picture window: start, high bits", 0x14: "picture window: rows / 4, low byte", 0x18: "picture window: rows / 4, high bits", 0x38: "picture window: on"}
STOCK_RATIO = BOTTOM or (REAL and VER < 6)             # the real rows of v1 to v5 kept it by mistake; the bottom band is a 16:9 picture and needs it
PAV = (2, 1) if STOCK_RATIO else (27, 16)              # stored record +6/+7 over +4/+5 = 2/1: 27/32, so that the resize calculation takes every row
STOCK_OUT = (4320, 2430)
OUT = (4320, 2880) if REAL else STOCK_OUT              # the first scaler's picture (the front end)

u16 = lambda b, o: struct.unpack_from("<H", b, o)[0]
rd = lambda a, n: X[a - B:a - B + n]


def row(tbl, i):
    base, n = tbl
    return list(struct.unpack_from("<%dH" % (n // 2), X, base - B + n * i))


def ids():
    return list(struct.unpack_from("<%dI" % NMODES, X, IDS - B))


def geom(mode):
    """(stage rows H, phase-detect rows p, window row, band row, active rows, first active row) of a mode, from its table rows."""
    i = ids().index(mode)
    s0, s1, cr = row(S0, i), row(S1, i), row(CROP, i)
    return (s0[12] + s0[13] + s0[14], s1[13], s0[10] + s0[11], cr[3], s0[13], s0[10] + s0[11] + s0[12])


def xgeom(mode, rec):
    """geom() plus (frame width, Lrc output width, Lrc output rows): the column and output terms, used only to classify fields."""
    s0 = row(S0, ids().index(mode))
    _, _, target = N.pair_inputs(rec)
    return geom(mode) + (s0[3] + s0[4] + s0[5], target[0], target[1])


def matrix_rows():
    out, r = [], 0
    while struct.unpack_from("<I", X, MATRIX - B + MROW * r)[0]:
        out.append(struct.unpack_from("<I", X, MATRIX - B + MROW * r)[0])
        r += 1
    base = min(out)
    return {p - base: k for k, p in enumerate(out)}, base


def check_sensor_facts():
    ii = ids()
    idx = [ii.index(m) for m in MODES]
    assert idx == [2, 3, 4, 5], idx
    col = struct.unpack_from("<%dI" % NMODES, X, COLMAP - B)
    assert all(col[i] == MCOL for i in idx) and sum(c == MCOL for c in col) == 4, "column 2 is not exactly the four 4K modes'"
    for tbl in (CROP, S0, S1, LC):
        assert all(row(tbl, i) == row(tbl, idx[0]) for i in idx), f"table {tbl[0]:#x}: the four modes' rows differ"
    ro = [row(RO, i) for i in idx]
    assert all(r[:18] == ro[0][:18] and r[19:] == ro[0][19:] for r in ro), "read-out rows differ beyond field 18"
    s0, s1, cr, lc = row(S0, idx[0]), row(S1, idx[0]), row(CROP, idx[0]), row(LC, idx[0])
    assert (s0[4], s0[13], s0[10:16]) == (4320, 2430, [12, 2, 8, 2430, 8, 2]), s0
    assert (s1[13], s1[15], cr[3], cr[9], lc[4], lc[6], ro[0][11], ro[0][20], ro[0][21]) == (114, 36, 222, 5, 535, 631, 58, 679, 679)
    # the full-height values: the still / live-view modes that read the full height (0xa000 full res, 0x5020 3x3, 0x5000 6x6)
    for m in (0xA000, 0x5020, 0x5000):
        i = ii.index(m)
        assert row(CROP, i)[3] == 0 and row(CROP, i)[9] == 0 and row(LC, i)[6] == 151, hex(m)
    for m in (0x5020, 0x5000):
        i = ii.index(m)
        assert row(S1, i)[13] == 134, hex(m)
    # the picture records' phase-detect total (+0x290) = stream-1 [9] + [13] + [15] in every family; the 2x2 family keeps [9] = 113 and
    # [15] = 36 in both its windows (0x8c0 and 0x7e0), so only [13] moves
    assert row(S1, ii.index(0x7E0))[9] == s1[9] == 113 and row(S1, ii.index(0x7E0))[15] == s1[15] == 36
    for at, m in ((0xBFE6F4, 0x8C0), (0xBFCF84, 0x7E0), (0xBFFE64, 0x821), (0xC08B04, 0xB20)):
        r = row(S1, ii.index(m))
        assert u16(X, at - B + 0x290) == r[9] + r[13] + r[15], hex(m)
    # LC[4] = base + binning x band row (2x2: 91 + 2 x 222, crop mode 0x7e0: 91 + 2 x 362)
    assert lc[4] == 91 + 2 * cr[3] and row(LC, ii.index(0x7E0))[4] == 91 + 2 * row(CROP, ii.index(0x7E0))[3]
    # register matrix: the window rows and +0x90 = 33 + n in sensor mode 0x14
    rows, _ = matrix_rows()
    cell = lambda off, c: X[MATRIX - B + MROW * rows[off] + 4 + c]
    full_cols = [c for c in range(25) if cell(0x20, c) == 1]
    for c in range(25):
        k = 2 if cell(0x24, c) > 31 else 1
        assert cell(0x20, c) + cell(0x24, c) // k == 31, (c, cell(0x20, c), cell(0x24, c))
    for c in (1, 2, 6):                                     # the three columns of sensor mode 0x14
        assert cell(0, c) == 0x14 and cell(0x90, c) == 33 + cell(0x24, c), (c, cell(0x90, c), cell(0x24, c))
    assert all(cell(0x24, c) in (30, 60) for c in full_cols)
    for off, (old, new) in MATRIX_EDITS.items():
        assert cell(off, MCOL) == old, (hex(off), cell(off, MCOL))
    assert AF_EDITS[0x90][1] == 33 + 30
    if not V1:
        assert (WIN_A, WIN_B) == {2: (83, 724), 5: (87, 724), 6: (87, 724)}.get(VER, (79, 724)) and (MATRIX_EDITS[0x18][0], MATRIX_EDITS[0x14][0]) == (6, 0xB2)
        R.check_stock(sys.modules[__name__])
    sel, _ = S.records(BUILD)
    for p, modes in USES.items():
        assert all(sel[m] == [PAIRS[p]["L"], PAIRS[p]["R"]] for m in modes), {hex(m): sel[m] for m in modes}
    users = sorted(hex(m) for m, r in sel.items() if set(r) & {a for pp in PAIRS.values() for a in pp.values()})
    assert users == sorted(hex(m) for m in MODES), users
    geo = {}
    for r in range(48):
        mid = struct.unpack_from("<I", X, GEO - B + 12 * r)[0]
        if mid in MODES:
            geo[mid] = GEO + 12 * r
    assert sorted(geo) == sorted(MODES) and all(u16(X, a - B + 10) == 222 for a in geo.values())
    return idx, geo, rows


def cells(idx, geo, rows):
    """Table sites: one per table over the rows of indices 2..5, the geometry rows, and the three matrix cells."""
    p_new, ro_len = 134, 679 - (2462 - 12 - sum(ROWS)) // 4       # v1 2912 rows: 679 + 112.5 -> 792; from v2 on 2906 rows: 679 + 111 = 790
    assert ro_len == (792 if V1 else 790)
    stock_rows = (2, 8, 2430, 8, 2)
    edits = {CROP: {3: BAND, 9: 0}, S0: {11 + k: v for k, v in enumerate(ROWS) if v != stock_rows[k]}, S1: {13: p_new}, LC: {4: LC4, 6: 151}, RO: {11: 33 + 30, 20: ro_len, 21: ro_len}}
    names = {CROP: "crop", S0: "stream-0 window", S1: "stream-1 (phase detect)", LC: "LC", RO: "read-out"}
    sites, imgcells = [], []
    for tbl, ed in edits.items():
        base, n = tbl
        lo, hi = base + n * idx[0], base + n * (idx[-1] + 1)
        old = bytearray(rd(lo, hi - lo))
        new = bytearray(old)
        for i in idx:
            for f, v in ed.items():
                struct.pack_into("<H", new, n * (i - idx[0]) + 2 * f, v)
                imgcells.append((base + n * i + 2 * f, v))
        sites.append({"kind": "S", "addr": hex(lo), "old": bytes(old).hex(), "new": bytes(new).hex(), "where": "file",
                      "note": f"{names[tbl]} table {base:#x}, rows of indices 2-5 (0x820, 0x2820, 0x8c0, 0x28c0): "
                              + ", ".join(f"field {f} {u16(old, 2 * f)} -> {v}" for f, v in ed.items())})
    glo, ghi = min(geo.values()), max(geo.values()) + 12
    old = bytearray(rd(glo, ghi - glo))
    new = bytearray(old)
    for m, a in geo.items():
        struct.pack_into("<H", new, a - glo + 10, BAND)
        imgcells.append((a + 10, BAND))
    sites.append({"kind": "S", "addr": hex(glo), "old": bytes(old).hex(), "new": bytes(new).hex(), "where": "file",
                  "note": f"geometry table (12-byte rows by mode id): band row 222 -> {BAND} in the rows of " + ", ".join(hex(m) for m in sorted(geo))})
    for off, (o, nv) in MATRIX_EDITS.items():
        a = MATRIX + MROW * rows[off] + 4 + MCOL
        sites.append({"kind": "S", "addr": hex(a), "old": "%02x" % o, "new": "%02x" % nv, "where": "file",
                      "note": f"register matrix row {rows[off]} (shadow +{off:#x}), column 2 (sensor mode 0x14, used by the four 4K modes only): "
                              f"{o} -> {nv} ({CELL_NAMES[off]})"})
        imgcells.append((a, bytes([nv])))
    return sites, imgcells, {"p": p_new, "readout_length": ro_len}


# ---------------------------------------------------------------- the row model

def pair(at):
    return {h: rd(a, SIZE) for h, a in at.items()}


TERMS = {"H": lambda g: g[0], "p": lambda g: g[1], "row": lambda g: g[2], "band": lambda g: g[3], "H+row": lambda g: g[0] + g[2],
         "H+row+p": lambda g: g[0] + g[2] + g[1], "p+row": lambda g: g[1] + g[2], "act": lambda g: g[4], "first": lambda g: g[5],
         "act+first": lambda g: g[4] + g[5], "margin": lambda g: g[5] - g[2],
         # column and output terms: a field that follows one of these is left stock (the design keeps the width and the front end)
         "W": lambda g: g[6], "oW": lambda g: g[7], "oH": lambda g: g[8]}
CANDS = [("H", Fr(1)), ("H", Fr(1, 2)), ("H", Fr(1, 4)), ("H+row", Fr(1)), ("H+row", Fr(1, 2)), ("row", Fr(1)), ("row", Fr(1, 2)),
         ("p", Fr(1)), ("p", Fr(1, 2)), ("H+row+p", Fr(1)), ("p+row", Fr(1)), ("band", Fr(1)),
         ("act", Fr(1)), ("act", Fr(1, 2)), ("act", Fr(1, 4)), ("first", Fr(1)), ("first", Fr(1, 2)), ("act+first", Fr(1))]
CANDS += [("margin", Fr(1))] if VER == 4 else []        # the margin above the picture alone (stream-0 [12]): the 16 fields v2, v3, v5 and v6 leave stock
OUTCANDS = [(t, k) for t in ("W", "oW", "oH") for k in (Fr(1), Fr(1, 2), Fr(1, 4), Fr(1, 8))]
ROUND = {"floor": lambda v, m: (v // m) * m, "ceil": lambda v, m: -((-v) // m) * m, "near": lambda v, m: ((v + Fr(m, 2)) // m) * m}


def value(rule, base_v, g0, g):
    kind, k, rnd = rule
    if kind == "const":
        return base_v
    if kind == "band" and k == 1 and rnd is None and base_v == g0[3]:
        return g[3]
    v = base_v + k * (TERMS[kind](g) - TERMS[kind](g0))
    if rnd:
        how, m, c = rnd
        v = ROUND[how](TERMS[kind](g) * k + c, m)
    return v


LAST_ROW = 0x2A0                                       # the frame's last row: it counts the autofocus rows, whose layout differs in the other sensor modes; a1_rows.py and main() check it on its own
NO_AF = ("H", "row", "H+row", "act", "first", "act+first", "margin")                     # the terms without the autofocus rows


def movie_pairs():
    """Every picture-record pair of this camera with a movie output: {(left, right): one of its modes}. Stills and the pair for RAW output leave the output's fields empty."""
    pairs = {}
    for m, r in S.records(BUILD)[0].items():
        if len(r) >= 2 and r[0] != r[1]:
            pairs.setdefault(tuple(r[:2]), m)
    return {k: m for k, m in pairs.items() if u16(X, k[1] - B + R.COL_OUT)}


def fits(cands, v, gx, also=()):
    """The first candidate rule (kind, k, rounding or None) that every pair of the family obeys exactly. A rounded rule has so much play that four pairs can obey it by chance: it also has to give the
    values in `also`, [(geometry, value)]."""
    for kind, k in cands:
        if all(Fr(v["A"]) + k * (TERMS[kind](gx[n]) - TERMS[kind](gx["A"])) == v[n] for n in v):
            return (kind, k, None)
    for plain in (True, False) if also else (False,):           # with `also`: a rounding without a constant first, as Sony's are
        for kind, k in cands:                                   # a rounded term: round(k * term + c, m), one c for the family
            for how in ROUND:
                for m in (1, 4, 8, 16):
                    c0 = v["A"] - k * TERMS[kind](gx["A"])        # only constants that can give pair A's value
                    for c in (0,) if plain else range(int(c0) - m - 1, int(c0) + m + 2):
                        if all(ROUND[how](k * TERMS[kind](gx[n]) + c, m) == v[n] for n in v) and all(ROUND[how](k * TERMS[kind](g) + c, m) == w for g, w in also):
                            return (kind, k, (how, m, c))
    return None


def fit_rules(M, fam):
    """Classify every 16-bit field that differs within the 2x2 family and is not written by the planner or a packer:
       row rule (H, p, window row, band row)  -> applied to the design
       column / output rule (frame width, Lrc output size) -> left stock (the design keeps the width and the front end)
       neither -> listed, and asserted to be none."""
    recs = {n: pair(a) for n, (a, _) in fam.items()}
    gx = {n: xgeom(m, recs[n]) for n, (_, m) in fam.items()}
    planner = set(range(N.COLS[0], N.COLS[1], 2))
    every = [] if OLD else [(dict(zip("LR", (rd(a, SIZE) for a in k))), geom(m)) for k, m in movie_pairs().items()]
    rules, column_like, unexplained, ambiguous = {}, {}, {}, {}
    for h in "LR":
        rules[h], column_like[h], unexplained[h], ambiguous[h] = {}, [], [], []
        for o in range(0, SIZE, 2):
            v = {n: u16(recs[n][h], o) for n in recs}
            if len(set(v.values())) == 1 or o in M.packer or o in planner:
                continue
            r_row, r_out = fits(CANDS, v, gx, [(g, u16(r[h], o)) for r, g in every if o != LAST_ROW]), fits(OUTCANDS, v, gx)
            if r_row and r_out:
                ambiguous[h].append((hex(o), str(r_row), str(r_out)))
            if r_row and not r_out:
                rules[h][o] = r_row
            elif r_out:
                column_like[h].append(o)
            else:
                unexplained[h].append(o)
    return rules, column_like, {n: g[:6] for n, g in gx.items()}, unexplained, ambiguous


def apply_rules(rules, base, g0, g):
    out = {}
    for h in "LR":
        r = bytearray(base[h])
        for o, rule in rules[h].items():
            v = value(rule, Fr(u16(base[h], o)), g0, g)
            assert v.denominator == 1 and 0 <= v < 0x10000, (h, hex(o), rule, v)
            struct.pack_into("<H", r, o, int(v))
        out[h] = bytes(r)
    return out


def build_pair(M, rules, base, g0, g, frame, crop, target):
    mod = apply_rules(rules, base, g0, g)
    return N.assemble(M, mod, target, frame=frame, crop=crop, mirror_as=base)


def frame_crop(mode, H=None):
    """Lrc frame and crop of a mode's pair, from its stream-0 row (as N.pair_inputs reads them from a stock pair)."""
    s0 = row(S0, ids().index(mode))
    h = s0[13] if H is None else H
    return (s0[3] + s0[4] + s0[5], s0[12] + h + s0[14]), (s0[3], s0[12], s0[4], h)


def main():
    idx, geo, mrows = check_sensor_facts()
    sites, imgcells, sfacts = cells(idx, geo, mrows)
    M = F.Model(A)
    rules, column_like, gm, unexplained, ambiguous = fit_rules(M, FAMILY)
    print("rules", {h: len(r) for h, r in rules.items()}, "column/output", {h: len(c) for h, c in column_like.items()},
          "unexplained", {h: [hex(o) for o in u] for h, u in unexplained.items()}, "ambiguous", ambiguous)
    # rules in H / window row only, checked on the other families too; since 2027-01-02 in every movie mode of the camera, and the rounded ones with them
    other = {n: (pair(a), geom(m)) for n, (a, m) in (OTHER if OLD else {hex(m): (dict(zip("LR", k)), m) for k, m in movie_pairs().items()}).items()}
    other_bad = []
    for h in "LR":
        for o, rule in rules[h].items():
            if rule[0] in NO_AF and (rule[2] is None or not OLD):
                for n, (rec, g) in other.items():
                    want = value(rule, Fr(u16(pair(FAMILY["A"][0])[h], o)), gm["A"], g)
                    if want != u16(rec[h], o):
                        other_bad.append((h, hex(o), n, str(rule), int(want), u16(rec[h], o)))
    # self-test: rebuild each real pair from another of a different height (and width): rows by the model, columns by the planner. Compared
    # over the fields the design changes by rule and the planner's range; the width and output fields outside it are the base's by design
    # (the A1 II has no two 2x2 pairs of the same width and different height, so those cannot be cross-checked; the design keeps both).
    selftest = {}
    planner = range(N.COLS[0], N.COLS[1], 2)
    for name, frm_n, to_n in (("A_from_crop", "crop", "A"), ("crop_from_A", "A", "crop"), ("s35a_from_A", "A", "s35a"), ("A_from_s35b", "s35b", "A")):
        base, want = pair(FAMILY[frm_n][0]), pair(FAMILY[to_n][0])
        frame, crop, target = N.pair_inputs(want)
        got, _ = build_pair(M, rules, base, gm[frm_n], gm[to_n], frame, crop, target)
        diff = {h: [hex(o) for o in sorted(set(rules[h]) | set(planner)) if got[h][o:o + 2] != want[h][o:o + 2]] for h in "LR"}
        selftest[name] = diff
        print(f"self-test {name}: rule/planner fields that differ L {len(diff['L'])} R {len(diff['R'])}", {h: d[:12] for h, d in diff.items() if d})
    print("H/row rules off on the other families:", other_bad[:20])
    if "--check" in sys.argv:
        return
    exact = all(not d["L"] and not d["R"] for d in selftest.values())
    assert exact, "the row model does not rebuild the stock pairs"
    # The fields the rules leave stock follow the width or the output (or both with rows fixed): none of them may be a field the A7 IV's
    # own row model (build_fhstage, fitted on A7 IV designs that changed only the rows; evidence/a7s3/a7iv_fhstage_rules.json) moves.
    a7rows = json.loads((ROOT / "evidence/a7s3/a7iv_fhstage_rules.json").read_text(encoding="utf8"))
    a7_row_fields = {h: {int(r[0], 16) for r in a7rows[h]} for h in "LR"}
    missing = {h: [hex(o) for o in sorted(a7_row_fields[h]) if o not in rules[h] and not N.COLS[0] <= o < N.COLS[1]] for h in "LR"}
    assert not missing["L"] and not missing["R"], ("A7 IV row fields without an A1 II row rule", missing)
    assert not other_bad, other_bad
    # the design pairs
    first = 12 + ROWS[0] + ROWS[1]                      # the full frame's first active row, counted from the first picture row
    g_new = (STAGE_H, sfacts["p"], 12 + ROWS[0], BAND, NEW_H, first)
    frame, crop = (frame_crop(0x8C0)[0][0], STAGE_H), (6, ROWS[1], 4320, NEW_H)
    assert frame == (4332, STAGE_H) and gm["A"][2] == 14 and frame_crop(0x8C0)[1][0] == 6 and STAGE_H == {1: 2896, 3: 2888, 4: 2888}.get(VER, 2892)
    band = BAND                                                          # the stage's first row, counted as crop [3]
    if BOTTOM:                                                           # (v2 counted from the first active row: 2 more)
        band = BAND + gm["A"][2] + BOTTOM_ROWS - 12 - ROWS[0] if VER >= 3 else gm["A"][5] + BOTTOM_ROWS - first
    if BOTTOM:              # stage rows, active rows stock; window row, first active row and band row move down by BOTTOM_ROWS; the frame-level
        #                   phase-detect rows are the full frame's (the sensor sends the whole height)
        g_new = (gm["A"][0], sfacts["p"], gm["A"][2] + BOTTOM_ROWS, band, gm["A"][4], gm["A"][5] + BOTTOM_ROWS)
        frame, crop = frame_crop(0x8C0)
    recs, lrc, nfields, post_lrc = {}, {}, {}, {}
    first_pair = pair(PAIRS["A"])
    for p, at in PAIRS.items():
        base = pair(at)
        # the RAW-output pair (B) leaves part of the row fields empty: from v4 on they stay empty
        empty = {h: [o for o in rules[h] if u16(base[h], o) != u16(first_pair[h], o)] for h in "LR"}
        assert all(u16(base[h], o) == 0 for h in "LR" for o in empty[h]) and [len(empty[h]) for h in "LR"] == ([0, 0] if p == "A" else [49, 49]), (p, empty)
        own = rules if VER < 4 else {h: {o: r for o, r in rules[h].items() if o not in empty[h]} for h in "LR"}
        assert N.pair_inputs(base) == (frame_crop(0x8C0)[0], frame_crop(0x8C0)[1], STOCK_OUT), (p, N.pair_inputs(base))
        rec, facts = build_pair(M, own, base, gm["A"], g_new, frame, crop, OUT)
        lint, _ = LINT.lint_design_records(rec["L"], rec["R"])
        broken = {r: d for r, (ok, d) in lint.items() if not ok}
        assert not broken, (p, broken)
        lrc[p] = {}
        for h in "LR":
            k = LINT.lrc(rec[h])
            lrc[p][h] = {"input": list(k["in"]), "output": list(k["out"]), "step_q12": list(k["step"]), "start": list(k["start"])}
            assert k["in"][1] == (2446 if BOTTOM else STAGE_H) and u16(rec[h], 0x95E) == band
            moved = [hex(o) for o in range(0x174, 0x1D8, 2) if rec[h][o:o + 2] != base[h][o:o + 2]]
            post_lrc.setdefault(p, {})[h] = {"row_pad": [u16(base[h], 0x186), u16(rec[h], 0x186)], "fields": moved}
            if not REAL:            # only the Lrc output's row padding may move (the movie row rule: padded rows = rows + 2 x the fit's pad)
                assert set(moved) <= {"0x17a", "0x182", "0x186"}, (p, h, moved)
        recs[p] = rec
        nfields[p] = {h: sum(rec[h][x:x + 2] != base[h][x:x + 2] for x in range(0, SIZE, 2)) for h in "LR"}
        for h in "LR":
            sites.append({"kind": "R", "addr": hex(at[h]), "old": base[h].hex(), "new": bytes(rec[h]).hex(), "where": "file",
                          "note": f"{'left' if h == 'L' else 'right'} picture record of modes {', '.join(hex(m) for m in USES[p])}: first stage "
                                  f"{STAGE_H if V1 or not BOTTOM else 2446} rows (crop 4320 x {NEW_H if V1 or not BOTTOM else 2430}), "
                                  + (f"kept whole by Lrc ({OUT[0]} x {OUT[1]} front end); " if REAL else f"squeezed by Lrc into the stock {OUT[0]} x {OUT[1]} front end; ")
                                  + f"{nfields[p][h]} fields differ"})
    sites.sort(key=lambda s: int(s["addr"], 16))
    rows = None
    if not V1:              # no stage may wait for a row the sensor does not send; here every count is the same: 283 + 12 + 2,894 = 3,189 rows
        new_sites = [(int(s["addr"], 16), bytes.fromhex(s["new"])) for s in sites]
        rows = R.require(sys.modules[__name__], new_sites, MODES, NAME, old=V2 or V3, stock_margin=VER >= 5 and not BOTTOM, inside=VER >= 5, all_columns=not OLD)
        assert rows["sent"] == rows["tables_count"] == rows["picture_stage_waits_for"] == 283 + 12 + sum(ROWS) and rows["autofocus_rows"] == rows["autofocus_rows_in_record"] == 283, rows
        assert rows["picture_starts_at"] == rows["picture_rows_start_at"] + (2 + BOTTOM_ROWS if BOTTOM else ROWS[0]), rows
        print("rows per frame:", {k: v for k, v in rows.items() if isinstance(v, int)})
    # stored records: the A1 II's own calculator, stock and with the cells, NTSC (60 Hz) and PAL (50 Hz) timing
    f = E.CONSTS[BUILD]["fields"]
    pal = [(f[0x2C], rd(f[0x30], 24 * NMODES))]
    stored = {}
    for system, base in (("ntsc", []), ("pal", pal)):
        st, l1 = E.records(BUILD, base)
        de, l2 = E.records(BUILD, base + imgcells)
        assert not l1 and not l2 and all(st[m][2] is None and de[m][2] is None for m in st)
        changed_modes = sorted(m for m in st if st[m][1] != de[m][1])
        assert changed_modes == sorted(MODES), [hex(m) for m in changed_modes]
        stored[system] = {m: (bytearray(st[m][1]), bytearray(de[m][1])) for m in MODES}
    ids_all = ids()
    recs_out, fields = {}, {}
    for m in MODES:
        var = {}
        for system in ("ntsc", "pal"):
            s, d = stored[system][m]
            assert s[4:8] == b"\x02\x01\x02\x01", s[4:8].hex()
            d[6], d[7] = PAV
            # the fields the cells move, found by value in this build's 0x15c-byte layout (fields are not all 16-bit aligned): each
            # (stock, design) pair must sit at one offset at least
            want = [(2430, NEW_H), (114, sfacts["p"]), (535, LC4), (222, BAND), (631, 151), (679, sfacts["readout_length"])]      # the read-out mirror field [11] (58 -> 63) is not a 16-bit field of this record
            found = {w: [k for k in range(REC - 1) if u16(s, k) == w[0] and u16(d, k) == w[1] and s[k:k + 2] != d[k:k + 2]] for w in want}
            assert all(found.values()), (hex(m), system, {str(w): v for w, v in found.items()})
            fields.setdefault(m, {})[system] = {f"{w[0]}->{w[1]}": [hex(k) for k in v] for w, v in found.items()}
            var[system] = (bytes(s), bytes(d))
        offs = sorted({k for s, d in var.values() for k in range(len(s)) if s[k] != d[k]})
        timing_only = [hex(k) for k in range(0, REC, 2) if k not in offs and var["ntsc"][0][k:k + 2] != var["pal"][0][k:k + 2]]
        recs_out[hex(m)] = {"index": ids_all.index(m), "offsets_that_differ": [hex(k) for k in offs],
                            "fields_found_by_value": fields[m],
                            "ntsc_pal_stock_differ_elsewhere_untouched": timing_only,
                            **{sy: {"stock": var[sy][0].hex(), "design": var[sy][1].hex(),
                                    "words": {hex(k): [u16(var[sy][0], k), u16(var[sy][1], k)] for k in range(0, REC, 2)
                                              if var[sy][0][k:k + 2] != var[sy][1][k:k + 2]}} for sy in var}}
        print(f"stored record {m:#06x}: {len(offs)} bytes are sites {[hex(k) for k in offs]}")
    ev = OUTDIR or ROOT / "evidence/a1/sensor"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / f"{NAME}_stored_records_emu.json").write_text(json.dumps({
        "about": "Stored drive-parameter records (0x15c bytes) of the four 4K modes, from the A1 II's own calculator 0x348c24 "
                 "(build/emu_drvparam.py a1_400), stock and with the design's table cells, plus the vertical sampling ratio 27/16 at +6/+7 "
                 "(over +4/+5 = 2/1), with the 60 Hz (ntsc) and the 50 Hz (pal) timing table. The sites are the union of the bytes either variant changes.",
        "records_base_in_emulation": hex(f[0x10]), "record_bytes": REC, "modes": recs_out}, indent=1) + "\n", encoding="utf8", newline="\n")
    (ev / f"{NAME}_selftest.json").write_text(json.dumps({
        "about": "build/build_og_a1.py self-test: the row model (fitted on the A1 II's 2x2-binned pairs) with build_fhnative.assemble (planner "
                 "columns, movie row rule, firmware packers) rebuilds each real pair from another",
        "family": {n: {"pair": {h: hex(a) for h, a in at.items()}, "mode": hex(m), "geometry_H_p_row_band": geom(m)} for n, (at, m) in FAMILY.items()},
        "rules": {h: {hex(o): f"{r[0]}*{r[1]}" + (f" rounded {r[2]}" if r[2] else "") for o, r in sorted(rules[h].items())} for h in "LR"},
        "fields_left_stock_column_or_output_dependent": {h: [hex(o) for o in v] for h, v in column_like.items()},
        "fields_left_stock_no_simple_rule": {h: [hex(o) for o in v] for h, v in unexplained.items()},
        "a7iv_row_fields_all_covered": True,
        "H_or_row_rules_that_other_families_do_not_follow": other_bad,
        "rebuilds": selftest, "exact": exact}, indent=1) + "\n", encoding="utf8", newline="\n")
    out = {"design": NAME, "build": BUILD, "camera": "ILCE-1 (A1), firmware 4.00",
           "title": "A1 open gate, sensor side: 4320 x 2880 (3:2, 2x2 binned, full height) in modes 0x820/0x2820/0x8c0/0x28c0, first stage "
                    + ("4332 x 2896, every row kept by the first scaler (4320 x 2880 front end); the second scaler makes 3840 x 2560 at 1.125 on both axes"
                       if REAL else "4332 x 2896 squeezed into the stock 4320 x 2430 front end, vertical sampling ratio 27/32"),
           "status": "built from the firmware files and emulated in parts; never run on a camera",
           "artifact": "cpapp-b.bin", "artifact_sha256": SHA, "generated_by": "build/build_og_a1.py",
           "ported_from": {"design": "ogsq_v3", "build": "a7iv_602",
                           "how": "the A7 IV's mechanism (full-height window, Lrc squeeze, 27/32) rebuilt on the A1 II's own tables and records; "
                                  "the window is the sensor's own vertical window registers in the 4K sensor mode (the A7 IV switched modes)"},
           "modes": [hex(m) for m in MODES], "mode_indices": idx,
           "summary": {"window": [4320, NEW_H], "stock_window": [4320, 2430], "first_stage": [4332, NEW_H + 16], "front_end": list(OUT),
                       "sensor": {"mode": "0x14 (2x2 binning)", "window_registers": {"start_block": [6, 1], "half_height": [25, 30], "reg_0x90": [58, 63]}},
                       "pdaf": sfacts, "line_periods_per_frame": {"23.98p": 6320, "29.97p": 5056, "25p": 5888}, "sensor_lines_read": 2912,
                       "lrc": lrc, "record_fields_changed": nfields, "post_lrc_row_padding": post_lrc, "sites": len(sites), "bytes": sum(len(s["old"]) // 2 for s in sites),
                       "expected_working_state": {"crop": [4320, NEW_H], "front_end": list(OUT), "second_scaler_takes": "the whole front end",
                                                  "file": [3840, 2560]}},
           "patches": sites, "record_size": REC,
           "stored_records": {k: {"index": v["index"], "offsets_that_differ": v["offsets_that_differ"],
                                  "ntsc": {"stock": v["ntsc"]["stock"], "design": v["ntsc"]["design"]},
                                  "pal": {"stock": v["pal"]["stock"], "design": v["pal"]["design"]}} for k, v in recs_out.items()},
           "stored_record_note": "RAM, filled by the camera at start-up from the tables; records base = the drive-parameter object's +0x10 "
                                 "(emulation " + hex(f[0x10]) + ") + index x 0x15c; the write level finds each mode's record through the pointer chain",
           "stored_record_extra": [] if STOCK_RATIO else [{"offset": "0x6", "old": "02", "new": "%02x" % PAV[0], "note": "vertical sampling ratio, numerator (+4/+5 = 2/1 kept)"},
                                   {"offset": "0x7", "old": "01", "new": "%02x" % PAV[1], "note": "vertical sampling ratio, denominator"}],
           "not_shown": ["that the sensor reads 2,880 binned rows in mode 0x14 with s = 1, n = 30 (the window rule holds in every stock column; "
                         "no stock column is 2x2 at full height)",
                         "the margins a full-height 2x2 window gives (the stock 4K margins 8 / 8 + 2 trailing are kept; the full-res still mode has 12 "
                         "physical rows each side)",
                         "+0x90 = 63 (33 + n holds in the three 0x14 columns)",
                         "the resize fit with 27/16 over 2/1 on this body (CalcRC / the RC calc were not emulated on the A1 II)",
                         "that the raw write buffer holds the 2,896-row stage (modding/A1_PORT_DMM_SIZE.md)",
                         "anything on a camera"],
           "evidence": [f"evidence/a1/sensor/{NAME}_selftest.json", f"evidence/a1/sensor/{NAME}_stored_records_emu.json",
                        "evidence/a1/sensor_matrix_dump.txt", "evidence/a1/modes_overview.txt"]}
    if not V1:
        out["build_id"] = BUILD_IDS[NAME]
        out["title"] = TITLES["bottom" if BOTTOM else "real" if REAL else "squeeze"]
        out["ported_from"]["how"] = ("the A7 IV's mechanism (full-height read-out, Lrc squeeze, 27/32) rebuilt on this body's own tables and records; the window is "
                                     "the sensor's own picture window in the 4K sensor mode (the A7 IV switched modes)")
        out["replaces"] = {"design": NAME.replace("_v3", "_v2"), "why": WHY3} if VER == 3 else {"design": NAME.replace("_v4", "_v3"), "why": WHY4} if VER == 4 else {"design": NAME.replace("_v5", "_v4"), "why": WHY5} if VER == 5 else {"design": NAME.replace("_v6", "_v5"), "why": WHY6} if VER == 6 else {"design": NAME.replace("_v2", "_v1"), "why": "v1 moved only the autofocus rows: the sensor kept sending its 16:9 band while the tables "
                                                                       "waited for the full height, and the camera core restarted itself (build/a1_rows.py)"}
        out["summary"]["first_stage"] = [4332, 2446 if BOTTOM else STAGE_H]
        out["summary"]["sensor"] = {"mode": "0x14 (2x2 binning)", "picture_window": {"on": [0, 1], "start": [382, WIN_A], "rows_div_4": [1714, WIN_B]},
                                    "autofocus_rows": {"start_block": [6, 1], "half_height": [25, 30], "reg_0x5d": [58, 63]}}
        out["summary"]["sensor_lines_read"] = 12 + sum(ROWS)
        out["summary"]["rows_per_frame"] = {k: v for k, v in rows.items() if k != "window" and (VER >= 3 or k != "window_start_off_step") and (VER >= 4 or not k.startswith("autofocus_map"))}
        out["stored_record_extra"] = [] if STOCK_RATIO else out["stored_record_extra"]
        out["not_shown"] = NOT_SHOWN3 if VER == 3 else NOT_SHOWN4 if VER == 4 else NOT_SHOWN5 if VER == 5 else NOT_SHOWN6 if VER == 6 else ["that the sensor takes a picture window taller than its 16:9 band in mode 0x14 (no stock mode asks for one; the test with the "
                            "window moved but not taller, fhband v2, checks the window registers first)",
                            "the resize fit with 27/16 over 2/1 on this body", "autofocus at full height (the autofocus layouts stay stock, as on the "
                            "bodies whose open gate works)", "anything on a camera"]
    dst = (OUTDIR or ROOT / "modding/designs") / f"{NAME}.json"
    dst.write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    print("wrote", dst)
    print(json.dumps(out["summary"]))


if __name__ == "__main__":
    main()
