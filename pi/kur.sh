#!/usr/bin/env bash
# Kamera yayını, komut köprüsü ve ses servisini Pi her açıldığında kendiliğinden başlatır.
# Bir kez çalıştırılır; klasör taşınırsa ya da güncellenirse tekrar çalıştırılabilir.
#
#   bash kur.sh          kur ve başlat
#   bash kur.sh ses      yalnız ses servisini kur (sürüş ve kamera durmaz)
#   bash kur.sh piyasa   Bluetooth hoparlör (piyasa modu) için gerekenleri kur
#   bash kur.sh guncelle dosyalar yenilendi: servisleri yeniden yaz ve başlat (guncelle.py)
#   bash kur.sh kaldir   otomatik başlatmayı kaldır
#
# Durum:   systemctl status robot-kamera robot-kopru robot-ses
# Kayıt:   journalctl -u robot-kopru -f
set -euo pipefail

KLASOR="$(cd "$(dirname "$0")" && pwd)"
KULLANICI="$(id -un)"
SERVISLER="robot-kamera.service robot-kopru.service robot-ses.service"

if [ "$KULLANICI" = root ]; then
  echo "sudo olmadan çalıştırın: bash kur.sh" >&2
  exit 1
fi

if [ "${1:-}" = kaldir ]; then
  sudo systemctl disable --now $SERVISLER
  sudo rm -f /etc/systemd/system/robot-kamera.service /etc/systemd/system/robot-kopru.service \
    /etc/systemd/system/robot-ses.service
  sudo systemctl daemon-reload
  sudo systemctl --global unmask --quiet pipewire.socket pipewire.service pipewire-pulse.socket \
    pipewire-pulse.service wireplumber.service pulseaudio.socket pulseaudio.service || true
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
TimeoutStopSec=3

[Install]
WantedBy=multi-user.target
EOF
}

# Paketle gelen bu servis telefonun sesini ses.py'den önce kapıp karta kendisi çalar.
calani_kapat() {
  if [ -e /usr/lib/systemd/system/bluealsa-aplay.service ]; then
    sudo systemctl disable --now --quiet bluealsa-aplay.service || true
    sudo systemctl mask --quiet bluealsa-aplay.service
  fi
}

# PipeWire ya da PulseAudio varsa telefonu ve ses kartını ses.py'den önce kapar, müziği kendi
# kısık düzeyinde çalar. Robotta sesi yalnız ses.py kullanır; "kur.sh kaldir" geri açar.
SES_SUNUCULARI="pipewire.socket pipewire.service pipewire-pulse.socket pipewire-pulse.service \
wireplumber.service pulseaudio.socket pulseaudio.service"
sunuculari_kapat() {
  local birim var="" kisi
  for birim in $SES_SUNUCULARI; do
    [ ! -e "/usr/lib/systemd/user/$birim" ] || var="$var $birim"
  done
  [ -n "$var" ] || return 0
  sudo systemctl --global mask --quiet $var
  for kisi in $(ps -o user:32= -C pipewire,pipewire-pulse,wireplumber,pulseaudio | sort -u); do
    sudo systemctl --user -M "$kisi@" daemon-reload || true
    sudo systemctl --user -M "$kisi@" stop $var || true
  done
  sudo pkill -x 'pipewire|pipewire-pulse|wireplumber|pulseaudio' || true
}

piyasa_kur() {
  local paketler="bluez bluez-alsa-utils bluez-tools rfkill"
  if ! command -v bluealsa-cli >/dev/null || ! command -v bt-agent >/dev/null; then
    # Pi'nin interneti olmayabilir. robot.py bu bağlantıda PC'nin internetini 1080'den açar.
    local vekil=""
    if (exec 3<>/dev/tcp/127.0.0.1/1080) 2>/dev/null; then
      vekil="-o Acquire::http::Proxy=socks5h://127.0.0.1:1080 -o Acquire::https::Proxy=socks5h://127.0.0.1:1080"
    fi
    local apt="sudo DEBIAN_FRONTEND=noninteractive apt-get -q -o Acquire::Retries=3 -o DPkg::Lock::Timeout=120 $vekil"
    sudo dpkg --configure -a   # önceki kurulum yarıda kaldıysa
    $apt update
    $apt install -y --no-install-recommends $paketler
  fi
  # Telefon robotu hoparlör olarak göstersin, silinip yeniden eklenirse sorun çıkarmasın
  local ayar=/etc/bluetooth/main.conf
  sudo sed -i -E 's/^#?\s*Class\s*=.*/Class = 0x240414/; s/^#?\s*JustWorksRepairing\s*=.*/JustWorksRepairing = always/' "$ayar"
  calani_kapat
  sunuculari_kapat
  sudo rfkill unblock bluetooth
  sudo usermod -aG audio "$KULLANICI"
  sudo systemctl enable --quiet bluetooth.service bluealsa.service
  sudo systemctl restart bluetooth.service
  sleep 2
  sudo systemctl restart bluealsa.service
}

if [ "${1:-}" = piyasa ]; then
  piyasa_kur
fi
servis_yaz robot-ses "Enkaz robotu ses servisi" "/usr/bin/python3 \"$KLASOR/ses.py\""
if [ "${1:-}" = ses ] || [ "${1:-}" = piyasa ]; then
  sudo systemctl daemon-reload
  sudo systemctl enable --quiet robot-ses.service
  sudo systemctl restart robot-ses.service
  if [ "$1" = piyasa ]; then
    sleep 5
    [ -n "$(bluetoothctl list)" ] || { echo "HATA: Pi'nin Bluetooth'u görünmüyor." >&2; exit 1; }
    systemctl is-active --quiet bluealsa robot-ses || { echo "HATA: Ses servisi başlamadı." >&2; exit 1; }
    echo "Piyasa modu kuruldu."
    exit 0
  fi
  echo "Ses servisi kuruldu."
  exit 0
fi
servis_yaz robot-kamera "Enkaz robotu kamera yayını" "/usr/bin/bash \"$KLASOR/kamera_yayin.sh\""
servis_yaz robot-kopru "Enkaz robotu komut köprüsü" "/usr/bin/python3 \"$KLASOR/kopru.py\""

if [ "${1:-}" = guncelle ]; then
  calani_kapat
  sunuculari_kapat
  sudo systemctl daemon-reload
  sudo systemctl enable --quiet $SERVISLER
  sudo systemctl restart $SERVISLER
  exit 0
fi

# Pico USB yerine UART ile bağlanırsa diye UART'ı aç, aynı hattı kullanan Linux seri konsolunu kapat
sudo raspi-config nonint do_serial_hw 0
sudo raspi-config nonint do_serial_cons 1

sudo systemctl daemon-reload
sudo systemctl enable $SERVISLER
sudo systemctl restart $SERVISLER
sleep 3
systemctl is-active $SERVISLER || true
echo "Kuruldu. Ayarların tamamı için bir kez yeniden başlatın: sudo reboot"
