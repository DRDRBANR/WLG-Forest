@echo off
setlocal DisableDelayedExpansion
if /i "%~1"=="--clas" goto launch
if /i "%~1"=="--forest" goto launch
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 (
  pause
  exit /b 1
)
call "%~dp0Setup\Playtest\Preview.cmd" build
if errorlevel 1 exit /b 1
:launch
call "%~dp0Setup\RTX\Play-RTX.cmd" %*
exit /b %ERRORLEVEL%
