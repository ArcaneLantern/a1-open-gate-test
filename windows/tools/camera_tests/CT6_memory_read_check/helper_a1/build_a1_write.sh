#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
# Build the A1 4.00 write libraries from the A7 IV helper's source (helper/readcheck.c), with this build's tables and constants
# (A1 port, 2026-11-28; kit 0.12: the v5 designs, test 7's stays v4; kit 0.14: the 29.97p steps and the 59.94p one: these libraries print their design's build id). Run gen_a1_write.py first.
# usage: build_a1_write.sh        (writes libJit_a1_<step>.so into this folder and prints SHA-256, size, step)
# Flags are those of helper/rebuild.sh. Differences from an A7 IV build: the headers of gen_a1_write.py, the A1 4.00 libsencore.so to link
# against, and these constants (modding/A1_PORT.md section 3):
#   level 5/6   IMAGER 0x13399e0 (the getter 0x895772 returns it), drive-parameter pointer at control +0x684 (the constructor block stores it
#            at 0x897896), stored record 0x15c bytes (0x89956e). The headers set MULTI_REC: four stored records (0x820, 0x2820, 0x8c0,
#            0x28c0), each in an NTSC and a PAL variant.
#   level 19/20  av-cam.bin at physical 0x401000000 (kemco: memrsv=0x01000000@0x401000000:ex)
# Steps: L = open gate (5/6 sensor side ogsq_a1_v5, 16/17 output size, 19/20 encoder side with the MP4 header heights), R5/R6 = the real-rows
# sensor step, P16/P17 = the picture window moved (test7), T5/T6 = the bottom-band diagnostic (test5), N19 = the encoder side without the header
# heights, I = XAVC S-I 4K (19/20), S = the screen words for a 4:3 panel (16/17, lcdratio32_a1_v1), W = the screen words for a 3:2 panel
# (16/17, lcdfill_a1_v1), C = the C3 preview routine in appFw.so (19/20). No raw-write-buffer step and no resize-override step: the A1's
# stock buffer holds the 2,896-row stage and the A1 has no override (modding/A1_PORT_DMM_SIZE.md).
# M19/M20 = the encoder side with 29.97p as well (apply --rate30, in L19's place), J19/J20 = XAVC S-I 4K with 29.97p as well (in I19's place). M20 puts
# back L19's and N19's state too, J20 I19's: their sites are M19's and J19's, with the same bytes (gen_a1_write.py asserts it).
# H19/H20 = the encoder's entries of 59.94p and 50p (apply --rate60, one more step after M19 and J19; put back first).
set -e
H="$(cd "$(dirname "$0")" && pwd)"
SEN="$H/../../../work/extracted/a1_400/0700_part_image/dev/nflasha15/lib/libsencore.so"
cd "$H/../helper"
CC=(../../../work/venv_zig/Scripts/python.exe -m ziglang cc -target aarch64-linux-gnu -std=gnu11 -O1 -Wall -Wextra -Werror -fPIC -shared -nostdlib -ffreestanding
    -fno-stack-protector -fno-builtin -fno-asynchronous-unwind-tables -Wl,-soname,libJit.so -Wl,--no-undefined -Wl,-z,now -g0 -s -Wl,-z,max-page-size=4096)
# six compilers at a time; the script stops at the first one that fails
PIDS=()
drain() { for P in "${PIDS[@]}"; do wait "$P"; done; PIDS=(); }
build() { "${CC[@]}" "$@" & PIDS+=($!); if [ ${#PIDS[@]} -ge 6 ]; then drain; fi; }
SENSOR=(-DDESIGN_LABEL=SITES_DESIGN -DIMAGER=0x13399e0UL -DCTRL_DRVPARAM=0x684U -DREC=0x15cU)
for L in 5 6; do
  for PAIR in L:ogsq_a1_v5 R:ogh2880_a1_v6 T:ogbb_a1_v5; do
    S="${PAIR%%:*}"; D="${PAIR##*:}"
    build -DLEVEL=$L "-DSITES_H=\"expected_sites_$D.h\"" "${SENSOR[@]}" readcheck.c "$SEN" -o "$H/libJit_a1_$S$L.so"
  done
done
for L in 16 17; do
  build -DLEVEL=$L '-DWORDS_H="expected_words_outsz2560_a1_v1.h"' readcheck.c "$SEN" -o "$H/libJit_a1_L$L.so"
  build -DLEVEL=$L '-DWORDS_H="expected_words_lcdratio32_a1_v1.h"' readcheck.c "$SEN" -o "$H/libJit_a1_S$L.so"
  build -DLEVEL=$L '-DWORDS_H="expected_words_lcdfill_a1_v1.h"' readcheck.c "$SEN" -o "$H/libJit_a1_W$L.so"
  build -DLEVEL=$L '-DWORDS_H="expected_words_fhband_a1_v4.h"' readcheck.c "$SEN" -o "$H/libJit_a1_P$L.so"
done
for L in 19 20; do
  build -DLEVEL=$L '-DMP_H="expected_mp_ogfile2560_hs_s_a1_v2.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_L$L.so"
  build -DLEVEL=$L '-DMP_H="expected_mp_ogfilesi2560_a1_v1.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_I$L.so"
  build -DLEVEL=$L '-DMP_H="expected_mp_ogfile2560_hs_s_a1_v3.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_M$L.so"
  build -DLEVEL=$L '-DMP_H="expected_mp_ogfilesi2560_a1_v2.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_J$L.so"
  build -DLEVEL=$L '-DMP_H="expected_mp_ogfile2560r60_a1_v1.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_H$L.so"
  build -DLEVEL=$L '-DMP_H="expected_mp_lcdcycle_a1_v1.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_C$L.so"
done
build -DLEVEL=19 '-DMP_H="expected_mp_ogfile2560_hs_s_a1_v1.h"' -DAVCAM_PHYS=0x401000000UL readcheck.c -o "$H/libJit_a1_N19.so"
drain
cd "$H"
for N in L5 L6 R5 R6 T5 T6 P16 P17 L16 L17 S16 S17 W16 W17 L19 L20 N19 M19 M20 I19 I20 J19 J20 H19 H20 C19 C20; do echo "$(sha256sum libJit_a1_$N.so | cut -d' ' -f1) $(stat -c %s libJit_a1_$N.so) $N"; done
