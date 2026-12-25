@echo off
setlocal DisableDelayedExpansion
call "%~dp0..\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
if not defined WLG_PY goto failed
if not defined WLG_UE goto failed
"%WLG_PY%" -I -B "%~dp0launch.py" --engine "%WLG_UE%" %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Setup stopped. Check the message above. For normal play use Play-Windows.cmd or Play-Windows.cmd --safe.
pause
exit /b 1
