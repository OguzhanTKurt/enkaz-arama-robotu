<div align="center">

# 🛰️ Enkaz Arama Robotu

**Kablolu (Cat6) haberleşmeli, gerçek zamanlı görüntü ve ses aktarımlı enkaz altı arama-kurtarma robotu**

[![Lisans: MIT](https://img.shields.io/badge/Lisans-MIT-green.svg)](LICENSE)
![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%204%20%2B%20Pico-c51a4a)
![Dil](https://img.shields.io/badge/Dil-Python%20%7C%20MicroPython-3776ab)
![Durum](https://img.shields.io/badge/Durum-Geli%C5%9Ftiriliyor-orange)

Kocaeli Sağlık ve Teknoloji Üniversitesi · Bilgisayar Mühendisliği · Bitirme Projesi

</div>

---

## İçindekiler
- [Neden bu proje?](#neden-bu-proje)
- [Nasıl çalışır?](#nasıl-çalışır)
- [Ölçülebilir hedefler](#ölçülebilir-hedefler)
- [Donanım](#donanım)
- [Yol haritası](#yol-haritası)
- [Depo yapısı](#depo-yapısı)
- [Ekip](#ekip)
- [Katkı ve lisans](#katkı-ve-lisans)

## Neden bu proje?

Deprem sonrası enkazda ilk saatler hayati önemdedir. Enkaz boşluklarına giren küçük robotlar, kurtarma
ekiplerinin göremediği yerleri görmelerini ve enkaz altındakilerle konuşabilmelerini sağlar. Ancak kablosuz
haberleşme beton ve donatı içinde hızla zayıflar; bağlantı koptuğunda robot da görüntü de kaybolur.

Bu proje, haberleşmeyi **ince bir Cat6 kablo** üzerinden taşıyarak bu sorunu ortadan kaldırmayı ve
bunu **ölçülebilir** biçimde göstermeyi amaçlar: gecikme, paket kaybı, görüntü gecikmesi ve güvenlik
davranışları (failsafe, takılma tespiti) sayılarla raporlanır.

## Nasıl çalışır?

```mermaid
flowchart LR
    PC["💻 Operatör PC<br/>görüntü · ses · sürüş"]
    PI["Raspberry Pi 4<br/>kamera · ses kartı · ağ<br/>komut köprüsü"]
    PICO["Raspberry Pi Pico<br/>motor PWM · failsafe<br/>INA219 · ADXL345"]
    DRV["2 × TB6612FNG"]
    MOT["4 × JGA25-370<br/>12 V 60 rpm"]
    BAT["🔋 3S Li-ion + BMS"]

    PC <-- "20 m Cat6<br/>Gigabit Ethernet" --> PI
    PI <-- USB --> PICO
    PICO --> DRV --> MOT
    BAT -. 12 V .-> DRV
    BAT -. "XL4015 → 5 V" .-> PI
```

| Katman | Görev |
|---|---|
| **Operatör PC** | Canlı görüntü ve ses, klavye/joystick ile sürüş, ölçüm kayıtları |
| **Raspberry Pi 4** | Kamera (donanım H.264), USB ses kartı, ağ, PC ↔ Pico komut köprüsü |
| **Raspberry Pi Pico** | Motor PWM ve yumuşak kalkış, failsafe, akım ve eğim ölçümü, takılma tespiti |

**Tasarım kararı:** Motorlar bilinçli olarak Pico'dan sürülür. Pi üzerindeki Linux takılsa ya da yeniden
başlasa bile Pico kendi döngüsünde komut kesintisini algılar ve motorları durdurur.

Mimarinin ayrıntıları: [`docs/mimari.md`](docs/mimari.md)

## Ölçülebilir hedefler

| Metrik | Hedef | Nasıl ölçülür |
|---|---|---|
| Komut kanalı gidiş-dönüş süresi (p95) | **< 50 ms** | PC ↔ Pi yankı testi, CSV kaydı |
| Paket kaybı | **< %0,1** | Numaralı paketler, uzun süreli test |
| Görüntü gecikmesi (camdan cama) | **< 150 ms** | Ekrandaki kronometre + kamera görüntüsü aynı karede |
| Failsafe tepki süresi | **≤ 500 ms** | Kablo çekildikten motorlar durana kadar |
| Takılma tespiti | Akım artışı ≥ %40, ≥ 300 ms | INA219 akım kaydı |

## Donanım

| Grup | Parçalar |
|---|---|
| Hesaplama | Raspberry Pi 4 (8 GB), Raspberry Pi Pico |
| Görüntü ve ses | Raspberry Pi kamera, USB ses kartı, yaka mikrofonu, PAM8403 + hoparlör |
| Tahrik | 4 × JGA25-370 12 V 60 rpm, 2 × TB6612FNG |
| Güç | 3S Li-ion (3 × Orion 18650, 2450 mAh) + BMS, XL4015, 10 A sigorta, XT60/XT30 |
| Sensörler | 2 × INA219 (akım + batarya gerilimi), ADXL345 (eğim) |
| Aydınlatma | 2 × 3 W LED, sabit akım sürücü, PWM ile parlaklık |
| Haberleşme | 20 m Cat6 |

Tam liste: [`docs/donanim.md`](docs/donanim.md) · Güç hattı ve akım bütçesi: [`docs/guc-hatti.md`](docs/guc-hatti.md)

## Yol haritası

Proje, her aşamanın bir öncekinin üzerine eklendiği **modüler** bir sırayla ilerler. Hiçbir parça iki kez
kurulmaz: güç hattı ilk günden son kesitiyle çekilir, her modül konnektörle bağlanır, ileride gelecek
parçalar için yer baştan ayrılır.

| # | Aşama | Bitiş ölçütü | Durum |
|---|---|---|---|
| 0 | Raspberry Pi kurulumu | PC'den şifresiz SSH | ✅ |
| 1 | Cat6 bağlantısı ve sabit IP | 1000 Mb/s bağlantı, ping ve iperf3 sonuçları | 🔄 |
| 2 | Veri alışverişi testi | RTT, kayıp ve jitter CSV'de | ⬜ |
| 3 | Kamera | Canlı görüntü, gecikmesi ölçülmüş | ✅ |
| 4 | Ana güç hattı, Pi bataryada | Yük altında `get_throttled = 0x0` | ⬜ |
| 5 | Pico ve motorlar | 4 motor rampayla dönüyor | ⬜ |
| 6 | Uzaktan sürüş ve failsafe | Kablo çekilince motorlar ≤ 500 ms'de duruyor | ⬜ |
| 7 | Gövde ve saha testi | Engelli ortamda sürüş | ⬜ |
| + | Akım ölçümü, ses, aydınlatma | Ayrılmış konnektörlere takılıyor | ⬜ |

Her aşamanın yapılacaklar listesi: [`docs/yol-haritasi.md`](docs/yol-haritasi.md)

## Depo yapısı

```
├── pi/      Raspberry Pi 4 tarafı (ağ, kamera, ses, komut köprüsü)
├── pico/    Raspberry Pi Pico yazılımı (MicroPython)
├── pc/      Operatör bilgisayarı (kontrol arayüzü, ölçüm araçları)
├── arayuz/  Sürüş arayüzü, çift tıkla açılan Windows programı (Go + web)
├── robot.py Kurulum, test ve sürüş komutları (operatör PC)
└── docs/    Mimari, donanım, güç hattı, yol haritası, ölçüm sonuçları
```

Sürüş arayüzünün son hâli: [EnkazRobotu.exe](../../releases/latest/download/EnkazRobotu.exe). Üstteki **Güncelle** düğmesi programı GitHub'dan, robotu (Pi ve Pico) da Cat6 üzerinden yeniler.
Yeni sürüm yayımlamak için `arayuz/SURUM` dosyasındaki numara artırılır ve altına değişiklikler yazılır; main'e birleşince Windows'ta denenip yayımlanır.

## Ekip

| Kişi | Rol |
|---|---|
| Dr. Öğr. Üyesi Yusuf Gürcan Şahin | Proje yürütücüsü, danışman |
| Oğuzhan Talha Kurt | Donanım, gömülü yazılım, sistem entegrasyonu |
| Muhammed Yusuf Ayar | Yazılım |

## Katkı ve lisans

Öneri ve hata bildirimleri için [issue](../../issues) açabilirsiniz; katkı kuralları [`CONTRIBUTING.md`](CONTRIBUTING.md) dosyasında.
Proje [MIT lisansı](LICENSE) ile açık kaynaktır.
Gürültü azaltmada kullanılan `gtcrn.wasm` başkalarının açık kaynak işidir, lisansları [gtcrn-lisans.txt](arayuz/web/gtcrn-lisans.txt) dosyasındadır.
