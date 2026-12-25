@echo off
setlocal DisableDelayedExpansion
set "WLG_ORIGINAL="
set "WLG_MAP=Ridge"
call "%~dp0Play-Windows.cmd" %*
exit /b %ERRORLEVEL%
