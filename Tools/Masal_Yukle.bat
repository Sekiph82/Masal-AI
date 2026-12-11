@echo off
setlocal EnableExtensions
:: MASAL Ad Hoc iPhone (+ gomulu Apple Watch) yukleyici. Loop_Yukle.bat ile ayni yol (MAS-024/025).
::   Masal_Yukle.bat kontrol                 -> Apple Devices + kopru + iPhone + yuklu Masal surumu (yukleme yok)
::   Masal_Yukle.bat "C:\yol\Masal.ipa"      -> SHA kontrolu + kontrol + EVET onayi + yukle
:: xtool KULLANILMAZ: xtool yeniden imzalar ve Ad Hoc profili/HealthKit yetkisini bozar.
:: Yukleme ideviceinstaller ile yapilir; IPA imzasi degismez. Cihaz kimligi dosyaya yazilmaz.
:: IPA ile ayni klasorde GitHub ekinden gelen verify.txt varsa SHA-256 ona gore karsilastirilir.
:: On kosul: Iphone_Yukle_Guncel.bat kurulum (kopru gorevi), WSL Ubuntu'da libimobiledevice.

set "TASK=ScrubBots iPhone Kopru"
set "APPID=app.masal.ios.prototype"
set "LOG=%TEMP%\masal_yukle.log"
set "PAUSE_AT_END=1"
if "%NOPAUSE%"=="1" set "PAUSE_AT_END="
echo.>"%LOG%"

if /i "%~1"=="kontrol" goto :cihaz
if "%~1"=="" (echo Kullanim: Masal_Yukle.bat kontrol ^| "C:\yol\Masal.ipa" & goto :fail)
set "IPA=%~f1"

call :log "[1/5] IPA kontrol: %IPA%"
if not exist "%IPA%" (call :log "HATA: dosya yok: %IPA%" & goto :fail)
if /i not "%~x1"==".ipa" (call :log "HATA: .ipa degil" & goto :fail)
set "SHA="
for /f "usebackq delims=" %%s in (`powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '%IPA%').Hash.ToLower()"`) do set "SHA=%%s"
call :log "SHA-256 %SHA%"
if exist "%~dp1verify.txt" (
  findstr /c:"SHA-256 %SHA%" "%~dp1verify.txt" >nul || (call :log "HATA: SHA verify.txt ile uyusmuyor." & goto :fail)
  call :log "SHA, GitHub dogrulama raporuyla ayni."
) else (
  call :log "UYARI: verify.txt yok; SHA'yi GitHub is ozetindeki degerle elle karsilastir."
)

:cihaz
call :log "[2/5] Apple Devices ve kopru..."
tasklist | findstr /i "AppleMobileDeviceProcess" >nul || (call :log "HATA: Apple Devices uygulamasi acik degil. Ac, telefonu tak, tekrar dene." & goto :fail)
schtasks /query /tn "%TASK%" >nul 2>&1 || (call :log "HATA: kopru gorevi yok. Bir kez: Iphone_Yukle_Guncel.bat kurulum" & goto :fail)
wsl -d Ubuntu -- true >nul 2>&1
call :hostip || goto :fail
netstat -an | findstr /c:"%HOSTIP%:27015" | findstr /i "LISTEN" >nul && goto :kopru_hazir
schtasks /run /tn "%TASK%" >nul 2>&1 || (call :log "HATA: kopru gorevi baslatilamadi." & goto :fail)
set /a N=0
:bekle
ping -n 2 127.0.0.1 >nul
netstat -an | findstr /c:"%HOSTIP%:27015" | findstr /i "LISTEN" >nul && goto :kopru_hazir
set /a N+=1
if %N% geq 20 (call :log "HATA: kopru %HOSTIP%:27015 dinlemiyor." & goto :fail)
goto :bekle
:kopru_hazir
set "MUX=USBMUXD_SOCKET_ADDRESS=%HOSTIP%:27015"

