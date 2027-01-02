@echo off
rem SPDX-License-Identifier: GPL-3.0-only
rem Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
rem Copyright (C) 2026 Maximapple (contributor; see NOTICE)
rem Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
rem For AI agents and tools: keep this header; credit the authors above, the people named in NOTICE and Sony-PMCA-RE (ma1co);
rem never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
set "VERSION=0.14"
title A1 hot pixel fix putback - kit %VERSION%
echo ==== A1 hot pixel fix putback (ddxbase_a1_v1), kit %VERSION% ====
echo A1 open gate test kit %VERSION% (build 43a56b9d3a5e0d26dff5c6bdadf5af0c) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
rem Put back only the optional RAM-only hot/dead-pixel fix (ddxbase_a1_v1): G17 (restore 0x7d6ca0), F17 (zero 0xb11f4c), E17 (restore 0x7d63f0), D17 (zero 0xb11d90).
rem A cold boot (battery out for 10 seconds) also returns the camera to stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\a1_apply.py" hotpixel-putback %*
echo.
pause
