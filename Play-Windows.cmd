@echo off
setlocal
call "%~dp0Setup\Playtest\Preview.cmd" build
if errorlevel 1 exit /b 1
call "%~dp0Setup\RTX\Play-RTX.cmd" %*
exit /b %ERRORLEVEL%
