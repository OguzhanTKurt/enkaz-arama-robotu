# Güç hattı

```
3S paket (BMS) ─ XT60 ─ sigorta 10 A ─ dağıtım (lehimli yıldız) ─┬─ XT30 ─ XL4015 (5,1 V) ─┬─ Pi 4 (USB-C)
   (XT60 = ana şalter)                                           │                          ├─ 2 × 5 V fan (JST)
                                                                 │                          └─ PAM8403
                                                                 ├─ XT30 ─ [INA219 #1] ─ XT30 ─ Sol TB6612 VM
                                                                 ├─ XT30 ─ [INA219 #2] ─ XT30 ─ Sağ TB6612 VM
                                                                 └─ XT30 ─ XL4015 ACAV (sabit akım) ─ AOD4184 ─ 2 × LED
```

## Akım bütçesi (12 V hattı, tahmini)

| Yük | Normal | En fazla |
|---|---|---|
| 4 × JGA25-370 | ~1,4 A | 5,2 A (dördü kilitli, anlık) |
| Pi 4 + kamera + ses kartı (XL4015 üzerinden) | ~0,9 A | ~1,4 A |
| Fanlar + amfi | ~0,1 A | ~0,2 A |
| LED (XL4015 ACAV üzerinden) | ~0,3 A | ~0,4 A |
| **Toplam** | **~2,7 A** | **~7,2 A** |

Sınırlar: BMS 8 A sürekli, sigorta 10 A. Hücrelerin (Orion 2450 mAh) sürekli akım sınırı doğrulanmadı.

## Kurallar

- Pi bağlanmadan önce XL4015 çıkışı multimetreyle **5,1–5,2 V**'a ayarlanır.
- Batarya gerilimi INA219'lardan okunur; paket **9,9 V**'a (3,3 V/hücre) düşünce yazılım uyarır ve güvenli kapatır.
- LED sürücüsünde (XL4015 ACAV) gerilim ayarı LED çalışma geriliminin biraz üstüne (~3,5 V) çekilir; PWM ile açılışta akım sıçraması olmasın.
- Bütün GND'ler ortaktır.
