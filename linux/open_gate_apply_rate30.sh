#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 gsaintmartin (contributor; see NOTICE)
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
VERSION="0.16"
export KIT_LAUNCHER="A1 open gate apply rate30" KIT_VERSION="$VERSION"
printf '\033]0;%s\007' "A1 open gate apply rate30 - kit $VERSION"
echo "==== A1 open gate apply rate30, kit $VERSION ===="
echo "A1 open gate test kit $VERSION (build 5463dd026b65bfce5abf88b18ed8e41f) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
# A1 (firmware 4.00): the open gate with 29.97p (30p) as well as 24p and 25p (run it after open_gate_apply has worked on your camera): the read-only check, then L5, L16, M19, J19, S16, C19, all in ONE USB session. 30p is in XAVC S 4K and XAVC S-I 4K (a PAL camera has 25p there, and the plain open gate covers that). 30p has recorded on two A1s. NOT SET UP: 60p, 50p, 120p, 100p and S&Q; such a recording can freeze the camera. Ends with the read-only Movie check.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; a sleep or the power switch undoes only a part of it (seen on an A1 II).
# Extra options are passed on, e.g.  --dry-run
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply apply --rate30 "$@"
