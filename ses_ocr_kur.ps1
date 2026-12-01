# Hukuk Ekibi - tarama/ses destegi icin ISTEGE BAGLI kurulum (yonetici gerekmez, yalnizca C:\Users\<kullanici>\kaya altina yazar).
# Gemini (tarama/gorsel OCR) ve Groq Whisper (ses) icin kurulum GEREKMEZ: anahtarlar PC'de zaten ortam degiskeni.
# ffmpeg yalnizca .amr/.aac/.wma/.3gp ses dosyalari ve 24 MB ustu ses kayitlari icin gerekir (~38 MB indirme, ~100 MB disk).
# Kullanim (gizli, log'lu):
#   Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File C:\Users\ad\kaya\hukuk\ses_ocr_kur.ps1'
# Log: C:\Users\ad\kaya\hukuk\ses_ocr_kur.log   (son satir: SONUC: TAMAM | KISMEN | HATA)
param([switch]$Zorla, [switch]$DenemeYok)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = 'SilentlyContinue'
$kok = Join-Path $env:USERPROFILE 'kaya'
$hukuk = Join-Path $kok 'hukuk'
$hedef = Join-Path $kok 'ffmpeg'
$exe = Join-Path $hedef 'ffmpeg.exe'
$log = Join-Path $hukuk 'ses_ocr_kur.log'
New-Item -ItemType Directory -Force -Path $hedef, $hukuk | Out-Null
"" | Set-Content $log
function L($m) { $s = ('{0:HH:mm:ss} {1}' -f (Get-Date), $m); Add-Content -Path $log -Value $s; Write-Host $s }
$sonuc = 'TAMAM'
try {
    L "basladi (kullanici=$env:USERNAME)"
    foreach ($n in 'GEMINI_API_KEY', 'GROQ_API_KEY') {
        $v = [Environment]::GetEnvironmentVariable($n, 'User')
        L ("{0}: {1}" -f $n, $(if ($v) { 'var' } else { 'YOK  <-- Kullanici ortam degiskeni olarak ayarlanmali' }))
    }
    $var = $false
    if ((Test-Path $exe) -and -not $Zorla) {
        try { $o = & $exe -version 2>&1 | Select-Object -First 1; L "ffmpeg zaten kurulu: $o"; $var = $true } catch { L 'mevcut ffmpeg calismiyor, yeniden indirilecek' }
    }
    if (-not $var) {
        $wh = $null
        try {
            $j = Invoke-RestMethod -Uri 'https://pypi.org/pypi/imageio-ffmpeg/json' -TimeoutSec 60
            $wh = ($j.urls | Where-Object { $_.filename -like '*win_amd64.whl' } | Select-Object -First 1).url
        } catch { L "PyPI sorgusu basarisiz: $($_.Exception.Message)" }
        if (-not $wh) { $wh = 'https://files.pythonhosted.org/packages/82/0c/a1d49f3dd2688bd750b4986f8e271ad11f8e729a896070ea25f587b44da8/imageio_ffmpeg-0.8.1-py3-none-win_amd64.whl' }
        $tmp = Join-Path $env:TEMP 'imageio_ffmpeg_win.whl'
        L "indiriliyor (~38 MB): $wh"
        Invoke-WebRequest -Uri $wh -OutFile $tmp -TimeoutSec 900 -UseBasicParsing
        $boyut = (Get-Item $tmp).Length
        L ("indirildi: {0:N1} MB" -f ($boyut / 1MB))
        if ($boyut -lt 20MB) { throw 'indirilen dosya beklenenden kucuk' }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $z = [System.IO.Compression.ZipFile]::OpenRead($tmp)
        try {
            $e = $z.Entries | Where-Object { $_.FullName -match 'binaries/ffmpeg-win.*\.exe$' } | Select-Object -First 1
            if (-not $e) { throw 'wheel icinde ffmpeg.exe bulunamadi' }
            [System.IO.Compression.ZipFileExtensions]::ExtractToFile($e, $exe, $true)
        } finally { $z.Dispose() }
        Remove-Item $tmp -Force -ErrorAction SilentlyContinue
        $o = & $exe -version 2>&1 | Select-Object -First 1
        L "ffmpeg kuruldu: $o -> $exe"
    }
} catch {
    L "ffmpeg adimi HATA: $($_.Exception.Message)"
    $sonuc = 'KISMEN'
}
if (-not $DenemeYok) {
    try {
        $ErrorActionPreference = 'Continue'  # PS 5.1: uv'nin stderr ciktisi hata sayilmasin
        $uv = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
        if (-not (Test-Path $uv)) { throw 'uv.exe yok' }
        $env:PYTHONUTF8 = '1'; $env:PYTHONIOENCODING = 'utf-8'
        L 'canli deneme (Gemini gorsel + Groq ses + karisik PDF) calisiyor...'
        $cikti = & $uv run --python 3.11 --no-project --with pypdf --with pillow (Join-Path $hukuk 'ocr_ses_dene.py') 2>&1 | Out-String
        $kod = $LASTEXITCODE
        foreach ($s in ($cikti -split "`r?`n")) { if ($s.Trim()) { L "  $s" } }
        if ($kod -ne 0) { $sonuc = 'KISMEN' }
    } catch {
        L "deneme HATA: $($_.Exception.Message)"
        $sonuc = 'KISMEN'
    }
}
L "SONUC: $sonuc"
