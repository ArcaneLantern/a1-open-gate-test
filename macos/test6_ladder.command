#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 leogenot (contributor; see NOTICE)
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
VERSION="0.7"
export KIT_LAUNCHER="A1 test6 ladder" KIT_VERSION="$VERSION"
printf '\033]0;%s\007' "A1 test6 ladder - kit $VERSION"
echo "==== A1 test6 ladder, kit $VERSION ===="
echo "A1 open gate test kit $VERSION (build 9579de0578cf6b052c633a36c3f1cea7) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
# A1 (firmware 4.00): LADDER v1 (after test5; cold boot, the switch on MOVIE, SteadyShot OFF): test5 with the picture 0, 16, 32, 64, 128 and 256 rows lower, from the lowest up, stopping at the first restart. Each rung: one session, then unplug, watch the screen 15 s in Movie, plug in; a read-only dump says whether the camera restarted; a clean rung is put back before the next. It measures how many rows below the 16:9 band reach the camera core.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply ladder "$@"
