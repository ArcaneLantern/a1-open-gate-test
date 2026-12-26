# A1 4.00 open gate: port notes

Status 2026-12-26, kit 0.12: kit 0.8's open gate again, with only the start row of the sensor's window moved (83 -> 87) and the places that name that row.
Built from the firmware 4.00 files and emulated. The sensor steps (P16, L5, R5, T5) have **not run on an A1**. An A1 II, whose sensor tables are the
same, ran the values of kit 0.8 (its own kit 5.0, 25 December 2026): it recorded 3840 x 2560 without a restart, with a blue cast and fine bands.
With the open gate of kit 0.11 (its own 5.3) the same camera restarted, twice, on 26 December. It also ran test 7 of kit 0.10 (its own 5.2):
no blue cast and no restart, but bands of the test's own. L16, L19, I19, S16 and C19 have been applied on an A1 (17 December 2026, every one DONE;
no clip recorded).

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
  - *Kit 0.11's open gate* started on 79 too, and restarted that A1 II twice (jacky5ting-ops, the same day). Which of its changes does it is not known (the
    table below).
  - *Kit 0.12* takes kit 0.8's margins again and moves the band row alone, 0 -> 2: LC [4] = 95 and the start is 95 - 4 - 4 = 87. The places that name
    the row go with it: LC [4], crop [3], the geometry's band row and +0x95e of each record. The rows sent (3,189) and the read-out length stay. The
    picture lies two rows of the read-out lower than before.
- **The autofocus rows' map (kit 0.11).** The sensor's autofocus pixels sit in fixed rows, the same ones in every 60 (30 in the 2x2 read-out). Every
  movie picture record points at up to three bit maps of these rows (+0x948, +0x94c, +0x950; length at +0x958)
  and says at +0x95e at which sensor row its picture starts. In all six stock movie settings of both bodies that is the real row, crop [3].
  - So a design has to write the row it uses, or move the picture by a multiple of 30 rows of the read-out. The full open gate writes it
    (offset 0). Test 7 of kit 0.10 moved the picture by 224 rows and wrote nothing, so the camera corrected the wrong rows.
  - *On a camera:* that test's clip has bands every 30 rows of the read-out (26.7 output rows; jacky5ting-ops, issue 4 of the A1 II kit). Blue is lowest on rows 9 to 11 and
    14 to 16 of every 30 in an older A1 II clip whose picture came 20 rows late; the third map marks rows 9, 10, 15 and 16.
  - *Not shown:* that a clip is clean when the map fits. No open gate has recorded with the window on the step yet.
- **Who waits:** the picture stage waits for the last row its picture record names, the autofocus stage for the last row of its layout. When a
  stage is still busy after 11 frames the camera core forces an exception ('S-Ele Refresh ng', pc 0x42b1ba) and the camera restarts.

Counted this way, every result but one comes out right (`a1_rows.py`; rows per frame in the 4K modes):

| Design | The sensor sends | The picture stage waits for | On a camera |
|---|---|---|---|
| stock | 2,725 | 2,725 | runs |
| ladder, 0 rows lower (old `ogbb0_a1_v1`) | 2,745 | 2,745 | ran, twice |
| ladder, 16 rows lower (old `ogbb16_a1_v1`) | 2,745 | 2,761 | restarted |
| old open gate and old test 5 (`ogsq_a1_v1`, `ogbb_a1_v1`) | 2,745 | 3,193 | restarted |
| kit 0.8, test 7 (`fhband_a1_v2`) | 2,725 | 2,725 | on an A1 II: recorded, blue and banded |
| kit 0.8, open gate (`ogsq_a1_v2`) | 3,189 | 3,189 | on an A1 II: recorded 3840 x 2560, blue and banded |
| kit 0.10, test 7 (`fhband_a1_v3`) | 2,725 | 2,725 | on an A1 II: recorded, no blue cast; bands every 30 rows, from the map |
| kit 0.10, open gate, real rows, test 5 (`ogsq`, `ogh2880`, `ogbb_a1_v3`) | 3,189 | 3,189 | not run |
| kit 0.11, open gate (`ogsq_a1_v4`) | 3,189 | 3,189 | on an A1 II: **restarted, twice: the row count does not explain this one** |
| kit 0.11, real rows, test 5 (`ogh2880`, `ogbb_a1_v4`) | 3,189 | 3,189 | not run |
| **kit 0.12, open gate, real rows, test 5** (`ogsq`, `ogh2880`, `ogbb_a1_v5`) | 3,189 | 3,189 | not run |
| **kits 0.11 and 0.12, test 7** (`fhband_a1_v4`) | 2,725 | 2,725 | not run |

The autofocus stage waits for 2,725 rows in every one of them. The builders now refuse a design in which a stage waits for more rows than
the sensor sends, whose window starts off the step of 8, whose picture lies where its map does not
fit, or whose records keep another frame's row count.

- **The version that recorded, the one that restarted, and this one** (24p and 25p full-frame 4K; the other steps are the same library files in all three):

| | kit 0.8 (v2), recorded | kit 0.11 (v4), restarted | kit 0.12 (v5), not run |
|---|---|---|---|
| first row of the window; rows it covers | 83; 83 to 5874 | 79; 79 to 5870 | 87; 87 to 5878 |
| lead, margin above, margin below, trail (stream-0 [11], [12], [14], [15]) | 2, 6, 6, 0 | 6, 4, 4, 0 | 2, 6, 6, 0 |
| stage rows; spare rows behind the first scaler | 2,892; 4 + 4 | 2,888; 2 + 2 | 2,892; 4 + 4 |
| the 16 margin fields of each record pair (below) | 8, as stock | 4 | 8, as stock |
| band row: crop [3], geometry, record +0x95e | 0 | 2 | 2 |
| 98 row fields of the RAW output pair (below) | filled | empty, as stock | empty, as stock |

