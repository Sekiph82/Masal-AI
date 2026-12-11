# MAS-024: copy the Loop-Personal Apple signing settings into Sekiph82/Masal-AI GitHub secrets.
# Run by the owner. Values are read from the owner's local files or pasted at gh's own prompt;
# nothing is printed, logged or written to this repository.
$ErrorActionPreference = 'Stop'
$repo = 'Sekiph82/Masal-AI'
$keyId = '8KMZ47CCV9'   # App Store Connect API key used by Loop-Personal (Loop-Personal/SIGNING.md)

$key = Get-ChildItem -Path "$env:USERPROFILE\Downloads" -Recurse -Filter "AuthKey_$keyId.p8" -ErrorAction SilentlyContinue |
       Select-Object -First 1
if (-not $key) { throw "AuthKey_$keyId.p8 bulunamadi (Downloads altinda)." }
$matchFile = "$env:USERPROFILE\Documents\Loop-Personal-secrets\MATCH_PASSWORD.txt"
if (-not (Test-Path $matchFile)) { throw "MATCH_PASSWORD.txt bulunamadi: $matchFile" }

gh secret set TEAMID --repo $repo --body 'C8NYQF627W'
gh secret set MATCH_GIT_URL --repo $repo --body 'https://github.com/Sekiph82/Loop-Personal.git'
gh secret set FASTLANE_KEY_ID --repo $repo --body $keyId
gh secret set FASTLANE_KEY --repo $repo --body (Get-Content -LiteralPath $key.FullName -Raw)
gh secret set MATCH_PASSWORD --repo $repo --body (Get-Content -LiteralPath $matchFile -Raw).Trim()

Write-Host ''
Write-Host 'Simdi iki deger yapistiracaksin (ekranda gorunmez):'
Write-Host '1) Issuer ID: App Store Connect > Users and Access > Integrations > App Store Connect API sayfasinin ustundeki uzun kimlik.'
gh secret set FASTLANE_ISSUER_ID --repo $repo
Write-Host '2) Loop-Personal icin olusturdugun ince ayarli GitHub jetonu (Contents: Read and write).'
gh secret set MATCH_GIT_TOKEN --repo $repo

Write-Host ''
gh secret list --repo $repo
