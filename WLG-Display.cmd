@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B -u "%~dp0Setup\RTX\Display\display.py" %*
if errorlevel 1 goto failed
if "%~1"=="" pause
exit /b 0
:failed
echo WLG Display stopped. See Setup\RTX\Display\README_RU.md
if "%~1"=="" pause
exit /b 1
