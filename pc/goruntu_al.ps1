# Pi'den gelen H.264 görüntüyü düşük gecikmeyle oynatır (ffplay).
# Önce Pi'de pi/kamera_yayin.sh çalışıyor olmalı.
# Gereken: ffmpeg (winget install --id Gyan.FFmpeg -e)
#
# Kullanım:  .\goruntu_al.ps1
#            .\goruntu_al.ps1 -Pi 192.168.50.2 -Port 5000
param(
  [string]$Pi = "192.168.50.2",
  [int]$Port = 5000,
  [int]$Fps = 30
)

Write-Host "Bağlanılıyor: tcp://${Pi}:${Port}  (kapatmak için pencere içindeyken q)"
ffplay -hide_banner -loglevel warning `
  -f h264 -framerate $Fps -fflags nobuffer -flags low_delay -framedrop `
  -sync ext -vf setpts=0 `
  -window_title "Enkaz Robotu - Kamera" `
  "tcp://${Pi}:${Port}"
