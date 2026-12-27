@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
set "UE_ADDITIONAL_PLUGIN_PATHS="
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B -u "%~dp0Setup\RTX\Temporal\temporal_build.py" %*
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Temporal build did not complete. Check the first error above.
echo If your engine was built without --compact, use Build-Temporal.cmd --no-compact.
echo Play-Native.cmd still uses the original project.
pause
exit /b 1
