[CmdletBinding()]
param([string]$DevKitPath = (Join-Path $env:LOCALAPPDATA 'MasalAI\siwc-devkit'), [switch]$SignIn, [switch]$Verify)
$ErrorActionPreference='Stop'
$commit='0a36fefeb913055c8c7a1a29b63d82b96b2e841a'
$Node=(Get-Command node.exe -ErrorAction Stop).Source
$NodeVersion=& $Node --version
$Major=[int]($NodeVersion.TrimStart('v').Split('.')[0])
$Minor=[int]($NodeVersion.TrimStart('v').Split('.')[1])
if ($Major -lt 22 -or ($Major -eq 22 -and $Minor -lt 12)) { throw 'Node.js 22.12 or newer is required.' }
if (-not (Test-Path -LiteralPath (Join-Path $DevKitPath '.git'))) {
    if (Test-Path -LiteralPath $DevKitPath) { throw 'The DevKit path already contains unrelated files.' }
    $null=New-Item -ItemType Directory -Force (Split-Path $DevKitPath)
    & git clone 'https://github.com/openai/sign-in-with-chatgpt-devkit.git' $DevKitPath
    if ($LASTEXITCODE) { throw 'Official OpenAI DevKit clone failed.' }
}
Push-Location -LiteralPath $DevKitPath
try {
    $origin=& git remote get-url origin
    if ($origin -ne 'https://github.com/openai/sign-in-with-chatgpt-devkit.git') { throw 'Unexpected DevKit Git remote.' }
    $actual=& git rev-parse HEAD
    if ($actual -ne $commit) {
        & git checkout --detach $commit
        if ($LASTEXITCODE) { throw 'Could not check out the pinned official DevKit revision.' }
    }
    if ($actual -ne $commit -or -not (Test-Path -LiteralPath 'packages\local\dist\index.js')) {
        & npm.cmd ci
        if ($LASTEXITCODE) { throw 'Could not install official DevKit dependencies.' }
        & npm.cmd run build -w '@siwc/local'
        if ($LASTEXITCODE) { throw 'Could not prepare the local DevKit module.' }
    }
} finally { Pop-Location }
$env:MASAL_SIWC_DEVKIT=(Resolve-Path -LiteralPath $DevKitPath).Path
$bridge=Join-Path $PSScriptRoot 'bridge.mjs'
if ($SignIn) {
    & $Node $bridge signin
    if ($LASTEXITCODE) { throw 'ChatGPT plan sharing was not confirmed.' }
}
if ($Verify) {
    $status=(& $Node $bridge status | Out-String)|ConvertFrom-Json
    if (!$status.connected -or !$status.sharing) { throw 'Sign in and allow MASAL AI to use your ChatGPT plan first.' }
    # This sends one harmless synthetic prompt, no user or project data.
    $inputJson='{"user":"Say the test code MASAL-GPT-OK exactly, in the text field.","history":[]}'
    $resultRaw=($inputJson | & $Node $bridge ask | Out-String)
    if ($LASTEXITCODE) { throw 'ChatGPT plan request failed. No API key fallback was used.' }
    $result=$resultRaw|ConvertFrom-Json
    if ($result.result -notmatch 'MASAL-GPT-OK') { throw 'ChatGPT responded, but the test code did not match.' }
    'MASAL-GPT-OK: Plan sharing and the first model response are verified.'
}
