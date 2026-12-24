#!/usr/bin/env bash
# Kamera yayını ve komut köprüsünü Pi her açıldığında kendiliğinden başlatır.
# Bir kez çalıştırılır; klasör taşınırsa ya da güncellenirse tekrar çalıştırılabilir.
#
#   bash kur.sh          kur ve başlat
#   bash kur.sh kaldir   otomatik başlatmayı kaldır
#
# Durum:   systemctl status robot-kamera robot-kopru
# Kayıt:   journalctl -u robot-kopru -f
set -euo pipefail

KLASOR="$(cd "$(dirname "$0")" && pwd)"
KULLANICI="$(id -un)"
SERVISLER="robot-kamera.service robot-kopru.service"

if [ "$KULLANICI" = root ]; then
  echo "sudo olmadan çalıştırın: bash kur.sh" >&2
  exit 1
fi

if [ "${1:-}" = kaldir ]; then
  sudo systemctl disable --now $SERVISLER
  sudo rm -f /etc/systemd/system/robot-kamera.service /etc/systemd/system/robot-kopru.service
  sudo systemctl daemon-reload
  echo "Otomatik başlatma kaldırıldı."
  exit 0
fi

servis_yaz() {  # ad, açıklama, komut
  sudo tee "/etc/systemd/system/$1.service" >/dev/null <<EOF
[Unit]
Description=$2
StartLimitIntervalSec=0

[Service]
User=$KULLANICI
ExecStart=$3
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
}

servis_yaz robot-kamera "Enkaz robotu kamera yayını" "/usr/bin/bash \"$KLASOR/kamera_yayin.sh\""
servis_yaz robot-kopru "Enkaz robotu komut köprüsü" "/usr/bin/python3 \"$KLASOR/kopru.py\""

# Pico USB yerine UART ile bağlanırsa diye UART'ı aç, aynı hattı kullanan Linux seri konsolunu kapat
sudo raspi-config nonint do_serial_hw 0
sudo raspi-config nonint do_serial_cons 1

sudo systemctl daemon-reload
sudo systemctl enable $SERVISLER
sudo systemctl restart $SERVISLER
sleep 3
systemctl is-active $SERVISLER || true
echo "Kuruldu. Ayarların tamamı için bir kez yeniden başlatın: sudo reboot"
