@echo off
setlocal DisableDelayedExpansion
for %%I in ("%~dp0..") do set "WLGROOT=%%~fI"
set "WLG_PY="
if not exist "%WLGROOT%\Setup\Playtest\FindUE.cmd" goto missing
call "%WLGROOT%\Setup\Playtest\FindUE.cmd"
if errorlevel 1 goto missing
"%WLG_PY%" -I -B -u "%~dp0tools\check_wlg.py" --root "%WLGROOT%" --logs --files
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
:missing
echo WLG or Unreal Python not found. See START_HERE_RU.txt
pause
exit /b 2
