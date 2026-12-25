#!/usr/bin/env bash
# Kamera görüntüsünü H.264 olarak Cat6 üzerinden operatör PC'ye gönderir.
# Pi TCP 5000'de bekler; PC (pc/goruntu_al.ps1) bağlanınca yayın başlar.
# PC bağlantıyı kapatırsa script yeniden beklemeye geçer.
# Bağlantıyı PC başlattığı için Windows güvenlik duvarında kural gerekmez.
#
# Kullanım:
#   ./kamera_yayin.sh                          # 1280x720, 30 fps, 3 Mbit/s
#   GENISLIK=1920 YUKSEKLIK=1080 ./kamera_yayin.sh
#
# Normalde robot-kamera servisi (kur.sh) açılışta başlatır. Elle denemek için önce
# servisi durdurun: sudo systemctl stop robot-kamera
set -uo pipefail

PORT="${PORT:-5000}"
GENISLIK="${GENISLIK:-1280}"
YUKSEKLIK="${YUKSEKLIK:-720}"
FPS="${FPS:-30}"
BITRATE="${BITRATE:-3000000}"   # bit/s
INTRA="${INTRA:-15}"            # anahtar kare aralığı; düşük = izleyici hızlı bağlanır

# Önceki bir yayın kamerayı tutuyorsa kapat
pkill -9 -x rpicam-vid 2>/dev/null && sleep 1

# Cat6 çekilirse rpicam-vid kopuk bağlantıya dakikalarca takılı kalır ve yeni izleyici
# kabul etmez. Kablo takılıyken çıkarsa yayını kapatıyoruz; döngü yeniden başlatıyor.
kablo() { cat /sys/class/net/eth0/carrier 2>/dev/null || echo 0; }

trap 'pkill -x rpicam-vid 2>/dev/null; exit 0' INT TERM

while true; do
  echo "Bekleniyor: tcp://0.0.0.0:${PORT}  (${GENISLIK}x${YUKSEKLIK} @ ${FPS} fps, ${BITRATE} bit/s)"
  rpicam-vid -t 0 -n \
    --width "$GENISLIK" --height "$YUKSEKLIK" --framerate "$FPS" \
    --codec h264 --bitrate "$BITRATE" --intra "$INTRA" --inline --flush --rotation 180 \
    -l -o "tcp://0.0.0.0:${PORT}" &
  yayin=$!
  onceki=$(kablo)
  while kill -0 "$yayin" 2>/dev/null; do
    sleep 1
    simdi=$(kablo)
    if [ "$onceki" = 1 ] && [ "$simdi" != 1 ]; then
      echo "Kablo çıktı, yayın yenileniyor"
      kill -9 "$yayin" 2>/dev/null
    fi
    onceki=$simdi
  done
  wait "$yayin" 2>/dev/null
  echo "İzleyici ayrıldı, yeniden bekleniyor..."
  sleep 1
done
