@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.10"
title A1 test5 bottom band - kit %VERSION%
echo ==== A1 test5 bottom band, kit %VERSION% ====
echo A1 open gate test kit %VERSION% (build 96fb49b6c4e6508d20eab1ffcc37f48d) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
rem A1 (firmware 4.00): TEST 5 (ONLY if test7 moved the picture but open_gate_apply restarted the camera; cold boot, tripod, SteadyShot OFF): the full-height sensor step with the stock-size picture taken from the BOTTOM of the frame. Compare the BOTTOM edge with stock: A) a normal 16:9 picture framed about 9% LOWER, or B) a purple/black band and/or a restart? Ends with the read-only Movie check.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock; whether the power switch does is not known.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\a1_apply.py" test5 %*
echo.
pause
