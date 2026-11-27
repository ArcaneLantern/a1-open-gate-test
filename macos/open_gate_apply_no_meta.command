#!/bin/bash
# A1 (firmware 4.00): the open gate with the MP4 headers left at 3840x2160 (N19 for L19).
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; whether the power switch alone does on the A1 is not known.
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply apply --no-meta "$@"
