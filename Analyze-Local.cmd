@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "RUNNER=python"
if exist ".venv\Scripts\python.exe" set "RUNNER=.venv\Scripts\python.exe"
"%RUNNER%" -m ledhot.research --model --excerpts 3 --fetch-reports --open %*
set "RESULT=%ERRORLEVEL%"
popd
if not "%RESULT%"=="0" (
    echo Check the error above. See docs\local-research.md
    pause
)
exit /b %RESULT%
