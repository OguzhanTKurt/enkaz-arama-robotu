# Yol haritası

Her aşama bir öncekinin üzerine eklenir; geçici kurulum yapılmaz.

## 0 · Raspberry Pi kurulumu ✅
- [x] Raspberry Pi OS Lite 64-bit (Debian 13 Trixie)
- [x] Hostname `pi`, SSH açık
- [x] PC'den anahtarla şifresiz SSH

## 1 · Cat6 bağlantısı 🔄
- [x] Sistem güncellemesi, `iperf3`
- [x] Pi `eth0` → `192.168.50.2/24` (NetworkManager, ağ geçidi yok)
- [x] PC Ethernet → `192.168.50.1/24`
- [x] Bağlantı hızı 1000 Mb/s (1 m referans)
- [ ] `ping` (20 paket) ve 10 dakikalık uzun ping
- [x] `iperf3` iki yönde, 1 m referans: 949 / 911 Mbit/s
- [ ] Aynı testler 20 m robot kablosuyla
- [ ] Sonuçlar `docs/olcumler/` altında

## 2 · Veri alışverişi testi
- [ ] Numaralı UDP yankı aracı (PC ve Pi)
- [ ] RTT (ortalama, p95, en kötü), kayıp, jitter
- [ ] CSV kaydı ve özet rapor

## 3 · Kamera ✅
- [x] `rpicam-hello` ile kamera testi (OV5647)
- [x] H.264 → TCP yayın, PC'de ffplay ile oynatma
- [x] Camdan cama gecikme ölçümü: ~210 ms (720p30)

## 4 · Ana güç hattı, Pi bataryada
- [ ] Batarya → XT60 → sigorta → dağıtım
- [ ] XL4015 çıkışı 5,1–5,2 V'a ayarlı, Pi USB-C ile besleniyor
- [ ] Fanlar bağlı
- [ ] Motor kolları (XT30) hazır, boşta bekliyor
- [ ] Yük altında `vcgencmd get_throttled` = `0x0`

## 5 · Pico ve motorlar
- [ ] Pico MicroPython, pin planı ([mimari](mimari.md))
- [ ] TB6612FNG'ler kollara takılı, motorlar JST ile bağlı
- [ ] 20 kHz PWM, yumuşak kalkış rampası
- [ ] Tek motor → dört motor testi

## 6 · Uzaktan sürüş ve failsafe
- [ ] PC kontrol arayüzü (klavye/joystick)
- [ ] Pi komut köprüsü (UDP ↔ USB seri)
- [ ] Pico failsafe: 500 ms komut yoksa dur
- [ ] Kablo çekme testi, tepki süresi ölçümü

## 7 · Gövde ve saha testi
- [ ] Gövde (PETG) ve palet/tekerlek (TPU)
- [ ] Modüllerin gövdeye takılması
- [ ] Engelli ortamda sürüş, rampa, kablo sürükleme

## + · Eklentiler
- [ ] INA219 ×2: akım ölçümü, takılma tespiti, batarya gerilimi ve düşük batarya kapatması
- [ ] ADXL345: eğim ve devrilme uyarısı
- [ ] Ses: USB ses kartı, yaka mikrofonu, PAM8403, hoparlör
- [ ] Aydınlatma: sabit akım sürücü, PWM ile parlaklık
