@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
set "RUNNER=python"
if exist ".venv\Scripts\python.exe" set "RUNNER=.venv\Scripts\python.exe"
echo Refreshing the PUBLIC website from the existing GitHub workflow.
echo No local files or drafts will be uploaded.
"%RUNNER%" -u tools\publish_once.py --publish
set "RESULT=%ERRORLEVEL%"
popd
if /i not "%~1"=="--no-pause" pause
exit /b %RESULT%
