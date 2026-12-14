# MASAL Windows sunucusu: Claude API + yerel Whisper, Edge TTS ve DH_live yuzu.
# Anahtarlar ilk acilista bir kez sorulur ve Windows DPAPI ile yalniz bu Windows kullanicisinin
# acabilecegi bicimde %LOCALAPPDATA%\MasalAI\anahtarlar altina sifreli kaydedilir (repoya girmez).
# Anahtarlari yeniden girmek icin: -YeniAnahtar
param([switch]$YeniAnahtar)
$ErrorActionPreference = "Stop"
$voice = Join-Path $env:LOCALAPPDATA "MasalAI\voice-v1"
$py = Join-Path $voice "venv\Scripts\python.exe"
$server = Join-Path $PSScriptRoot "..\Backend\masal_server.py"

$vault = Join-Path $env:LOCALAPPDATA "MasalAI\anahtarlar"
function Get-SavedSecret($name, $prompt) {
    $file = Join-Path $vault "$name.dpapi"
    if (-not $YeniAnahtar -and (Test-Path $file)) {
        $secure = (Get-Content $file -Raw).Trim() | ConvertTo-SecureString  # DPAPI: only this Windows user
    } else {
        $secure = Read-Host $prompt -AsSecureString
        New-Item -ItemType Directory -Force $vault | Out-Null
        $secure | ConvertFrom-SecureString | Set-Content $file -Encoding ascii
    }
    [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
}

if (-not $env:ANTHROPIC_API_KEY) { $env:ANTHROPIC_API_KEY = Get-SavedSecret "anthropic" "Anthropic API anahtari" }
if (-not $env:MASAL_DEVICE_TOKEN) { $env:MASAL_DEVICE_TOKEN = Get-SavedSecret "cihaz" "Cihaz erisim anahtari (telefondakiyle ayni, 32+ karakter)" }
if ($env:MASAL_DEVICE_TOKEN.Length -lt 32) {
    Remove-Item (Join-Path $vault "cihaz.dpapi") -ErrorAction SilentlyContinue
    throw "Cihaz erisim anahtari en az 32 karakter olmali. Yeniden baslatip tekrar girin."
}

$env:MASAL_WHISPER_MODEL = Join-Path $voice "faster-whisper-small"
$espeakDir = Join-Path $voice "espeak-verified-portable-v4\eSpeak NG"
$env:MASAL_ESPEAK_EXE = Join-Path $espeakDir "espeak-ng.exe"
# Tasinabilir eSpeak kayit defteri yolu olmadan veri klasorunu bulamaz ve coker.
$env:ESPEAK_DATA_PATH = $espeakDir
$env:TORCH_HOME = Join-Path $voice "torch"
$env:PYTHONPATH = $voice
$env:PYTHONIOENCODING = "utf-8"

# Ses: Edge TTS cocuksu Emel (yalniz cevap metni Microsoft'a gider); hata olursa yerel eSpeak.
# pip install edge-tts (voice venv). Kapatmak icin: $env:MASAL_VOICE = "espeak"
# Yuz: yerel DH_live Mini (_yerel\dh_live; repoya girmez). Yoksa telefonlar kendi dudak animasyonunu kullanir.
$dh = Join-Path $PSScriptRoot "..\_yerel\dh_live"
# Yuzu kapatmak icin: $env:MASAL_FACE = "off"
if ($env:MASAL_FACE -ne "off" -and (Test-Path (Join-Path $dh "work\listening\assets\combined_data.json.gz"))) {
    $env:MASAL_DH_PYTHON = Join-Path $dh "venv\Scripts\python.exe"
    $env:MASAL_DH_UPSTREAM = Join-Path $dh "upstream"
    # listening_own: same face, but the open-mouth reference is Masal's own mouth (from sleepy.mp4)
    # instead of DH_live's stock smiling-teeth sample; prepared locally, never committed.
    $own = Join-Path $dh "work\listening_own\assets"
    $env:MASAL_DH_AVATAR = if (Test-Path (Join-Path $own "combined_data.json.gz")) { $own } else { Join-Path $dh "work\listening\assets" }
}

Write-Host "MASAL sunucusu 127.0.0.1:8047 uzerinde aciliyor (Tailscale: https://masal-host.tail60be04.ts.net). Durdurmak icin Ctrl+C."
& $py $server
