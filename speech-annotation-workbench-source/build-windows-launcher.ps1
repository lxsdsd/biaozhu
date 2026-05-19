$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$LauncherDir = Join-Path $ScriptDir "tools\windows-launcher"
$BuildDir = Join-Path $ScriptDir "build"
$WorkDir = Join-Path $BuildDir "windows-launcher-build"
$OutputPath = Join-Path $BuildDir "SpeechAnnotationWorkbenchLauncher.exe"

function Assert-LastExitCode([string]$StepName) {
    if ($LASTEXITCODE -ne 0) {
        throw "$StepName failed with exit code $LASTEXITCODE."
    }
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "node was not found. Install Node.js 18 or later first."
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm was not found. Install Node.js 18 or later first."
}

$NodeVersionText = (& node --version).Trim()
if ($NodeVersionText.StartsWith("v")) {
    $NodeVersionText = $NodeVersionText.Substring(1)
}

$NodeMajorVersion = [int]($NodeVersionText.Split(".")[0])
if ($NodeMajorVersion -lt 18) {
    throw "Node.js 18 or later is required. Current version: $NodeVersionText"
}

New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
if (Test-Path $WorkDir) {
    Remove-Item -Recurse -Force $WorkDir
}
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

Copy-Item (Join-Path $LauncherDir "index.js") $WorkDir
Copy-Item (Join-Path $LauncherDir "package.json") $WorkDir

Push-Location $WorkDir
try {
    npm install --no-package-lock
    Assert-LastExitCode "npm install"

    $PkgCmd = Join-Path $WorkDir "node_modules\.bin\pkg.cmd"
    if (-not (Test-Path $PkgCmd)) {
        throw "pkg.cmd was not generated in $WorkDir"
    }

    & $PkgCmd . --targets node18-win-x64 --output $OutputPath
    Assert-LastExitCode "pkg build"
}
finally {
    Pop-Location
}

if (-not (Test-Path $OutputPath)) {
    throw "Build finished without creating $OutputPath"
}

Write-Host "Windows launcher created:"
Write-Host "  $OutputPath"
