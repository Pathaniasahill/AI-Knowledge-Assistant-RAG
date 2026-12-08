[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$rootEnv = Join-Path $projectRoot '.env'

function New-LocalSecret {
    $bytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $generator.GetBytes($bytes) } finally { $generator.Dispose() }
    return -join ($bytes | ForEach-Object { $_.ToString('x2') })
}

# Never replace existing configuration or print generated secrets.
if (-not (Test-Path -LiteralPath $rootEnv)) {
    $content = [System.IO.File]::ReadAllText((Join-Path $projectRoot '.env.example'))
    foreach ($key in @('POSTGRES_PASSWORD', 'MINIO_SECRET_KEY', 'JWT_SECRET_KEY')) {
        $secret = New-LocalSecret
        $content = [regex]::Replace($content, "(?m)^${key}=.*$", "${key}=$secret")
    }
    [System.IO.File]::WriteAllText($rootEnv, $content)
    Write-Output 'Created root .env with random local secrets.'
} else {
    Write-Output 'Preserved existing root .env.'
}

$values = @{}
foreach ($line in [System.IO.File]::ReadAllLines($rootEnv)) {
    if ($line -match '^([A-Z_]+)=(.*)$') { $values[$matches[1]] = $matches[2].TrimEnd("`r") }
}
$backendEnv = Join-Path $projectRoot 'backend\.env'
if (-not (Test-Path -LiteralPath $backendEnv)) {
    $content = [System.IO.File]::ReadAllText((Join-Path $projectRoot 'backend\.env.example'))
    $databaseUrl = 'postgresql+psycopg://{0}:{1}@127.0.0.1:{2}/{3}' -f $values.POSTGRES_USER, $values.POSTGRES_PASSWORD, $values.POSTGRES_PORT, $values.POSTGRES_DB
    $overrides = @{
        DATABASE_URL = $databaseUrl
        REDIS_URL = "redis://127.0.0.1:$($values.REDIS_PORT)/0"
        CELERY_BROKER_URL = "redis://127.0.0.1:$($values.REDIS_PORT)/1"
        QDRANT_URL = "http://localhost:$($values.QDRANT_HTTP_PORT)"
        MINIO_ENDPOINT = "localhost:$($values.MINIO_API_PORT)"
        FRONTEND_URL = "http://localhost:$($values.FRONTEND_PORT)"
        BACKEND_URL = "http://localhost:$($values.BACKEND_PORT)"
    }
    foreach ($key in @('MINIO_ACCESS_KEY', 'MINIO_SECRET_KEY', 'MINIO_BUCKET_NAME', 'JWT_SECRET_KEY', 'QDRANT_API_KEY', 'OPENAI_API_KEY', 'LLM_MODEL', 'EMBEDDING_MODEL', 'EMBEDDING_DIMENSIONS')) {
        $overrides[$key] = $values[$key]
    }
    foreach ($key in $overrides.Keys) {
        $content = [regex]::Replace($content, "(?m)^${key}=.*$", "${key}=$($overrides[$key])")
    }
    [System.IO.File]::WriteAllText($backendEnv, $content)
    Write-Output 'Created backend .env with host service URLs.'
} else {
    Write-Output 'Preserved existing backend .env.'
}

$frontendEnv = Join-Path $projectRoot 'frontend\.env.local'
if (-not (Test-Path -LiteralPath $frontendEnv)) {
    [System.IO.File]::WriteAllText($frontendEnv, "BACKEND_INTERNAL_URL=http://localhost:$($values.BACKEND_PORT)`n")
    Write-Output 'Created frontend .env.local.'
} else {
    Write-Output 'Preserved existing frontend .env.local.'
}
