[CmdletBinding()]
param([string]$DevKitPath = (Join-Path $env:LOCALAPPDATA 'MasalAI\siwc-devkit'), [switch]$SignIn)
$ErrorActionPreference = 'Stop'
$commit = '0a36fefeb913055c8c7a1a29b63d82b96b2e841a'
if (-not (Test-Path (Join-Path $DevKitPath '.git'))) {
    if (Test-Path $DevKitPath) { throw 'DevKit konumu zaten dolu.' }
    $null = New-Item -ItemType Directory -Force (Split-Path $DevKitPath)
    git clone https://github.com/openai/sign-in-with-chatgpt-devkit.git $DevKitPath
    if ($LASTEXITCODE -ne 0) { throw 'Resmî DevKit alınamadı.' }
}
Push-Location $DevKitPath
try {
    $origin = git remote get-url origin
    if ($origin -ne 'https://github.com/openai/sign-in-with-chatgpt-devkit.git') { throw 'DevKit kaynağı beklenen resmî repo değil.' }
    git checkout --detach $commit
    if ($LASTEXITCODE -ne 0) { throw 'Doğrulanan DevKit revizyonuna geçilemedi.' }
    npm ci
    if ($LASTEXITCODE -ne 0) { throw 'DevKit bağımlılıkları kurulamadı.' }
    npm run build -w '@siwc/local'
    if ($LASTEXITCODE -ne 0) { throw 'DevKit yerel modülü hazırlanamadı.' }
} finally { Pop-Location }
$env:MASAL_SIWC_DEVKIT = (Resolve-Path $DevKitPath).Path
if ($SignIn) {
    node (Join-Path $PSScriptRoot 'bridge.mjs') signin
    if ($LASTEXITCODE -ne 0) { throw 'ChatGPT plan bağlantısı onaylanmadı.' }
} else {
    Write-Output 'Yerel DevKit hazır. Hesap bağlantısını başlatmak için -SignIn ekleyin.'
}
Write-Output 'Sunucuyu başlatmadan önce aynı PowerShell oturumunda MASAL_SIWC_DEVKIT yolunu ayarlayın.'
