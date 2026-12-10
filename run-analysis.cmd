@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The virtual environment is missing.
    echo Run setup-environment.cmd first.
    pause
    exit /b 1
)

if not exist "..\requests\.git" (
    echo The requests repository is missing.
    echo Run this command in PowerShell from the parent folder:
    echo git clone https://github.com/psf/requests.git
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m reposcope analyze "..\requests" --output "results" --top 20
set "ANALYSIS_EXIT=%ERRORLEVEL%"
echo.
if "%ANALYSIS_EXIT%"=="0" (
    echo Analysis completed. Open results\report.md
) else (
    echo Analysis failed with exit code %ANALYSIS_EXIT%.
)
echo.
pause
exit /b %ANALYSIS_EXIT%
