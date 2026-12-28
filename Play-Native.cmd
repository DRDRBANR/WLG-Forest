@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B -u "%~dp0Setup\ue_queue.py" -- "%WLG_PY%" -I -B -u "%~dp0Setup\RTX\Integrated\native.py" play %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo WLG native profile did not complete. See Setup\RTX\Integrated\README_RU.md
echo For a walk on the unmodified engine use Play-Forest.cmd.
pause
exit /b 1
