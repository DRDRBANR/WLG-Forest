@echo off
setlocal DisableDelayedExpansion
set "PATH=%ProgramFiles%\Git\cmd;%LocalAppData%\Programs\Git\cmd;%ProgramFiles%\GitHub CLI;%LocalAppData%\Programs\GitHub CLI;%PATH%"
set "MODE="
if /i "%~1"=="--offline" set "MODE=--offline"
set "WLG_BASH="
for /f "delims=" %%G in ('where.exe git.exe 2^>nul') do if not defined WLG_BASH if exist "%%~dpG..\bin\bash.exe" set "WLG_BASH=%%~dpG..\bin\bash.exe"
if not defined WLG_BASH (
  echo Git for Windows with Bash is required. See Team\README.md
  exit /b 1
)
pushd "%~dp0" || exit /b 1
"%WLG_BASH%" --noprofile --norc Setup/Team.sh %MODE%
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
