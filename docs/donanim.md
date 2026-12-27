# Donanım listesi

## Hesaplama ve görüntü
| Parça | Adet | Not |
|---|---|---|
| Raspberry Pi 4 Model B 8 GB | 1 | Ana bilgisayar |
| Raspberry Pi kamera modülü | 1 | CSI (15 pin) |
| Raspberry Pi Pico | 1 | Motor kontrolü, failsafe, sensörler |
| microSD kart | 1 | Raspberry Pi OS Lite 64-bit |
| Cat6 kablo | 20 m | Robot ↔ operatör PC |

## Tahrik
| Parça | Adet | Not |
|---|---|---|
| JGA25-370 12 V 60 rpm redüktörlü DC motor | 4 | Nominal ~0,3–0,35 A, kilitlenme ~1,3 A |
| TB6612FNG çift kanallı motor sürücü | 2 | Her palete bir sürücü, her motora bir kanal |

## Güç
| Parça | Adet | Not |
|---|---|---|
| 3S Li-ion paket (3 × Orion 18650, 2450 mAh) | 1 | 10,8–12,6 V, BMS'li (punta) |
| 3S BMS 8 A (balanssız) | 1 | Pakete puntalı |
| 3S şarj modülü 12,6 V Type-C | 1 | |
| XL4015 5 A gerilim düşürücü | 1 | Pi + fanlar + amfi için 5,1 V |
| 5×20 mm cam sigorta 10 A + panel sigorta yuvası | 1 | Paketin artı ucuna yakın |
| XT60 konnektör çifti | 2 | Batarya ↔ ana hat (ana şalter görevi), şarj ucu |
| XT30 konnektör çifti | 6 | Kollar ve INA219 yerleri |
| Güç kablosu ~0,75 mm² (≈18 AWG) | — | Ana hat ve kollar |
| 5 V fan | 2 | |

## Sensörler
| Parça | Adet | I²C adresi | Not |
|---|---|---|---|
| INA219 (0,1 Ω, ±3,2 A) | 2 | 0x40, 0x41 (A0 köprülü) | Sol/sağ sürücü VM hattı; batarya gerilimi de buradan okunur |
| ADXL345 | 1 | 0x53 | Eğim / devrilme uyarısı |

## Ses
| Parça | Adet | Not |
|---|---|---|
| VegGieg USB ses kartı (ayrı mikrofon ve kulaklık girişi) | 1 | Linux'ta sürücüsüz |
| Yaka mikrofonu, 3,5 mm TRS | 1 | Ses kartının mikrofon girişine |
| PAM8403 amfi | 1 | Ses kartı çıkışı → hoparlör |
| Hoparlör 1,5 W 8 Ω 20×30 mm | 1 | |

## Aydınlatma
| Parça | Adet | Not |
|---|---|---|
| 5730 5 V 3 W LED modül | 2 | Paralel |
| XL4015 ACAV (sabit akım) | 1 | LED sürücüsü |
| AOD4184 MOSFET modül | 1 | Pico'dan PWM ile parlaklık |

## Bağlantı elemanları
| Parça | Adet | Kullanım |
|---|---|---|
| JST kablo çifti 10 cm | 10 | Motorlar, fanlar, LED modülleri, hoparlör |
| Dupont dişi-dişi / dişi-erkek 20 cm | 1'er set | Sinyal hatları |
| 1×40 erkek header | 5 | Modüllere lehimlenecek |
| Makaron seti | 1 | |
