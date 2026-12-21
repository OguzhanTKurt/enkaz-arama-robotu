# Pi'den gelen H.264 görüntüyü düşük gecikmeyle oynatır (ffplay).
# Gereken: ffmpeg (winget install --id Gyan.FFmpeg -e)
#
# Kullanım:  .\goruntu_al.ps1            (varsayılan port 5000)
#            .\goruntu_al.ps1 -Port 5000
param([int]$Port = 5000)

Write-Host "UDP $Port dinleniyor. Pencereyi kapatmak için içindeyken q'ya bas."
ffplay -hide_banner -loglevel warning `
  -fflags nobuffer -flags low_delay -framedrop `
  -probesize 32 -analyzeduration 0 -sync ext `
  -window_title "Enkaz Robotu - Kamera" `
  "udp://@:$Port"
