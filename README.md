# Enkaz Arama Robotu

Kablolu (Cat6) haberleşme altyapılı, gerçek zamanlı görüntü ve ses aktarımlı enkaz altı arama-kurtarma robotu.
Kastamonu Üniversitesi Bilgisayar Mühendisliği bitirme projesi.

Robot, enkaz içine 20 m'lik ince Cat6 kabloyla bağlı olarak girer. Operatör bilgisayarı ile robot arasındaki
tüm görüntü, ses ve komut trafiği bu kablo üzerinden akar; robot kendi bataryasıyla çalışır.

## Mimari

```
 Operatör PC ──── 20 m Cat6 (Gigabit Ethernet) ──── Raspberry Pi 4 ── USB ── Raspberry Pi Pico
  (görüntü, ses,                                      (kamera, ses,          (motor PWM, failsafe,
   kontrol arayüzü)                                    ağ, komut köprüsü)     INA219, ADXL345)
                                                                                 │
                                                                     2 × TB6612FNG ── 4 × JGA25-370
```

| Katman | Görev |
|---|---|
| **PC** | Görüntü/ses alma, klavye/joystick ile sürüş, ölçüm kayıtları |
| **Raspberry Pi 4** | Kamera (H.264), USB ses kartı, ağ, PC ↔ Pico komut köprüsü |
| **Raspberry Pi Pico** | Motor PWM ve rampa, failsafe (komut kesilirse dur), akım ve eğim ölçümü, takılma tespiti |

Motorlar bilinçli olarak Pico'dan sürülür: Pi'deki Linux takılsa bile Pico kendi döngüsünde komut kesintisini
algılayıp motorları durdurur.

## Donanım

Ayrıntılı liste ve bağlantılar için [`docs/donanim.md`](docs/donanim.md) ve [`docs/guc-hatti.md`](docs/guc-hatti.md).

## Yol haritası

| Aşama | İş | Bitiş ölçütü | Durum |
|---|---|---|---|
| 0 | Pi kurulumu (Raspberry Pi OS Lite 64-bit) | PC'den SSH ile bağlanılıyor | ⏳ |
| 1 | Cat6 bağlantısı, sabit IP | ping ve iperf3 sonuçları alındı | ⬜ |
| 2 | Veri alışverişi testi | RTT, kayıp ve jitter ölçülüp CSV'ye yazıldı | ⬜ |
| 3 | Kamera | Görüntü PC'ye geliyor, gecikmesi ölçüldü | ⬜ |
| 4 | Ana güç hattı, Pi'nin bataryaya geçmesi | Yük altında `vcgencmd get_throttled` = `0x0` | ⬜ |
| 5 | Pico ve motorlar | 4 motor rampayla dönüyor | ⬜ |
| 6 | Uzaktan sürüş ve failsafe | Kablo çekilince motorlar duruyor | ⬜ |
| 7 | Gövde ve saha testi | Modüller gövdede, engelli ortamda sürüş | ⬜ |
| + | INA219, ses, LED | Önceden ayrılan konnektörlere takılıyor | ⬜ |

**Kural:** Hiçbir şey iki kez kurulmaz. Güç hattı ilk günden son kesitiyle çekilir, her modül konnektörle
bağlanır, sonradan gelecek parçalar için (ör. INA219) hatlarda önceden yer bırakılır.

## Klasör yapısı

```
pi/     Raspberry Pi 4 tarafı (ağ, kamera, ses, komut köprüsü)
pico/   Raspberry Pi Pico yazılımı (MicroPython)
pc/     Operatör bilgisayarı tarafı (kontrol arayüzü, ölçüm araçları)
docs/   Donanım listesi, bağlantı şemaları, ölçüm sonuçları
```

## Lisans

MIT — bkz. [`LICENSE`](LICENSE).
