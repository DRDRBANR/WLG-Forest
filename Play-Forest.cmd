@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
call "%~dp0Setup\RTX\Play-RTX.cmd" --forest %*
exit /b %ERRORLEVEL%
