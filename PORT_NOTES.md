# A1 4.00 open gate: port notes

Status 2027-01-02, kit 0.16: **the open gate records the whole 3:2 picture on an A1.** With kit 0.13 an A1 made a clean 3840 x 2560 clip in full frame on
28 December 2026, without a restart (rrm30008, issue 2; [below](#the-first-clip-of-the-whole-picture-on-an-a1-2026-12-28)). Kit 0.14 has the same open gate, byte for byte
(the designs and libraries of kit 0.12), and beside it the encoder side for more frame rates: [29.97p](#2997p-kit-014-2026-12-28) (M19 and J19, a second form of the two encoder steps) and
[59.94p and 50p](#5994p-and-50p-kit-014-2026-12-28) (H19, one more step on top of those). Two A1s record with them at 29.97p and one at 59.94p ([what ran](#kit-014-on-two-a1s-2026-12-28-to-30)); nobody has reported 50p.
Kit 0.16 leaves the open gate as it is, and corrects [the columns of test 5](#the-columns-of-a-half-kit-016-2027-01-02). Kit 0.15 corrected [the real rows](#real-rows-the-missing-ratio-kit-015-2026-12-31), and since then the kit says [how a PAL camera has to stand](#a-pal-camera-apply-on-movie-kit-015-2026-12-31) and [what can freeze the camera](#what-can-freeze-the-camera-kit-015-2026-12-31).
L5, L16, L19, M19, J19, H19, S16 and C19 work on an A1. So does R5 in the form of kit 0.15, for 11 seconds so far. I19 (XAVC S-I at 23.98p) was written, but nobody has recorded with it on an A1; on an A1 II it records. P16 and T5 have not run on an A1 in their present form. An
A1 II, whose sensor tables are the same, ran these values on 26 and 28 December 2026 (its own kits 5.4 and 5.5): six clean 3840 x 2560 clips, one of them 3:02 minutes long, without a
restart (jacky5ting-ops, issue 4 of the A1 II kit, which GitHub no longer shows). The versions before did not get that far on it: the values of kit 0.8 recorded with a blue cast and fine
bands, those of kit 0.11 restarted the camera, twice. The design files keep the status line of the day they were built, "never run on a camera".

## The camera's software, in one paragraph

BODYDATA 4.00 decrypts with the public CXD90057 key. The A1 is a mix of generations: its sensor tables (crop, receiver windows, phase
detect, LC, read-out, timing, the 100-row sensor register matrix, the 44 drive modes) are **byte-identical to the A1 II's**; the code
around them is the A1 II's on the older record layout (stored drive-parameter record 0x15c bytes, pointer at control +0x684); the resize
set-up, movie size table, memory manager, display (VDF) code, encoder tables (av-cam) and MP4 writer (libmpr) are the **A7 IV / A7S III
generation's**, relinked. So the sensor step is the A1 II's design and every other step is the A7 IV / A7S III one that runs on cameras.

## The sensor: how many rows it sends, and who waits for them

The kits before 0.8 took three register cells for the picture's window. They are the autofocus rows'. How a frame is made on these two
bodies (A1 and A1 II; the same tables):

- A frame is the autofocus rows, then the picture rows. Autofocus rows = stream-1 fields [9] + [13] + [15]; picture rows = stream-0 fields
  [10] + ... + [15] (black rows, lead rows, the picture, trailing rows).
- The register matrix sets both (a cell at shadow +o holds the value of the register whose number stands at +o - 2):

| Register | Matrix row | What it sets | Stock 4K | Test 7 | Full height |
|---|---|---|---|---|---|
| 0x0039 | 13 | picture window on / off | 0 | 1 | 1 |
| 0x001f, 0x0020 | 3, 4 | its first row (low byte, high bits) | 382, unused | 287 | 87 |
| 0x0021, 0x0022 | 5, 6 | its number of rows / 4 (low byte, high bits) | 1714, unused | 613 | 724 |
| 0x0029, 0x002a, 0x005d | 8, 9, 18 | autofocus rows: start, half-height, count | 6, 25, 58 | stock | 1, 30, 63 |

- **From the firmware:** in every cropped movie column (sensor modes 0x12, 0x14, 0x17), 4 x the rows value = the rows sent + 2, and in modes
  0x14 and 0x17 the first row = LC [4] - binning x stream-0 [11] - 4, exactly. The magnifier's code writes its vertical position into the
  first-row register. With the window off, the sensor sends the mode's own band: the 16:9 band in the 4K modes.
- **From the cameras:** with only the autofocus cells changed, a tripod comparison on an A1 II shows the picture framed as stock. With the
  window switched on, an A1 II recorded whole clips while the picture stage waited for 3,189 rows: the taller frame arrives.
- **The start row (kit 0.10).** The first-row register counts sensor rows, and in this read-out setting a window starts on a step of 8:
  - *Tables:* the rule above gives 527 (the 4K modes' own band), 799 (mode 0x7e0) and 1343 (0xb21, 0xbc1, 0xae1) for the 2x2 columns, 975 and
    1335 for the 3x3 ones: each is 7 more than a multiple of 8. The three of the 4K modes' own setting (2x2) are
    even 15 more than a multiple of 16; so is 79, and 87 is not. The bands of kit 0.8 repeat every 8 sensor rows, so a step of 8 should do. If a
    clip made with 87 has bands that repeat every 16, the step is 16, and the next row to try is 95.
  - *Code:* the focus magnifier's routine (0x348b0c) rounds its vertical position down to 8 rows before it writes the register.
  - *Kit 0.8* started on 83, four rows off the step: it had taken the row margins of the still modes (stream-0 [11..15] = 2, 6, 2880, 6, 0,
    LC [4] = 91). An A1 II's clips with the same values have bands that repeat about 607 times per frame with test 7's 2,430 rows and 722 times
    with 2,880 (jacky5ting-ops, issue 4 of the A1 II kit): once per 4 binned rows, so once per 8 sensor rows. Maximapple named the start row
    in the same issue, from the tables alone.
  - *Kits 0.10 and 0.11* took the row margins of Sony's own cropped 2x2 mode 0x7e0 (6, 4, .., 4, 0) and band row 2, so LC [4] = 95 and the start was
    95 - 12 - 4 = 79. The 2,880 picture rows are the same sensor rows as before; the rows sent (3,189) and the read-out length stay too.
  - *On a camera:* test 7 on an A1 II started on 79 (jacky5ting-ops, 26 December 2026): no blue cast, and none of the bands of 8 sensor rows.
  - *Kit 0.11's open gate* started on 79 too, and restarted that A1 II twice (jacky5ting-ops, the same day). That row alone does not do it, as
    test 7 shows. Most likely it was the 16 missing columns ([below](#the-columns-of-a-half-kit-016-2027-01-02)).
  - *Kit 0.12* takes kit 0.8's margins again and moves the band row alone, 0 -> 2: LC [4] = 95 and the start is 95 - 4 - 4 = 87. The places that name
    the row go with it: LC [4], crop [3], the geometry's band row and +0x95e of each record. The rows sent (3,189) and the read-out length stay. The
    picture lies two rows of the read-out lower than before. *On an A1 II:* two clean clips, no restart; the bands of 8 sensor rows are gone. *On an A1* (kit 0.13): the same.
- **The autofocus rows' map (kit 0.11).** The sensor's autofocus pixels sit in fixed rows, the same ones in every 60 (30 in the 2x2 read-out). Every
  movie picture record points at up to three bit maps of these rows (+0x948, +0x94c, +0x950; length at +0x958)
  and says at +0x95e at which sensor row its picture starts. In all six stock movie settings of both bodies that is the real row, crop [3].
  - So a design has to write the row it uses, or move the picture by a multiple of 30 rows of the read-out. The full open gate writes it
    (offset 0). Test 7 of kit 0.10 moved the picture by 224 rows and wrote nothing, so the camera corrected the wrong rows.
  - *On a camera:* that test's clip has bands every 30 rows of the read-out (26.7 output rows; jacky5ting-ops, issue 4 of the A1 II kit). Blue is lowest on rows 9 to 11 and
    14 to 16 of every 30 in an older A1 II clip whose picture came 20 rows late; the third map marks rows 9, 10, 15 and 16.
  - *With the map right* (the open gate of the A1 II's kit 5.4) the bands every 30 rows are gone to the eye. About 0.1 of 1023 is left of them, below the grain; a stock clip has as much.
- **Who waits:** the picture stage waits for the last row its picture record names, the autofocus stage for the last row of its layout. When a
  stage is still busy after 11 frames the camera core forces an exception ('S-Ele Refresh ng', pc 0x42b1ba) and the camera restarts.

Counted this way, and with [the columns](#the-columns-of-a-half-kit-016-2027-01-02) beside the rows, every result comes out right (`a1_rows.py`; rows per frame in the 4K modes; what falls short is in bold):

| Design | The sensor sends | The picture stage waits for | The right half hands on, of 1,280 columns | On a camera |
|---|---|---|---|---|
| stock | 2,725 | 2,725 | 1,280 | runs |
| ladder, 0 rows lower (old `ogbb0_a1_v1`) | 2,745 | 2,745 | 1,280 | ran, twice |
| ladder, 16 rows lower (old `ogbb16_a1_v1`) | 2,745 | **2,761** | **1,264** | restarted |
| old open gate (`ogsq_a1_v1`) | 2,745 | **3,193** | 1,280 | restarted |
| old test 5 (`ogbb_a1_v1`) | 2,745 | **3,193** | **832** | restarted |
| kit 0.8, test 7 (`fhband_a1_v2`) | 2,725 | 2,725 | 1,280 | on an A1 II: recorded, blue and banded |
| kit 0.8, open gate (`ogsq_a1_v2`) | 3,189 | 3,189 | 1,280 | on an A1 II: recorded 3840 x 2560, blue and banded |
| kit 0.10, test 7 (`fhband_a1_v3`) | 2,725 | 2,725 | 1,280 | on an A1 II: recorded, no blue cast; bands every 30 rows, from the map |
| kit 0.10, open gate and real rows (`ogsq`, `ogh2880_a1_v3`) | 3,189 | 3,189 | **1,264** | not run |
| kit 0.11, open gate (`ogsq_a1_v4`) | 3,189 | 3,189 | **1,264** | on an A1 II: **restarted, twice** |
| kit 0.11, real rows (`ogh2880_a1_v4`) | 3,189 | 3,189 | **1,264** | not run |
| kits 0.8 to 0.15, test 5 (`ogbb_a1_v2` to `_v5`) | 3,189 | 3,189 | **832** | not run |
| **kits 0.12 to 0.16, open gate** (`ogsq_a1_v5`) | 3,189 | 3,189 | 1,280 | **recorded 3840 x 2560, clean**: on two A1s and on an A1 II |
| kits 0.12 to 0.14, real rows (`ogh2880_a1_v5`) | 3,189 | 3,189 | 1,280 | recorded once on an A1, 6 seconds (30 December), [too tall](#real-rows-the-missing-ratio-kit-015-2026-12-31) |
| kits 0.15 and 0.16, real rows (`ogh2880_a1_v6`) | 3,189 | 3,189 | 1,280 | recorded once on an A1, 11 seconds (31 December), [in the right shape](#real-rows-the-missing-ratio-kit-015-2026-12-31) |
| kit 0.16, test 5 (`ogbb_a1_v6`) | 3,189 | 3,189 | 1,280 | not run |
| kits 0.11 to 0.16, test 7 (`fhband_a1_v4`) | 2,725 | 2,725 | 1,280 | not run |

The autofocus stage waits for 2,725 rows in every one of them. The builders now refuse a design in which a stage waits for more rows than
the sensor sends, whose window starts off the step of 8, whose picture lies where its map does not
fit, whose records keep another frame's row count, or in which a half does not hand on exactly the columns that its later stages wait for (since kit 0.16).

- **The version that recorded in blue, the one that restarted, and the one that records clean, all on an A1 II** (24p and 25p full-frame 4K; the other steps are the same library files in all three):

| | kit 0.8 (v2), recorded, blue | kit 0.11 (v4), restarted | kits 0.12 to 0.16 (v5), clean |
|---|---|---|---|
| first row of the window; rows it covers | 83; 83 to 5874 | 79; 79 to 5870 | 87; 87 to 5878 |
| lead, margin above, margin below, trail (stream-0 [11], [12], [14], [15]) | 2, 6, 6, 0 | 6, 4, 4, 0 | 2, 6, 6, 0 |
| stage rows; spare rows behind the first scaler | 2,892; 4 + 4 | 2,888; 2 + 2 | 2,892; 4 + 4 |
| the 16 margin fields of each record pair (below) | 8, as stock | 4 | 8, as stock |
| band row: crop [3], geometry, record +0x95e | 0 | 2 | 2 |
| first column of the right half (record +0x55e); columns it hands on, of 1,280 | 16; 1,280 | **32; 1,264** | 16; 1,280 |
| 98 row fields of the RAW output pair (below) | filled | empty, as stock | empty, as stock |

Sony's own modes read rows 82 to 5889. Kit 0.11's window started above those, and it had fewer spare rows; test 7
of kit 0.10 started on 79 without a restart (with the stock number of rows). The most likely reason is [the columns](#the-columns-of-a-half-kit-016-2027-01-02).

- **Two things in the picture records (`a1_rows.py`).** 268 fields of a record pair follow one of the frame's row counts by the same rule in all six stock
  movie settings, and the builders check every one. 16 of them name the margin above the picture. Kits 0.8 and 0.10 left them at the stock 8, where
  their frames had 6 and 4; kit 0.11 wrote 4; kit 0.12 leaves them at 8 again, as in the version that recorded, where its frame has 6. The builder lets
  only these 16 pass. The other thing: the pair of modes 0x2820 and 0x28c0 (RAW output over HDMI) leaves 302 fields empty where the 4K pair holds a
  value. Our designs wrote row counts into 98 of them (test 5: 8) until kit 0.10. They stay empty since kit 0.11. What either does to the picture is not
  known.

## Steps

| Step | Design | What it changes |
|---|---|---|
| L5 / L6 | `ogsq_a1_v5` | register matrix column 2 (sensor mode 0x14, 2x2 binning; used by the four FF 4K drive modes 0x820, 0x2820, 0x8c0, 0x28c0 only): the picture window at full height and the autofocus rows with it (8 cells); six table spans; four picture records (first stage 4332 x 2892, squeezed by the first scaler into the stock 4320 x 2430 front end); four stored records with the sampling ratio 27/32, NTSC and PAL forms |
| R5 / R6 | `ogh2880_a1_v6` | the same window; the first scaler keeps all 2,880 rows; the stored records have the ratio of L5 ([why](#real-rows-the-missing-ratio-kit-015-2026-12-31)) |
| T5 / T6 | `ogbb_a1_v6` | diagnostic (test 5, if the open gate restarts the camera): the same window; the stock-size picture taken 444 rows further down, so that its last row is the last one the sensor sends ([corrected in kit 0.16](#the-columns-of-a-half-kit-016-2027-01-02)) |
| P16 / P17 | `fhband_a1_v4` | diagnostic (test 7, if the open gate's picture has bands or a colour cast): only the picture window, on, from row 287 = 527 - 240, 613 x 4 rows: as many as stock, 120 rows of the picture (4.9 %) further up (4 matrix cells; the first row's high byte is the stock one) |
| L16 / L17 | `outsz2560_a1_v1` | one word of the movie size table (0x14b774c): 3840x2160 -> 3840x2560 |
| L19 / L20, N19 | `ogfile2560_hs_s_a1_v2` / `_v1` | 101 av-cam sites + 4 libmpr rows (XAVC HS 4K and XAVC S 4K encode at 2560 rows), v2 also the two MP4 header heights |
| M19 / M20 | `ogfile2560_hs_s_a1_v3` | v2 plus 29.97p (149 av-cam sites); `--rate30`, in L19's place. M20 puts back v1, v2 and v3 (their sites are v3's, with the same bytes) |
| I19 / I20 | `ogfilesi2560_a1_v1` | XAVC S-I 4K: 16 av-cam sites + 1 libmpr row |
| J19 / J20 | `ogfilesi2560_a1_v2` | the same plus 29.97p (24 av-cam sites); `--rate30`, in I19's place. J20 puts back either |
| H19 / H20 | `ogfile2560r60_a1_v1` | 59.94p and 50p (148 av-cam sites, none of them another step's); `--rate60`, on top of M19 and J19, and put back before them |
| S16 / S17 | `lcdratio32_a1_v1` | 4:3 panels: the picture-ratio constants 9/16 -> 2/3 and the frame rectangles (14 words; the A7S III's step). The A1 reports both panels as 4:3 |
| W16 / W17 | `lcdfill_a1_v1` | only for a 3:2 rear panel (`--panel-3x2`): fit word and frame rectangles (7 words; the A7 IV's step) |
| C19 / C20 | `lcdcycle_a1_v1` | the C3 routine in appFw.so (1,856 bytes in the tail of the first segment's last page, one branch at `process_input_event`) |

No raw-write-buffer step: the stock unit (six of 26,214,400 bytes) holds the 4332 x 2892 stage even at 2 bytes per pixel (the A1 II's
does not, but only RAW output over HDMI needs that). No resize-override step: the A1's resize set-up has no override.

## Checked offline

- Sensor: the camera core's own copy, start and send routines run in Unicorn for each drive mode: with the new designs the four 4K modes send
  window on, start 87 and 724 x 4 rows (test 7: 287 and 613 x 4), and no other mode changes. The row model rebuilds the A1's own stock record pairs from each other
  with 0 differences (4 cross-rebuilds); the stored records come from the A1's own calculator, stock and with the design's cells.
- Encoder: every site ported 1:1 from the A7 IV / A7S III / FX3 designs (unique context matches); 30 emulation checks, 23 more for the forms with 29.97p, 14 for 59.94p and 50p; the MP4 writer
  gives 3840x2560 for all 416 accepted requests.
- Raw format: the normal 4K modes write one byte per pixel (0x4337c2: format 6 unless the RAW-output word is 2).
- Resize set-up emulated: first scaler 4320x2430 (the records'), output 3840x2560 in all four modes. The A1 II's own set-up gave the same on a camera.
- The part of the picture that goes into the file, for every version ([real rows](#real-rows-the-missing-ratio-kit-015-2026-12-31)), and what a change between 50 and 60 Hz leaves of each sensor step ([PAL](#a-pal-camera-apply-on-movie-kit-015-2026-12-31)).
- Screen: 82 emulated cases of the C3 routine, 20 of the A1's own display code.
- Helper libraries: 227 emulated write cases (apply, repeat, put back, wrong guard, lost write, other cameras' kits refused), 40 read
  cases with 4 foreign kits; runner self-tests and every launcher's dry run from the published tree; Linux takeover tests in WSL.
- The restart check: read back on 34 saved dumps from both bodies, with the restarts and their times as found by hand.

## What the kits got wrong before 0.8

- **"The sensor takes the full height"** (kit of 28 November): it took the autofocus rows. The picture window stayed off.
- **"Rung 0 restarted"** (17 December): the dump found the restart of an earlier run in the log. The power switch only suspends the camera and
  the log goes on, so an old restart stays in it until the battery is taken out. The kit now looks at the patch first: if any of it is still on
  the camera core there was no restart since the write; only restarts after the write count, and older ones are listed as older.
- **The closing check of the full apply missed a restart** (17 December): it ended 2 seconds too early. It now asks for a cable that was out for 8
  seconds, and says so if the camera had not been in a 4K movie mode since the write.

## Not known until an A1 runs it

1. *Answered on 28 December:* this open gate runs on an A1 as it does on an A1 II. Should it restart another A1, test 5 (the same sensor
   frame, the stock-size stage) tells the sensor side from the stages behind it.
   (A mode swap like the A1 II kit's test 6 is no way out: it restarted the first A1 II that ran it with the right table values.)
2. *Answered with it:* the resize set-up's output limit branch is not taken for the 4K movie request (it would give 3840x2430 picture rows with the
   squeezed form). The closing dump's view: 4320x2430 -> 3840x2560.
3. *Answered on 27 December:* appFw.so's first mapping covers the cave. C19 ran, and C3 cycled the preview. The three dumps in Movie hold the 3:2 state in all 21 screen words.
4. *Answered with it:* C3 sends 0x2150006 and system mode 3 is movie on an A1 too.
5. Autofocus at full height (its layouts stay stock, as on the bodies whose open gate works); SteadyShot and long takes. On an A1 II a clip with SteadyShot on and a take of 3:02 minutes came out clean (its kit 5.5),
   on A1s one of 4:32 minutes and one of two minutes with AF-C ([what ran](#kit-014-on-two-a1s-2026-12-28-to-30)). Whether the focus stays on the subject has not been reported.
6. *Answered on 27 December:* a sleep or the power switch undoes only a part of it, as on an A1 II. After one, a second apply found the sensor side, the output size
   and the screen at stock (L5, L16, S16: DONE) and the rest in place (L19, I19, C19: NOTHING TO DO).
7. In-camera playback of 3840x2560 clips; XAVC S-I 4K at 23.98p and 59.94p (works on an A1 II); 25p and 50p. *Answered on 28 and 29 December:* [29.97p](#2997p-kit-014-2026-12-28) and [59.94p](#5994p-and-50p-kit-014-2026-12-28) record.
8. *Answered on 28 December:* the [coloured dot](#the-first-clip-of-the-whole-picture-on-an-a1-2026-12-28) in the first clip is one of many. Another A1 shows hundreds of [bright dots](#kit-014-on-two-a1s-2026-12-28-to-30) in dark pictures.

Pinned library hashes are in `windows/tools/camera_tests/CT6_memory_read_check/a1_run.py`.

## The first clip of the whole picture on an A1 (2026-12-28)

rrm30008, issue 2: kit 0.13 from macOS, an NTSC camera, *APS-C S35 Shooting* and power saving off, cold boot. The check and all six steps DONE in one USB session. The closing dump about
four minutes later: every place in place (22, 1, 107 and 14), no restart, no sleep; drive mode 0x8c0, so full frame at 23.98p; window on from row 87, 2,896 rows;
view 4320x2430 -> 3840x2560.

- **The clips:** a stock one (3840x2160, 180 frames) and an open-gate one (3840x2560, 216 frames) of the same scene, XAVC HS 4K at 23.98p, HEVC 4:2:2 10-bit, S-Log3. Measured on all frames.
  The MP4 headers say 3840x2560; the camera's own XML data in the clip still say 3840x2160.
- **More scene, not a stretched picture:** the stock picture lies inside the taller one at the same scale, 197 rows from its top and 203 from its bottom.
- **Colour:** on the same part of the scene within 4.3 (Y), 1.5 (Cb) and 0.6 (Cr) of 1023 of the stock clip.
- **Bands**, on a plain wall, in parts of 1023: every 8 sensor rows 0.004 (stock 0.008), every 60 sensor rows 0.043 (stock 0.042). So the second one, 26.7 output rows, is the camera's own.
  Every 16 sensor rows, 7.1 output rows: 0.025 in Y and 0.03 in Cr, stock 0.004 and 0.000. **This one comes from our read-out**, which had been open since the A1 II's clips. It is far below the grain,
  so the first row stays 87. If it ever matters, the next row to try is 95: 15 above a multiple of 16, as all of Sony's own starts are.
- **One coloured dot:** magenta, 3 to 4 pixels, at column 683 and row 1190, in the same place through the whole clip. The stock clip has nothing at that place of the scene. Most likely it is a faulty pixel of
  this sensor. The camera corrects those from lists that are laid out for its 16:9 picture. Nothing in this kit touches them.
- **Not shown by these clips:** sound, autofocus, longer takes, other frame rates, XAVC S 4K and XAVC S-I 4K.

## Kit 0.14 on two A1s (2026-12-28 to 30)

- **23.98p and 29.97p** (hehemetaball-stack, issue 3): XAVC HS 4K at 23.98p, XAVC S 4K and XAVC S-I 4K at 29.97p. Clean by their own check, no restart. The longest take is 4:32 minutes, in XAVC S-I 4K.
- **23.98p, 29.97p and 59.94p** (rrm30008, issue 2): two minutes at 23.98p with AF-C. Two clips measured here on every picture: 29.97p in XAVC S 4K (4:2:2 10-bit, 140 Mbit/s, 630 pictures) and
  59.94p in XAVC HS 4K (4:2:0 10-bit, 150 Mbit/s, 1,290 pictures). Every time step is right and no picture is repeated. No restart.
- **The format that the kit leaves out freezes the camera** (rrm30008): XAVC HS 4K at 59.94p with 4:2:2 10-bit. The recording stayed at 0:00. After Stop the card light kept blinking, and the menu and USB did not
  answer until the battery was out for 10 seconds. The camera did not restart.
- **Real rows, R5** (hehemetaball-stack, issue 5): XAVC S 4K at 23.98p, 144 pictures. No restart, all 22 places still in place; resize view 4320x2880 -> 3840x2560, drive mode 0x8c0.
  Its picture was 1.18 to 1.19 times too tall: [a fault of that version](#real-rows-the-missing-ratio-kit-015-2026-12-31). The corrected form ran there a day later, with kit 0.15.
- **Bright dots** (hehemetaball-stack, issue 4): lens cap on, S-Log3, ISO 4000, 29.97p. In the mean of 31 pictures 1,857 pixels are more than 20 of 1023 above black, in a stock clip 2. They lie all over the picture, not only in
  the added rows. The cause, from the A1's own code in emulation: the open gate still takes the list of faulty pixels that is made for the 16:9 picture. In the left half its corrections land 222 rows too high, and in the right
  half they are wrong too. No step of this kit touches that.

## 29.97p (kit 0.14, 2026-12-28)

hehemetaball-stack asked for it (issue 3) and named what was missing: the encoder steps covered 23.98p and 25p only. `apply --rate30`, or `open_gate_apply_rate30`, runs M19
in L19's place and J19 in I19's. **Both record on A1s** ([what ran](#kit-014-on-two-a1s-2026-12-28-to-30)).

- **Sensor side: nothing to add.** Drive modes 0x820 and 0x2820 (29.97p) are two of the four that L5 changes, with the same values as 0x8c0 and 0x28c0. The sensor itself runs
  at twice the file's rate there, 59.94 pictures a second ([why](#5994p-and-50p-kit-014-2026-12-28)). One picture has 5,056 line periods (6,320 at 23.98p, 5,888 on a PAL camera), and the taller one sends 3,189 rows. The data in an A1 II's clip put the
  read-out of the taller picture at 9.5 ms, and it has 16.7.
- **Encoder side: two designs that hold the plain ones.** The camera looks up its encoder set-up by format, size and frame rate, and 29.97p has rows of its own.
  M19 (`ogfile2560_hs_s_a1_v3`) is L19's 107 places with the same bytes, and 48 more: 14 long-GOP descriptors (43 instead of 29) and 34 places in their profiles.
  J19 (`ogfilesi2560_a1_v2`) is I19's 17 places, and 8 more: 2 XAVC S-I descriptors (6 instead of 4) and 6 places in their profiles. As in stock at this rate, one encoder core
  works on a long-GOP stream and both on XAVC S-I. The memory blocks are those of 23.98p, and the bit rates stay the menu's.
- **In the menu** 29.97p is in XAVC S 4K and XAVC S-I 4K only, and so is 25p on a PAL camera. XAVC HS 4K has 23.98p, 59.94p and 119.88p. The table rows of XAVC HS at 29.97p are changed as well, but no menu asks for them.
- **On top of the plain open gate** M19 writes only its 48 further places and J19 only its 8. L19 on a camera that holds M19 says NOTHING TO DO. M20 puts back L19, N19 and M19, and J20 puts back I19 and J19, so the put
  back runs J20 and M20, whatever was applied. L20 and I20 are kept as the plain steps' own put backs; after M19 or J19 they would leave the further places.
- **Checked** on the A1's own code: 23 emulation checks (every changed descriptor is found at 3840x2560 and at no other size; other rates, formats and 8K answer as before; the memory of every row fits the 4K class's
  blocks; the start blocks; the MP4 headers), and 34 more emulated write cases.
- **On a camera:** two A1s record 3840x2560 at 29.97p, in XAVC S 4K and XAVC S-I 4K. An FX2 (pull request 36 of its kit) and an FX30 (issue 44 of the Patch Kit) had done so before, with the same kind of encoder step.

## 59.94p and 50p (kit 0.14, 2026-12-28)

jacky5ting-ops asked for it (issue 4 of the A1 II kit). `apply --rate60`, or `open_gate_apply_rate60`, runs the steps of `--rate30` and then one more, H19 (`ogfile2560r60_a1_v1`). **It records on an A1** ([what ran](#kit-014-on-two-a1s-2026-12-28-to-30)) **and on an A1 II.**

- **Sensor side: nothing to add here either.** For full-frame 4K at 59.94p and 50p the camera's mode chooser takes drive mode 0x820, or 0x2820 with RAW output, as it does for 29.97p. L5 changes both. By the timing
  tables the sensor runs at 59.94 pictures a second in these modes, also when the file has 29.97. One picture has 5,056 line periods (5,888 at 50p), and the taller one sends 3,189 rows.
- **Encoder side:** 22 descriptors of 59.94p and 50p (14 XAVC S, 6 XAVC HS 4:2:0 10-bit, 2 XAVC S-I) and their profiles, 148 places, all in av-cam.bin, none of them a place of another step. Both encoder cores work on
  one picture, 1,280 rows each, as Sony's own 3840x2160 entries at 119.88p and 100p do it. XAVC S and XAVC HS get Level 6,
  the lowest whose picture size holds 3840x2560; XAVC S-I keeps its level, as at 24p. The bit rates stay the menu's.
- **Left out:** XAVC HS 4K at 4:2:2 10-bit (#404, 405, 443, 444, 554 and 555). At these rates its encoder keeps one reference picture more and needs a block of 59.0 MB for 2,560 rows; the 4K class has 50.8. The camera finds no entry
  for 3840x2560 there, and an A1 that tried to record in it [froze](#kit-014-on-two-a1s-2026-12-28-to-30).
- **Order:** H19 goes on after M19 and J19 and comes off before them (H20, J20, M20). The put back always runs H20. `--rate60` is refused together with `--no-si` and `--no-meta`.
- **Checked** on the A1's own code: 14 emulation checks (every changed descriptor is found at 3840x2560, the ones left out are not, 742 other requests answer as before; the memory of every row; the start
  blocks with 1,280 rows for the first core; the MP4 headers), and 19 more emulated write cases.
- **The load,** for the record: each core gets 295 million pixels a second, against 498 in Sony's own entries for XAVC S and XAVC HS. In XAVC S-I it is 1.11 times Sony's largest S-I entry (4096 x 2160). The sensor side delivers
  746 million a second, against 1,258 for 8K at 29.97p and 994 for 4K at 119.88p.
- **On a camera:** the stages between the sensor and the encoder keep up. No picture is repeated in an A1's clip in XAVC HS 4K (1,290 pictures) and in an A1 II's three clips in XAVC S 4K and XAVC S-I 4K (3,300).
  Not known: longer takes, and 50p.
- **Corrected: the frame rates of the drive modes.** Until now these notes took the clock of the timing tables for 36 MHz, and so gave the drive modes half their real frame rate. It is 72 MHz. A row of the full-frame 4K
  read-out takes 237.5 of its ticks, which is 3.30 µs. That is what an A1 II's clips say themselves: 8,020 µs for the 2,430 rows of stock, 9,504 µs for the 2,880 of the open gate. Read-out times measured in a
  [lab](https://www.cined.com/sony-a1-lab-test-rolling-shutter-dynamic-range-and-latitude/) fit it as well. So mode 0x820 runs at 59.94 pictures a second and 0x8c0 at 47.95. Mode 0x7e0, a 1.125x crop, runs at 119.88: it belongs to 4K at 120p, not to 60p and 30p.
- **The read-only check** reads four whole encoder descriptors to tell that the camera runs the 4.00 software. They were the first four of the table, and the fourth is one of 59.94p: with H19 applied the check would have said NOT READY.
  The kit's own test found it. They are now four that no step changes, and check and dump were rebuilt for that (`a1read_v6`). Nothing else in them is different.

## What can freeze the camera (kit 0.15, 2026-12-31)

An A1 froze in XAVC HS 4K at 59.94p with 4:2:2 10-bit ([what ran](#kit-014-on-two-a1s-2026-12-28-to-30)). That setting is not special. It is one of many without an entry in the encoder tables.

- **Why there are so many:** the size that the camera asks its encoder for stands in one table row for each format (`g_videoParamComb` in libmpr.so, rows 0, 2, 5, 7, and 9 for XAVC S-I). The frame rate has no part in it. So
  after an apply the camera asks for 3840x2560 at every frame rate, and finds an entry only where a step has changed one.
- **In emulation** (the A1's own search routine over its own tables, asked for 3840x2560 with each stock 3840x2160 entry) it finds one in the settings that the kit names, and nothing in any other:

| After | Finds an entry | Finds none |
|---|---|---|
| `apply` | 23.98p, 25p | 29.97p, 50p, 59.94p, 100p, 119.88p; every S&Q entry |
| `apply --rate30` | 23.98p, 25p, 29.97p | 50p, 59.94p, 100p, 119.88p; every S&Q entry |
| `apply --rate60` | 23.98p, 25p, 29.97p, 50p, 59.94p | XAVC HS 4K 4:2:2 10-bit at 50p and 59.94p; 100p, 119.88p; every S&Q entry |

- **On a camera** only the one case has been seen. What the camera does after an empty answer was not traced, so the kit says *can freeze*.
- **`--no-si`** leaves row 9 at stock, so XAVC S-I 4K still finds Sony's own 3840x2160 entry, while the stage before the encoder makes 2,560 rows. That is no such dead end, but it is not set up either.
- **What changed in the kit:** `not_set_up()`, `freeze_warning()` and `record_in()` in `a1_apply.py`, and the same words in the window and in the app.

## A PAL camera: apply on Movie (kit 0.15, 2026-12-31)

A PAL A1 II, applied on STILL and then set to MOVIE, held 18 of the 22 places of L5. Applied on MOVIE at 25p, it held all 22 (marcusguacamole, issue 5 of the A1 II kit: two runs each way, with their dumps). The four places are the stored records of the four 4K
modes. Read in the code, and run in emulation:

- **With still images the camera runs at 60 Hz,** whatever *NTSC/PAL Selector* says. The mode-change code takes the camera's own setting for Movie, S&Q, playback and the rest, but NTSC for the stills live view (0x4412a6,
  behind a flag that is set once at start-up (0x42252c -> 0x14b7700; 1 in all 26 saved dumps)). So a PAL camera changes its system on every way between the two. An NTSC camera never does.
- **On a change** (wanted 0x15724e4 against present 0x15724e3, called from 0x441c18 and 0x441c3c) 0x9fa2d6 calls the method 0x89a214, and that runs the calculator 0x348c24 for all 44 drive modes again, from the tables in memory. Ours are
  among them. So the new records have our window, band row, autofocus rows and read-out length, now with the 50 Hz timing.
- **What gets lost** is the vertical step of the picture, +6/+7 of the record. The calculator can only write a whole number there: 2/1 comes out where the open gate has 27/16. This is the one thing in L5 that no table holds.
- **What that does:** the resize calculation then takes the middle 2,430 of the 2,880 rows for the file (the [next section](#real-rows-the-missing-ratio-kit-015-2026-12-31)). The tester's dumps hold the camera's own result: 4320 x 2050.3 of the first scaler's 4320 x 2430,
  from row 189.8, and in the second run, with SteadyShot's cut on top, 1,822.7 rows where the right state has 2,160.3. So a clip would hold the normal 16:9 picture, 1.185 times too tall. None was sent.
- **Checked in emulation,** with the calculator and the method above, for every sensor step on both bodies: at each change, to 50 Hz and back, L5 and R5 lose these two bytes in each of the four records and nothing else. T5 keeps
  every byte (it has the stock ratio on purpose), and P16 does not touch the records. For the tester's first dump the emulation gives the four records byte for byte.
- **Visiting Movie before the apply** is no way out: back in still images the camera is at 60 Hz again.
- **What the kit does.** `a1_apply.py` says where the camera has to stand, for NTSC and for PAL (`ON_STILL`, `ON_MOVIE`). The closing check knows the state as *worked out again* (`worked_out_again()` in `what_it_says.py`), and says what it means
  instead of naming four odd places. A second apply or a put back over it writes nothing: the library finds *neither timing variant*, and the script says why (`neither_form()`). `check_readonly` alone still says READY there.
- **Not built:** a step that repairs the state, or one that survives the change. The second needs code in the camera's own calculation.

## Real rows: the missing ratio (kit 0.15, 2026-12-31)

A fault of ours, found while reading the PAL dumps. The first scaler of R5 does not squeeze the picture, so we had left the ratio in its stored records at the camera's own 2/1 over 2/1. But the camera uses that ratio
once more. Its resize calculation (0xa2795e, called from 0x43e376) works out from it which part of the first scaler's picture has the shape 16:9, and hands that part to the last scaler. The output size is set
elsewhere, and stays 3840 x 2560.

| Version | +4 to +7 | It takes | The picture |
|---|---|---|---|
| stock, test 5 | 2/1, 2/1 | 4320 x 2430 of 4320 x 2430 | right |
| the open gate (L5) | 2/1, 27/16 | 4320 x 2430 of 4320 x 2430, which hold all 2,880 rows | right |
| real rows until kit 0.14 (`ogh2880_a1_v5`) | 2/1, 2/1 | the middle 4320 x 2430 of 4320 x 2880 | 16:9 framing, 1.185 times too tall |
| real rows since kit 0.15 (`ogh2880_a1_v6`) | 2/1, 27/16 | 4320 x 2880 of 4320 x 2880 | right |

- **How it was checked:** `modding/a1/emu_fit_rows_a1.py` runs the camera's own set-up and its own calculation on the records of each version, NTSC and PAL. Where a tester's dump holds the camera's result
  (ten words at 0x14ccc10), it is the same: in a dump of the open gate.
- **On a camera:** one A1 ran both forms at 23.98p in XAVC S 4K, set to NTSC (hehemetaball-stack, issue 5; their measurements, no clip was sent). *The old one,* on 30 December for six seconds: no restart, every place in place; the shape went
  unnoticed that day, by us as well. Measured later, it was 1.18 to 1.19 times too tall. *The new one,* on 31 December for 11 seconds: 264 pictures, no restart, all 22 places in place, no bands, no colour cast. Its shape agrees with a clip of L5 from
  the same position to about 0.01 %, and the camera's own data say 4320 x 2880 of 4320 x 2880.
- **No more detail than L5:** not at 3x magnification, and not in the mean of 64 pictures either. That is one indoor scene with one lens (FE 28mm F2), so not the last word, but L5 stays the one to use. Nobody has reported long takes, 29.97p, 59.94p, XAVC HS or
  XAVC S-I with R5.
- **What changed:** the design, and the libraries of R5 and R6. Two bytes in each of the four stored records are new. Every other library is the file of kit 0.14.

## The columns of a half (kit 0.16, 2027-01-02)

A fault of ours in test 5, found while comparing the versions that restarted a camera with those that run. The camera makes each picture in two halves, left and right, and each half has a picture record of its own. In the 4K modes:

| Place in the record | What it holds | Left half | Right half |
|---|---|---|---|
| +0x55e | the first column that the half hands on | 0 | 16: the halves overlap |
| +0x562 | the last one | 1,183 | 1,295 |
| +0x62e | the last column that the later stages wait for, counted from 0 | 1,183 | 1,279 |
| +0x6b0 | how many they wait for | 1,184 | 1,280 |

So (+0x562) - (+0x55e) + 1 = (+0x62e) + 1 = (+0x6b0). That holds in all 140 halves of Sony's own movie modes that we read, on 13 cameras. Our builder had taken +0x55e for a row: the one on which the first stage starts, rounded up to a
multiple of 16. That fits the four records it was fitted on, and gives the right 16 for a stage that starts on row 14, as in stock. It is no rule: in this camera's own mode 0xaa0 the stage starts on row 18, and the column is 16. Our check against the
other modes should have shown that, but it left out every rule with a rounding in it.

| Version | The first stage starts on row | +0x55e, right half | Columns handed on, of 1,280 | On a camera |
|---|---|---|---|---|
| stock, the open gate (L5), real rows (R5), test 7 | 14 | 16 | 1,280 | run |
| kit 0.11's open gate (`ogsq_a1_v4`) | 18 | **32** | **1,264** | on an A1 II: restarted, twice |
| test 5 until kit 0.15 (`ogbb_a1_v1` to `_v5`) | 458 (v1: 464) | **464** | **832** | v1 restarted; v2 to v5 not run |
| test 5 since kit 0.16 (`ogbb_a1_v6`) | 458 | 16 | 1,280 | not run |

- **What happens then:** the later stages wait for columns that never come, so the picture is never finished. After 11 frames the camera core stops on purpose, and the camera restarts. Missing rows end the same way.
- **What speaks for it:** the first kits' open gate had every column and too few rows, kit 0.11's every row and too few columns. Both restarted the camera. All 12 runs of our versions with too few columns, on both bodies, ended in a restart (ten of them had too
  few rows as well). Before two of those restarts the dark screen of an A1 showed something on the right: two vertical bars (test 5) and two grey lines (the ladder's rung 16).
- **What it does not show:** no run has had this number changed alone. So it is the most likely reason for kit 0.11's restarts, not a proven one. What neither rows nor columns explain is the restart of the A1 II kit's mode swap (its test 6).
- **What changed in kit 0.16:** the design, and the libraries of T5 and T6. In the right-hand record of the 4K pair, and in that of the pair for RAW output (672 of 1,120 columns before), +0x55e stays the camera's own: two bytes in each. Every other library is
  the file of kit 0.15. The builder now checks the columns of both halves in every design (`columns()` in `modding/a1/a1_rows.py`), and its rounded rules against every movie mode.
- **How it was checked:** the rows, the columns, the sensor registers and the part of the picture that goes into the file, each from the camera's own tables or code, NTSC and PAL. Test 5 passes all of them, and has not run on a camera.

## The end of an apply, and ten lines less (kit 0.14, 2026-12-28)

Both come from jacky5ting-ops's report on the A1 II's kit 5.5 (issue 4 of the A1 II kit).

- **The exit code.** 0: every step says DONE or NOTHING TO DO, and the closing check, if there is one, says "in place". 1: the run stopped before that. 3: the steps are applied, but the closing check found something else,
  could not start or did not finish. (2 is a wrong option.) Until kit 0.13 the runs of the last kind ended with 0. And if the check had not finished, the sentence that said so stood above many other lines. Now it is the last thing that
  the script prints: APPLIED, BUT NOT CONFIRMED. The window and the phone app show the code.
- **`!! read failed -21`.** Every write step first reads some of the camera's files for the report, by a fixed list of names. Ten of them, `/proc/driver/pcie/0` to `4`, `pcie_c`, `pcie_i`, `pcie_n`, `pcie_m0` and `pcie_m1`,
  are folders, and reading a folder as a file ends with -21. It is harmless and has nothing to do with the step: an open gate of six steps showed 60 such lines. The libraries are the same and still try, so
  `readcheck_result.txt` has the lines. The report leaves out exactly these (`problem_lines()` in `what_it_says.py`). Any other failed read is still shown.

## How "in place" is decided (kit 0.13, 2026-12-27)

Until kit 0.12 one place on the camera core that held a value of ours was enough for "in place": `in_place()` in `a1_run.py` asked only whether there was
any. With one place right, and all the others at stock, foreign or not read, the closing check would have said that the steps are still in place.
Maximapple found it by reading the code, jacky5ting-ops asked for full agreement (issue 4 of the A1 II kit). No camera has shown such a state: a restart
and a sleep both put the whole camera core back.

- **Two questions, two answers.** *Did the camera restart or sleep since the write?* One value of ours that is still on the camera core is enough to say
  no (`any_left()`, `restart_log.py`: "no restart"). *Is everything there?* takes every place (`steps_held()` in `what_it_says.py`). The closing check says
  "in place" only if both say so.
- **What is compared.** Each step has its design file, the one its library was built from. `steps_held()` takes every place that the read-out covers and that a
  design writes, and compares it byte for byte: on the camera core, the four rows and the MP4 heights in libmpr.so, and av-cam.bin by its count. The four stored
  records count as a whole, in the NTSC or the PAL form. The report gives the numbers per step: L5 22 places, L16 1, L19 107, S16 14.
- **What it can say.** *In place*: every place of every step holds its value. *Partly*: some do not; they are named, with what they hold instead. *Mixed*:
  whole steps are there, but the sensor side, the output size and the encoder side do not belong together, for example after a sleep. *Not known*: a place
  could not be read. *Stock*, *encoder side only*: as before. *Worked out again* (since kit 0.15): [a PAL camera](#a-pal-camera-apply-on-movie-kit-015-2026-12-31) has changed between still images and Movie. For everything but the first the closing check stops with a box, says not to record like
  this, and asks for the battery to come out and a new apply. It never applies anything again by itself.
- **The C3 preview** writes the screen step's places itself: all of them, with the values of its state. A preview left at 2:1, 2.25:1 or 2.4:1 therefore counts as
  in place, if every screen word that was read fits that one state (`preview_state()`; the states come from the routine's design file). The lines then say where the
  preview is. The routine as shipped was pressed in emulation from every state: it leaves exactly these words and changes no others.
- **After a sleep** a press of C3 puts the screen back at 3:2 on an A1, on its own, while the sensor side stays at stock. So after a run that changed more than the screen, the screen's places do not
  count as a sign that the camera core has not started again (`any_left()`), and the report still says that the camera slept.
- **What it does not look at.** The steps for XAVC S-I (I19, J19) and the C3 preview (C19) change places that neither read-only library reads. M19, the encoder step with 29.97p, holds L19's
  107 places with the same values and 48 more: the 107 are compared, the 48 are not. The 148 places of H19, the step for 59.94p and 50p, are not compared either. The report says so.
- **Checked.** The kit's own check and dump libraries ran on an emulated camera: 24 states of the kit in NTSC and PAL, 88 cases with one single place put
  to stock or to a foreign value, 14 with a page that cannot be read. All 126 are named right. The 26 saved read-outs of testers' cameras that hold values of a
  kit (both bodies) agree in full with the design versions of their time, so the rule raises no false alarm on real read-outs. A camera fills in some
  fields of the stored records by itself while it runs. In the 60 saved read-outs that show such a record none of those bytes is one that the record is
  judged by, and laid over the present design each of them still reads as in place. The six read-outs of the A1 of 27 December, taken with kit 0.12, read as in
  place in every one of 22 + 1 + 107 + 14 places. The first camera to run this rule will be a tester's.

## The APS-C / Super 35 crop (2026-12-27)

The open gate changes the full-frame 4K modes only: 0x820, 0x2820, 0x8c0 and 0x28c0, column 2 of the register matrix. The crop has drive modes of its own, and
they are easy to get into: *APS-C S35 Shooting* stands on *Auto* or *On*, and on *Auto* an APS-C lens is enough.

| Drive mode | Column | What it reads | Used for |
|---|---|---|---|
| 0x8c1, 0x821 | 5 (sensor mode 0x12) | 5760 x 3240, every pixel, from row 1341, left margin 1476 | 4K: 0x8c1 at 23.976p, 0x821 at 29.97p and 59.94p, and most likely at 25p and 50p on a PAL camera, as 0x820 in full frame |
| 0xbc1, 0xb21, 0xae1; 0xaa1 | 6; 7 | the same area, 2 x 2 and 3 x 3 binned | HD |
| 0x5001, 0x5201, 0x5401, 0xc010, 0xc110; 0x5021, 0x5004 | 12; 11 | 5616 x 3744, 6 x 6 and 3 x 3 binned | stills live view |

- **What happens there.** The sensor side of the open gate does not touch these modes, so the camera reads its normal 16:9 crop. The first scaler makes 4336 x 2438
  of it, and the steps for the output size and the encoder then make 3840 x 2560 of that: the normal picture, 2560 / 2160 = 1.185 times too tall. Seen on the
  A1 of 27 December: three dumps in Movie, all in mode 0x8c1, view 4336 x 2438 -> 3840 x 2560, the sensor's registers those of column 5.
- **How the kit sees it.** The resize set-up's view holds the drive mode. In all 34 saved dumps of both bodies with a mode of the table there, the sensor's registers
  are closest to the column of the same mode, so the two are only used together (`crop()` in `a1_run.py`). Named are the movie modes and, more softly, the stills live view.
- **Corrected.** These notes called column 1 (0x7e0, 0x7e2) "the APS-C modes". It is not: it reads 3840 x 2160 out of 4320 x 2430, a 1.125x crop.
  The camera takes it for 4K at 120p and 100p. (Until kit 0.13 this line said "at 59.94p and 29.97p", from the wrong clock: [corrected](#5994p-and-50p-kit-014-2026-12-28).)
- **Not built:** an open gate for the crop itself.

## The camera core's message log (kit 0.13, 2026-12-27)

A dump copies the two areas that the firmware's settings (`ulogio.bin`) name for the camera core's own message log, and its helper prints NOT AS EXPECTED. The log is there: it begins 0x57c and
0x51c bytes into the copies, behind a header of its own ("RBUF", the start, the size, the free bytes, the read and the write position), and what lies behind the write
position is old. In the 25 saved dumps of testers' A1s that hold the copies it holds one kind of message only: *MP Liro Start*, *Stop* and *Stop end*. Each has one start,
and one stop and start more for every sleep or use of the power switch that the main processor's log shows since the camera's last start, 25 of 25 (and 6 of 6 for an A1 II, at the same offsets); the clock then goes on
at the next million seconds. `core_log()` reads it, and the report gives it in one line. The helper itself did not change.

## The register check in a dump (kit 0.10, 2026-12-25)

The sensor's register copy (100 registers) is compared with every column of the register matrix, and the closest column names the sensor
setting. Kits 0.8 and 0.9 compared it with the matrix of the 4.00 file. The full open gate changes eight cells of column 2, and two of the new
values (window on, high bits of the row count) are those of column 1 (0x7e0, 0x7e2: the 1.125x crop of 4K at 120p): on an A1 II column 1 came out ahead by 81 to 79, and
the line that says what the window registers were last set to was left out (found by jacky5ting-ops, issue 4 of the A1 II kit). The check now
reads the matrix in the camera's memory. It trusts that only if it is the file's everywhere but in those eight cells, and otherwise falls back
to the file's. Column 2 then has 87 of 100 (the other 13 hold values of the moment). The report shows the result against the file's matrix
beside it when the two differ. The self-test rebuilds the tester's numbers from a model of the camera's memory.

## The crash record in a dump (since kit 0.9, 2026-12-24)

A check and a dump end with WHAT THIS SAYS (`what_it_says.py`, the same file in every kit; this body's facts are `SAYS` in `a1_run.py`): the
steps in place, everything at stock after a run that ended in DONE, or a mixed state (the camera core at stock, the encoder side not); how that is
decided since kit 0.13 stands above. A dump also reads the crash record. Texts and report only: no step, library, design or address of the kit changed. Checked on the emulated
results of the kit's own check and dump libraries (40 states of a model camera), on made-up logs, and on the 19 saved dumps of testers' A1s
(27 November to 17 December 2026; private, not in the repo): 7 with values of this kit or an earlier one in place, 12 at stock, 7 of those
with a crash record (six different ones). The report has run on A1s since (28 to 30 December): it found no crash record in normal runs, and after a restart it named the
camera's own stop ([issue 5](https://github.com/ArcaneLantern/a1-open-gate-test/issues/5)).

- **The log.** The camera core keeps its log at `0xe0000` (128 KB, `GOLK` header; the `cp_kprint_*.bin` files of a dump). It survives a
  restart, and a crash writes a record into it first: registers, stack, task, cause. Taking the battery out clears it. The power switch
  clears it as well on this body: in testers' dumps the main processor's own log goes on over a switch-off, while this one starts afresh.
- **The camera's own stop.** Task `CAM_VD_SEQUENCE`, data abort, pc `0x42b1ba`, lr `0x42b1ad`. The function is at `0x42b134` (`cpapp-b.bin`,
  load base `0x108000`). It counts frames that did not finish, and at 11 it writes to address 0 on purpose, right after the call that writes
  "FW: S-Ele Refresh ng force exception". Six crash records in testers' dumps hold these addresses. jeromykovatana worked out the same stop
  on the ZV-E10 II (zve10ii-open-gate-test issues 3, 4 and 6); donisioloswijk122-oss (issue 3 there) and preston-inter (issue 9 there)
  confirmed it from their own cameras' dumps.
- **The time in the text.** On the way from the function that runs at every frame, the word at sp + 4 is the last frame's time stamp (2 MHz
  from the camera core's start; 32 bits, so it wraps after 35.8 minutes) and `r10` the number of frames counted since that start. The report
  gives a time only if the stack holds that way's return address (`0x42b39f` at sp + `0x14`) and the rate comes out between 20 and 130
  frames a second.
- **What the block looks at.** The sensor side (the register matrix, the table spans, the picture and stored records), the output size, the
  encoder side and the screen words (S16 for 4:3 panels, W16 for a 3:2 rear panel). Each step is compared with its own design: since kit 0.13
  `--real-rows` and tests 5 and 7 as well. The XAVC S-I step (I19) and the C3 routine (C19) change places that neither library reads: the block says so,
  and a saved run of only those does not count as the newest apply.
- **Two logs.** The restart check at the top of the report (`restart_log.py`) reads the main processor's kernel log. The power switch does
  not clear that one, and it dates every start. WHAT THIS SAYS takes the check's verdict and adds what only the camera core's log holds: why
  it stopped. A check has no kernel log to read, so it points to `dump_info`; the closing Movie check is a dump and has both.
