#!/usr/bin/env bash
# Pi tarafının tek ekranlık durum özeti. Hiçbir ayarı değiştirmez.
satir() { printf '%-14s %s\n' "$1:" "$2"; }

for s in kamera kopru; do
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

if [ ! -e /dev/serial0 ]; then
  satir "UART" "KAPALI (kur adımını tekrarla)"
elif grep -qE 'console=(serial0|ttyS0|ttyAMA0)' /proc/cmdline; then
  satir "UART" "MEŞGUL (Pi'yi yeniden başlat)"
else
  satir "UART" "hazır"
fi

pico=$(journalctl -b -u robot-kopru -o cat 2>/dev/null | grep '^Pico' | tail -n 1)
[ -n "$pico" ] || pico="henüz cevap vermedi (Test 5'ten önce normal)"
satir "Pico" "$pico"

guc=$(vcgencmd get_throttled 2>/dev/null || echo okunamadı)
if [ "$guc" = "throttled=0x0" ]; then
  satir "Pi beslemesi" "iyi"
else
  satir "Pi beslemesi" "SORUN VAR, gerilim düşmüş ya da ısınmış ($guc)"
fi
