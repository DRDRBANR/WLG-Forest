@echo off
setlocal DisableDelayedExpansion
call "%~dp0FindUE.cmd"
if errorlevel 1 goto failed
"%WLG_PY%" -I -B "%~dp0prepare.py"
if errorlevel 1 goto failed
for %%P in ("%~dp0..\..\Local\Walk\WLGForest.uproject") do set "PROJECT=%%~fP"
echo Building the local Win64 Development Editor module...
call "%WLG_UE%\Engine\Build\BatchFiles\Build.bat" WLGForestEditor Win64 Development -Project="%PROJECT%" -WaitMutex -NoEngineChanges -NoHotReloadFromIDE
if errorlevel 1 goto failed
if /i "%~1"=="build" exit /b 0
echo WASD or arrows: move. Mouse: look. Shift: brisk walk. R: porch. Esc: quit.
rem Read GameDefaultMap and GlobalDefaultGameMode from the validated Local/Walk config.
"%WLG_PY%" -I -B -u "%~dp0..\ue_queue.py" -- "%WLG_UE%\Engine\Binaries\Win64\UnrealEditor.exe" "%PROJECT%" -game -windowed -ResX=1600 -ResY=900 -dx11
if errorlevel 1 goto failed
exit /b 0
:failed
echo WLG walk could not start. Check the message above, the map and Visual Studio C++ tools.
pause
exit /b 1
