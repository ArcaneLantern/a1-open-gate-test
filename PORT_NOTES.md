# A1 4.00 open gate: port notes

Status 2026-11-28: built from the firmware 4.00 files and emulated. **Not run on a camera.**

## The camera's software, in one paragraph

BODYDATA 4.00 decrypts with the public CXD90057 key. The A1 is a mix of generations: its sensor tables (crop, receiver windows, phase
detect, LC, read-out, timing, the 100-row sensor register matrix, the 44 drive modes) are **byte-identical to the A1 II's**; the code
around them is the A1 II's on the older record layout (stored drive-parameter record 0x15c bytes, pointer at control +0x684); the resize
set-up, movie size table, memory manager, display (VDF) code, encoder tables (av-cam) and MP4 writer (libmpr) are the **A7 IV / A7S III
generation's**, relinked. So the sensor step is the A1 II's design and every other step is the A7 IV / A7S III one that runs on cameras.

## Steps

| Step | Design | What it changes |
|---|---|---|
| L5 / L6 | `ogsq_a1_v1` | sensor register matrix column 2 (sensor mode 0x14, 2x2 binning; the four FF 4K drive modes 0x820, 0x2820, 0x8c0, 0x28c0): window start block 6 -> 1, half-height 25 -> 30, +0x90 58 -> 63; six table spans; four picture records (first stage 4332 x 2896, squeezed by the first scaler into the stock 4320 x 2430 front end); four stored records with the sampling ratio 27/32, NTSC and PAL forms |
| R5 / R6 | `ogh2880_a1_v1` | the same window; the first scaler keeps all 2,880 rows |
| T5 / T6 | `ogbb_a1_v1` | diagnostic (test5): full-height sensor, stock-size stage taken from active row 450 |
| B5 / B6 | `fhband_a1_v1` | diagnostic (test0): only the three matrix cells and the read-out length |
| L16 / L17 | `outsz2560_a1_v1` | one word of the movie size table (0x14b774c): 3840x2160 -> 3840x2560 |
| L19 / L20, N19 | `ogfile2560_hs_s_a1_v2` / `_v1` | 101 av-cam sites + 4 libmpr rows (XAVC HS 4K and XAVC S 4K encode at 2560 rows), v2 also the two MP4 header heights |
| I19 / I20 | `ogfilesi2560_a1_v1` | XAVC S-I 4K: 16 av-cam sites + 1 libmpr row |
| S16 / S17 | `lcdratio32_a1_v1` | 4:3 panels: the picture-ratio constants 9/16 -> 2/3 and the frame rectangles (14 words; the A7S III's step) |
| W16 / W17 | `lcdfill_a1_v1` | only for a 3:2 rear panel (`--panel-3x2`): fit word and frame rectangles (7 words; the A7 IV's step) |
| C19 / C20 | `lcdcycle_a1_v1` | the C3 routine in appFw.so (1,856 bytes in the tail of the first segment's last page, one branch at `process_input_event`) |

No raw-write-buffer step: the stock unit (six of 26,214,400 bytes) holds the 4332 x 2896 stage even at 2 bytes per pixel (the A1 II's
does not). No resize-override step: the A1's resize set-up has no override.

## Checked offline

- Sensor: the row model rebuilds the A1's own stock record pairs from each other with 0 differences (4 cross-rebuilds); the stored
  records come from the A1's own calculator run in Unicorn, stock and with the design's cells.
- Encoder: every site ported 1:1 from the A7 IV / A7S III / FX3 designs (unique context matches); 30 emulation checks; the MP4 writer
  gives 3840x2560 for all 416 accepted requests.
- Resize set-up emulated: first scaler 4320x2430 (the records'), output 3840x2560 in all four modes.
- Screen: 82 emulated cases of the C3 routine, 20 of the A1's own display code.
- Helper libraries: 155 emulated write cases (apply, repeat, put back, wrong guard, lost write, other cameras' kits refused), 28 read
  cases, 5 foreign kits; runner self-tests and every launcher's dry run from the published tree; Linux takeover tests in WSL.

## Not known until an A1 runs it

1. **Whether sensor mode 0x14 delivers 2,880 rows.** In stock firmware no movie sensor mode (0x12, 0x14, 0x17) is ever taller than 16:9;
   full height appears only in still and live-view modes. On the A1 II the same step left the lower band empty and the camera core forced
   a restart ('S-Ele Refresh ng'). test5 answers this. If the mode caps at 16:9, the next approach is the A7S III's: give the 4K drive
   mode a full-height sensor mode of its own (candidates: 3x3 mode 0x02, or the fast full-resolution still modes 0x30..0x33).
2. Whether the resize set-up's output limit branch is taken for the 4K movie request (it would give 3840x2430 picture rows with the
   squeezed form; the real-rows form is immune; the closing dump prints the view and says so).
3. The panel type bytes (rear 0x1585f60, viewfinder 0x1586090; 2 = 4:3 expected, as the A7S III reads). The dump reads them.
4. That appFw.so's first mapping covers the cave (inferred from the ELF header; seen in an A7S III dump of the same layout).
5. C3's event id 0x2150006 and system mode 3 = movie (carried from the A7 IV / A7S III, where they hold).
6. Whether the power switch alone clears the patch; in-camera playback of 3840x2560 clips; 29.97p (not built).

Pinned library hashes are in `windows/tools/camera_tests/CT6_memory_read_check/a1_run.py`.
