$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$ComposeFile = Join-Path $RepoRoot "docker-compose.yml"
$RuntimeDir = Join-Path $RepoRoot "var\\label-studio-data"

if (Test-Path $EnvFile) {
    docker compose --env-file $EnvFile -f $ComposeFile down --remove-orphans --volumes
} else {
    docker compose -f $ComposeFile down --remove-orphans --volumes
}

if (Test-Path $RuntimeDir) {
    Remove-Item -Recurse -Force $RuntimeDir
}

New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null
Write-Host "Speech Annotation Workbench runtime data has been reset."
