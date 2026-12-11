[CmdletBinding()]
param(
    [string]$Project='FormuLab',
    [string]$Repo='Sekiph82/FormuLab',
    [ValidateRange(1024,65535)][int]$Port=8792,
    [string]$Workspace=(Join-Path $env:USERPROFILE 'Desktop\FormuLab'),
    [string]$Text='FormuLab: projenin şu anki durumunu özetle.',
    [string]$IssueUrl='',
    [string]$JobId=''
)
# MAS-010 live run, owner-approved for Sekiph82/FormuLab only: one Issue, one channel job.
if ($Repo -cne 'Sekiph82/FormuLab') { throw 'MAS-010 approval covers only Sekiph82/FormuLab.' }
$ErrorActionPreference='Stop'
$Backend=Split-Path $PSScriptRoot -Parent
$Py=(Get-Command py -ErrorAction Stop).Source
$Claude=(Get-Command claude -ErrorAction Stop).Source
$Node=(Get-Command node.exe -ErrorAction Stop).Source
if (!(Test-Path -LiteralPath $Workspace)) { throw "Workspace not found: $Workspace" }
if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'node_modules\@modelcontextprotocol\sdk'))) {
    throw 'Run npm ci --ignore-scripts in Backend\ClaudeChannel first.'
}
$auth = (& $Claude auth status | Out-String) | ConvertFrom-Json
if ($auth.loggedIn -ne $true -or $auth.authMethod -ne 'claude.ai') { throw 'Claude Code subscription login required in this shell.' }

$prevGh=$env:MASAL_GITHUB_TOKEN
if ($IssueUrl) {
    # Resend an existing Issue to the channel: no GitHub token, no new Issue.
    if ($IssueUrl -cnotmatch '^https://github\.com/Sekiph82/FormuLab/issues/[1-9][0-9]*$') { throw 'Only a Sekiph82/FormuLab Issue URL is allowed.' }
    if ($JobId -cnotmatch '^[0-9a-f]{32}$') { throw 'Give the -JobId written in that Issue body (masal-job).' }
    $jobId=$JobId
} else {
    if (-not $env:MASAL_GITHUB_TOKEN) {
        $secure=Read-Host -AsSecureString 'MASAL GitHub token (yalniz FormuLab, Issues: Read and write)'
        $env:MASAL_GITHUB_TOKEN=[Net.NetworkCredential]::new('', $secure).Password
    }
    $jobId=[Guid]::NewGuid().ToString('N')
}
$common=@('--project',$Project,'--repo',$Repo,'--port',$Port,'--text',$Text,'--job-id',$jobId)
if ($IssueUrl) { $common+=@('--issue-url',$IssueUrl) }
Push-Location $Backend
try { & $Py -3 live_channel_issue.py preview @common } finally { Pop-Location }
Write-Host ''
if ($IssueUrl) {
    if ((Read-Host "Mevcut $IssueUrl kanala yeniden gonderilecek (yeni Issue yok). Onay icin gonder yazin") -cne 'gonder') {
        Write-Host 'Iptal: kanala gonderilmedi.'; return
    }
} else {
    Write-Host "UYARI: $Repo herkese acik. Bu Issue'yu herkes gorebilir." -ForegroundColor Yellow
    if ((Read-Host 'Tek Issue acmak ve Claude kanalina gondermek icin baslat yazin') -cne 'baslat') {
        $env:MASAL_GITHUB_TOKEN=$prevGh; Write-Host 'Iptal: Issue acilmadi.'; return
    }
}

$ConfigDir=Join-Path ([IO.Path]::GetTempPath()) ('masal-live-'+[Guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $ConfigDir
$config=Join-Path $ConfigDir 'channels.json'
@{mcpServers=@{masal=@{command=$Node; args=@((Join-Path $PSScriptRoot 'channel.mjs'))}}}|ConvertTo-Json -Depth 6 |
  ForEach-Object { [IO.File]::WriteAllText($config,$_,(New-Object Text.UTF8Encoding($false))) }
$prevToken=$env:MASAL_CLAUDE_CHANNEL_TOKEN; $prevPort=$env:MASAL_CLAUDE_CHANNEL_PORT
$env:MASAL_CLAUDE_CHANNEL_TOKEN=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
$env:MASAL_CLAUDE_CHANNEL_PORT=[string]$Port
$runner=$null
try {
    $runner=Start-Job -ArgumentList $Backend,$Py,$common -ScriptBlock {
        param($Backend,$Py,$common)
        Set-Location $Backend
        & $Py -3 live_channel_issue.py run @common 2>&1
    }
    Write-Host 'FormuLab Claude oturumu MASAL kanaliyla aciliyor. Kanal uyarisini yalniz masal icin onaylayin.'
    Write-Host 'Claude report_masal ile yanit verince /exit yazin; sonuc burada yazdirilir.'
    Push-Location $Workspace
    try { & $Claude --mcp-config $config --dangerously-load-development-channels server:masal }
    finally { Pop-Location }
    $null=Wait-Job $runner -Timeout 15
    Receive-Job $runner
    if ($runner.State -ne 'Completed') { Write-Host 'Sonuc dogrulanmadan oturum kapandi.' }
} finally {
    if ($runner) { Stop-Job $runner -ErrorAction SilentlyContinue; Remove-Job $runner -Force -ErrorAction SilentlyContinue }
    $env:MASAL_CLAUDE_CHANNEL_TOKEN=$prevToken; $env:MASAL_CLAUDE_CHANNEL_PORT=$prevPort; $env:MASAL_GITHUB_TOKEN=$prevGh
    Remove-Item -LiteralPath $config -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $ConfigDir -ErrorAction SilentlyContinue
}
