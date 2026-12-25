@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
call "%~dp0Setup\RTX\Play-RTX.cmd" --clas %*
exit /b %ERRORLEVEL%
