#!/bin/bash
# A1 (firmware 4.00): THE OPEN GATE (run test5 first; cold boot, SteadyShot OFF): the read-only check, then L5, L16, L19, I19, S16, C19, all in ONE USB session. True 3840x2560 XAVC HS / S / S-I 4K at 24p (25p PAL), the screen at 3:2, C3 cycles the anamorphic preview.
# UNTESTED ON AN A1. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
# Extra options are passed on, e.g.  --dry-run
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply apply "$@"
