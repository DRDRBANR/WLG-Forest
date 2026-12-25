@echo off
setlocal DisableDelayedExpansion
call "%~dp0Setup\Playtest\FindUE.cmd"
if errorlevel 1 (
  pause
  exit /b 1
)
call "%~dp0Setup\Playtest\Preview.cmd" build
if errorlevel 1 exit /b 1
call "%~dp0Setup\RTX\Play-RTX.cmd" %*
exit /b %ERRORLEVEL%
