#!/usr/bin/env bash
# Pi tarafının tek ekranlık durum özeti. Hiçbir ayarı değiştirmez.
satir() { printf '%-14s %s\n' "$1:" "$2"; }

for s in kamera kopru ses; do
  if systemctl is-active --quiet "robot-$s"; then
    satir "robot-$s" "çalışıyor"
  else
    satir "robot-$s" "ÇALIŞMIYOR"
  fi
done

if rpicam-hello --list-cameras 2>/dev/null | grep -q '^0 :'; then
  satir "Kamera" "VAR"
else
  satir "Kamera" "YOK (Pi kapalıyken şerit kabloya bak)"
fi

if grep -qs '^2e8a$' /sys/class/tty/ttyACM*/device/../idVendor; then
  satir "Pico USB" "takılı"
else
  satir "Pico USB" "takılı değil"
fi

if grep -qs 'USB-Audio' /proc/asound/cards; then
  satir "Ses kartı" "takılı"
else
  satir "Ses kartı" "takılı değil"
fi

pico=$(journalctl -b -u robot-kopru -o cat 2>/dev/null | grep '^Pico' | tail -n 1)
[ -n "$pico" ] || pico="henüz cevap vermedi (kablo ve ana kod yüklü mü?)"
satir "Pico" "$pico"

guc=$(vcgencmd get_throttled 2>/dev/null || echo okunamadı)
if [ "$guc" = "throttled=0x0" ]; then
  satir "Pi beslemesi" "iyi"
else
  satir "Pi beslemesi" "SORUN VAR, gerilim düşmüş ya da ısınmış ($guc)"
fi
