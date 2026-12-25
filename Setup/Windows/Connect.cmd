@echo off
setlocal DisableDelayedExpansion
set "PATH=%ProgramFiles%\Git\cmd;%LocalAppData%\Programs\Git\cmd;%ProgramFiles%\GitHub CLI;%LocalAppData%\Programs\GitHub CLI;%PATH%"
set "BASH_EXE="
call :findbash
if defined BASH_EXE goto havegit
echo Install Git for Windows with Git LFS enabled. Review installation prompts.
winget.exe install --id Git.Git --exact --source winget --interactive
if errorlevel 1 goto failed
call :findbash
if not defined BASH_EXE goto failed
:havegit
where.exe /q gh.exe
if not errorlevel 1 goto havegh
echo Install GitHub CLI. Review installation prompts.
winget.exe install --id GitHub.cli --exact --source winget --interactive
if errorlevel 1 goto failed
where.exe /q gh.exe
if errorlevel 1 goto failed
:havegh
pushd "%~dp0" || goto failed
"%BASH_EXE%" --noprofile --norc ../Sync.sh windows
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" goto failed
echo Ready. Opening the private working folder.
start "" explorer.exe "%USERPROFILE%\GamesDev\WLG-Forest"
pause
exit /b 0
:findbash
if exist "%ProgramFiles%\Git\bin\bash.exe" set "BASH_EXE=%ProgramFiles%\Git\bin\bash.exe"
if exist "%LocalAppData%\Programs\Git\bin\bash.exe" set "BASH_EXE=%LocalAppData%\Programs\Git\bin\bash.exe"
if not defined BASH_EXE for /f "delims=" %%G in ('where.exe git.exe 2^>nul') do if exist "%%~dpG..\bin\bash.exe" set "BASH_EXE=%%~dpG..\bin\bash.exe"
exit /b 0
:failed
echo Setup stopped. Check the error above. Install Git with LFS and GitHub CLI if missing.
echo Run Connect.cmd again after completing setup on the Mac.
pause
exit /b 1
