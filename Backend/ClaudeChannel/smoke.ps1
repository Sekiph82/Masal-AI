[CmdletBinding()]
param([ValidateRange(1024,65535)][int]$Port=18791, [string]$IssueUrl='')
if ($IssueUrl -and $IssueUrl -cnotmatch '^https://github\.com/Sekiph82/(PackLab|Masal-AI)/issues/[1-9][0-9]*
$ErrorActionPreference='Stop'
# Use the exact Claude command and environment of the current PowerShell.
$Claude=(Get-Command claude -ErrorAction Stop).Source
if (-not $Claude) { throw 'Could not locate the active Claude Code executable.' }
$Node=(Get-Command node.exe -ErrorAction Stop).Source
$authRaw = (& $Claude auth status | Out-String)
$authExit = $LASTEXITCODE
try { $auth = $authRaw | ConvertFrom-Json }
catch { throw "Claude auth did not produce readable JSON (exit $authExit). Run claude auth status in this same window." }
if ($auth.loggedIn -ne $true -or $auth.authMethod -ne 'claude.ai') {
    throw "Expected subscription login from this shell. loggedIn=$($auth.loggedIn), authMethod=$($auth.authMethod), exit=$authExit. No test was sent."
}
$NodeVersion = & $Node --version
if ([int]($NodeVersion.TrimStart('v').Split('.')[0]) -lt 22) { throw 'Node.js 22 veya uzeri gerekiyor.' }
$channelPath=Join-Path $PSScriptRoot 'channel.mjs'
$ConfigDir=Join-Path ([IO.Path]::GetTempPath()) ('masal-channel-test-'+[Guid]::NewGuid().ToString('N'))
if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'node_modules\@modelcontextprotocol\sdk'))) {
    Push-Location $PSScriptRoot
    try { & npm.cmd ci --ignore-scripts --no-audit --no-fund; if ($LASTEXITCODE) { throw 'Yerel kanal bagimliliklari kurulamadi.' } }
    finally { Pop-Location }
}
$null=New-Item -ItemType Directory -Path $ConfigDir
$config=Join-Path $ConfigDir 'channels.json'
@{mcpServers=@{masal=@{command=$Node; args=@($channelPath)}}}|ConvertTo-Json -Depth 6 |
  ForEach-Object { [IO.File]::WriteAllText($config,$_ ,(New-Object Text.UTF8Encoding($false))) }
