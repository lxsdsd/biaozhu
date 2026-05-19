param(
    [Parameter(Mandatory = $true)]
    [string]$SampleDir,
    [int]$DurationSeconds = 300,
    [int]$Concurrency = 2,
    [int]$SampleCount = 5,
    [int]$SummaryWindowSeconds = 60,
    [string]$Output = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir

function Get-DockerCliPath {
    $preferred = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    if (Test-Path $preferred) { return $preferred }
    $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
    if ($dockerCmd) { return $dockerCmd.Source }
    throw "未找到 Docker CLI。请先安装并启动 Docker Desktop。"
}

function Get-PythonCommand {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        return @{
            Path = $python.Source
            PrefixArgs = @()
        }
    }

    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        return @{
            Path = $py.Source
            PrefixArgs = @("-3")
        }
    }

    throw "未找到 Python 3。请先安装 Python 3。"
}

function Assert-DockerReady {
    $serverVersion = & (Get-DockerCliPath) version --format "{{.Server.Version}}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        throw "Docker Desktop Linux 引擎未就绪。请先确认 Docker Desktop 显示 Running。"
    }
}

Assert-DockerReady

$argsList = @(
    "$RepoRoot\scripts\endurance_real_samples.py",
    "--sample-dir", $SampleDir,
    "--duration-seconds", "$DurationSeconds",
    "--concurrency", "$Concurrency",
    "--sample-count", "$SampleCount",
    "--summary-window-seconds", "$SummaryWindowSeconds"
)
if ($Output) { $argsList += @("--output", $Output) }

$python = Get-PythonCommand
& $python.Path @($python.PrefixArgs + $argsList)
