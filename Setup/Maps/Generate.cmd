@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "WLG_LEVEL=%~1"
if not defined WLG_LEVEL set "WLG_LEVEL=BlueHour"
if not "%~2"=="" goto usage
set WLG_LEVEL | "%SystemRoot%\System32\findstr.exe" /R /X "WLG_LEVEL=[A-Za-z][A-Za-z0-9_]*" >nul || goto usage
if not "%WLG_LEVEL:~24,1%"=="" goto usage
pushd "%~dp0..\.." || exit /b 1
set "RECIPE=Data\Maps\%WLG_LEVEL%.json"
if not exist "%RECIPE%" (
    echo Map recipe not found: %RECIPE% 1>&2
    popd
    exit /b 2
)
set "WLG_PY="
for %%P in ("%ProgramFiles%\Blender Foundation" "%LocalAppData%\Programs\Blender Foundation") do (
    for /d %%D in ("%%~fP\Blender*") do (
        for /d %%V in ("%%~fD\*") do if not defined WLG_PY if exist "%%~fV\python\bin\python.exe" (
            "%%~fV\python\bin\python.exe" -B -c "import numpy, sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
            if not errorlevel 1 set "WLG_PY=%%~fV\python\bin\python.exe"
        )
    )
)
if defined WLG_PY goto run
for /f "delims=" %%F in ('where.exe blender.exe 2^>nul') do (
    for /d %%V in ("%%~dpF*") do if not defined WLG_PY if exist "%%~fV\python\bin\python.exe" (
        "%%~fV\python\bin\python.exe" -B -c "import numpy, sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
        if not errorlevel 1 set "WLG_PY=%%~fV\python\bin\python.exe"
    )
)
if defined WLG_PY goto run
for %%P in (python3.exe python.exe) do (
    for /f "delims=" %%F in ('where.exe %%P 2^>nul ^| findstr.exe /I /V /L "WindowsApps"') do if not defined WLG_PY (
        "%%F" -B -c "import numpy, sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
        if not errorlevel 1 set "WLG_PY=%%F"
    )
)
if defined WLG_PY goto run
if not defined WLG_PY (
    echo No local Python with NumPy found. Install Blender or supply Python 3.10+ with NumPy on PATH. 1>&2
    popd
    exit /b 1
)
:run
echo Generating %WLG_LEVEL% with "%WLG_PY%"
"%WLG_PY%" -B -X utf8 Tools\boreal.py "%RECIPE%"
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
:usage
echo Usage: Generate.cmd [map name without .json], for example Ridge 1>&2
exit /b 2
