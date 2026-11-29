#!/bin/bash
# A1 (firmware 4.00): put back test0 (B6). After any other test use open_gate_putback or a cold boot.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply putback-test0 "$@"
