#!/bin/bash
# A1 (firmware 4.00): TEST 1 (cold boot, SteadyShot OFF): only the sensor step L5 (full-height window, squeezed). In Movie: the whole sensor squeezed into the 16:9 view, no purple/black band, no restart? Then one read-only session.
# UNTESTED ON AN A1. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
# Extra options are passed on, e.g.  --dry-run
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply test1 --movie-check "$@"
