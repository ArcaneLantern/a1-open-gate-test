#!/bin/bash
# A1 (firmware 4.00): only the screen steps (S16, C19), on top of an applied open gate.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply screen "$@"
