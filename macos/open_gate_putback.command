#!/bin/bash
# A1 (firmware 4.00): put every step back to stock (steps that find stock say NOTHING TO DO). Press C3 until the preview is 3:2 first.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply putback "$@"
