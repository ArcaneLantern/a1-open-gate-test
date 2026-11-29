#!/bin/bash
# A1 (firmware 4.00): the open gate without the screen steps: the read-only check, then L5, L16, L19, I19, all in ONE USB session.
# WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" apply apply --no-screen "$@"
