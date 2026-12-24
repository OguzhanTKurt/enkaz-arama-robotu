# İlk sürüşe kadar testler

Komutlar operatör PC'de, bu klasörün içinde çalışır. Bir test geçmeden sonrakine geçilmez.

| Test | Donanım | Komut | Geçti sayılır |
|---|---|---|---|
| 1 | Pi, kamera, Cat6 | `python robot.py kur` (bir kez), 1 dakika sonra `python robot.py test1` | İki servis çalışıyor, UART hazır, Pi beslemesi iyi, görüntü geliyor |
| 2 | Pertinaksta yalnız Pico, USB ile PC'de | `python robot.py test2` | LED 5 kez yanıp söner, `TEST 2 GEÇTİ`, ana kod yüklenir |
| 3 | + iki INA219 ve ADXL345, robot düz duruyor | `python robot.py test3` | Üç kart da VAR, `TEST 3 GEÇTİ` (batarya yokken 0 V) |
| 4 | + TB6612'ler, motorlar, AOD4184 ve LED, XT30'lar, XT60. Tekerlekler havada, Pi fişi ayrı | `python robot.py test4` | LED önce kısık, sonra tam yanar; İLERİ yazarken o tarafın iki tekerleği de öne döner, akım sıfır değil |
| 5 | XT60 ve USB çekilir, sonra Pi fişi ve XT60 takılır | `python robot.py test5` | `Pico bağlandı` |
| 6 | Aynı, önce tekerlekler havada | `python robot.py sur` | W ile 4 tekerlek ileri; Cat6 çekilince motorlar yarım saniyede durur; L ışığı açar |

- **Acil durdurma:** XT60'ı çek.
- Pico'nun USB'si PC'ye takılıyken Pi fişi pertinakstan ayrı olmalı.
- Fanlar 5 V'a doğrudan bağlıdır, yazılım istemez: güç gelince dönmeleri yeter.
- Pico'da MicroPython yoksa: BOOTSEL'e basılı tutarak USB'yi tak, açılan sürücüye
  <https://micropython.org/download/RPI_PICO/> sayfasındaki en son `.uf2` dosyasını sürükle.
