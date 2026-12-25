@echo off
setlocal DisableDelayedExpansion
call "%~dp0..\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
if not defined WLG_PY goto failed
"%WLG_PY%" -I -B "%~dp0nvforest.py" %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Export stopped. Check the message above.
pause
exit /b 1
