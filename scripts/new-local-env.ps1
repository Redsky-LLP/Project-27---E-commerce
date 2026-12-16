[CmdletBinding()]
param(
    [string]$Path = (Join-Path $PSScriptRoot "..\.env")
)

$ErrorActionPreference = "Stop"
$target = [System.IO.Path]::GetFullPath($Path)
if (Test-Path -LiteralPath $target) {
    throw "Refusing to overwrite existing environment file: $target"
}

function New-RandomSecret([int]$ByteCount) {
    $bytes = [byte[]]::new($ByteCount)
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($bytes)
    }
    finally {
        $generator.Dispose()
    }
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

$lines = @(
    "DB_ADMIN_PASSWORD=$(New-RandomSecret 32)"
    "DB_MIGRATOR_PASSWORD=$(New-RandomSecret 32)"
    "DB_APP_PASSWORD=$(New-RandomSecret 32)"
    "DB_TEST_PASSWORD=$(New-RandomSecret 32)"
    "DJANGO_SECRET_KEY=$(New-RandomSecret 54)"
    "APP_PORT=8000"
)

[System.IO.File]::WriteAllLines(
    $target,
    $lines,
    [System.Text.UTF8Encoding]::new($false)
)
Write-Output "Created local environment file at $target (values not displayed)."
