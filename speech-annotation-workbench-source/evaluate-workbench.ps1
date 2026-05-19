param(
    [Parameter(Mandatory = $true)]
    [string]$Manifest,
    [string]$Version,
    [string]$HotwordsFile,
    [int]$Limit = 0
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

function Assert-DockerReady {
    $serverVersion = & (Get-DockerCliPath) version --format "{{.Server.Version}}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        throw "Docker Desktop Linux 引擎未就绪。请先确认 Docker Desktop 显示 Running。"
    }
}

Assert-DockerReady

if (-not (Test-Path $Manifest)) {
    throw "评测 manifest 不存在: $Manifest"
}

if (-not $Version) {
    $Version = "eval-" + (Get-Date -Format "yyyyMMdd-HHmmss")
}

$outputDir = Join-Path $RepoRoot "artifacts\evaluations"
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$outputPath = Join-Path $outputDir "$Version.json"

if (-not $HotwordsFile) {
    $defaultHotwords = Join-Path $RepoRoot "artifacts\models\current\hotwords.txt"
    if (Test-Path $defaultHotwords) {
        $HotwordsFile = $defaultHotwords
    }
}

$dockerArgs = @(
    "run", "--rm",
    "-v", "${RepoRoot}:/workspace",
    "-w", "/workspace",
    "--entrypoint", "python3",
    "asr-module:latest",
    "/workspace/scripts/evaluate_model.py",
    "--manifest", "/workspace/" + ([System.IO.Path]::GetFullPath($Manifest)).Substring($RepoRoot.Length + 1).Replace("\", "/"),
    "--output", "/workspace/" + $outputPath.Substring($RepoRoot.Length + 1).Replace("\", "/"),
    "--limit", "$Limit"
)
if ($HotwordsFile) {
    $dockerArgs += @("--hotwords-file", "/workspace/" + ([System.IO.Path]::GetFullPath($HotwordsFile)).Substring($RepoRoot.Length + 1).Replace("\", "/"))
}

& (Get-DockerCliPath) @dockerArgs | Out-Host
Write-Host "评测结果已生成: $outputPath"
