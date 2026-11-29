#!/bin/bash
# A1 (firmware 4.00): put every step back to stock after open_gate_apply_real_rows or test2.
# UNTESTED ON AN A1. WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock.
# Extra options are passed on, e.g.  --dry-run
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply putback --real-rows "$@"
