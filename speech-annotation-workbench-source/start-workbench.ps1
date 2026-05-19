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

function Get-Port {
    $port = Get-DeliveryValue -Name "LABEL_STUDIO_PORT"
    if ($port) { return $port }
    return "8080"
}

function Resolve-ImageArchive {
    param([string]$Requested)

    $candidates = @()
    if ($Requested) { $candidates += $Requested }
    $configuredArchive = Get-DeliveryValue -Name "WORKBENCH_IMAGE_ARCHIVE"
    if ($configuredArchive) { $candidates += $configuredArchive }
    $defaultArchiveName = Get-DeliveryValue -Name "DEFAULT_IMAGE_ARCHIVE_NAME" -Default "workbench-images.tar"
    $candidates += (Join-Path $RepoRoot "images\$defaultArchiveName")
    $candidates += (Join-Path $RepoRoot "release\$defaultArchiveName")

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return [System.IO.Path]::GetFullPath($candidate)
        }
    }

    return $null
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

    throw "Docker CLI was not found. Install and start Docker Desktop first."
}

function Assert-DockerReady {
    $dockerVersionFormat = '{{.Server.Version}}'
    $serverVersion = & (Get-DockerCliPath) version --format $dockerVersionFormat 2>&1
    if ($LASTEXITCODE -ne 0 -or -not (($serverVersion | Out-String).Trim())) {
        $message = ($serverVersion | Out-String).Trim()
        if (-not $message) {
            $message = "docker version check failed."
        }
        throw "Docker Desktop Linux engine is not ready. Ensure Docker Desktop is Running, then retry. Raw error: $message"
    }
}

function Get-ComposeImageName {
    param(
        [string]$ComposePath,
        [string]$Key
    )

    $pattern = '^\s*' + [regex]::Escape($Key) + ':\s*&[^\s]+\s+"([^"]+)"'
    $line = Get-Content $ComposePath | Where-Object { $_ -match $pattern } | Select-Object -First 1
    if (-not $line) {
        throw "Failed to resolve image name for '$Key' from $ComposePath"
    }

    $match = [regex]::Match($line, $pattern)
    if (-not $match.Success) {
        throw "Failed to parse image name for '$Key' from line: $line"
    }

    return $match.Groups[1].Value
}

function Test-DockerImage {
    param([string]$ImageName)

    & (Get-DockerCliPath) image inspect $ImageName *> $null
    return ($LASTEXITCODE -eq 0)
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

    $dockerInspectFormat = '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}'
    $status = & (Get-DockerCliPath) inspect --format $dockerInspectFormat $containerId 2>$null
    $value = ($status | Out-String).Trim()
    if (-not $value) {
        return "unknown"
    }
    return $value
}

function Wait-ServiceHealthy {
    param(
        [string]$ServiceName,
        [int]$Attempts = 180,
        [int]$SleepSeconds = 2
    )

    for ($i = 1; $i -le $Attempts; $i++) {
        $status = Get-ServiceHealthStatus -ServiceName $ServiceName
        if ($status -eq "healthy") {
            return
        }
        Write-Host "Waiting for $ServiceName ($i/$Attempts), current status: $status"
        Start-Sleep -Seconds $SleepSeconds
    }

    throw "$ServiceName did not become healthy in time."
}

function Ensure-RequiredImages {
    param([string[]]$ImageNames)

    $defaultArchiveName = Get-DeliveryValue -Name "DEFAULT_IMAGE_ARCHIVE_NAME" -Default "workbench-images.tar"

    $missing = @($ImageNames | Where-Object { -not (Test-DockerImage $_) })
    if ($missing.Count -eq 0) {
        return
    }

    $archive = Resolve-ImageArchive
    if ($archive) {
        Write-Host "Importing delivery image archive: $archive"
        & (Get-DockerCliPath) load -i $archive | Out-Host
        $missing = @($ImageNames | Where-Object { -not (Test-DockerImage $_) })
    }

    if ($missing.Count -gt 0) {
        throw "Missing required images: $($missing -join ', '). Put $defaultArchiveName under .\\images\\ for one-click startup, or run .\\bootstrap-workbench.ps1 first."
    }
}

Import-DeliveryEnv -Path $EnvFile

$Port = Get-Port
$WorkbenchUrl = "http://127.0.0.1:$Port/"
$LabelStudioImageName = Get-ComposeImageName -ComposePath $ComposeFile -Key "label_studio_image"
$MlBackendImageName = Get-ComposeImageName -ComposePath $ComposeFile -Key "ml_backend_image"

Assert-DockerReady
Ensure-RequiredImages -ImageNames @("asr-module:latest", $LabelStudioImageName, $MlBackendImageName, "postgres:16")

if (Test-Path $EnvFile) {
    & (Get-DockerCliPath) compose --env-file $EnvFile -f $ComposeFile up -d --remove-orphans --no-build | Out-Host
} else {
    & (Get-DockerCliPath) compose -f $ComposeFile up -d --remove-orphans --no-build | Out-Host
}

for ($i = 1; $i -le 60; $i++) {
    try {
        Invoke-WebRequest -UseBasicParsing -Uri ($WorkbenchUrl + "nginx_health") -TimeoutSec 5 | Out-Null
        Start-Process $WorkbenchUrl
        Write-Host "Speech Annotation Workbench started: $WorkbenchUrl"
        $mlStatus = Get-ServiceHealthStatus -ServiceName "ml-backend"
        if ($mlStatus -ne "healthy") {
            Write-Host "ml-backend is still warming up in the background. Current status: $mlStatus"
        }
        exit 0
    } catch {
        Start-Sleep -Seconds 2
    }
}

throw "Containers started, but the HTTP health check still failed: $WorkbenchUrl"
