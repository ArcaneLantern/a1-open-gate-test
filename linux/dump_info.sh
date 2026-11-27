#!/bin/bash
# A1 (firmware 4.00): read-only dump of facts for the port (logs, tables, memory map).
# READ-ONLY: nothing in the camera's memory or settings is changed. Extra options are passed on, e.g.  --dry-run  --selftest
cd "$(dirname "$0")" || exit 1
case " $* " in
  *" --dry-run "*|*" --selftest "*) exec "$PWD/run.sh" run dump "$@" ;;
esac
read -r -p "Firmware version shown in the camera's menu (Setup, Version), e.g. 4.00: " FWV
exec "$PWD/run.sh" run dump --go --firmware-shown "$FWV" "$@"
