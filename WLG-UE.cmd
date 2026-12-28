@echo off
setlocal DisableDelayedExpansion
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 exit /b 1
"%WLG_PY%" -I -B -u "%~dp0Setup\ue_queue.py" %*
exit /b %errorlevel%
