@echo off
setlocal DisableDelayedExpansion
call "%~dp0FindUE.cmd"
if errorlevel 1 goto failed
set "MODE=--play"
if /i "%~1"=="build" set "MODE="
echo Local first-person preview. WASD to move, mouse to look, Alt+F4 to close.
"%WLG_PY%" -I -B "%~dp0preview.py" %MODE%
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the error above. No Visual Studio installation is required for this mode.
pause
exit /b 1
