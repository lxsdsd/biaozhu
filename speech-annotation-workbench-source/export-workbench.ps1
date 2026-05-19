param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,
    [string]$OutputPath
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

Assert-DockerReady

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$exportDir = Join-Path $RepoRoot "artifacts\exports"
$runtimeExportDir = Join-Path $RepoRoot "var\label-studio-data\export\workbench"
New-Item -ItemType Directory -Force -Path $exportDir | Out-Null
if (-not $OutputPath) {
    $OutputPath = Join-Path $exportDir "project-$ProjectId-$timestamp.json"
}

$fileName = Split-Path -Leaf $OutputPath
$containerPath = "/label-studio/data/export/workbench/$fileName"
$runtimeOutputPath = Join-Path $runtimeExportDir $fileName

if (Test-Path $EnvFile) {
    & (Get-DockerCliPath) compose --env-file $EnvFile -f $ComposeFile exec -T app sh -lc "mkdir -p /label-studio/data/export/workbench && label-studio export $ProjectId JSON --export-path $containerPath" | Out-Host
} else {
    & (Get-DockerCliPath) compose -f $ComposeFile exec -T app sh -lc "mkdir -p /label-studio/data/export/workbench && label-studio export $ProjectId JSON --export-path $containerPath" | Out-Host
}

if (-not (Test-Path $runtimeOutputPath)) {
    throw "导出完成，但未在宿主机发现导出文件: $runtimeOutputPath"
}

if ((Resolve-Path $runtimeOutputPath).Path -ne [System.IO.Path]::GetFullPath($OutputPath)) {
    Copy-Item -Force $runtimeOutputPath $OutputPath
}

Write-Host "项目导出完成: $OutputPath"
