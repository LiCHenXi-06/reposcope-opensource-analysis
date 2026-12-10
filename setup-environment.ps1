[CmdletBinding()]
param(
    [string]$ProjectRoot = "",
    [switch]$SkipRequests
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
Set-StrictMode -Version Latest

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Add-UserPath {
    param([string]$Directory)

    $currentPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if ([string]::IsNullOrWhiteSpace($currentPath)) {
        $entries = @()
    }
    else {
        $entries = @($currentPath -split ";" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
    }

    $alreadyPresent = $entries | Where-Object {
        $_.TrimEnd("\") -ieq $Directory.TrimEnd("\")
    }
    if (-not $alreadyPresent) {
        $newPath = (@($entries) + $Directory) -join ";"
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    }
}

if ([string]::IsNullOrWhiteSpace($ProjectRoot)) {
    $ScriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
    $ProjectRoot = $ScriptDirectory
}
$ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path
$CacheRoot = Join-Path $ProjectRoot ".setup-cache"
$VenvRoot = Join-Path $ProjectRoot ".venv"
$RequestsRoot = Join-Path (Split-Path -Parent $ProjectRoot) "requests"
$ResultsRoot = Join-Path $ProjectRoot "results"

New-Item -ItemType Directory -Path $CacheRoot -Force | Out-Null

Write-Step "Checking Python 3.12"
$PythonRoot = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312"
$PythonExe = Join-Path $PythonRoot "python.exe"

if (-not (Test-Path -LiteralPath $PythonExe)) {
    $PythonInstaller = Join-Path $CacheRoot "python-3.12.10-amd64.exe"
    if (-not (Test-Path -LiteralPath $PythonInstaller)) {
        Write-Host "Downloading Python 3.12.10 from python.org..."
        Invoke-WebRequest `
            -Uri "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe" `
            -OutFile $PythonInstaller `
            -UseBasicParsing
    }

    Write-Host "Installing Python for the current user..."
    $PythonArguments = @(
        "/quiet",
        "InstallAllUsers=0",
        "PrependPath=1",
        "Include_launcher=1",
        "Include_test=0",
        "Include_pip=1",
        "TargetDir=$PythonRoot"
    )
    $PythonProcess = Start-Process `
        -FilePath $PythonInstaller `
        -ArgumentList $PythonArguments `
        -Wait `
        -PassThru
    if ($PythonProcess.ExitCode -notin @(0, 3010)) {
        throw "Python installation failed with exit code $($PythonProcess.ExitCode)."
    }
}
else {
    Write-Host "Found Python: $PythonExe"
}

if (-not (Test-Path -LiteralPath $PythonExe)) {
    throw "Python was not found after installation: $PythonExe"
}

Write-Step "Checking Git"
$GitRoot = Join-Path $env:LOCALAPPDATA "Programs\Git"
$GitCmd = Join-Path $GitRoot "cmd\git.exe"

$InstalledGit = Get-Command git -ErrorAction SilentlyContinue
if ($InstalledGit) {
    $GitCmd = $InstalledGit.Source
}
else {
    $GitCandidates = @(
        "C:\Program Files\Git\cmd\git.exe",
        (Join-Path $env:LOCALAPPDATA "Programs\Git\cmd\git.exe")
    )
    foreach ($Candidate in $GitCandidates) {
        if (Test-Path -LiteralPath $Candidate) {
            $GitCmd = $Candidate
            break
        }
    }
}

if (-not (Test-Path -LiteralPath $GitCmd)) {
    Write-Host "Looking up the latest stable Git for Windows release..."
    $Release = Invoke-RestMethod `
        -Uri "https://api.github.com/repos/git-for-windows/git/releases/latest" `
        -Headers @{ "User-Agent" = "RepoScope-Environment-Setup" }
    $Asset = @(
        $Release.assets |
            Where-Object { $_.name -match "^Git-.*-64-bit\.exe$" } |
            Select-Object -First 1
    )
    if ($Asset.Count -ne 1) {
        throw "The Git for Windows 64-bit installer was not found."
    }

    $GitInstaller = Join-Path $CacheRoot $Asset[0].name
    if (-not (Test-Path -LiteralPath $GitInstaller)) {
        Write-Host "Downloading $($Asset[0].name)..."
        Invoke-WebRequest `
            -Uri $Asset[0].browser_download_url `
            -OutFile $GitInstaller `
            -UseBasicParsing
    }

    Write-Host "Installing Git for the current user..."
    $GitArguments = '/VERYSILENT /NORESTART /NOCANCEL /SP- /CLOSEAPPLICATIONS /DIR="' +
        $GitRoot + '"'
    $GitProcess = Start-Process `
        -FilePath $GitInstaller `
        -ArgumentList $GitArguments `
        -Wait `
        -PassThru
    if ($GitProcess.ExitCode -notin @(0, 3010)) {
        throw "Git installation failed with exit code $($GitProcess.ExitCode)."
    }
}
else {
    Write-Host "Found Git: $GitCmd"
}

if (-not (Test-Path -LiteralPath $GitCmd)) {
    throw "Git was not found after installation: $GitCmd"
}

Write-Step "Updating the current user PATH"
$UserPathEntries = @(
    $PythonRoot,
    (Join-Path $PythonRoot "Scripts"),
    (Split-Path -Parent $GitCmd)
)
foreach ($Entry in $UserPathEntries) {
    Add-UserPath -Directory $Entry
}
$env:Path = (@($UserPathEntries) + $env:Path) -join ";"

Write-Step "Verifying Python and Git"
& $PythonExe --version
& $PythonExe -m pip --version
& $GitCmd --version

Write-Step "Creating the project virtual environment"
$VenvPython = Join-Path $VenvRoot "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & $PythonExe -m venv $VenvRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create the virtual environment."
    }
}

Write-Step "Installing RepoScope and development dependencies"
Push-Location $ProjectRoot
try {
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to upgrade pip."
    }
    & $VenvPython -m pip install -e .
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install project dependencies."
    }
}
finally {
    Pop-Location
}

