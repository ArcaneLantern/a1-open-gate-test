#!/bin/bash
# A1 (firmware 4.00): put every step back to stock (steps that find stock say NOTHING TO DO). Press C3 until the preview is 3:2 first.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; whether the power switch alone does on the A1 is not known.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply putback "$@"
