# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""A1 (ILCE-1) firmware 4.00: run one of the two READ-ONLY helper libraries, or one write step, and save what it reports.

  python a1_run.py check --dry-run | --selftest
  python a1_run.py dump  --dry-run | --selftest
  python a1_run.py check --go --firmware-shown 4.00
  python a1_run.py dump  --go --firmware-shown 4.00 [--clear-result SHA256]
  python a1_run.py <write step> --go --writes-memory --firmware-shown 4.00      (a1_apply.py runs these)

  check   identity of the camera's software and what every site of the open-gate designs holds now: READY / NOT READY
          (the screen step's words are reported as well, not counted: it is optional)
  dump    the same, plus kernel and memory facts, the coprocessor's logs and some of its tables (sensor registers and the window cells of
          the register matrix, stored records, the scaler's state, the memory manager's records, the display: panel type, fit word,
          frame tables, the C3 routine's ratio constants)

Both read-only libraries only read. Each creates one file, its result, on the camera's RAM disk; this script fetches it. The
library is written to the camera's service partition, loaded once, and deleted again in the same session.

The A1 counterpart of fx30_run.py (A1 port, 2026-11-26): this camera's libraries, pins and result reader. The A1's main-processor
software is the A7 IV's family; its image processor's sensor tables and picture records are its own. In the 4K sensor mode the picture has its
own window registers (on/off, first row, rows / 4), which the open gate sets, with the autofocus rows to match, in the 4K modes' own column
of the register matrix (modding/A1_PORT.md).

Kit 0.9 (2026-12-24): a check and a dump end with WHAT THIS SAYS (what_it_says.py): whether the steps are in place, everything is at stock after a run
that ended in DONE, or the state is a mixed one. A dump also reads the crash record in the camera core's kept log. Report only: no step changed.

Kit 0.10 (2026-12-25): the picture window starts on row 79 instead of 83 (THE START ROW, below), and a dump compares the sensor's registers with the
register matrix in the camera's memory instead of the firmware file's (decode_pages; found by jacky5ting-ops, issue 4 of the A1 II kit's repository).

Kit 0.11 (2026-12-26): the picture records of the full open gate are put right in two places, and test 7 moves the picture by 120 rows instead of 224
(THE AUTOFOCUS ROWS, below).

Kit 0.12 (2026-12-26): the full open gate is kit 0.8's again, with only its start row moved, from 83 to 87. The same values recorded on an A1 II (its kit
5.0), and those of kit 0.11 restarted that camera (its kit 5.3; THE VERSION THAT RECORDED, below). The restart check now says that its seconds count from
the start of the USB session.

Kit 0.13 (2026-12-27): "in place" takes every place that the read-out covers, each step compared with its own design (what_it_says.steps_held). Until
kit 0.12 one place on the camera core was enough (found by Maximapple, asked for by jacky5ting-ops, issue 4 of the A1 II kit's repository). No step
changed: the open gate is kit 0.12's, byte for byte. The same values recorded clean clips on an A1 II (its kit 5.4).

The same kit names the APS-C / Super 35 crop (crop_words): the open gate is for the full frame only, and the first A1 that recorded a 3840x2560 file had the
crop on (mode 0x8c1). The report said only "not in a 4K movie mode". It also reads the camera core's own message log where an A1 has it
(core_log), instead of calling it NOT AS EXPECTED.

Kit 0.14 (2026-12-28): two more encoder steps, M19 and J19 (apply --rate30): L19 and I19 with 29.97p (30p) as well, asked for by hehemetaball-stack
(issue 3 of the A1 kit's repository). M20 and J20 put back every version of the encoder steps, and the put back now runs them. No other step changed. The
sensor side needed nothing: L5 already covers the 29.97p mode. Built from the camera's own tables and checked in emulation. Two A1s have recorded with it since.

The same kit has one for 59.94p and 50p, H19 (apply --rate60, on top of M19 and J19), asked for by jacky5ting-ops (issue 4 of the A1 II kit's repository).
The sensor side needed nothing here either: the full-frame 4K modes of 59.94p and 50p are 0x820 and 0x2820, the ones of 29.97p. Not covered: XAVC HS 4K at
4:2:2 10-bit, whose reference pictures would not fit the memory that the camera has for them. H20 puts it back, first of the encoder steps. Checked in
emulation. 59.94p has recorded on an A1 and on an A1 II since; nobody has reported 50p.

A write step's result no longer lists the ten folders of /proc/driver/pcie as problem lines (what_it_says.problem_lines; asked about by jacky5ting-ops).

Kit 0.15 (2026-12-31): the real-rows step (R5; R6 puts it back) is corrected (THE REAL ROWS' SHAPE, below). No other step and no other library changed. A report also knows stored records that
the camera has worked out again, as a PAL camera does on every way between Still and Movie (found by marcusguacamole on an A1 II, issue 5 of its kit's repository), and says what to do. The apply
script warns of the frame rates and formats that it does not set up: a recording in one of them froze an A1 (rrm30008, issue 2).

Kit 0.16 (2027-01-02): the sensor step of test 5 (T5; T6 puts it back) is corrected (THE COLUMNS, below). No other step and no other library changed.
"""
import argparse
import functools
import json
import platform
import re
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "CT1_usb_first_contact"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "helper"))
sys.path.insert(0, str(HERE / "helper_a1"))
import ct1_common as c  # noqa: E402
import ct6_level1_run as R  # noqa: E402
import restart_log  # noqa: E402
import what_it_says  # noqa: E402

FIRMWARE, MODEL, BUILD = "4.00", "ILCE-1", "a1_400"
S3 = HERE / "helper_a1"                      # this kit's folder (the name S3 is kept from s3_run.py)
PINS = {"check": ("libJit_a1_check.so", "b8ab12f2696648158351e0d9a55bbcaad7a9ea9b592b91dff446f2e9a2c46c80"),      # a1read_v6 (2026-12-28: its sample of encoder entries is one that no step writes)
        "dump": ("libJit_a1_dump.so", "0ad02d6bd8c670de5dd30ad499d91e3436ef1b9a2e2be4ba46adb39a5d18e4b0")}       # + the two logs
LEVELS = {"check": 101, "dump": 102}              # numbers outside the A7 IV runner's own levels: none of its level-specific code runs
# THE WRITE STEPS. Each is one library built from the A7 IV helper's write code with this camera's tables (helper_a1/build_a1_write.sh).
# They change the running camera's memory until a cold boot. They are run through a1_apply.py, never by a launcher of the read-only kit.
# Kit 0.8 (2026-12-24), THE PICTURE WINDOW: the three register-matrix cells the kits before it changed set only the sensor's AUTOFOCUS rows.
# The picture has its own window registers (0x0039 on/off, 0x001f/0x0020 first row, 0x0021/0x0022 rows / 4), and the 4K modes leave them
# off: the sensor kept sending its fixed 16:9 band while the tables waited for the full height, so the camera restarted. L5, R5 and T5 now
# switch the picture window on at full height; P16 is the small test of the same registers.
# Kit 0.10 (2026-12-25), THE START ROW: a window of this read-out setting starts on a step of 8 sensor rows. Every start in Sony's own movie modes of
# this setting is 7 more than a multiple of 8, and the focus magnifier's code rounds its position down to 8 rows. The v2 designs of kit 0.8 started
# on row 83, four rows off that step: an A1 II, whose sensor tables are the same, recorded with that row, for whole clips and without a restart, but with a strong
# blue cast and fine bands that repeat every 8 sensor rows (issue 4 of the A1 II kit's repository: jacky5ting-ops's runs, Maximapple's reading of the start row).
# Since then the window starts on row 79, with the row margins of Sony's own cropped 2x2 mode 0x7e0. Test 7 ran with it, on an A1 II: no blue cast and none
# of those bands (jacky5ting-ops, 26 December 2026).
# Kit 0.11 (2026-12-26), THE AUTOFOCUS ROWS: that clip had other bands, every 30 rows of the 4K picture: by the firmware, test 7's own. The autofocus pixels sit
# in fixed rows of the sensor, the same ones in every 60 (30 in the 2x2 read-out). The camera corrects those rows by a map, and each picture record says
# at which row of the sensor its picture starts. Test 7 moved the picture by 224 rows and left the records alone, so the map no longer fitted. The full
# open gate writes the records itself, and there the two belong together; test 7 now moves the picture by 120 rows, four times the map's 30.
# The v4 designs of the full open gate (ogsq, ogh2880) differ from the v3 ones in the picture records only. 16 places of each pair of records held
# the stock margin of 8 rows above the picture; the new frame has 4. And in the pair for RAW output over HDMI, 98 places that the camera leaves
# empty held a row count (8 places in test 5's design, ogbb); they stay empty since then. An A1 II restarted with the v4 designs, in both of
# its runs (its kit 5.3; jacky5ting-ops, 26 December 2026).
# Kit 0.12 (2026-12-26), THE VERSION THAT RECORDED: from the values of kit 0.8, which recorded on an A1 II, to those of kit 0.11, which restarted the same
# camera, the start row, the margins and those record places all changed. So the runs do not say which of the changes restarts it. (THE COLUMNS, below, most likely do.)
# The v5 designs (ogsq, ogh2880, ogbb) are kit 0.8's v2 ones with one change: the window starts on row 87 instead of 83, and the places that name that row
# go with it. 87 is on the 8-row step, and the whole window (rows 87 to 5878) lies inside the rows that Sony's own modes read (82 to 5889). The margins are
# kit 0.8's again, the stock 8 rows in those 16 places too, though this frame has 6. Only the pair for RAW output over HDMI, which ordinary recording does
# not use, keeps its 98 places empty, as the camera leaves them. They recorded clean clips on an A1 II on 26 December
# 2026 (its kit 5.4), and on an A1 on 28 December (kit 0.13).
#
# Kit 0.15 (2026-12-31), THE REAL ROWS' SHAPE: R5's design up to kit 0.14 (ogh2880_a1_v5) left the sampling ratio in the stored records (+4 to +7) at the camera's own value. From it
# the camera's resize calculation works out which part of the picture goes into the file. With the stock ratio that is the middle 4320x2430 of the 4320x2880, stretched to 2,560
# rows: the normal 16:9 framing, 1.185 times too tall. v6 has the ratio of the open gate (27/16 for the rows, as in L5): all 2,880 rows, in the right shape. Shown in emulation on
# the camera's own resize code, which gives the very numbers that cameras gave in three dumps (modding/a1/emu_fit_rows_a1.py). On an A1, v5 ran once, for
# six seconds, and v6 a day later for 11, in the right shape (hehemetaball-stack, issue 5, 30 and 31 December 2026). T5 keeps the stock ratio on purpose: its picture is the normal 16:9 one.
#
# Kit 0.16 (2027-01-02), THE COLUMNS: the camera makes each picture in two halves, left and right. At +0x55e the record of the right half names the first COLUMN that this half hands on: 16 in the
# full-frame 4K modes, where the halves overlap. Our builder had taken that number for a row, the one on which the first stage starts, rounded up to 16. In ogsq_v5 and ogh2880_v6 that stage starts on
# row 14, as in stock, and 16 is right. In test 5 (ogbb) it starts on row 458, and v5 had 464 there: 832 of the 1,280 columns. Such a picture is never finished, and after 11 of them the camera
# restarts by itself. In all of Sony's own movie records that we read, a half hands on just as many columns as its later stages wait for; the builder checks it now (columns() in
# modding/a1/a1_rows.py). v6 leaves the camera's own 16: two bytes in each of two records, and nothing else. It HAS NOT RUN ON A CAMERA. The v4 open gate had the same fault, 32 instead
# of 16 (1,264 of 1,280 columns): the most likely reason for the restarts of kit 5.3 of the A1 II.
WRITE_STEPS = {
    # P16/P17 (test7): fhband_a1_v4, four register-matrix words and nothing else (the first row's high byte is the same as in stock). As many rows
    # as stock, 120 rows of the picture further up: no stage can run out of rows, and the framing moves by about 5% of the picture height.
    # A diagnostic for the case that the full apply's picture has bands or a colour cast.
    "P16": ("libJit_a1_P16.so", "8916dea097b8d1434e7292ac5b4a157600e8ce52f7df0373918fc05c830a8669",
            "apply the window test fhband_a1_v4 (the 4K modes' picture window switched on, 120 rows of the picture further up, as many rows as stock: 4 register-matrix cells; test7)"),
    "P17": ("libJit_a1_P17.so", "ef6f7a64fd09f586f9e6bc59a835cebc57744c7bdec11b10b84cd99297c99f5f", "put back the window test fhband_a1_v4"),
    "L5": ("libJit_a1_L5.so", "aa8723595130321a919439e3f015c310b3c0bba814c3b58dfac14f12fd029788",
           "apply the sensor-side design ogsq_a1_v5 (the 4K mode's 2x2-binned picture window made full height, 4320x2880, in modes 0x820/0x2820/0x8c0/0x28c0: "
           "8 register-matrix cells, 6 table spans, 4 picture records squeezed into the stock 4320x2430 front end, the 4 stored records with 27/32)"),
    "L6": ("libJit_a1_L6.so", "92a506441b42c1446287a6363d3b73a82c23862eb188f904724439e501224cc3", "put back the sensor-side design ogsq_a1_v5"),
    # R5/R6: the real-rows alternative (ogh2880_a1_v6): the same window, the first scaler keeps all 2,880 rows (4320x2880 front end) and the second
    # scaler makes 3840x2560 at 1.125 on both axes. Apply with --real-rows instead of L5; R6 puts it back (L6 refuses R5's records, and the reverse).
    "R5": ("libJit_a1_R5.so", "746082f51bfc147c4241f5fd911cf2dadfbbe982c6ab9aa39406c3361c92591f",
           "apply the sensor-side design ogh2880_a1_v6 (the same full-height window; the first scaler keeps every row: 4320x2880 front end)"),
    "R6": ("libJit_a1_R6.so", "affb1091b31db027abecf6f643d4b281ad218ce55e50a2d124ea02c242b25c25", "put back the sensor-side design ogh2880_a1_v6"),
    # T5/T6 (test5): ogbb_a1_v6 = the full design's sensor side with the stock-size 2,446-row stage taken 444 rows further down, so that its last row
    # is the last one the sensor sends (first scaler 1:1): a normal 16:9 picture framed about 9% lower if the full height arrives, a band at the
    # bottom and a restart if it does not. A diagnostic for the case that the full apply restarts the camera.
    "T5": ("libJit_a1_T5.so", "24e139a450b7f28efa8cdb282a1cc5dbb6ab85606dec32351d5ad377acef5f30",
           "apply the diagnostic sensor step ogbb_a1_v6 (full-height sensor window, the stock-size picture taken from the bottom of the frame: test5)"),
    "T6": ("libJit_a1_T6.so", "dd6d77024dd457004f06b7fde8e9b55aa88e3c7eb21074f99f308e95d12ed9b3", "put back the diagnostic sensor step ogbb_a1_v6"),
    "L16": ("libJit_a1_L16.so", "ece6a629f0ad7e8ad4523ed1f2b34f25a6f25f2a9dce394d1a5f7264d83c0951", "apply the output size outsz2560_a1_v1 (one word)"),
    "L17": ("libJit_a1_L17.so", "9a48fd4ae87c50e8c42346438ed04a4df994d443e75d7f1b38c4ba43cd3869b3", "put back the output size outsz2560_a1_v1"),
    # L19: the encoder side with the MP4 header heights (ogfile2560_hs_s_a1_v2: tkhd, stsd and Sony's PROF say 3840x2560). L20 puts back
    # either version. N19 = the same without the heights (apply --no-meta). M19 = the same with 29.97p as well (apply --rate30), in L19's place: L19's
    # places are M19's with the same bytes, and N19's are L19's. M20 therefore puts back any of the three, and it is the put back that the kit runs (L20 would leave
    # M19's 29.97p places). L20 is kept as L19's own put back.
    "L19": ("libJit_a1_L19.so", "0bec97dfdc7cfa5608e9c40cd9300aba3e6d31e788f4e271ba4592cc2528f9ef", "apply the encoder-side design ogfile2560_hs_s_a1_v2 (101 + 4 sites, and the MP4 headers say 3840x2560: 2 more)"),
    "L20": ("libJit_a1_L20.so", "2dc3611195c79028fcd3aed3b70f5660912aeeedacfb99c860ab863caa3cce5b", "put back the encoder-side design ogfile2560_hs_s_a1_v2 (or v1)"),
    "N19": ("libJit_a1_N19.so", "bc1673bdf6f4ab47a74ecf8a35a6cdb07cf274685bf139801a849cdc97060ed2", "apply the encoder-side design ogfile2560_hs_s_a1_v1 (101 + 4 sites; the MP4 headers keep 3840x2160)"),
    "M19": ("libJit_a1_M19.so", "712405e1be6eed3ce5085f7bdf43c28a0e5bd6cbc80ee59d9c7fe20e11ce7e16", "apply the encoder-side design ogfile2560_hs_s_a1_v3 (149 + 6 sites: 23.98p, 25p and 29.97p; the MP4 headers say 3840x2560)"),
    "M20": ("libJit_a1_M20.so", "1a4e1b586492d278984819158642edc3861f0aef98647e8855134c4d2a8be40d", "put back the encoder side (ogfile2560_hs_s_a1_v3; it puts back v2's and v1's state as well)"),
    # I19/I20: XAVC S-I 4K at 3840x2560 (ogfilesi2560_a1_v1, the FX3 kit's I step on the A1's tables): the last encoder step of the apply.
    # J19 = the same with 29.97p as well (apply --rate30), in I19's place; J20 puts back either (I19's places are J19's), and is the put back the kit runs.
    "I19": ("libJit_a1_I19.so", "af1822df93b230a6a89405862c9079628a0356fa3b2c5315bd3a05be0d40419e", "apply XAVC S-I 4K at 3840x2560: ogfilesi2560_a1_v1 (the S-I encoder request, 4 descriptors and their profiles: 16 + 1 sites)"),
    "I20": ("libJit_a1_I20.so", "e79a014d65ee50fd6d241ac0aead0e3f70b167d9d08a32b121335942f384e0a5", "put back XAVC S-I 4K: ogfilesi2560_a1_v1"),
    "J19": ("libJit_a1_J19.so", "e426e678c10d84fe75cd6d5dd6e031101cba01b506ae8630e906046a95890d71", "apply XAVC S-I 4K at 3840x2560 with 29.97p as well: ogfilesi2560_a1_v2 (6 descriptors and their profiles: 24 + 1 sites)"),
    "J20": ("libJit_a1_J20.so", "719dcc42fbabd7eb7eed58d563817481fe5e6fc0e0df1860779fc3725d6ff088", "put back XAVC S-I 4K (ogfilesi2560_a1_v2; it puts back v1's state as well)"),
    # H19/H20: the encoder's entries of 59.94p and 50p (apply --rate60), one more step after M19 and J19. It writes none of the places of the other encoder
    # steps, so it goes on last and comes off first.
    "H19": ("libJit_a1_H19.so", "e1485739ba964731aeb895a181f508016d9e10f86e19d91d784694b4699bbc0a", "apply the encoder's entries of 59.94p and 50p at 3840x2560: ogfile2560r60_a1_v1 (22 descriptors and their profiles: 148 sites)"),
    "H20": ("libJit_a1_H20.so", "5dc63aa2fdd561590d1074f401d76dd80b58f768f2c7dfb5d8384ae40154cbd8", "put back the encoder's entries of 59.94p and 50p: ogfile2560r60_a1_v1"),
    # The rear-screen steps (optional, on top of the open-gate state): S = the level 16/17 code with the screen words, C = the C3 preview routine
    # in appFw.so (levels 19/20 with MP_LIB appFw.so: the routine in the tail of appFw's first segment's last page, then one branch to it).
    "S16": ("libJit_a1_S16.so", "164ec2f45744384e4316f35922f5a1186c4fe84b1706d14c8cab08a0af39ca55", "apply the screen words lcdratio32_a1_v1 (a 4:3 rear screen and viewfinder show the picture at 3:2: the two picture-ratio constants and the frame rectangles, 14 words)"),
    "S17": ("libJit_a1_S17.so", "de9f4b5e3b47fba65820660abe6dc7bb40fec32748885e7bcba1026949220c1a", "put back the screen words lcdratio32_a1_v1"),
    # W16/W17: the same for a 3:2 rear panel (lcdfill_a1_v1, the A7 IV's step). Only with --panel-3x2, i.e. only if a dump reads rear panel type 3.
    "W16": ("libJit_a1_W16.so", "d1c6d494801255e094b603d3594734a88f0bf7d14a109d447c6467a038083d4b", "apply the screen words lcdfill_a1_v1 (a 3:2 rear screen filled with the whole picture, and the focus-frame rectangles: 7 words)"),
    "W17": ("libJit_a1_W17.so", "fbfddabaf63d6cb1003e543a5981407d41aec95df07b229dcb81c21e7ab60be6", "put back the screen words lcdfill_a1_v1"),
    "C19": ("libJit_a1_C19.so", "0a2f5ca6eb6f8c121bceef33b0572ab8409caf861b67b41785d00942a3df1d95", "apply the C3 preview routine lcdcycle_a1_v1 (3:2, 2:1, 2.25:1, 2.4:1; code in appFw.so: the routine, then one branch to it)"),
    "C20": ("libJit_a1_C20.so", "b4e84002cbb78ce8401a97e45afd203051ef2e194f15da371b0aedd2e49b6199", "put back the C3 preview routine lcdcycle_a1_v1"),
    # D/E/F/G (optional, RAM-only, OFFLINE-EMULATED ONLY — not yet tested on physical hardware): hot/dead-pixel fix ddxbase_a1_v1.
    # Order on apply: D16 (ddxcopy cave) -> E16 (ddxcopy commit) -> F16 (ddxbase cave) -> G16 (ddxbase commit).
    # Order on putback: G17 (ddxbase commit) -> F17 (ddxbase cave) -> E17 (ddxcopy commit) -> D17 (ddxcopy cave).
    "D16": ("libJit_a1_D16.so", "9d7a8c2bd8d8ffa00a206a47216fe9fcc8e71b36a05aadf40b322fe1772528f7", "apply ddxcopy_a1_cave_v1 (compact BIN2+STUB routine, 412 B at 0xb11d90; OFFLINE-EMULATED ONLY)"),
    "D17": ("libJit_a1_D17.so", "e7c30fa954a254b603481e49366762acb9b3d09f0d6a34c769ef48b191d78a45", "put back ddxcopy_a1_cave_v1 (zero 412 B at 0xb11d90; run AFTER E17)"),
    "E16": ("libJit_a1_E16.so", "a555205b6e10f5a25937153573f034e0b6db38f4732ca4fb24d6c9b66d5476b7", "apply ddxcopy_a1_commit_v1 (branch at 0x7d63f0 -> 0xb11d90; run AFTER D16; OFFLINE-EMULATED ONLY)"),
    "E17": ("libJit_a1_E17.so", "73fe4a28d19402976bb9f2f6366295ba6b866d55a8a1236ad9d315109b6d1f6c", "put back ddxcopy_a1_commit_v1 (restore 0x7d63f0; run BEFORE D17)"),
    "F16": ("libJit_a1_F16.so", "5c7099fbc7941e9b256a3d55552d8a0288fb255f7e3d89fcd508f8c249c13457", "apply ddxbase_a1_cave_v1 (redirect routine, NORMAL_ROWS=2460, 156 B at 0xb11f4c; OFFLINE-EMULATED ONLY)"),
    "F17": ("libJit_a1_F17.so", "23d104f8dffa2813bc0aaaa2fc9e8e778fbbc9c52f0741255a547498daa0e67c", "put back ddxbase_a1_cave_v1 (zero 156 B at 0xb11f4c; run AFTER G17)"),
    "G16": ("libJit_a1_G16.so", "4b63d8d797db408dc7e273b1c8f79e3ab2c13b03f809e85dc261253cf8e99992", "apply ddxbase_a1_commit_v1 (branch at 0x7d6ca0 -> 0xb11f4c; run AFTER F16; OFFLINE-EMULATED ONLY)"),
    "G17": ("libJit_a1_G17.so", "dca161557d720d5abb5b4b6a888f42f79045cfeb4bbaeb0920d9460128cfc6c1", "put back ddxbase_a1_commit_v1 (restore 0x7d6ca0; run BEFORE F17)"),
}
PINS.update({k: v[:2] for k, v in WRITE_STEPS.items()})
# This body's facts for WHAT THIS SAYS, the last lines of a check and a dump (what_it_says.py). The camera's own stop ("FW: S-Ele Refresh ng force
# exception") is the function at 0x42b134 of this firmware's cpapp-b.bin; the crash records that testers' cameras kept hold the same addresses.
# What each step writes: its design file (tools/modding/designs), which the last lines compare the camera with, place by place; its name there; and
# what record_state() calls the stored records that it leaves.
DESIGNS = {"P16": "fhband_a1_v4", "L5": "ogsq_a1_v5", "R5": "ogh2880_a1_v6", "T5": "ogbb_a1_v6", "L16": "outsz2560_a1_v1",
           "L19": "ogfile2560_hs_s_a1_v2", "N19": "ogfile2560_hs_s_a1_v1", "M19": "ogfile2560_hs_s_a1_v3", "S16": "lcdratio32_a1_v1", "W16": "lcdfill_a1_v1"}
STEP_NAMES = {"P16": "picture window of test 7", "L5": "sensor side", "R5": "sensor side, real rows", "T5": "sensor side of test 5",
              "L16": "output size", "L19": "encoder side", "N19": "encoder side without the header heights", "M19": "encoder side with 29.97p", "S16": "screen and viewfinder", "W16": "3:2 rear screen"}
STEP_RECORDS = {"L5": "applied", "R5": "applied", "T5": "applied with the stock ratio"}
OPEN_GATE_PARTS = {"sensor side": ("L5", "R5"), "output size": ("L16",), "encoder side": ("L19", "N19", "M19")}
# What to say when the camera has worked out the stored records of the open gate again by itself. It does so whenever it changes between 50 Hz and 60 Hz, and still images always run at
# 60 Hz: so a PAL camera does it on every way between still images and Movie, and an NTSC camera never (found by marcusguacamole on a PAL A1 II, 31 December 2026, issue 5 of that kit's repository).
WORKED_OUT_AGAIN = (
    "  The others are the stored records of the four 4K sensor modes. A PAL camera works them out again by itself on every way between still images and Movie, and leaves out the",
    "  scaling of the open gate: a clip recorded now would hold the normal 16:9 picture, about 1.2 times too tall. Do not record like this.",
    "  ON A PAL CAMERA APPLY WITH THE MODE DIAL ON MOVIE: unplug USB, take the battery out for 10 seconds, turn the camera on with the mode dial on MOVIE (4K at 25p), connect",
    "  USB when you see the picture, apply again, and leave the mode dial there until you have your clips.")
SAYS = what_it_says.camera(
    WRITE_STEPS, designs=lambda step: kit_design(DESIGNS[step]), names=STEP_NAMES, parts=OPEN_GATE_PARTS, records=STEP_RECORDS,
    elsewhere=("I19", "I20", "J19", "J20", "H19", "H20", "C19", "C20", "D16", "D17", "E16", "E17", "F16", "F17", "G16", "G17"), elsewhere_words="XAVC S-I, 60p / 50p, the C3 preview and the hot-pixel fix", others=("R5", "T5", "P16"),
    switch_clears_log=True, own_stop=(0x42b1ba, 0x42b1ad), own_stop_from=0x42b39f, frames="r10", stamp=4,
    preview=lambda: preview_words(), preview_steps=("S16", "W16"), wider={"M19": "L19"}, wider_words="29.97p",
    rebuilt={"L5": STEP_RECORDS["T5"], "R5": STEP_RECORDS["T5"]}, rebuilt_words=WORKED_OUT_AGAIN)
LEVELS.update({k: {"L": 200, "S": 300, "C": 400, "N": 500, "I": 700, "R": 800, "W": 900, "T": 1100, "P": 1200, "M": 1300, "J": 1400, "H": 1500, "D": 1600, "E": 1700, "F": 1800, "G": 1900}[k[0]] + int(k[1:]) for k in WRITE_STEPS})
# The libraries of the sensor steps, of the 29.97p steps and of the 59.94p one print the build id of their design; a step whose library prints another one
# does not count as done.
STEP_BUILD = {"L5": "6c2685449da33981b50a127941d4cd51", "R5": "db05182560cce22905d0e68d598ea7e4", "T5": "64fdbee5d668891f2df8e3148889b708",
              "P16": "063d87d3f859ca23b05d8a6434b68782", "M19": "ea6d4e4fc0dd36b9350d86b7003d8f7e", "J19": "0992ace09baffb43f69d07afca2975b9",
              "H19": "ea4fa046330c098167a53699da0501b0"}
STEP_BUILD.update({"L6": STEP_BUILD["L5"], "R6": STEP_BUILD["R5"], "T6": STEP_BUILD["T5"], "P17": STEP_BUILD["P16"], "M20": STEP_BUILD["M19"], "J20": STEP_BUILD["J19"], "H20": STEP_BUILD["H19"]})
WHICH = "check"
DESIGN_MODES = ("0x820", "0x2820", "0x8c0", "0x28c0")
# The APS-C / Super 35 crop, by the columns of the register matrix: its movie modes (5: 4K at 24p, 25p and 30p; 6 and 7: HD) and its stills live view
# (11, 12). The open gate changes column 2 only, the full-frame 4K modes. In the crop the sensor keeps its own 5760x3240 window, while the output size and
# the encoder still make 3840x2560 of it: the normal 16:9 picture, stretched (seen on an A1 on 27 December 2026, mode 0x8c1).
CROP_COLUMNS = {5: "movie", 6: "movie", 7: "movie", 11: "stills", 12: "stills"}
CROP_MENU = "MENU > Shooting > Image Quality > APS-C S35 Shooting"

def write_result(data):
    """The facts of a write step's result (the A7 IV helper's report format)."""
    import hashlib
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    pick = lambda start: next((ln for ln in lines if ln.startswith(start)), None)
    outcome = ("UNDO INCOMPLETE" if pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE") else "DONE" if pick("DONE: ") else "NOTHING TO DO" if pick("NOTHING TO DO") else
               "NOT DONE (everything put back)" if pick("NOT DONE: ") else "NOTHING WRITTEN" if any("nothing is written" in ln for ln in lines) else "UNKNOWN")
    problems = what_it_says.problem_lines(lines)
    variant = pick("the stored records are the ")
    m = re.search(r"^== level \d+: .*\(build ([0-9a-f]+)\)", text, re.M)
    build, want = m.group(1) if m else None, STEP_BUILD.get(WHICH)
    build_problem = None if not want or build == want else "the library printed build %s, not this step's %s" % (build, want)
    if build_problem:
        problems.append("!! " + build_problem)
        outcome += ", BUT " + build_problem
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "header_ok": lines[0].startswith("readcheck 1 level %s" % WHICH[1:]),
            "euid": "see the result", "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(problems),
            "complete": any(ln.startswith("== done") for ln in lines[-3:]),
            "s3": {"step": WHICH, "what": WRITE_STEPS[WHICH][2], "outcome": outcome, "ok": outcome in ("DONE", "NOTHING TO DO"),
                   "build": build, "build_problem": build_problem,
                   "outcome_line": pick("DONE: ") or pick("NOTHING TO DO") or pick("NOT DONE: ") or pick("!! UNDO INCOMPLETE") or pick("UNDO INCOMPLETE"),
                   "timing_variant": variant, "problem_lines": problems}}


def reference():
    return json.loads((S3 / "a1_reference.json").read_text(encoding="utf8"))


def expected():
    return json.loads((S3 / "a1_expected.json").read_text(encoding="utf8"))


@functools.lru_cache(maxsize=None)
def kit_design(name):
    """A design file of this kit (modding/designs beside the tools, as published), or None when it is not there. Read once; not to be changed."""
    try:
        return json.loads((HERE.parents[1] / "modding" / "designs" / (name + ".json")).read_text(encoding="utf8"))
    except (OSError, ValueError):
        return None


@functools.lru_cache(maxsize=None)
def preview_words():
    """What the C3 routine (C19) writes in each state of the preview, {state: {address: bytes}}, from its design file: the 3:2 panel's fit word (line A), the
    picture ratio (line B, two words) and the frame rectangles (two words each). Empty when the file is not there."""
    d = kit_design("lcdcycle_a1_v1")
    if not d:
        return {}
    first, fr, out = {x["name"]: int(x["first_site_word"], 16) for x in d["lines"]}, d["frame_rectangles"], {}
    word = lambda x: struct.pack("<I", int(x, 16))
    for state, s in d["states"].items():
        if "stock" in state:                                  # listed there for comparison; the routine never goes back to it
            continue
        words = {first["A"]: word(s["fit_word_3x2_panel"]), first["B"]: word(s["constants"][0]), first["B"] + 4: word(s["constants"][1])}
        for at, row in zip(fr["entries"], fr["rows"]):        # row 1: a 3:2 rear panel; rows 0 and 2: a 4:3 rear panel and the viewfinder
            x, y, w, h = s["frame_rectangle_3x2_panel" if row == 1 else "frame_rectangle"]
            words[int(at, 16)], words[int(at, 16) + 4] = struct.pack("<2H", x, y), struct.pack("<2H", w, h)
        out[state] = words
    return out


# ------------------------------------------------------------ reading a result

LOG_BLOCK = re.compile(rb"^== (klog|camlog_last|camlog_first) at (0x[0-9a-f]+) raw (\d+) bytes follow\n", re.M)
LOG_WORDS = ("CamCore", "AIF", "S-Ele", "memsize", "force exception", "Lost CAMOUT", "Refresh ng")


def split_logs(data):
    """Kit v3: the dump's raw log blocks (the kernel log, the camera core's two log areas), cut out of the result by their byte
    counts; what is left is the text the rest of the reader parses, with one line in place of each block."""
    logs, out, pos = {}, [], 0
    while True:
        m = LOG_BLOCK.search(data, pos)
        if not m:
            break
        name, n = m.group(1).decode(), int(m.group(3))
        logs[name] = data[m.end():m.end() + n]
        out.append(data[pos:m.end()] + b"(%d raw bytes, saved as %s.bin)" % (len(logs[name]), name.encode()))
        pos = m.end() + n
    out.append(data[pos:])
    return logs, b"".join(out)


def log_lines(logs, limit=40):
    """The log lines that say why the camera core refreshed or restarted (CamCore, AIF, S-Ele, memsize ...): camera core first, then the
    kernel log; each line once, non-printing bytes dropped."""
    out = []
    for name in ("camlog_first", "camlog_last", "klog"):
        blob = logs.get(name, b"")
        for raw in re.split(rb"[\r\n\x00]+", blob):
            ln = "".join(ch for ch in raw.decode("utf8", "replace") if " " <= ch <= "~").strip()
            if ln and any(w in ln for w in LOG_WORDS):
                ln = "%s: %s" % (name, ln[:200])
                if ln not in out:
                    out.append(ln)
                if len(out) >= limit:
                    return out
    return out


# The restart check is restart_log.py. What this runner adds: the sessions saved on this computer, whether any value of a step is still in the
# camera's memory, and the coprocessor's own record of its last exception, which survives a restart but has no time (detail, never a verdict).
CRASH_SITES = {0x42B1BA: "the firmware's own 'S-Ele Refresh ng force exception' (0x42b134): the image stage waited for a frame's rows "
                         "that never came, 11 times (counter 0x14cb508)"}
FILLED_BY_CAMERA = ("stored_record_", "outsize")          # the camera writes these places itself: they do not show whether a step is in place


def any_left(f, steps=()):
    """Whether this dump or check finds any value of this kit on the camera core (None: its places were not read). One is enough to show that the camera
    core has not started again since: a restart, a switch-off or a sleep puts all of it back. It does not show that a step is there in full: what_it_says
    tells that, from every place. steps: what was applied. If that is more on the camera core than the screen, the screen's places do not count: the C3
    routine writes them too, and on this body also after a sleep has put them back to stock."""
    more = any(k in WRITE_STEPS and k not in SAYS.preview_steps + SAYS.elsewhere and not k.endswith("19") for k in steps)
    by_c3 = set().union(*preview_words().values()) if more else ()
    read = [s for s in f.get("coprocessor_sites") or [] if not s["name"].startswith(FILLED_BY_CAMERA) and s["state"] != "NOT READ" and int(s["address"], 16) not in by_c3]
    return any(s["state"] != "STOCK" for s in read) if read else None


def exception_lines(pages):
    """What the coprocessor's print log (0xe0000) says about its last exception."""
    runs = [m.group().decode("ascii").strip() for m in restart_log.RUN.finditer(b"".join(blob for _, (name, blob) in sorted(pages.items()) if name == "kprint"))]
    out = []
    for i, ln in enumerate(runs):
        if not ln.startswith("[register dump]"):
            continue
        body = " ".join(runs[i + 1:i + 40])
        rec = {k: (re.search(p, body).group(1) if re.search(p, body) else None) for k, p in
               (("pc", r"pc: (0x[0-9a-f]+)"), ("lr", r"lr: (0x[0-9a-f]+)"), ("task", r"Running Task: (\S+)"),
                ("cause", r"cause: ([^\[]+?)(?: translation| permission| alignment| \[|$| Detect)"), ("dfar", r"DFAR: (0x[0-9a-f]+)"))}
        out.append("coprocessor's record of its last exception (it has no time): task %s, %s, pc %s (lr %s, fault address %s)"
                   % (rec["task"], (rec["cause"] or "?").strip(), rec["pc"], rec["lr"], rec["dfar"]))
        if rec["pc"]:
            out.append("  pc %s = %s" % (rec["pc"], CRASH_SITES.get(int(rec["pc"], 16), "not a site this kit knows")))
    return out


def saved_sessions():
    """[(started_utc, results)] of this kit's sessions saved on this computer, newest first."""
    out, root = [], c.PRIVATE_ROOT
    for folder in sorted((p for p in root.iterdir() if p.is_dir() and p.name.startswith("CT6_")), reverse=True) if root.is_dir() else ():
        try:
            man = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
            out.append((man["started_utc"], man["results"]))
        except (OSError, KeyError, TypeError, ValueError):
            continue
    return out


def restart_verdict(read_utc, f, logs, pages):
    """restart_log.verdict() for a read-only session of this kit started at read_utc."""
    before = [(stamp, res) for stamp, res in saved_sessions() if stamp < read_utc]
    write = restart_log.last_write(before)
    return restart_log.verdict(logs.get("klog", b""), read_utc, write, any_left(f, (write or {}).get("steps", ())), exception_lines(pages))


def since_then(f):
    """What happened since the newest apply, for WHAT THIS SAYS, as the restart check above has it: that dates every restart, so it goes before what the
    camera core's log says alone. None if it cannot tell: what_it_says then goes by that log."""
    r, crashed = f.get("restart") or {}, bool(((f.get("decoded") or {}).get("kept_log") or {}).get("crash_records"))
    return {"restarted": [what_it_says.THEN_AND_NOW, "  IT RESTARTED BY ITSELF (when: see the top of this report)" + (
                ": see the crash record below." if crashed else ". It was switched off and on, or went to sleep, after that, which clears the crash record." if r.get("switched_since") else ".")],
            "switched off": [what_it_says.THEN_AND_NOW, "  It was switched off, or went to sleep by itself (power saving), after that run. The main processor's log shows no restart since then."],
            "battery out": [what_it_says.THEN_AND_NOW, "  The battery was out after that run, which clears both logs. If it had restarted by itself before that, the crash record is gone."],
            "gone": ["  They are gone, although the main processor's log shows no new start of the camera since: were they put back from another computer or a phone?"]}.get(r.get("state"))


def core_log(logs):
    """The camera core's own message log, from the two areas that a dump copies: [[seconds, text], ...], or None if it is not there. The helper looks for
    the log's header where the firmware's settings (ulogio.bin) put it and prints NOT AS EXPECTED: the log begins a little further on, inside the copied area, behind
    a header of its own (48 bytes: "RBUF", the start, the size, the free bytes, the read and the write position). What lies behind the write position
    is old. In the 25 saved dumps of testers' A1s it holds only the core's starts and stops: one start, and one stop and one start more for every
    sleep or use of the power switch that the main processor's log shows since the camera's last start."""
    for name in ("camlog_first", "camlog_last"):
        blob = logs.get(name) or b""
        at = blob.find(b"RBUF")
        if at < 0 or at + 48 > len(blob):
            continue
        start, _, _, _, write = struct.unpack_from("<5I", blob, at + 4)
        o, end, out = at + 48, at + 48 + write - start, []
        while o + 16 <= min(end, len(blob)):
            n, _, _, us = struct.unpack_from("<IHHQ", blob, o)
            out.append([round(us / 1e6, 3), blob[o + 16:o + 16 + n].decode("ascii", "replace")])
            o += 16 + n
        return out
    return None


def core_log_words(f):
    """That log in one line, instead of the helper's header lines (they stay in the saved result)."""
    log = f.get("core_log")
    if log is None:
        return ["the camera core's own message log was not found in the copied memory (no fault: nothing in this report needs it)"]
    stops, rest = sum(t.endswith("MP Liro Stop") for _, t in log), [t for _, t in log if "MP Liro " not in t]
    return ["the camera core's own message log: it has %s since the camera's last start%s" % (
        "not stopped" if not stops else "stopped and started again %s (a sleep or the power switch)" % ("once" if stops == 1 else "%d times" % stops),
        "; other messages: " + " | ".join(rest[-6:]) if rest else "")]


def check_result(data):
    """The facts of a result file. Keys the A7 IV runner prints, plus this helper's own under "s3"."""
    if WHICH in WRITE_STEPS:
        return write_result(data)
    raw_bytes = data
    logs, data = split_logs(data)
    text = data.decode("utf8", "replace")
    lines = text.split("\n")
    head = lines[0] if lines else ""
    count = lambda pat: sum(1 for ln in lines if re.search(pat, ln))
    verdict = next((ln for ln in lines if ln.startswith("VERDICT ")), "no verdict line")
    pages = {}
    for ln in lines:
        if ln.startswith("cppage "):
            _, name, addr, hx = ln.split(" ", 3)
            pages[int(addr, 16)] = (name, bytes.fromhex(hx.strip()))
    sites, other = [], {}
    for ln in lines:
        m = re.match(r"site (\S+) (0x[0-9a-f]+) len (\d+)(?: bytes (?:differing from stock )?(\S+))?  (STOCK|TARGET|OTHER.*|NOT READ)$", ln)
        if m:
            sites.append({"name": m.group(1), "address": m.group(2), "length": int(m.group(3)), "shown": m.group(4), "state": m.group(5)})
        m = re.match(r"other (\S+) ([0-9a-f]+)$", ln)
        if m:
            other[m.group(1)] = bytes.fromhex(m.group(2))
    listed = {s["name"] for s in sites}                      # no list at all if the helper got no buffer, only its start if the result was cut off: not read either
    sites += [{"name": x["name"], "address": x["address"], "length": int(x["length"]), "shown": None, "state": "NOT READ"} for x in expected()["cp_sites"] if x["name"] not in listed]
    s3 = {"header": head, "verdict": verdict, "ready": verdict.startswith("VERDICT READY"),
          "identity_same": count(r"SAME as the 4\.00 update$"), "identity_differs": count(r"DIFFERS from the 4\.00 update$"),
          "coprocessor_sites": sites, "libmpr_sites": [ln for ln in lines if ln.startswith("lm ")],
          "avcam_stock": count(r"^av .*  STOCK$"), "avcam_target": count(r"^av .*  TARGET$"), "avcam_other": count(r"^av .*  OTHER$"),
          "avcam_guards": [ln for ln in lines if ln.startswith("guard ")], "problem_lines": [ln for ln in lines if ln.startswith("!!")],
          "pages": len(pages)}
    s3["stored_records"] = stored_record_states(sites, other)
    s3["steps_held"], s3["loose_places"] = what_it_says.steps_held(s3, other, SAYS)
    cmd = re.search(r"== file /proc/cmdline\n(.*?)\n== end", text, re.S)
    ver = re.search(r"== file /proc/version\n(.*?)\n== end", text, re.S)
    s3["kernel_command_line"], s3["kernel_version"] = (cmd.group(1).strip() if cmd else None), (ver.group(1).strip() if ver else None)
    if pages:
        s3["decoded"] = decode_pages(pages)
    s3["logs"] = {k: len(v) for k, v in logs.items()}
    s3["log_headers"] = [ln for ln in lines if ln.startswith("camlog ")]
    s3["core_log"] = core_log(logs)
    s3["log_lines"] = log_lines(logs)
    import hashlib
    return {"bytes": len(raw_bytes), "sha256": hashlib.sha256(raw_bytes).hexdigest(), "header_ok": head.startswith("a1read ") and "ILCE-1 4.00" in head,
            "euid": "not read", "sections": [ln for ln in lines if ln.startswith("== ")], "problems": len(s3["problem_lines"]), "complete": "== done" in lines[-3:],
            "s3": s3, "_pages": pages, "_logs": logs}


def record_state(mode, rec):
    """What one stored record holds at the designs' offsets: stock, applied (L5 and R5 write the same), or applied with the stock ratio, and in which timing
    variant (NTSC 60 Hz / PAL 50 Hz). With the stock ratio: test 5 (T5) writes it so. After L5 or R5 it says that the camera has worked the record out again since,
    from its tables: that keeps everything of theirs but the vertical sampling ratio (what_it_says.worked_out_again)."""
    ref = reference()
    whole = ref["stored_records_design"][mode]
    pairs = [("applied", whole), ("applied with the stock ratio", ref["stored_records_design_stock_ratio"][mode])]
    for label, sr in pairs:
        offs = sorted({int(x, 16) for x in (*whole["offsets_that_differ"], *sr["offsets_that_differ"])})            # the ratio too, where only the open gate differs
        got = bytes(rec[k] for k in offs)
        for v in ("ntsc", "pal"):
            for what, key in (("stock", "stock"), (label, "design")):
                if got == bytes(bytes.fromhex(sr[v][key])[k] for k in offs):
                    return f"{what} ({v.upper()})"
    return "other"


def stored_record_states(sites, other):
    out = {}
    for s in sites:
        if not s["name"].startswith("stored_record_"):
            continue
        mode = s["name"][len("stored_record_"):]
        if s["state"] in ("STOCK", "TARGET"):
            out[mode] = "stock (NTSC)" if s["state"] == "STOCK" else "applied (NTSC)"
        elif s["name"] in other:
            out[mode] = record_state(mode, other[s["name"]])
        else:
            out[mode] = "not read"
    return out


def window_state(got, cells):
    """Which state of this kit the sensor's window cells hold: "stock", "test 7", "open gate" or "other". got: {cell name: byte}."""
    return next((label for label, key in (("stock", "stock"), ("test 7", "test7"), ("open gate", "open_gate"))
                 if all(got[n] == cell[key] for n, cell in cells.items())), "other")


def window_text(got):
    """The sensor's window cells in words."""
    start, rows = got["picture_start_lo"] + 256 * got["picture_start_hi"], 4 * (got["picture_rows4_lo"] + 256 * got["picture_rows4_hi"])
    return "picture window %s; autofocus rows: start %d, half-height %d, register 0x005d %d" % (
        "ON, first row %d, %d rows" % (start, rows) if got["picture_on"] == 1 else "OFF, the fixed 16:9 band" if not got["picture_on"] else "switch %d (?)" % got["picture_on"],
        got["autofocus_start"], got["autofocus_half_height"], got["autofocus_reg_0x5d"])


def shadow_lines(sr):
    """The register check in words: the closest column of the matrix in the camera's memory, and what the 4.00 file's own matrix gives."""
    best, score, by_file = sr["closest_column"], sr["rows_equal_per_column"], sr["rows_equal_per_column_of_the_file"]
    first = max(range(len(by_file)), key=lambda k: by_file[k])
    out = ["sensor register shadow: closest matrix column %d (%d of %d rows equal; columns with the same score %s; modes %s), compared with %s"
           % (best, score[best], sr["rows"], sr["columns_with_the_same_score"], ", ".join(sr["modes_using_it"]), sr["compared_with"])]
    if score != by_file:
        out.append("  compared with the 4.00 file's matrix: closest column %d (%d of %d), column 2, the 4K modes', %d" % (first, by_file[first], sr["rows"], by_file[2]))
    return out


def model_pages(state, foreign=False):
    """The dump's pages that hold the register matrix and the sensor register shadow, on a camera in a 4K movie mode with one state of this kit in
    its matrix ("stock", "test7", "open_gate"). 13 of the 100 registers hold values of the moment, as on the camera of issue 4. foreign: one more
    matrix byte is not the file's."""
    ref, pages = reference(), {}
    rows, col = [(a, bytearray.fromhex(h)) for a, h in ref["matrix"]], ref["open_gate_column"]
    ours = {cell["row"]: cell[state] for cell in ref["window_cells"].values()}
    for i, v in ours.items():
        rows[i][1][col] = v
    moment = [i for i, (_, cols) in enumerate(rows) if i not in ours and cols[1] == cols[col]][:13]

    def put(addr, data):
        for o, x in enumerate(data, addr):
            pages.setdefault(o & ~0xFFF, ("model", bytearray(4096)))[1][o & 0xFFF] = x

    for i, (a, cols) in enumerate(rows):
        put(a, bytes([cols[col] ^ 0x55 if i in moment else cols[col]]))
    rows[moment[0]][1][20] ^= foreign
    put(int(ref["matrix_address"], 16), b"".join(struct.pack("<I", a) + cols for a, cols in rows))
    return pages


def delivered(record, steps):
    """The size the first scaler's records deliver, from the state of the picture record and the last steps applied; None if not known."""
    if record.startswith(("STOCK", "TARGET")):
        return [4320, 2430]                            # stock, test 7 and the squeezed open gate (L5)
    if record.startswith("OTHER"):                     # test 5 (T5) keeps the stock size, the real rows (R5) keep all 2,880
        return [4320, 2430] if "T5" in steps else [4320, 2880] if "R5" in steps else None
    return None


def picture_ratio(code):
    """The picture ratio the screen draws, height/width: the two numbers in `mov.w lr, #n` and `it eq; movs r0, #d` (stock 9/16, S16 2/3)."""
    if len(code) != 8 or code[:2] + code[3:6] + code[7:] != b"\x4f\xf0\x0e\x08\xbf\x20":
        return "not the expected code: %s" % code.hex()
    n, d = code[2], code[6]
    return "%d/%d (%s)" % (n, d, {(9, 16): "stock 16:9", (2, 3): "3:2", (1, 2): "2:1", (4, 9): "2.25:1", (5, 12): "2.4:1"}.get((n, d), "other"))


def decode_pages(pages):
    """What the dump's coprocessor pages say, set against the firmware file's tables."""
    ref, out = reference(), {}

    def mem(addr, n):
        b = bytearray()
        while n:
            page = pages.get(addr & ~0xFFF)
            if page is None:
                return None
            take = min(n, 4096 - (addr & 0xFFF))
            b += page[1][addr & 0xFFF:(addr & 0xFFF) + take]
            addr, n = addr + take, n - take
        return bytes(b)

    kept = what_it_says.kept_log(mem(what_it_says.KEPT_LOG, what_it_says.KEPT_LOG_BYTES), SAYS)      # the camera core's own log: restarts, crash records
    if kept:
        out["kept_log"] = kept
    # The register matrix in the camera's memory (100 registers, one column per sensor setting). The open gate changes eight cells of column 2, the
    # column of the four 4K modes, in place: five for the picture window (off -> on, first row 87, 724 x 4 rows), three for the autofocus rows.
    rows = [(a, bytes.fromhex(h)) for a, h in ref["matrix"]]
    ncol, width, cells = ref["matrix_columns"], ref["matrix_row_bytes"], ref["window_cells"]
    got, live = mem(int(ref["matrix_address"], 16), width * len(rows)), None
    if got is not None:
        want = b"".join(struct.pack("<I", a) + cols for a, cols in rows)
        at = {name: width * cell["row"] + 4 + ref["open_gate_column"] for name, cell in cells.items()}
        col2 = {name: got[o] for name, o in at.items()}
        out["matrix_equals_file"] = got == want
        out["matrix_column_2_window_cells"] = {"cells": col2, "state": window_state(col2, cells)}
        if all(got[o] == want[o] or o in at.values() for o in range(len(want))):
            live = [got[width * i + 4:width * (i + 1)] for i in range(len(rows))]
    # The sensor register shadow (what the camera sent last) against each column of that matrix. Kit 0.10 compares it with the matrix in the camera's
    # memory, if that is the file's everywhere but in those eight cells, else with the file's. The kits before it always took the file's: with the
    # full open gate applied, column 1 (modes 0x7e0 and 0x7e2, the 1.125x crop of 4K at 120p, whose window is on as well) then came out ahead of column 2 by 81 to 79 of 100, and the
    # window registers "as last sent" were missing (issue 4 of the A1 II kit's repository). The score against the file's matrix is kept beside it.
    shadow = [mem(a, 1) for a, _ in rows]
    if None not in shadow:
        sent, stock = b"".join(shadow), [cols for _, cols in rows]
        table = live or stock
        score, by_file = ([sum(cols[k] == v for cols, v in zip(t, sent)) for k in range(ncol)] for t in (table, stock))
        best = max(range(ncol), key=lambda k: score[k])
        users = [ref["mode_ids"][i] for i, col in enumerate(ref["column_map"]) if col == best]
        out["sensor_registers"] = {"rows": len(rows), "compared_with": "the matrix in the camera's memory" if live else "the 4.00 file's matrix",
                                   "rows_equal_per_column": score, "closest_column": best, "modes_using_it": users,
                                   "columns_with_the_same_score": [k for k in range(ncol) if score[k] == score[best]],
                                   "rows_equal_per_column_of_the_file": by_file,
                                   "rows_differing_from_it": [[i, hex(a), table[i][best], sent[i]] for i, (a, _) in enumerate(rows) if table[i][best] != sent[i]][:64]}
        now = {name: sent[cell["row"]] for name, cell in cells.items()}
        out["sensor_window_registers_now"] = {"cells": now, "state": window_state(now, cells) if best == ref["open_gate_column"] else "another mode"}
    # the stored drive-parameter records against the emulated ones, and the window the four design modes' records program
    r0, size = int(ref["records_address"], 16), ref["record_size"]
    recs, window = {}, {}
    wo = {k: int(v, 16) for k, v in ref["window"]["record_offsets"].items()}
    for i, mid in enumerate(ref["mode_ids"]):
        b = mem(r0 + i * size, size)
        if b is None:
            continue
        emu = bytes.fromhex(ref["emulated_stock_records"][mid])
        diff = [o for o in range(size) if b[o] != emu[o]]
        recs[mid] = {"index": i, "all_zero": not any(b), "bytes_differing_from_emulation": len(diff), "offsets": [hex(o) for o in diff[:48]], "record": b.hex()}
        if mid in DESIGN_MODES:
            u = lambda k: struct.unpack_from("<H", b, wo[k])[0]
            s = wo["sampling_ratio"]
            window[mid] = {"state": record_state(mid, b), "height": u("height"), "pdaf_rows": u("pdaf_rows"), "band_row": u("band"),
                           "lc": [u("lc4"), u("lc6")], "readout_line_periods": u("readout_length"), "sampling_ratio": [b[s], b[s + 1], b[s + 2], b[s + 3]]}
    out["stored_records"] = recs
    out["design_mode_windows"] = window
    t = mem(int(ref["size_table_address"], 16), 128)
    if t is not None:
        out["size_table"] = [list(struct.unpack_from("<HHI", t, 8 * k)) for k in range(16)]
    # the resize set-up's view (context 0x124f808 + 0x1884 = 0x125108c, 0x54 bytes; set-up 0x43d85c, caller 0x44205c): first-scaler size
    # +0x3c (what the second scaler is told it gets), output +0x48, drive mode +0x4c (emulated: build/emu_rcinput_a1.py). The A1 has no
    # override flag and no margin table (modding/A1_PORT_DMM_SIZE.md).
    v = mem(0x125108C, 0x54)
    if v is not None:
        hh = lambda o: list(struct.unpack_from("<HH", v, o))
        out["resize_view"] = {"first_scaler": hh(0x3C), "output": hh(0x48), "mode": hex(struct.unpack_from("<I", v, 0x4C)[0]), "raw": v.hex()}
    se = mem(0x14CB508, 8)
    if se is not None:
        out["s_ele_counters"] = list(struct.unpack("<2I", se))
    # The resize state pages (0x14cb000, 0x14cc000: where the S-Ele state sits) and the view page: searched for known sizes.
    st, seen = {}, {}
    pairs = {(4320, 2880), (4320, 2430), (4332, 2896), (4332, 2446), (4320, 2442), (4320, 2446), (3840, 2560), (3840, 2160), (2204, 2442), (2204, 2446),
             (2204, 2896), (2172, 2442), (1920, 1080)}
    for addr, (name, blob) in sorted(pages.items()):
        if name not in ("view", "resizestate"):
            continue
        for o in range(0, 4096 - 3, 2):
            p = struct.unpack_from("<HH", blob, o)
            if p in pairs:
                seen.setdefault("%dx%d" % p, []).append(hex(addr + o))
    st["where_sizes_occur"] = {k: v[:40] for k, v in sorted(seen.items())}
    if any(n in ("view", "resizestate") for n, _ in pages.values()):
        out["scaler_state"] = st
    # The display (modding/A1_PORT_SCREEN.md): panel-type bytes rear 0x1585f60 and viewfinder 0x1586090 (2 = 4:3 expected on both); the
    # fit word of a 16:9 picture on a 3:2 panel 0x1e5754 (3 letterbox stock, 0 fill with W16); the frame tables' 16:9 entries; the two
    # picture-ratio constants S16 and the C3 routine write (0x1e5a70 / 0x1e5a74: stock 9/16, 3:2 = 2/3).
    disp = {}
    types = mem(int(ref["panel_type"]["rear"], 16), 1), mem(int(ref["panel_type"]["evf"], 16), 1)
    if None not in types:
        name = {1: "16:9", 2: "4:3", 3: "3:2"}
        disp["panel_types"] = {"rear": types[0][0], "rear_aspect": name.get(types[0][0], "unknown"), "evf": types[1][0], "evf_aspect": name.get(types[1][0], "unknown")}
    fit = mem(0x1E5754, 4)
    if fit is not None:
        v = struct.unpack_from("<I", fit)[0]
        disp["fit_16x9_on_3x2_panel"] = {"word": v, "state": {3: "letterbox (stock)", 0: "fill (the C3 preview at 3:2, or W16)"}.get(v, "other")}
    rc = mem(0x1E5A70, 8)
    if rc is not None:
        disp["c3_ratio_constants"] = picture_ratio(rc)
    rws = {}
    for w in ref["screen_words"]:
        a = int(w["address"], 16)
        b = mem(a, 4)
        if b is not None:
            rws[w["address"]] = "stock" if b.hex() == w["stock"] else "applied" if b.hex() == w["new"] else "other " + b.hex()
    if rws:
        disp["screen_words"] = {"stock": sum(v == "stock" for v in rws.values()), "new": sum(v == "applied" for v in rws.values()),
                                "other": sum(v.startswith("other") for v in rws.values()), "each": rws}
    if disp:
        out["display"] = disp
    return out


# ------------------------------------------------------------ the A7 IV runner, pointed at this camera

def known_answer(session, camera):
    want = (S3 / "DeviceInfo.xml").read_bytes()
    there, data = R.read(camera, R.KNOWN_PATH)
    if not there or data != want:
        raise c.StopTest("DeviceInfo.xml is not the file of the 4.00 update (%s); nothing else is sent"
                         % ("the camera returned no file" if not there else "%d bytes, SHA-256 %s" % (len(data), c.sha256(data)[:16])))
    session.say("Known-answer read: DeviceInfo.xml equals the 4.00 file (the A7 IV, A1 and others have the same file: the helper itself checks which camera this is)")


def run_helper(data):
    """What loading the uploaded bytes gives on a model A1: the real AArch64 code in Unicorn if it is installed, else a canned text."""
    if WHICH in WRITE_STEPS:                        # the write libraries are emulated by helper_a1/emu_a1_write.py; here only the session flow is simulated
        head = "== level %s%s" % (WHICH[1:], ": the sites of this step (build %s)" % STEP_BUILD[WHICH] if WHICH in STEP_BUILD else "")
        text = "readcheck 1 level %s\neuid 0\n%s\nDONE: every site holds the target bytes (canned)\n== done, bytes written before this line: 0\n" % (WHICH[1:], head)
        return text.encode(), "canned"
    try:
        import emu_a1
    except Exception:
        text = "a1read a1read_v6 %s for ILCE-1 4.00; read-only\n== file /proc/version\nLinux (simulated)\n\n== end 18 bytes\n== summary\nVERDICT READY (canned)\n== done\n" % WHICH
        return text.encode(), "canned"
    r, text = emu_a1.run(bytes(data))
    if r.bad:
        raise AssertionError("the emulated helper stopped: %s" % r.bad)
    return r.writes.get(emu_a1.E.RESULT, b""), "emulated"           # the bytes as written (kit v3: the dump holds raw logs)


def make_sim(lib, files=None, fault=None):
    sim = _make_sim(lib, files, fault)
    if "/usr/share/pmbp/DeviceInfo.xml" not in (files or {}):
        sim.fs["/usr/share/pmbp/DeviceInfo.xml"] = (S3 / "DeviceInfo.xml").read_bytes()
    return sim


def use(which):
    """Point the runner's module state at one of this camera's libraries."""
    global WHICH
    WHICH = which
    name, sha = PINS[which]
    if not (S3 / name).is_file():
        raise SystemExit("%s is not in this kit%s. Nothing was sent." % (name, " (the write steps are not published yet)" if which in WRITE_STEPS else ""))
    R.LEVEL, R.DESIGN, R.LIB, R.LIB_SHA256 = LEVELS[which], "og4k_data_v1", S3 / name, sha
    R.check_result, R.known_answer, R.run_helper, R.make_sim = check_result, known_answer, run_helper, make_sim
    c.EXPECTED_FIRMWARE = FIRMWARE
    return R.library()


_make_sim = R.make_sim


def selftest(lib):
    done = []

    def check(cond, what):
        if not cond:
            raise AssertionError("self-test failed: " + what)
        done.append(what)

    W, D = "SET_FILE2", "FILE_DELETE2"
    s, sim, stopped = R.simulate(lib, R.body_run)
    r = s.results.get("ct6", {})
    check(not stopped and not sim.unexpected and R.sent(s).count(W) == 1 and R.sent(s).count(D) == 1, "normal run: one write, one delete, nothing off the list")
    check(R.sent(s).index(D) < len(R.sent(s)) - 2 and R.sent(s)[-1] == "GET_FILE2", "normal run: the delete comes before the result is read")
    check(R.LIB_PATH.decode() not in sim.fs and sim.loads == 1, "normal run: the library was loaded once and is gone afterwards")
    f = r.get("result", {}).get("s3", {})
    if WHICH in WRITE_STEPS:
        check(f.get("ok") and r["result"]["header_ok"], "normal run: the step's result is read as DONE")
        folder = lambda name, why: "== file %s\n\n!! read failed %d\n\n== end 0 bytes\n" % (name, why)
        g = lambda extra: write_result(("readcheck 1 level %s\n%s== level\nDONE: every site holds the target bytes (apply)\n== done\n" % (WHICH[1:], extra)).encode())["s3"]["problem_lines"]
        mine = ["!! the library printed build None, not this step's %s" % STEP_BUILD[WHICH]] if WHICH in STEP_BUILD else []
        check(g(folder("/proc/driver/pcie/0", -21) + folder("/proc/driver/pcie/pcie_m1", -21)) == mine and len(g(folder("/proc/driver/pcie/0", -5))) == len(mine) + 1,
              "a folder of /proc/driver/pcie that the step cannot read as a file is no problem line; any other failed read is one")
        if WHICH in STEP_BUILD:
            check(f.get("build") == STEP_BUILD[WHICH] and not f.get("build_problem"), "normal run: the library's build id is this step's (%s)" % STEP_BUILD[WHICH])
            g = write_result(b"readcheck 1 level 5\neuid 0\n== level 5: apply the 18 sites of x (build 0123) and the stored record\nDONE: every site holds the target bytes (apply)\n== done\n")["s3"]
            check(g["build_problem"] and not g["ok"] and g["problem_lines"], "a library that prints another build id is a problem: the step does not count as done")
    else:
        check(f.get("ready") and not f.get("identity_differs"), "normal run: the %s helper reports a stock 4.00 camera as READY" % sim.how)
    if sim.how == "emulated":
        check(len(f["coprocessor_sites"]) == len(expected()["cp_sites"]) == 46 and f["avcam_stock"] == 101 and len(f["libmpr_sites"]) == expected()["lm_sites"] == 6,
              "normal run: every coprocessor site (46), 6 libmpr (4 rows, 2 MP4 header heights) and 101 av-cam sites are reported")
        check(f.get("stored_records") == {m: "stock (NTSC)" for m in DESIGN_MODES}, "normal run: the four stored records read as stock (NTSC)")
        if WHICH == "dump":
            d = f.get("decoded", {})
            check(d.get("matrix_equals_file") and len(d.get("stored_records", {})) == 44 and d.get("size_table"), "dump: the pages decode (matrix, 44 records, size table)")
            check(d.get("matrix_column_2_window_cells", {}).get("state") == "stock", "dump: the register matrix's column 2 holds the stock window cells (picture window off)")
            check(all(v["height"] == 2430 and v["band_row"] == 222 and v["state"] == "stock (NTSC)" for v in d.get("design_mode_windows", {}).values())
                  and len(d.get("design_mode_windows", {})) == 4, "dump: the four design modes' records program the stock 4320x2430 window, band row 222")
            dp = d.get("display", {})
            check(dp.get("fit_16x9_on_3x2_panel", {}).get("state") == "letterbox (stock)" and dp.get("screen_words", {}).get("stock") == 14
                  and "panel_types" in dp and dp["c3_ratio_constants"] == "9/16 (stock 16:9)",
                  "dump: the display pages decode (the stock picture ratio, the fit word, the 14 screen words, the panel types)")
            lg = r.get("result", {}).get("_logs", {})
            check(f.get("logs") == {"klog": 0x40000, "camlog_last": 0x2000, "camlog_first": 0xA020} and len(lg.get("klog", b"")) == 0x40000
                  and len(f.get("log_headers", [])) == 3 and all("as expected" in ln for ln in f["log_headers"])
                  and any("CamCore: AIF0 out[3840x2560] > memsize[3840x2462]" in ln for ln in f.get("log_lines", []))
                  and f["log_lines"][0].startswith("camlog_first: "),
                  "dump (kit v3): the kernel log and the camera core's two log areas are cut out by their byte counts, the CamCore lines found")
            check(any_left(f) is False and not what_it_says.found(f["steps_held"]), "dump: no step of this kit is found in the stock camera's memory")
    for ok, what in restart_log.selftest():
        check(ok, what)
    entry = lambda us, text: struct.pack("<IHHQ", len(text), 3, 3, us) + text
    ring = lambda *e: bytes(1404) + b"RBUF" + struct.pack("<11I", 0x17266c, 0xa044, 0, 0x17266c, 0x17266c + len(b"".join(e)), *[0] * 6) + b"".join(e) + entry(10633000, b"[CAM_MP]: MP Liro Stop")
    on, off = entry(2948000, b"[CAM_MP]: MP Liro Start"), entry(130149000, b"[CAM_MP]: MP Liro Stop") + entry(130149000, b"[CAM_MP]: MP Liro Stop end")
    once, twice = core_log({"camlog_first": ring(on)}), core_log({"camlog_last": ring(on, off, on)})
    check(once == [[2.948, "[CAM_MP]: MP Liro Start"]] and "not stopped" in core_log_words({"core_log": once})[0] and len(twice) == 4 and core_log({"camlog_first": b"none"}) is None
          and "started again once" in core_log_words({"core_log": twice})[0] and "not found" in core_log_words({})[0],
          "the camera core's own message log is read up to its write position: the starts and stops, a sleep among them")
    seen_in = lambda mode, *sent: {"decoded": dict({"resize_view": {"mode": mode}}, **({"sensor_registers": {"closest_column": sent[0]}} if sent else {}))}
    check([crop(seen_in(m)) for m in ("0x8c1", "0x821", "0xbc1", "0x5001")] == ["movie"] * 3 + ["stills"] and crop(seen_in("0x8c1", 5)) == "movie"
          and not any(crop(seen_in(m)) for m in DESIGN_MODES + ("0x5000", "0x7e0", "0x7e2", "0x280", "0x11ef414", None)) and crop(seen_in("0x8c1", 2)) is None
          and crop({}) is None and "movie mode 0x8c1" in crop_words(seen_in("0x8c1"))[0] and "CROP IS ON" in crop_words(seen_in("0x5001"))[0]
          and CROP_MENU in crop_words(seen_in("0x8c1"))[2] and not crop_words(seen_in("0x8c0")),
          "the APS-C / Super 35 crop is named, in Movie and in stills, and no other mode is taken for it")
    if WHICH not in WRITE_STEPS:                    # the last argument: what the registers and the stack hold where it does not matter
        if sim.how == "emulated":
            check(what_it_says.verdict(f, SAYS) == "stock", "normal run: WHAT THIS SAYS reads the stock camera as stock")
        done.extend(what_it_says.selftest(SAYS, "1e8ef8bdf922baf441eaf72ad1b0fb01"))
        done.extend(what_it_says.body_selftest(SAYS, expected()["cp_sites"], lambda text: check_result(text.encode())["s3"]))
        g = check_result(what_it_says.read_out(["L19"], SAYS, expected()["cp_sites"], words=preview_words()["3:2"]).encode())["s3"]
        check(any_left(g, ["L5", "L16", "L19", "S16", "C19"]) is False and any_left(g, ["S16", "C19"]) is True and what_it_says.verdict(g, SAYS) == "mixed",
              "after a sleep and a press of C3 the screen's places are no sign that the open gate has stayed in place")
        check(all(kit_design(DESIGNS[k])["build_id"] == STEP_BUILD[k] for k in STEP_BUILD if k in DESIGNS) and kit_design("ogfilesi2560_a1_v2")["build_id"] == STEP_BUILD["J19"]
              and kit_design("ogfile2560r60_a1_v1")["build_id"] == STEP_BUILD["H19"],
              "the design files that the last lines compare with are those of the steps in this kit (build ids)")
        since = lambda state, crashes=0, **more: "\n".join(since_then({"restart": dict(more, state=state), "decoded": {"kept_log": {"crash_records": [{}] * crashes}}}) or ())
        check("BY ITSELF (" in since("restarted", 1) and "crash record below" in since("restarted", 1) and "clears the crash record" in since("restarted", switched_since=True)
              and not any("BY ITSELF (" in since(x) for x in ("switched off", "battery out", "gone")) and "started again" not in since("gone") and since_then({}) is None
              and not since("not known") and not since("not applied"), "WHAT THIS SAYS tells a restart, the power switch and the battery apart as the restart check does")
    kp = (b"GOLK\x00Initialize kprint log @ 0x000E0000\x00[register dump]\x00r0: 0x00000000  r1: 0x014cb50c\x00"
          b"r4: 0x0125e8e0  r5: 0x014cb508\x00ip: 0x00e8d5c6  sp: 0x02c37f18  lr: 0x0042b1ad  pc: 0x0042b1ba\x00"
          b"Running Task: CAM_VD_SEQUENCE (tid:0x00000094)\x00[Exception Syndrome]\x00cause: 4(data abort)\x00"
          b"translation fault, page (DFSR: 0x00000807, DFAR: 0x00000000)\x00Detect & keep kprint log @ 0x000E0000\x00")
    x = exception_lines({0xE0000: ("kprint", kp)})
    check(len(x) == 2 and "CAM_VD_SEQUENCE" in x[0] and "0x0042b1ba" in x[0] and "S-Ele Refresh ng" in x[1] and not exception_lines({0xE0000: ("kprint", kp[:40])}),
          "the coprocessor's exception record is read, with what its address means")
    cells = reference()["window_cells"]
    states = {key: window_state({n: v[key] for n, v in cells.items()}, cells) for key in ("stock", "test7", "open_gate")}
    check(states == {"stock": "stock", "test7": "test 7", "open_gate": "open gate"} and "OFF" in window_text({n: v["stock"] for n, v in cells.items()})
          and "ON, first row 287, 2452 rows" in window_text({n: v["test7"] for n, v in cells.items()}) and "ON, first row 87, 2896 rows" in window_text({n: v["open_gate"] for n, v in cells.items()}),
          "the sensor's window cells are read as stock, test 7 and open gate")
    seen = {key: decode_pages(model_pages(key)) for key in states}
    check(all(d["sensor_registers"]["closest_column"] == 2 and d["sensor_registers"]["rows_equal_per_column"][2] == 87
              and d["sensor_window_registers_now"]["state"] == states[key] for key, d in seen.items()),
          "in a 4K movie mode the sensor's registers are recognised with every state of this kit applied (column 2, 87 of 100)")
    reg = seen["open_gate"]["sensor_registers"]
    by_file, text = reg["rows_equal_per_column_of_the_file"], "\n".join(shadow_lines(reg))
    check(by_file[1:3] == [81, 79] and "column 2 (87 of 100" in text and "closest column 1 (81 of 100), column 2, the 4K modes', 79" in text
          and len(shadow_lines(seen["stock"]["sensor_registers"])) == 1,
          "with the full open gate the 4.00 file's matrix alone would name column 1, 81 to 79 (issue 4): the report shows both")
    other = decode_pages(model_pages("open_gate", foreign=True))["sensor_registers"]
    check(other["compared_with"] == "the 4.00 file's matrix" and other["rows_equal_per_column"] == by_file,
          "a register matrix that differs from the file anywhere else is not trusted: the file's own is used")
    check(delivered("STOCK", []) == delivered("TARGET", ["L5"]) == delivered("OTHER", ["T5"]) == [4320, 2430] and delivered("OTHER", ["R5"]) == [4320, 2880]
          and delivered("OTHER", []) is None, "the first scaler's size is known for every sensor step")
    s, sim, stopped = R.simulate(lib, R.body_run, files={R.LIB_PATH.decode(): b"someone else's"})
    check(stopped and W not in R.sent(s) and D not in R.sent(s), "a foreign libJit.so on the camera: stops, nothing written, nothing deleted")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp_wbshd/readcheck_result.txt": b"old"})
    check(stopped and W not in R.sent(s), "a result already on the RAM disk: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/tmp/jbusy": b""})
    check(stopped and W not in R.sent(s), "/tmp/jbusy present: stops, nothing written")
    s, sim, stopped = R.simulate(lib, R.body_run, files={"/usr/share/pmbp/DeviceInfo.xml": b"<other camera/>"})
    check(stopped and len(R.sent(s)) == 2, "another DeviceInfo.xml: stops after the known-answer read")
    s, sim, stopped = R.simulate(lib, R.body_run, fault="load")
    check(stopped and R.sent(s).count(D) == 1 and R.LIB_PATH.decode() not in sim.fs, "a camera that cannot load the library: it is still deleted")
    check(len(R.refusals(lib)) == 15, "the guard refuses the 15 listed packets (changed library, other paths, backup, flash and debug writes ...)")
    return done


def view_plausible(rv):
    """The resize view's words are judged only when they are those of a 4K movie mode: drive mode 0x820/0x2820/0x8c0/0x28c0, an output
    of 3840x2160, 3840x2430 or 3840x2560 and a first-scaler size of a 4K stage."""
    return (rv["mode"] in DESIGN_MODES and tuple(rv["output"]) in ((3840, 2160), (3840, 2430), (3840, 2560))
            and 1920 <= rv["first_scaler"][0] <= 4332 and 1080 <= rv["first_scaler"][1] <= 3000)


def crop(f):
    """"movie" or "stills" if the camera was in its APS-C / Super 35 crop when this dump was made, else None: by the drive mode, unless the sensor's own
    registers say another set-up (in every saved dump of both bodies the two agree)."""
    ref, d = reference(), f.get("decoded") or {}
    column = dict(zip(ref["mode_ids"], ref["column_map"])).get((d.get("resize_view") or {}).get("mode"))
    sent = (d.get("sensor_registers") or {}).get("closest_column", column)
    return CROP_COLUMNS.get(column) if sent == column else None


def crop_words(f):
    """What a dump says about the crop, if the camera was in it; else no lines."""
    where = crop(f)
    if not where:
        return []
    mode = f["decoded"]["resize_view"]["mode"]
    return [("THE CAMERA WAS IN ITS APS-C / SUPER 35 CROP (movie mode %s)." if where == "movie" else "THE CAMERA'S APS-C / SUPER 35 CROP IS ON (stills live view, mode %s).") % mode,
            "  The open gate is for the full frame only. With it applied, a 4K clip made in the crop is 3840x2560, but it shows the normal 16:9 picture,",
            "  stretched: everything looks about 16%% narrower. Set %s to Off." % CROP_MENU,
            "  (On Auto, an APS-C lens switches the crop on by itself.)"]


def report(session, facts, which):
    f = facts["s3"]
    if which in WRITE_STEPS:
        lines = ["A1 4.00 step %s: %s" % (which, f["what"]), "OUTCOME: %s" % f["outcome"], str(f["outcome_line"])]
        if f.get("timing_variant"):
            lines.append(f["timing_variant"])
        lines += ["  " + ln for ln in f["problem_lines"]]
        session.save_bytes("a1_report.txt", ("\n".join(lines) + "\n").encode())
        for ln in lines:
            session.say(ln)
        return
    lines, about = ["A1 4.00 %s, %s" % (which, time.strftime("%Y-%m-%d %H:%M:%S")), f["header"], f["verdict"]], []
    rl = restart_log.describe(f["restart"], "A1") if f.get("restart") else []
    if rl and since_then(f) and what_it_says.verdict(f, SAYS) == "encoder only":
        rl.append("  (that is the camera core; the encoder side still holds its steps: see WHAT THIS SAYS at the end)")
    lines += rl
    if f.get("logs") or f.get("log_headers"):           # kit v3 (dump): what the camera core and the kernel printed, first
        lines.append("logs copied: %s" % (", ".join("%s %d bytes" % kv for kv in f.get("logs", {}).items()) or "none"))
        about = core_log_words(f)
        lines += ["  " + ln for ln in about]
        lines += (["log lines (CamCore / AIF / S-Ele / memsize ...), camera core first:"] + ["  " + ln for ln in f["log_lines"]]
                  if f.get("log_lines") else ["log lines: none with CamCore / AIF / S-Ele / memsize"])
    lines += ["identity: %d same, %d differ" % (f["identity_same"], f["identity_differs"]),
              "kernel: %s" % f["kernel_version"], "command line: %s" % f["kernel_command_line"]]
    for s in f["coprocessor_sites"]:
        lines.append("  coprocessor %-22s %s len %-4d %s%s" % (s["name"], s["address"], s["length"], s["state"], "" if s["shown"] is None else "  (" + s["shown"] + ")"))
    lines.append("stored records of the four open-gate modes: " + ", ".join("%s %s" % kv for kv in f.get("stored_records", {}).items()))
    lines += ["  " + ln for ln in f["libmpr_sites"]] + ["  " + ln for ln in f["avcam_guards"]]
    lines.append("  av-cam.bin sites: %d stock, %d target, %d other" % (f["avcam_stock"], f["avcam_target"], f["avcam_other"]))
    lines += ["problem lines:"] + ["  " + ln for ln in f["problem_lines"]] if f["problem_lines"] else ["no problem lines"]
    d = f.get("decoded")
    if d:
        sr = d.get("sensor_registers")
        if sr:
            lines += shadow_lines(sr)
        lines.append("register matrix equals the file: %s" % d.get("matrix_equals_file"))
        mc, sw = d.get("matrix_column_2_window_cells"), d.get("sensor_window_registers_now")
        if mc:
            lines.append("sensor set-up of the 4K modes (register matrix column 2): %s -> %s" % (window_text(mc["cells"]), mc["state"].upper()))
        if sw:
            lines.append("sensor registers as last sent: %s" % ("the APS-C / Super 35 crop's set-up, which the open gate does not change" if crop(f)
                                                               else "another mode's set-up (the camera was not in a 4K movie mode)" if sw["state"] == "another mode"
                                                               else "%s -> %s" % (window_text(sw["cells"]), sw["state"].upper())))
        zero = [m for m, v in d.get("stored_records", {}).items() if v["all_zero"]]
        same = [m for m, v in d.get("stored_records", {}).items() if not v["bytes_differing_from_emulation"]]
        lines.append("stored drive-parameter records: %d read, %d equal to the emulated ones, %d all zero" % (len(d.get("stored_records", {})), len(same), len(zero)))
        for m, v in d.get("design_mode_windows", {}).items():
            lines.append("  mode %s: %s; window %d rows, band row %d, %d phase-detect rows, LC %s, read-out %d line periods, sampling %s"
                         % (m, v["state"], v["height"], v["band_row"], v["pdaf_rows"], v["lc"], v["readout_line_periods"], v["sampling_ratio"]))
        if d.get("size_table"):
            lines.append("movie size table: " + "; ".join("%dx%d id %#x" % tuple(r) for r in d["size_table"]))
        rv = d.get("resize_view")
        if rv and not view_plausible(rv):              # in stills (or any state but a 4K movie mode) these words are something else
            lines.append("resize view 0x125108c: %s (mode %s, first-scaler size %dx%d, output %dx%d): not judged"
                         % ("in the APS-C / Super 35 crop" if crop(f) else "not in the 4K movie state", rv["mode"], *rv["first_scaler"], *rv["output"]))
        elif rv:
            st = {s["name"]: s["state"] for s in f["coprocessor_sites"]}
            deliver = delivered(st.get("record_8c0_left", ""), (f.get("restart") or {}).get("steps", []))
            agree = deliver is not None and rv["first_scaler"] == deliver
            lines.append("resize view 0x125108c: first-scaler size %dx%d, output %dx%d, mode %s" % (*rv["first_scaler"], *rv["output"], rv["mode"]))
            lines.append("  the picture records deliver %s: %s" % ("%dx%d" % tuple(deliver) if deliver else "(unknown records)",
                         "the view AGREES" if agree else "the view DIFFERS (the second scaler would wait for rows that do not come)" if deliver else "not compared"))
            if rv["output"] == [3840, 2430]:
                lines.append("  OUTPUT LIMITED to the first-scaler height (2430): the A1's resize set-up took its limit branch (request +0x1c not 0); "
                             "the file would be 3840x2430 picture rows: report this, and try the real-rows form")
        if d.get("s_ele_counters"):
            lines.append("S-Ele refresh counters (0x14cb508, 0x14cb50c): %d, %d (the forced restart comes at 11)" % tuple(d["s_ele_counters"]))
        ss = d.get("scaler_state")
        if ss:
            lines.append("resize state and view pages (known sizes found):")
            for k, v in ss.get("where_sizes_occur", {}).items():
                lines.append("  %s at %s%s" % (k, ", ".join(v[:10]), " ..." if len(v) > 10 else ""))
        dp = d.get("display")
        if dp:
            lines.append("display (what the screen and C3 steps change):")
            if "panel_types" in dp:
                t = dp["panel_types"]
                lines.append("  panel types: rear %d (%s), viewfinder %d (%s)" % (t["rear"], t["rear_aspect"], t["evf"], t["evf_aspect"]))
            if "fit_16x9_on_3x2_panel" in dp:
                lines.append("  fit word of a 16:9 picture on a 3:2 panel (acts only if the rear panel is type 3): %(word)d, %(state)s" % dp["fit_16x9_on_3x2_panel"])
            if "c3_ratio_constants" in dp:
                lines.append("  picture ratio on the screen (0x1e5a70, what S16 and C3 set): %s" % dp["c3_ratio_constants"])
            if "screen_words" in dp:
                at = what_it_says.preview_state(f, SAYS)
                lines.append("  screen step words: %(stock)d stock, %(new)d applied, %(other)d other" % dp["screen_words"] + (", the C3 preview at %s" % at if at else ""))
    words = what_it_says.block(session, f, SAYS, c.PRIVATE_ROOT, since=since_then(f))
    words += ["  " + ln for ln in crop_words(f)] if words else []
    session.save_bytes("a1_report.txt", ("\n".join(lines + words) + "\n").encode())
    for ln in lines[:8 + len(rl) + len(about) + len(f.get("log_lines", []))] + lines[-6:]:
        session.say(ln)
    return words                                    # main() prints them last, below the lines about the USB connection


def last_saved_sha():
    """The SHA-256 of the result the newest saved session of this kit fetched, or None."""
    return next((s for s in (((r.get("ct6") or {}).get("result") or {}).get("sha256") for _, r in saved_sessions()) if s), None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", choices=sorted(PINS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--remove-only", action="store_true")
    ap.add_argument("--clear-result", metavar="SHA256", help="first delete the result file of an earlier run from the RAM disk, only if its SHA-256 is this")
    ap.add_argument("--firmware-shown")
    ap.add_argument("--writes-memory", action="store_true", help="needed for a write step (%s): it changes the running camera's memory" % ", ".join(WRITE_STEPS))
    a = ap.parse_args()
    if a.which in WRITE_STEPS and a.go and not (a.dry_run or a.selftest) and not a.writes_memory:
        raise SystemExit("%s is a write step: %s. It needs --writes-memory as well. Use a1_apply.py. Nothing was sent." % (a.which, WRITE_STEPS[a.which][2]))
    lib = use(a.which)
    if a.dry_run or a.selftest:
        if a.selftest:                              # --dry-run and --selftest win over --go (the launchers always pass --go): nothing is sent
            for line in selftest(lib):
                print("PASS  " + line)
            print("all checks passed; nothing was sent to any device")
        else:
            print("\n".join(R.dry_run_lines(lib)))
        return
    if not a.go or a.firmware_shown != FIRMWARE:
        raise SystemExit("A live run needs --go and --firmware-shown %s (the version the camera's menu shows). Nothing was sent." % FIRMWARE)
    R.refusals(lib)
    selftest(lib)                                   # the flow must pass on the simulated camera on the day, before the real one
    import ct1_stage2_service as service
    R.CLEAR_SHA = a.clear_result or last_saved_sha()
    body, words = R.body_remove_only if a.remove_only else R.body_run, []
    with c.Session("remove_only" if a.remove_only else "a1_%s" % a.which, test="CT6") as session:
        session.results.update(firmware_shown_on_camera=a.firmware_shown, model=MODEL, which=a.which, library_sha256=PINS[a.which][1],
                               pc={"platform": platform.platform(), "python": sys.version.split()[0]})
        inner = service.connect(session)
        try:
            R.service_session(session, inner, lambda cam: body(session, cam, lib), lib)
            facts = session.results.get("ct6", {}).get("result")
            if facts and not a.remove_only:
                pages = facts.pop("_pages", {})
                if a.which not in WRITE_STEPS:
                    facts["s3"]["restart"] = restart_verdict(session.started_utc, facts["s3"], facts.get("_logs", {}), pages)
                for addr, (name, blob) in sorted(pages.items()):
                    session.save_bytes("cp_%s_%08x.bin" % (name, addr), blob)
                for name, blob in sorted(facts.pop("_logs", {}).items()):          # kit v3: klog.bin, camlog_first.bin, camlog_last.bin
                    session.save_bytes("%s.bin" % name, blob)
                words = report(session, facts, a.which) or []
        finally:
            time.sleep(3)
            c.print_pnp(session, "after the stop request")
            out = session.results.get("ct6", {})
            print("Library sent: %s. On the camera now: %s." % (
                "yes" if out.get("library_sent") else "no",
                {False: "no (confirmed)", True: "YES", None: "not sent" if not out.get("library_sent") and not a.remove_only else "UNKNOWN"}[out.get("library_on_camera_after")]))
            if a.which in WRITE_STEPS:
                print("This was a WRITE step. What it wrote stays until the camera restarts. A cold boot (battery out for 10 seconds) undoes everything written. Keep the camera on between steps.")
            else:
                print("Nothing on the camera was changed. Unplug and replug the USB cable before another run; a cold boot (battery out) clears the result file.")
    if words:
        print("\n" + "\n".join(words), flush=True)


if __name__ == "__main__":
    main()
