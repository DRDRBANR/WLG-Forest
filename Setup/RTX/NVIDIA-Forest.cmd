@echo off
setlocal DisableDelayedExpansion
call "%~dp0..\Playtest\FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B "%~dp0nvidia_forest.py" %*
if errorlevel 1 goto failed
echo Options: --check  --export  --run  --bench
pause
exit /b 0
:failed
echo See Setup\RTX\NVIDIA-Forest.md. This is separate from the Unreal game.
pause
exit /b 1
