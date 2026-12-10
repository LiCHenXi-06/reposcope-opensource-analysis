@echo off
setlocal
cd /d "%~dp0"
echo RepoScope environment setup
echo This will install Python, Git and project dependencies for the current user.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-environment.ps1"
set "SETUP_EXIT=%ERRORLEVEL%"
echo.
if not "%SETUP_EXIT%"=="0" (
    echo Setup failed with exit code %SETUP_EXIT%.
) else (
    echo Setup completed successfully.
)
echo.
pause
exit /b %SETUP_EXIT%
