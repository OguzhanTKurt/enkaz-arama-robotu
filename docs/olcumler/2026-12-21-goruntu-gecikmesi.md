# Görüntü gecikmesi (camdan cama) — ilk ölçüm

- **Tarih:** 21.12.2026
- **Kamera:** OV5647 (Raspberry Pi kamera), Raspberry Pi 4
- **Yayın:** `rpicam-vid` H.264, 1280×720, 30 fps, 3 Mbit/s, anahtar kare 15, TCP (`pi/kamera_yayin.sh`)
- **İzleme:** `ffplay` (`pc/goruntu_al.ps1`), 1 m Cat6
- **Yöntem:** PC ekranında milisaniyeli kronometre; kamera ekrana çevrili. Telefonla çekilen fotoğrafta
  gerçek kronometre ile görüntüdeki kronometre arasındaki fark okundu. Ölçüme monitör yenileme ve
  tarayıcı çizim süresi de dahildir.

## Sonuçlar

| Ayar | Ölçümler | Ortalama |
|---|---|---|
| ffplay varsayılan (`-f h264`, kare hızı varsayılan 25) | 803, 809, ~818 ms | ~810 ms |
| ffplay `-framerate 30 -sync ext -vf setpts=0` | 236, 187 ms | **~210 ms** |

## Yorum

İlk ayarda ffplay akışı 25 fps sanıyor, kamera 30 fps gönderiyordu; kareler oynatıcıda birikti ve
gecikme sürekli arttı. Gerçek kare hızı verilip kareler geldiği anda gösterilince gecikme ~210 ms'ye indi.
Hedef 150 ms'ye inmek gerekirse ilk adım 640×480 @ 60 fps denemek (kare süresi 33 → 16 ms).
