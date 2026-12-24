# A1 4.00 open gate: port notes

Status 2026-12-24, kit 0.8: built from the firmware 4.00 files and emulated. The sensor steps (P16, L5, R5, T5) have **not run on a
camera**. L16, L19, I19, S16 and C19 have been applied on an A1 (17 December 2026, every one DONE; no clip recorded).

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
| 0x001f, 0x0020 | 3, 4 | its first row (low byte, high bits) | 382, unused | 83 | 83 |
| 0x0021, 0x0022 | 5, 6 | its number of rows / 4 (low byte, high bits) | 1714, unused | 613 | 724 |
| 0x0029, 0x002a, 0x005d | 8, 9, 18 | autofocus rows: start, half-height, count | 6, 25, 58 | stock | 1, 30, 63 |

- **From the firmware:** in every cropped movie column (sensor modes 0x12, 0x14, 0x17), 4 x the rows value = the rows sent + 2, and in modes
  0x14 and 0x17 the first row = LC [4] - binning x stream-0 [11] - 4, exactly. The magnifier's code writes its vertical position into the
  first-row register. With the window off, the sensor sends the mode's own band: the 16:9 band in the 4K modes.
- **From the cameras:** with only the autofocus cells changed, a tripod comparison on an A1 II shows the picture framed as stock.
- **Who waits:** the picture stage waits for the last row its picture record names, the autofocus stage for the last row of its layout. When a
  stage is still busy after 11 frames the camera core forces an exception ('S-Ele Refresh ng', pc 0x42b1ba) and the camera restarts.

Counted this way, every result so far comes out right (`a1_rows.py`; rows per frame in the 4K modes):

| Design | The sensor sends | The picture stage waits for | On a camera |
|---|---|---|---|
| stock | 2,725 | 2,725 | runs |
| ladder, 0 rows lower (old `ogbb0_a1_v1`) | 2,745 | 2,745 | ran, twice |
| ladder, 16 rows lower (old `ogbb16_a1_v1`) | 2,745 | 2,761 | restarted |
| old open gate and old test 5 (`ogsq_a1_v1`, `ogbb_a1_v1`) | 2,745 | 3,193 | restarted |
| **test 7** (`fhband_a1_v2`) | 2,725 | 2,725 | not run |
| **open gate, real rows, test 5** (`ogsq`, `ogh2880`, `ogbb_a1_v2`) | 3,189, if it obeys the window | 3,189 | not run |

The autofocus stage waits for 2,725 rows in every one of them. The builders now refuse a design in which a stage waits for more rows than
the sensor sends.

## Steps

