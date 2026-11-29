@echo off
rem A1 (firmware 4.00): TEST 2 (cold boot, SteadyShot OFF): only the real-rows sensor step R5. In Movie: a normal 16:9 picture, no purple/black band, no restart? Then one read-only session.
rem WRITES into the camera's memory (not firmware, not settings). A cold boot (battery out for 10 seconds) returns it to stock, and very likely the power switch too (every A1 power-on restores a boot snapshot).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\a1_apply.py" test2 --movie-check %*
echo.
pause