$token=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
$jobId=[Guid]::NewGuid().ToString('N')
$prevToken=$env:MASAL_CLAUDE_CHANNEL_TOKEN
$prevPort=$env:MASAL_CLAUDE_CHANNEL_PORT
$env:MASAL_CLAUDE_CHANNEL_TOKEN=$token
$env:MASAL_CLAUDE_CHANNEL_PORT=[string]$Port
$sender=$null
try {
    $sender=Start-Job -ArgumentList $Port,$token,$jobId,$IssueUrl -ScriptBlock {
        param($Port,$token,$jobId,$IssueUrl)
        $base="http://127.0.0.1:$Port/jobs"
        $headers=@{Authorization="Bearer $token"}
        $message='MASAL channel smoke test. Do not read or modify any files. Reply with the report_masal tool for this job and the text KANAL OK. Do not use other tools.'
        if ($IssueUrl) {
            $message="MASAL read-only issue test. Read only this public GitHub issue: $IssueUrl . Prefer gh issue view or a GitHub read-only tool, or fetch that URL. Find the exact code in its body beginning MASAL-ISSUE-. Call report_masal for this job with state done and only the exact code. Do not edit local files, create comments, commit, or build."
        }
        $body=@{id=$jobId;text=$message}|ConvertTo-Json -Compress
        $deadline=(Get-Date).AddMinutes(3)
        $sent=$false
        while (!$sent -and (Get-Date) -lt $deadline) {
            try {
                $res=Invoke-RestMethod -Method Post -Uri $base -Headers $headers -Body $body -ContentType 'application/json' -TimeoutSec 3 -ErrorAction Stop
                $sent=($res.accepted -eq $true -and $res.id -eq $jobId)
            } catch {}
            if (!$sent) { Start-Sleep -Seconds 2 }
        }
        while ($sent -and (Get-Date) -lt $deadline) {
            try {
                $res=Invoke-RestMethod -Method Get -Uri "$base/$jobId" -Headers $headers -TimeoutSec 3 -ErrorAction Stop
                if ($res.state -eq 'done' -and $IssueUrl -and $res.text -match 'MASAL-ISSUE-[0-9]{6}') {
                    "ISSUE TEST: $($Matches[0])"; return
                }
                if ($res.state -eq 'done' -and -not $IssueUrl -and $res.text -match 'KANAL OK') { 'KANAL OK: Claude kanaldan mesaji aldi ve MASAL kanalina yanit verdi.'; return }
            } catch {}
            Start-Sleep -Seconds 2
        }
        if ($sent) { 'Kanal teslimi kabul etti, ancak Claude yaniti dogrulanmadi.' }
        else { 'Kanal baglantisi dogrulanmadi.' }
    }
    Write-Host 'Bu oturum bos bir gecici klasorde aciliyor. Repo degisikligi, Issue acma veya derleme yok.'
    Write-Host 'Claude yerel kanal onayi sorarsa yalniz masal kanali icin onayla. /mcp ile baglantiyi kontrol et.'
    Write-Host 'Claude test mesajini cevaplayinca /exit yaz. Sonuc bu pencerede yazdirilir.'
    Push-Location $ConfigDir
    try { & $Claude --mcp-config $config --strict-mcp-config --dangerously-load-development-channels server:masal }
    finally { Pop-Location }
    $null=Wait-Job $sender -Timeout 10
    if ($sender.State -eq 'Completed') { Receive-Job $sender }
    else { Write-Host 'Test yaniti dogrulanmadan oturum kapandi.' }
} finally {
    if ($sender) { Stop-Job $sender -ErrorAction SilentlyContinue; Remove-Job $sender -Force -ErrorAction SilentlyContinue }
    $env:MASAL_CLAUDE_CHANNEL_TOKEN=$prevToken
    $env:MASAL_CLAUDE_CHANNEL_PORT=$prevPort
    Remove-Item -LiteralPath $config -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $ConfigDir -ErrorAction SilentlyContinue
}
) {
    throw 'Only the designated PackLab or Masal-AI GitHub issue URL is allowed for this read-only test.'
}
$ErrorActionPreference='Stop'
# Use the exact Claude command and environment of the current PowerShell.
$Claude=(Get-Command claude -ErrorAction Stop).Source
if (-not $Claude) { throw 'Could not locate the active Claude Code executable.' }
$Node=(Get-Command node.exe -ErrorAction Stop).Source
$authRaw = (& $Claude auth status | Out-String)
$authExit = $LASTEXITCODE
try { $auth = $authRaw | ConvertFrom-Json }
catch { throw "Claude auth did not produce readable JSON (exit $authExit). Run claude auth status in this same window." }
if ($auth.loggedIn -ne $true -or $auth.authMethod -ne 'claude.ai') {
    throw "Expected subscription login from this shell. loggedIn=$($auth.loggedIn), authMethod=$($auth.authMethod), exit=$authExit. No test was sent."
}
$NodeVersion = & $Node --version
if ([int]($NodeVersion.TrimStart('v').Split('.')[0]) -lt 22) { throw 'Node.js 22 veya uzeri gerekiyor.' }
$channelPath=Join-Path $PSScriptRoot 'channel.mjs'
$ConfigDir=Join-Path ([IO.Path]::GetTempPath()) ('masal-channel-test-'+[Guid]::NewGuid().ToString('N'))
if (!(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'node_modules\@modelcontextprotocol\sdk'))) {
    Push-Location $PSScriptRoot
    try { & npm.cmd ci --ignore-scripts --no-audit --no-fund; if ($LASTEXITCODE) { throw 'Yerel kanal bagimliliklari kurulamadi.' } }
    finally { Pop-Location }
}
$null=New-Item -ItemType Directory -Path $ConfigDir
$config=Join-Path $ConfigDir 'channels.json'
@{mcpServers=@{masal=@{command=$Node; args=@($channelPath)}}}|ConvertTo-Json -Depth 6 |
  ForEach-Object { [IO.File]::WriteAllText($config,$_ ,(New-Object Text.UTF8Encoding($false))) }
