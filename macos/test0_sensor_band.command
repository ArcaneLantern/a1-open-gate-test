#!/bin/bash
# A1 (firmware 4.00): TEST 0 (diagnostic; cold boot, SteadyShot OFF): only the sensor's window registers at full height, everything else stock. The framing moves UP about 9% if the sensor follows them. Then one read-only session.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply test0 --movie-check "$@"
