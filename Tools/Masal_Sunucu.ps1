# MASAL Windows sunucusu: Claude API + yerel Whisper/eSpeak/Vislign.
# Anahtarlar gizli girilir, diske ve repoya yazilmaz; yalniz bu PowerShell oturumunda yasar.
$ErrorActionPreference = "Stop"
$voice = Join-Path $env:LOCALAPPDATA "MasalAI\voice-v1"
$py = Join-Path $voice "venv\Scripts\python.exe"
$server = Join-Path $PSScriptRoot "..\Backend\masal_server.py"

function Read-Secret($prompt) {
    $s = Read-Host $prompt -AsSecureString
    [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))
}

if (-not $env:ANTHROPIC_API_KEY) { $env:ANTHROPIC_API_KEY = Read-Secret "Anthropic API anahtari" }
if (-not $env:MASAL_DEVICE_TOKEN) { $env:MASAL_DEVICE_TOKEN = Read-Secret "Cihaz erisim anahtari (telefondakiyle ayni, 32+ karakter)" }
if ($env:MASAL_DEVICE_TOKEN.Length -lt 32) { throw "Cihaz erisim anahtari en az 32 karakter olmali." }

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
    $env:MASAL_DH_AVATAR = Join-Path $dh "work\listening\assets"
}

Write-Host "MASAL sunucusu 127.0.0.1:8047 uzerinde aciliyor (Tailscale: https://masal-host.tail60be04.ts.net). Durdurmak icin Ctrl+C."
& $py $server
