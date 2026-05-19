$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = $ScriptDir
$EnvFile = if ($env:WORKBENCH_ENV_FILE) { $env:WORKBENCH_ENV_FILE } else { Join-Path $RepoRoot ".env.delivery" }
$ComposeFile = Join-Path $RepoRoot "docker-compose.yml"

if (Test-Path $EnvFile) {
    docker compose --env-file $EnvFile -f $ComposeFile down --remove-orphans
} else {
    docker compose -f $ComposeFile down --remove-orphans
}