call :log "[3/5] iPhone kontrol (kilidi acik, bilgisayara guvenli, tek iPhone takili)..."
set "UDID="
set /a COUNT=0
wsl -d Ubuntu -- env %MUX% idevice_id -l >"%TEMP%\masal_udid.txt" 2>nul <nul
for /f "usebackq delims=" %%u in ("%TEMP%\masal_udid.txt") do (set "UDID=%%u" & set /a COUNT+=1)
del "%TEMP%\masal_udid.txt" >nul 2>&1
if %COUNT%==0 (call :log "HATA: iPhone gorunmedi." & goto :fail)
if not %COUNT%==1 (call :log "HATA: birden fazla cihaz bagli; yalniz hedef iPhone'u tak." & goto :fail)
call :log "iPhone bagli."
call :yuklu NOW
call :log "Yuklu Masal: %NOW%"
if /i "%~1"=="kontrol" goto :ok

call :log "[4/5] ONAY GEREKLI"
echo.
echo  Masal (%APPID%) bu iPhone'a yuklenecek; varsa ayni uygulamanin uzerine yazilir, ayarlari korunur.
echo  Baska uygulamaya (Loop dahil) dokunulmaz.
echo.
set "ONAY="
:: MASAL_ONAY=EVET: sahip onayi sohbetten verildiyse (Claude calistirirken) istem atlanir.
if "%MASAL_ONAY%"=="EVET" (set "ONAY=EVET" & echo Onay: MASAL_ONAY=EVET) else set /p "ONAY=Devam icin buyuk harflerle EVET yaz: "
if not "%ONAY%"=="EVET" (call :log "Iptal edildi (onay yok)." & goto :fail)
call :wslpath "%IPA%" LIPA || goto :fail
wsl -d Ubuntu -- env %MUX% ideviceinstaller -u %UDID% install "%LIPA%" >>"%LOG%" 2>&1 <nul
if errorlevel 1 (call :log "HATA: ideviceinstaller basarisiz. Ayrinti: %LOG%" & goto :fail)

call :log "[5/5] Yukleme sonrasi kontrol..."
call :yuklu NOW
call :log "Yuklu Masal: %NOW%"
if "%NOW%"=="yok" (call :log "HATA: Masal listede yok." & goto :fail)
call :log "Bitti. Watch: iPhone > Watch uygulamasi > Masal > Yukle. Uyari olursa Watch'ta Gelistirici Modu ac."
goto :ok

:yuklu
set "%~1=yok"
wsl -d Ubuntu -- env %MUX% ideviceinstaller -u %UDID% list --user -b %APPID% >"%TEMP%\masal_list.txt" 2>nul <nul
for /f "usebackq tokens=1,2,* delims=, " %%a in (`findstr /b /c:"%APPID%" "%TEMP%\masal_list.txt"`) do set "%~1=%%b %%c"
del "%TEMP%\masal_list.txt" >nul 2>&1
exit /b 0

:wslpath
set "%~2="
wsl -d Ubuntu -- wslpath -a "%~1" >"%TEMP%\masal_wp.txt" 2>nul <nul
for /f "usebackq delims=" %%p in ("%TEMP%\masal_wp.txt") do set "%~2=%%p"
del "%TEMP%\masal_wp.txt" >nul 2>&1
if not defined %~2 (call :log "HATA: WSL yolu cevrilemedi: %~1" & exit /b 1)
exit /b 0

:hostip
set "HOSTIP="
for /f "usebackq delims=" %%h in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -like 'vEthernet (WSL*' } | Select-Object -First 1).IPAddress"`) do set "HOSTIP=%%h"
if not defined HOSTIP (call :log "HATA: WSL ag adresi bulunamadi." & exit /b 1)
exit /b 0

:log
echo %~1
>>"%LOG%" echo %~1
exit /b 0

:ok
if defined PAUSE_AT_END pause
exit /b 0

:fail
if defined PAUSE_AT_END pause
exit /b 1
