#!/usr/bin/env bash
# Kamera görüntüsünü H.264 olarak Cat6 üzerinden operatör PC'ye gönderir.
# Pi TCP 5000'de bekler; PC (pc/goruntu_al.ps1) bağlanınca yayın başlar.
# PC bağlantıyı kapatırsa script yeniden beklemeye geçer.
# Bağlantıyı PC başlattığı için Windows güvenlik duvarında kural gerekmez.
#
# Kullanım:
#   ./kamera_yayin.sh                          # 1280x720, 30 fps, 3 Mbit/s, sport pozlama
#   GENISLIK=1920 YUKSEKLIK=1080 ./kamera_yayin.sh
#   SHUTTER=5000 ./kamera_yayin.sh             # sabit 5 ms pozlama (güçlü ışıkta en az bulanıklık)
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
# Titreşim bulanıklığını azaltma: sport profili kısa pozlamayı önceler; 2x2 binning
# sensör modu (OV5647 1296x972) daha fazla ışık ve daha geniş açı verir.
POZLAMA="${POZLAMA:-sport}"     # normal | sport | short | long
SHUTTER="${SHUTTER:-0}"         # µs (0 = otomatik; ör. 5000 = 1/200 sn)
DENOISE="${DENOISE:-cdn_fast}"  # yüksek kazançta hızlı gürültü azaltma
SENSOR_MOD="${SENSOR_MOD:-1296:972:10:P}"

# Önceki bir yayın kamerayı tutuyorsa kapat
pkill -9 -x rpicam-vid 2>/dev/null && sleep 1

# Cat6 çekilirse rpicam-vid kopuk bağlantıya dakikalarca takılı kalır ve yeni izleyici
# kabul etmez. Kablo takılıyken çıkarsa yayını kapatıyoruz; döngü yeniden başlatıyor.
kablo() { cat /sys/class/net/eth0/carrier 2>/dev/null || echo 0; }

trap 'pkill -x rpicam-vid 2>/dev/null; exit 0' INT TERM

EK_ARG=(--exposure "$POZLAMA" --denoise "$DENOISE")
[ -n "$SENSOR_MOD" ] && EK_ARG+=(--mode "$SENSOR_MOD")
[ "${SHUTTER:-0}" -gt 0 ] 2>/dev/null && EK_ARG+=(--shutter "$SHUTTER")

hizli_cikis=0
while true; do
  basla=$SECONDS
  echo "Bekleniyor: tcp://0.0.0.0:${PORT}  (${GENISLIK}x${YUKSEKLIK} @ ${FPS} fps, ${BITRATE} bit/s, pozlama=${POZLAMA})"
  rpicam-vid -t 0 -n \
    --width "$GENISLIK" --height "$YUKSEKLIK" --framerate "$FPS" \
    --codec h264 --bitrate "$BITRATE" --intra "$INTRA" --inline --flush --rotation 180 \
    "${EK_ARG[@]}" \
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
  # Kamera ya da rpicam-vid bu görüntü ayarlarını kabul etmiyorsa görüntüsüz kalma
  if [ $((SECONDS - basla)) -lt 3 ]; then hizli_cikis=$((hizli_cikis + 1)); else hizli_cikis=0; fi
  if [ "$hizli_cikis" -ge 3 ] && [ ${#EK_ARG[@]} -gt 0 ]; then
    echo "Yayın üst üste hemen kapandı, görüntü ayarları olmadan deneniyor"
    EK_ARG=()
  fi
  echo "İzleyici ayrıldı, yeniden bekleniyor..."
  sleep 1
done