| Step | Design | What it changes |
|---|---|---|
| P16 / P17 | `fhband_a1_v2` | test 7: only the picture window, on, from row 83, 613 x 4 rows: as many as stock, from the top of the sensor (5 matrix cells) |
| L5 / L6 | `ogsq_a1_v2` | register matrix column 2 (sensor mode 0x14, 2x2 binning; used by the four FF 4K drive modes 0x820, 0x2820, 0x8c0, 0x28c0 only): the picture window at full height and the autofocus rows with it (8 cells); six table spans; four picture records (first stage 4332 x 2892, squeezed by the first scaler into the stock 4320 x 2430 front end); four stored records with the sampling ratio 27/32, NTSC and PAL forms |
| R5 / R6 | `ogh2880_a1_v2` | the same window; the first scaler keeps all 2,880 rows |
| T5 / T6 | `ogbb_a1_v2` | diagnostic (test 5): the same window; the stock-size picture taken 444 rows further down, so that its last row is the last one the sensor sends |
| L16 / L17 | `outsz2560_a1_v1` | one word of the movie size table (0x14b774c): 3840x2160 -> 3840x2560 |
| L19 / L20, N19 | `ogfile2560_hs_s_a1_v2` / `_v1` | 101 av-cam sites + 4 libmpr rows (XAVC HS 4K and XAVC S 4K encode at 2560 rows), v2 also the two MP4 header heights |
| I19 / I20 | `ogfilesi2560_a1_v1` | XAVC S-I 4K: 16 av-cam sites + 1 libmpr row |
| S16 / S17 | `lcdratio32_a1_v1` | 4:3 panels: the picture-ratio constants 9/16 -> 2/3 and the frame rectangles (14 words; the A7S III's step). The A1 reports both panels as 4:3 |
| W16 / W17 | `lcdfill_a1_v1` | only for a 3:2 rear panel (`--panel-3x2`): fit word and frame rectangles (7 words; the A7 IV's step) |
| C19 / C20 | `lcdcycle_a1_v1` | the C3 routine in appFw.so (1,856 bytes in the tail of the first segment's last page, one branch at `process_input_event`) |

No raw-write-buffer step: the stock unit (six of 26,214,400 bytes) holds the 4332 x 2892 stage even at 2 bytes per pixel (the A1 II's
does not, but only RAW output over HDMI needs that). No resize-override step: the A1's resize set-up has no override.

## Checked offline

- Sensor: the camera core's own copy, start and send routines run in Unicorn for each drive mode: with the new designs the four 4K modes send
  window on, start 83, rows 613 or 724, and no other mode changes. The row model rebuilds the A1's own stock record pairs from each other
  with 0 differences (4 cross-rebuilds); the stored records come from the A1's own calculator, stock and with the design's cells.
- Encoder: every site ported 1:1 from the A7 IV / A7S III / FX3 designs (unique context matches); 30 emulation checks; the MP4 writer
  gives 3840x2560 for all 416 accepted requests.
- Raw format: the normal 4K modes write one byte per pixel (0x4337c2: format 6 unless the RAW-output word is 2).
- Resize set-up emulated: first scaler 4320x2430 (the records'), output 3840x2560 in all four modes.
- Screen: 82 emulated cases of the C3 routine, 20 of the A1's own display code.
- Helper libraries: 161 emulated write cases (apply, repeat, put back, wrong guard, lost write, other cameras' kits refused), 32 read
  cases with 4 foreign kits; runner self-tests and every launcher's dry run from the published tree; Linux takeover tests in WSL.
- The restart check: read back on 34 saved dumps from both bodies, with the restarts and their times as found by hand.

## What the kits got wrong before 0.8

- **"The sensor takes the full height"** (kit of 28 November): it took the autofocus rows. The picture window stayed off.
- **"Rung 0 restarted"** (17 December): the dump found the restart of an earlier run in the log. The power switch only suspends the camera and
  the log goes on, so an old restart stays in it until the battery is taken out. The kit now looks at the patch first: if it is still in
  memory there was no restart since the write; only restarts after the write count, and older ones are listed as older.
- **The closing check of the full apply missed a restart** (17 December): it ended 2 seconds too early. It now asks for a cable that was out for 8
  seconds, and says so if the camera had not been in a 4K movie mode since the write.

## Not known until an A1 runs it

1. **Whether the sensor obeys its picture window in mode 0x14 beyond 16:9.** No stock mode opens it that far. Test 7 answers the first half
   (does it move?), the open gate or test 5 the second (does it get taller?). If the answer is no, the other way is a mode swap as on the
   A1 II (its kit's test 6): the 3x3 full-height live-view mode, 2880 x 1920.
2. Whether the resize set-up's output limit branch is taken for the 4K movie request (it would give 3840x2430 picture rows with the
   squeezed form; the real-rows form is immune; the closing dump prints the view and says so).
3. That appFw.so's first mapping covers the cave (inferred from the ELF header; seen in an A7S III dump of the same layout). C19 was applied
   on an A1 and ended in DONE; whether C3 cycles the preview was not reported.
4. C3's event id 0x2150006 and system mode 3 = movie (carried from the A7 IV / A7S III, where they hold).
5. Autofocus at full height (its layouts stay stock, as on the bodies whose open gate works).
6. Whether the patch survives the power switch; in-camera playback of 3840x2560 clips; 29.97p (not built).

Pinned library hashes are in `windows/tools/camera_tests/CT6_memory_read_check/a1_run.py`.