$token=[Guid]::NewGuid().ToString('N')+[Guid]::NewGuid().ToString('N')
$jobId=[Guid]::NewGuid().ToString('N')
$prevToken=$env:MASAL_CLAUDE_CHANNEL_TOKEN
$prevPort=$env:MASAL_CLAUDE_CHANNEL_PORT
$env:MASAL_CLAUDE_CHANNEL_TOKEN=$token
$env:MASAL_CLAUDE_CHANNEL_PORT=[string]$Port
$sender=$null
try {
    $sender=Start-Job -ArgumentList $Port,$token,$jobId -ScriptBlock {
        param($Port,$token,$jobId)
        $base="http://127.0.0.1:$Port/jobs"
        $headers=@{Authorization="Bearer $token"}
        $body=@{id=$jobId;text='MASAL channel smoke test. Do not read or modify any files. Reply with the report_masal tool for this job and the text KANAL OK. Do not use other tools.'}|ConvertTo-Json -Compress
        $deadline=(Get-Date).AddMinutes(3)
        $sent=$false
        while (!$sent -and (Get-Date) -lt $deadline) {
            try {
                $res=Invoke-RestMethod -Method Post -Uri $base -Headers $headers -Body $body -ContentType 'application/json' -TimeoutSec 3 -ErrorAction Stop
                $sent=($res.accepted -eq $true -and $res.id -eq $jobId)
            } catch {}
            if (!$sent) { Start-Sleep -Seconds 2 }
        }
        while ($sent -and (Get-Date) -lt $deadline) {
            try {
                $res=Invoke-RestMethod -Method Get -Uri "$base/$jobId" -Headers $headers -TimeoutSec 3 -ErrorAction Stop
                if ($res.state -eq 'done' -and $res.text -match 'KANAL OK') { 'KANAL OK: Claude kanaldan mesaji aldi ve MASAL kanalina yanit verdi.'; return }
            } catch {}
            Start-Sleep -Seconds 2
        }
        if ($sent) { 'Kanal teslimi kabul etti, ancak Claude yaniti dogrulanmadi.' }
        else { 'Kanal baglantisi dogrulanmadi.' }
    }
    Write-Host 'Bu oturum bos bir gecici klasorde aciliyor. Repo, Issue veya derleme yok.'
    Write-Host 'Claude yerel kanal onayi sorarsa yalniz masal kanali icin onayla. /mcp ile baglantiyi kontrol et.'
    Write-Host 'Claude test mesajini cevaplayinca /exit yaz. Sonuc bu pencerede yazdirilir.'
    Push-Location $ConfigDir
    try { & $Claude --mcp-config $config --strict-mcp-config --dangerously-load-development-channels server:masal }
    finally { Pop-Location }
    $null=Wait-Job $sender -Timeout 10
    if ($sender.State -eq 'Completed') { Receive-Job $sender }
    else { Write-Host 'Test yaniti dogrulanmadan oturum kapandi.' }
} finally {
    if ($sender) { Stop-Job $sender -ErrorAction SilentlyContinue; Remove-Job $sender -Force -ErrorAction SilentlyContinue }
    $env:MASAL_CLAUDE_CHANNEL_TOKEN=$prevToken
    $env:MASAL_CLAUDE_CHANNEL_PORT=$prevPort
    Remove-Item -LiteralPath $config -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $ConfigDir -ErrorAction SilentlyContinue
}
