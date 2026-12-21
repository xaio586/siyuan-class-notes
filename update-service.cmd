@echo off
setlocal
pushd "%~dp0" || exit /b 1
where python.exe >nul 2>nul
if errorlevel 1 (
    py -3 -X utf8 scripts\service_update.py --interactive
) else (
    python -X utf8 scripts\service_update.py --interactive
)
set "result=%errorlevel%"
popd
pause
exit /b %result%
