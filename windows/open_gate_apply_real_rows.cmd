@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.16"
title A1 open gate apply real rows - kit %VERSION%
echo ==== A1 open gate apply real rows, kit %VERSION% ====
echo A1 open gate test kit %VERSION% (build 5463dd026b65bfce5abf88b18ed8e41f) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
rem A1 (firmware 4.00): the open gate with the real-rows sensor step (the first scaler keeps all 2,880 rows; only after the plain apply has worked. It has recorded on an A1 at 24p, in the right shape; its owner saw no more detail than with the plain open gate): the read-only check, then R5, L16, L19, I19, S16, C19, all in ONE USB session. NOT SET UP: 30p, 60p, 50p, 120p, 100p and S&Q; such a recording can freeze the camera. Ends with the read-only Movie check.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; a sleep or the power switch undoes only a part of it (seen on an A1 II).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\a1_apply.py" apply --real-rows %*
echo.
pause