Write-Step "Running compile checks and unit tests"
& $VenvPython -m compileall -q (Join-Path $ProjectRoot "src")
if ($LASTEXITCODE -ne 0) {
    throw "Python compile checks failed."
}

$TestOutput = & $VenvPython -m unittest discover -s tests -v 2>&1
$TestOutput | Tee-Object -FilePath (Join-Path $ProjectRoot "test-result.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Unit tests failed. See test-result.txt for details."
}

if (-not $SkipRequests) {
    Write-Step "Downloading the requests repository for analysis"
    if (-not (Test-Path -LiteralPath (Join-Path $RequestsRoot ".git"))) {
        if (Test-Path -LiteralPath $RequestsRoot) {
            throw "The target exists but is not a Git repository: $RequestsRoot"
        }
        & $GitCmd clone "https://github.com/psf/requests.git" $RequestsRoot
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to clone the requests repository."
        }
    }
    else {
        Write-Host "Found the requests repository: $RequestsRoot"
    }

    Write-Step "Running the first real analysis"
    & $VenvPython -m reposcope analyze $RequestsRoot --output $ResultsRoot --top 20
    if ($LASTEXITCODE -ne 0) {
        throw "The first repository analysis failed."
    }
}

Write-Host ""
Write-Host "Environment setup completed." -ForegroundColor Green
Write-Host "Python: $VenvPython"
Write-Host "Virtual environment: $VenvRoot"
Write-Host "Test result: $(Join-Path $ProjectRoot 'test-result.txt')"
if (-not $SkipRequests) {
    Write-Host "Sample repository: $RequestsRoot"
    Write-Host "Analysis results: $ResultsRoot"
}
Write-Host ""
Write-Host "Restart PowerShell before using the updated PATH." -ForegroundColor Yellow
