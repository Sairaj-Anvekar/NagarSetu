$ErrorActionPreference = 'Stop'
$frontendPath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../frontend'))
$previousApiUrl = $env:VITE_API_BASE_URL
$previousMockMode = $env:VITE_USE_MOCK_API
Push-Location $frontendPath
try {
    $env:VITE_API_BASE_URL = '/api/v1'
    $env:VITE_USE_MOCK_API = 'false'
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw 'The demo frontend build failed.' }
} finally {
    $env:VITE_API_BASE_URL = $previousApiUrl
    $env:VITE_USE_MOCK_API = $previousMockMode
    Pop-Location
}
