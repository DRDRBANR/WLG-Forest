@echo off
rem Shared with Setup\RTX. The caller must use setlocal DisableDelayedExpansion.
set "WLG_PY="
if defined WLG_UE goto validate
for /f "tokens=2,*" %%A in ('reg.exe query "HKLM\SOFTWARE\EpicGames\Unreal Engine\5.9" /v InstalledDirectory /reg:64 2^>nul') do if /i "%%A"=="REG_SZ" set "WLG_UE=%%B"
if not defined WLG_UE set "WLG_UE=%ProgramFiles%\Epic Games\UE_5.9"
if not exist "%WLG_UE%\Engine\Binaries\Win64\UnrealEditor.exe" if exist "%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" set "WLG_UE=%USERPROFILE%\Epic Games\UE_5.9"
:validate
if not exist "%WLG_UE%\Engine\Binaries\Win64\UnrealEditor.exe" goto choose
if exist "%WLG_UE%\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe" set "WLG_PY=%WLG_UE%\Engine\Binaries\ThirdParty\Python3\3.13\Win64\python.exe"
if not defined WLG_PY for /d %%P in ("%WLG_UE%\Engine\Binaries\ThirdParty\Python3\*") do if exist "%%~fP\Win64\python.exe" set "WLG_PY=%%~fP\Win64\python.exe"
if not defined WLG_PY if exist "%WLG_UE%\Engine\Binaries\ThirdParty\Python3\Win64\python.exe" set "WLG_PY=%WLG_UE%\Engine\Binaries\ThirdParty\Python3\Win64\python.exe"
if defined WLG_PY exit /b 0
echo Missing the Unreal Engine Python runtime. Verify the UE 5.9 installation.
exit /b 1
:choose
echo Enter the UE 5.9 folder, e.g. D:\Epic Games\UE_5.9
set "WLG_UE="
set /p "WLG_UE=Folder: "
if not defined WLG_UE exit /b 1
set "WLG_UE=%WLG_UE:"=%"
if exist "%WLG_UE%\Engine\Binaries\Win64\UnrealEditor.exe" goto validate
echo Unreal Editor was not found there.
exit /b 1
