#!/usr/bin/env bash
# Kamera görüntüsünü H.264 olarak Cat6 üzerinden operatör PC'ye UDP ile gönderir.
# PC tarafında pc/goruntu_al.ps1 ile izlenir.
#
# Kullanım:
#   ./kamera_yayin.sh                 # 1280x720, 30 fps, 3 Mbit/s
#   GENISLIK=1920 YUKSEKLIK=1080 ./kamera_yayin.sh
set -euo pipefail

HEDEF="${HEDEF:-192.168.50.1}"   # operatör PC
PORT="${PORT:-5000}"
GENISLIK="${GENISLIK:-1280}"
YUKSEKLIK="${YUKSEKLIK:-720}"
FPS="${FPS:-30}"
BITRATE="${BITRATE:-3000000}"     # bit/s
INTRA="${INTRA:-15}"              # anahtar kare aralığı (kare); düşük = bağlantı kopunca hızlı toparlanır

echo "Yayın: ${GENISLIK}x${YUKSEKLIK} @ ${FPS} fps, ${BITRATE} bit/s -> udp://${HEDEF}:${PORT}"
exec rpicam-vid -t 0 -n \
  --width "$GENISLIK" --height "$YUKSEKLIK" --framerate "$FPS" \
  --codec h264 --bitrate "$BITRATE" --intra "$INTRA" --inline --flush \
  -o "udp://${HEDEF}:${PORT}"
