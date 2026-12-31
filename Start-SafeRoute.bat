@echo off
setlocal EnableExtensions DisableDelayedExpansion
title SafeRoute - Mumbai classroom demo
pushd "%~dp0" || goto folder_error
if not exist "launch_saferoute.py" goto missing
set "CHECK=import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,10) and struct.calcsize('P')==8 else 1)"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -I -c "%CHECK%" >nul 2>&1
    if not errorlevel 1 goto local
)
py -3.10 -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto launcher
python -I -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto python
echo SafeRoute needs 64-bit Python 3.10. Install it from python.org and try again.
echo If Python is already installed, check that py -3.10 or python works.
goto failed

:local
".venv\Scripts\python.exe" -I -X utf8 "launch_saferoute.py"
goto done
:launcher
py -3.10 -I -X utf8 "launch_saferoute.py"
goto done
:python
python -I -X utf8 "launch_saferoute.py"
:done
if errorlevel 1 goto failed
popd
exit /b 0

:missing
echo Extract the entire SafeRoute ZIP first. Keep the launcher files together.
:failed
popd
:folder_error
echo SafeRoute did not start. Check the message above.
pause
exit /b 1