Sony's own modes read rows 82 to 5889. Kit 0.11's window started above those, and it had fewer spare rows; neither is shown to be the reason, and test 7
of kit 0.10 started on 79 without a restart (with the stock number of rows).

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
| R5 / R6 | `ogh2880_a1_v5` | the same window; the first scaler keeps all 2,880 rows |
| T5 / T6 | `ogbb_a1_v5` | diagnostic (test 5, if the open gate restarts the camera): the same window; the stock-size picture taken 444 rows further down, so that its last row is the last one the sensor sends |
| P16 / P17 | `fhband_a1_v4` | diagnostic (test 7, if the open gate's picture has bands or a colour cast): only the picture window, on, from row 287 = 527 - 240, 613 x 4 rows: as many as stock, 120 rows of the picture (4.9 %) further up (4 matrix cells; the first row's high byte is the stock one) |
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
  window on, start 87 and 724 x 4 rows (test 7: 287 and 613 x 4), and no other mode changes. The row model rebuilds the A1's own stock record pairs from each other
  with 0 differences (4 cross-rebuilds); the stored records come from the A1's own calculator, stock and with the design's cells.
- Encoder: every site ported 1:1 from the A7 IV / A7S III / FX3 designs (unique context matches); 30 emulation checks; the MP4 writer
  gives 3840x2560 for all 416 accepted requests.
- Raw format: the normal 4K modes write one byte per pixel (0x4337c2: format 6 unless the RAW-output word is 2).
- Resize set-up emulated: first scaler 4320x2430 (the records'), output 3840x2560 in all four modes. The A1 II's own set-up gave the same on a camera.
- Screen: 82 emulated cases of the C3 routine, 20 of the A1's own display code.
- Helper libraries: 172 emulated write cases (apply, repeat, put back, wrong guard, lost write, other cameras' kits refused), 36 read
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

1. **Whether this open gate runs, and whether its picture is clean.** `open_gate_apply` answers both. If it restarts the camera, test 5 (the same sensor
   frame, the stock-size stage) tells the sensor side from the stages behind it.
   (A mode swap like the A1 II kit's test 6 is no way out: it restarted the first A1 II that ran it with the right table values.)
2. Whether the resize set-up's output limit branch is taken for the 4K movie request (it would give 3840x2430 picture rows with the
   squeezed form; the real-rows form is immune; the closing dump prints the view and says so).
3. That appFw.so's first mapping covers the cave (inferred from the ELF header; seen in an A7S III dump of the same layout). C19 was applied
   on an A1 and ended in DONE; whether C3 cycles the preview was not reported.
4. C3's event id 0x2150006 and system mode 3 = movie (carried from the A7 IV / A7S III, where they hold).
5. Autofocus at full height (its layouts stay stock, as on the bodies whose open gate works).
6. Whether the patch survives the power switch; in-camera playback of 3840x2560 clips; 29.97p (not built).

Pinned library hashes are in `windows/tools/camera_tests/CT6_memory_read_check/a1_run.py`.

## The register check in a dump (kit 0.10, 2026-12-25)

The sensor's register copy (100 registers) is compared with every column of the register matrix, and the closest column names the sensor
setting. Kits 0.8 and 0.9 compared it with the matrix of the 4.00 file. The full open gate changes eight cells of column 2, and two of the new
values (window on, high bits of the row count) are those of column 1, the APS-C modes: on an A1 II column 1 came out ahead by 81 to 79, and
the line that says what the window registers were last set to was left out (found by jacky5ting-ops, issue 4 of the A1 II kit). The check now
reads the matrix in the camera's memory. It trusts that only if it is the file's everywhere but in those eight cells, and otherwise falls back
to the file's. Column 2 then has 87 of 100 (the other 13 hold values of the moment). The report shows the result against the file's matrix
beside it when the two differ. The self-test rebuilds the tester's numbers from a model of the camera's memory.

## The crash record in a dump (since kit 0.9, 2026-12-24)

A check and a dump end with WHAT THIS SAYS (`what_it_says.py`, the same file in every kit; this body's facts are `SAYS` in `a1_run.py`): the
steps in place, everything at stock after a run that ended in DONE, or a mixed state (the camera core at stock, the encoder side not). A
dump also reads the crash record. Texts and report only: no step, library, design or address of the kit changed. Checked on the emulated
results of the kit's own check and dump libraries (40 states of a model camera), on made-up logs, and on the 19 saved dumps of testers' A1s
(27 November to 17 December 2026; private, not in the repo): 7 with values of this kit or an earlier one in place, 12 at stock, 7 of those
with a crash record (six different ones). The new report has not run on a camera.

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
  encoder side and the screen words (S16 for 4:3 panels, W16 for a 3:2 rear panel), each with the values of the first 3840 x 2560 design
  (L5, L16, L19, S16). `--real-rows` and tests 5 and 7 hold other values in some of these places: the block then names the run that put them
  there, if this computer saved it, and does not call it a fault. The XAVC S-I step (I19) and the C3 routine (C19) change places that
  neither library reads: the block says so, and a saved run of only those does not count as the newest apply.
- **Two logs.** The restart check at the top of the report (`restart_log.py`) reads the main processor's kernel log. The power switch does
  not clear that one, and it dates every start. WHAT THIS SAYS takes the check's verdict and adds what only the camera core's log holds: why
  it stopped. A check has no kernel log to read, so it points to `dump_info`; the closing Movie check is a dump and has both.
