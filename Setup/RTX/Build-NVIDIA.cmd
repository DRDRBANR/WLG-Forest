@echo off
setlocal DisableDelayedExpansion
call "%~dp0..\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B "%~dp0Build-NVIDIA.py"
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo See NVIDIA-Forest.md for the prerequisites.
pause
exit /b 1
