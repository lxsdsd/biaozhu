param(
    [Parameter(Mandatory = $true)]
    [string]$SampleDir,
    [int]$ProjectId = 1,
    [int]$Count = 100,
    [switch]$ClearProject,
    [string]$Output = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$script:DeliveryEnv = @{}

function Import-DeliveryEnv {
    param([string]$Path)

    if (-not (Test-Path $Path)) { return }
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    foreach ($lineRaw in [System.IO.File]::ReadAllLines($Path, $utf8)) {
        $line = $lineRaw.Trim()
        if (-not $line -or $line.StartsWith("#")) { continue }
        $parts = $line.Split("=", 2)
        if ($parts.Count -eq 2) {
            $script:DeliveryEnv[$parts[0].Trim()] = $parts[1].Trim().Trim('"').Trim("'")
        }
    }
}

function Get-DeliveryValue {
    param([string]$Name, [string]$Default = $null)
    if ($script:DeliveryEnv.ContainsKey($Name)) { return $script:DeliveryEnv[$Name] }
    if (Test-Path "Env:$Name") { return (Get-Item "Env:$Name").Value }
    return $Default
}

function Get-PythonCommand {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) { return @{ Path = $python.Source; PrefixArgs = @() } }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { return @{ Path = $py.Source; PrefixArgs = @("-3") } }
    throw "未找到 Python 3。"
}

function Get-DockerCliPath {
    $preferred = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    if (Test-Path $preferred) { return $preferred }
    $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
    if ($dockerCmd) { return $dockerCmd.Source }
    throw "未找到 Docker CLI。"
}

function Assert-DockerReady {
    $serverVersion = & (Get-DockerCliPath) version --format "{{.Server.Version}}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        throw "Docker Desktop Linux 引擎未就绪。"
    }
}

Import-DeliveryEnv -Path $EnvFile
Assert-DockerReady

$port = Get-DeliveryValue -Name "LABEL_STUDIO_PORT" -Default "8080"
$email = Get-DeliveryValue -Name "LOCAL_BOOTSTRAP_EMAIL" -Default "admin@localhost"
$password = Get-DeliveryValue -Name "LOCAL_BOOTSTRAP_PASSWORD" -Default "ChangeMe123!"

$argsList = @(
    "$RepoRoot\scripts\import_real_samples_project.py",
    "--sample-dir", $SampleDir,
    "--project-id", "$ProjectId",
    "--count", "$Count",
    "--workbench-url", "http://127.0.0.1:$port/",
    "--email", $email,
    "--password", $password
)
if ($ClearProject) { $argsList += "--clear-project" }
if ($Output) { $argsList += @("--output", $Output) }

$python = Get-PythonCommand
& $python.Path @($python.PrefixArgs + $argsList)
