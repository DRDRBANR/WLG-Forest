@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL=1"
call "%~dp0Play-Windows.cmd" %*
exit /b %ERRORLEVEL%
