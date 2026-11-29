#!/bin/bash
# A1 (firmware 4.00): LADDER v1 (after test5; cold boot, the switch on MOVIE, SteadyShot OFF): test5 with the picture 0, 16, 32, 64, 128 and 256 rows lower, from the lowest up, stopping at the first restart. Each rung: one session, then unplug, watch the screen 15 s in Movie, plug in; a read-only dump says whether the camera restarted; a clean rung is put back before the next. It measures how many rows below the 16:9 band reach the camera core.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply ladder "$@"
