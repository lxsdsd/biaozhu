$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$ComposeFile = Join-Path $RepoRoot "docker-compose.yml"
$script:DeliveryEnv = @{}

function Import-DeliveryEnv {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        return
    }

    $utf8 = [System.Text.UTF8Encoding]::new($false)
    foreach ($lineRaw in [System.IO.File]::ReadAllLines($Path, $utf8)) {
        $line = $lineRaw.Trim()
        if (-not $line -or $line.StartsWith("#")) {
            continue
        }

        $parts = $line.Split("=", 2)
        if ($parts.Count -eq 2) {
            $name = $parts[0].Trim()
            $value = $parts[1].Trim()
            if ($value.Length -ge 2) {
                if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
                    $value = $value.Substring(1, $value.Length - 2)
                }
            }
            $script:DeliveryEnv[$name] = $value
        }
    }
}

function Get-DeliveryValue {
    param(
        [string]$Name,
        [string]$Default = $null
    )

    if ($script:DeliveryEnv.ContainsKey($Name)) {
        return $script:DeliveryEnv[$Name]
    }

    if (Test-Path "Env:$Name") {
        return (Get-Item "Env:$Name").Value
    }

    return $Default
}

function Get-DockerCliPath {
    if ($script:DockerCliPath) {
        return $script:DockerCliPath
    }

    $preferred = "C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    if (Test-Path $preferred) {
        $script:DockerCliPath = $preferred
        return $script:DockerCliPath
    }

    $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
    if ($dockerCmd) {
        $script:DockerCliPath = $dockerCmd.Source
        return $script:DockerCliPath
    }

    throw "未找到 Docker CLI。请先安装并启动 Docker Desktop。"
}

function Assert-DockerReady {
    $serverVersion = & (Get-DockerCliPath) version --format "{{.Server.Version}}" 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        $message = ($serverVersion | Out-String).Trim()
        if (-not $message) {
            $message = "docker version check failed."
        }
        throw "Docker Desktop Linux 引擎未就绪。请先确认 Docker Desktop 显示 Running，再重试。原始错误: $message"
    }
}

function Get-ServiceContainerId {
    param([string]$ServiceName)

    if (Test-Path $EnvFile) {
        $id = & (Get-DockerCliPath) compose --env-file $EnvFile -f $ComposeFile ps -q $ServiceName
    } else {
        $id = & (Get-DockerCliPath) compose -f $ComposeFile ps -q $ServiceName
    }

    return (($id | Out-String).Trim())
}

function Get-ServiceHealthStatus {
    param([string]$ServiceName)

    $containerId = Get-ServiceContainerId -ServiceName $ServiceName
    if (-not $containerId) {
        return "missing"
    }

    $status = & (Get-DockerCliPath) inspect --format "{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}" $containerId 2>$null
    $value = ($status | Out-String).Trim()
    if (-not $value) {
        return "unknown"
    }
    return $value
}

Import-DeliveryEnv -Path $EnvFile

$Port = Get-DeliveryValue -Name "LABEL_STUDIO_PORT" -Default "8080"
$WorkbenchUrl = "http://127.0.0.1:$Port/"

Assert-DockerReady

if (Test-Path $EnvFile) {
    & (Get-DockerCliPath) compose --env-file $EnvFile -f $ComposeFile ps
} else {
    & (Get-DockerCliPath) compose -f $ComposeFile ps
}

Invoke-WebRequest -UseBasicParsing -Uri ($WorkbenchUrl + "nginx_health") -TimeoutSec 5 | Out-Null
Invoke-WebRequest -UseBasicParsing -Uri ($WorkbenchUrl + "health/") -TimeoutSec 5 | Out-Null

$backendStatus = Get-ServiceHealthStatus -ServiceName "ml-backend"
if ($backendStatus -ne "healthy") {
    throw "ML Backend 未就绪，当前状态: $backendStatus"
}

Write-Host "语音标注工具健康检查通过: $WorkbenchUrl"
