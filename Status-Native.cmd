@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B -u "%~dp0Setup\RTX\Integrated\native.py" status %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Cannot inspect local build files. See Setup\RTX\Integrated\README_RU.md
echo For a walk on the unmodified engine use Play-Forest.cmd.
pause
exit /b 1
