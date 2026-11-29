#!/bin/bash
# A1 (firmware 4.00): the open gate with the real-rows sensor step (the first scaler keeps all 2,880 rows): the read-only check, then R5, L16, L19, I19, S16, C19, all in ONE USB session.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply apply --real-rows "$@"
