@echo off
setlocal DisableDelayedExpansion
call "%~dp0WLG-Display.cmd" --editor
if errorlevel 1 (
    echo Check the first error above and Setup\RTX\Temporal\README_RU.md.
    pause
    exit /b 1
)
exit /b 0
