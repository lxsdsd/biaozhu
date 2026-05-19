param(
    [string]$ProjectId,
    [string]$ExportJson,
    [string]$Version,
    [switch]$DownloadRemote
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$ComposeFile = Join-Path $RepoRoot "docker-compose.yml"

function Get-DockerCliPath {
    $preferred = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    if (Test-Path $preferred) { return $preferred }
    $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
    if ($dockerCmd) { return $dockerCmd.Source }
    throw "未找到 Docker CLI。请先安装并启动 Docker Desktop。"
}

function Assert-DockerReady {
    $serverVersion = & (Get-DockerCliPath) version --format "{{.Server.Version}}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        throw "Docker Desktop Linux 引擎未就绪。请先确认 Docker Desktop 显示 Running。"
    }
}

if (-not $ProjectId -and -not $ExportJson) {
    throw "请提供 -ProjectId 或 -ExportJson。"
}

Assert-DockerReady

if (-not $Version) {
    $Version = "adapt-" + (Get-Date -Format "yyyyMMdd-HHmmss")
}

if (-not $ExportJson) {
    $ExportDir = Join-Path $RepoRoot "artifacts\exports"
    New-Item -ItemType Directory -Force -Path $ExportDir | Out-Null
    $ExportJson = Join-Path $ExportDir "project-$ProjectId-$Version.json"
    & powershell -ExecutionPolicy Bypass -File (Join-Path $RepoRoot "export-workbench.ps1") -ProjectId $ProjectId -OutputPath $ExportJson
}

if (-not (Test-Path $ExportJson)) {
    throw "导出 JSON 不存在: $ExportJson"
}

$LogsDir = Join-Path $RepoRoot "artifacts\logs"
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null
$LogPath = Join-Path $LogsDir "$Version.log"
$RemoteFlag = if ($DownloadRemote) { "--download-remote" } else { "" }

$dockerArgs = @(
    "run", "--rm",
    "-v", "${RepoRoot}:/workspace",
    "-w", "/workspace",
    "--entrypoint", "python3",
    "asr-module:latest",
    "/workspace/scripts/build_training_artifacts.py",
    "--export-json", "/workspace/" + $ExportJson.Substring($RepoRoot.Length + 1).Replace("\", "/"),
    "--repo-root", "/workspace",
    "--version", $Version,
    "--apply-current"
)
if ($RemoteFlag) { $dockerArgs += $RemoteFlag }

& (Get-DockerCliPath) @dockerArgs | Tee-Object -FilePath $LogPath

if (Test-Path $EnvFile) {
    & (Get-DockerCliPath) compose --env-file $EnvFile -f $ComposeFile restart ml-backend | Out-Host
} else {
    & (Get-DockerCliPath) compose -f $ComposeFile restart ml-backend | Out-Host
}

Write-Host "训练/适配产物已生成:"
Write-Host "  数据集: $(Join-Path $RepoRoot "artifacts\datasets\$Version")"
Write-Host "  模型适配包: $(Join-Path $RepoRoot "artifacts\models\$Version")"
Write-Host "  当前启用版本: $(Join-Path $RepoRoot "artifacts\models\current")"
Write-Host "  日志: $LogPath"
