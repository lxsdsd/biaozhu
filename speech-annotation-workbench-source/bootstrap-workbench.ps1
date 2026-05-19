$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$ComposeFile = Join-Path $RepoRoot "docker-compose.yml"
$script:DeliveryEnv = @{}
$DefaultModelTarName = "asr_voice_recognition_new.tar"
$LegacyModelTarName = "asr_voice_recognition_v2.tar"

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

function Resolve-ModelTar {
    param([string]$Requested)

    $candidates = @()
    if ($Requested) { $candidates += $Requested }
    $configuredModelTar = Get-DeliveryValue -Name "ASR_MODEL_TAR"
    if ($configuredModelTar) { $candidates += $configuredModelTar }
    $candidates += (Join-Path $RepoRoot "models\\$DefaultModelTarName")
    $candidates += (Join-Path $RepoRoot "models\\$LegacyModelTarName")
    $candidates += (Join-Path (Split-Path -Parent $RepoRoot) $DefaultModelTarName)
    $candidates += (Join-Path (Split-Path -Parent $RepoRoot) $LegacyModelTarName)

    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            return [System.IO.Path]::GetFullPath($candidate)
        }
    }

    throw "未找到模型 tar。请设置 ASR_MODEL_TAR，或将 $DefaultModelTarName / $LegacyModelTarName 放到 .\\models\\ 下。"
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

function Test-DockerImage {
    param([string]$ImageName)

    & (Get-DockerCliPath) image inspect $ImageName *> $null
    return ($LASTEXITCODE -eq 0)
}

function Ensure-RequiredImages {
    param([string[]]$ImageNames)

    $missing = @($ImageNames | Where-Object { -not (Test-DockerImage $_) })
    if ($missing.Count -eq 0) {
        return $true
    }

    $archive = Resolve-ImageArchive
    if ($archive) {
        Write-Host "正在导入交付镜像归档: $archive"
        & (Get-DockerCliPath) load -i $archive | Out-Host
        $missing = @($ImageNames | Where-Object { -not (Test-DockerImage $_) })
    }

    return ($missing.Count -eq 0)
}

Import-DeliveryEnv -Path $EnvFile

$ModelTar = Resolve-ModelTar -Requested $args[0]
$LabelStudioImageName = Get-ComposeImageName -ComposePath $ComposeFile -Key "label_studio_image"
$MlBackendImageName = Get-ComposeImageName -ComposePath $ComposeFile -Key "ml_backend_image"
$RequiredImages = @("asr-module:latest", $LabelStudioImageName, $MlBackendImageName, "postgres:16")

Assert-DockerReady
if (Ensure-RequiredImages -ImageNames $RequiredImages) {
Write-Host "交付镜像已就绪。现在可以直接双击 start-workbench.bat 启动。"
    exit 0
}

Write-Host "未发现交付镜像归档，将进入首次初始化。此过程会导入模型 tar 并构建镜像。"
Write-Host "首次初始化耗时较长，并会占用较多 CPU、内存、磁盘和网络资源。"

& (Get-DockerCliPath) load -i $ModelTar | Out-Host
& (Get-DockerCliPath) build -t $LabelStudioImageName $RepoRoot | Out-Host
& (Get-DockerCliPath) build -t $MlBackendImageName (Join-Path $RepoRoot "tools\\label-studio-asr-backend") | Out-Host

Write-Host "首次初始化完成。现在可以直接双击 start-workbench.bat 启动。"
