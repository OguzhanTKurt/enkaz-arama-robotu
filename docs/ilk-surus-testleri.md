# İlk sürüşe kadar testler

Komutlar operatör PC'de, bu klasörün içinde çalışır. Bir test geçmeden sonrakine geçilmez.

| Test | Donanım | Komut | Geçti sayılır |
|---|---|---|---|
| 1 | Pi, kamera, Cat6 | `python robot.py kur` (bir kez), 1 dakika sonra `python robot.py test1` | İki servis çalışıyor, Pi beslemesi iyi, görüntü geliyor |
| 2 | Pertinaksta yalnız Pico, USB ile PC'de | `python robot.py test2` | LED 5 kez yanıp söner, `TEST 2 GEÇTİ`, ana kod yüklenir |
| 3 | + iki INA219 ve ADXL345, robot düz duruyor | `python robot.py test3` | Üç kart da VAR, `TEST 3 GEÇTİ` (batarya yokken 0 V) |
| 4 | + TB6612'ler, motorlar, AOD4184 ve LED, XT30'lar, XT60. Tekerlekler havada | `python robot.py test4` | LED önce kısık, sonra tam yanar; İLERİ yazarken o tarafın iki tekerleği de öne döner, akım sıfır değil |
| 5 | XT60 çekiliyken Pico'nun USB'si PC'den çıkarılıp Pi'nin USB portuna takılır, sonra XT60 takılır | `python robot.py test5` | `Pico USB: takılı`, `Pico: Pico bağlandı (USB)` |
| 6 | Aynı, önce tekerlekler havada | `python robot.py sur` | W ile 4 tekerlek ileri; Cat6 çekilince motorlar yarım saniyede durur; L ışığı açar |

- **Acil durdurma:** XT60'ı çek.
- **Bir tarafın iki tekerleği de ters dönüyorsa:** `python robot.py cevir sol` (ya da `sag`), sonra yönlere yeniden bakılır. Yalnız bir tekerlek tersse o motorun iki teli değiştirilir.
- **Yazılım değişince:** arayüzdeki **Güncelle** düğmesi Pi'yi de Pico'yu da yeniler. Elle: `python robot.py yukle`. Pi tarafı değişince `python robot.py kur`.
- `cevir` ve `yukle`, Pico PC'ye takılı değilse Pi üzerinden çalışır; Pico'yu sökmek gerekmez.
- **Dururken akım görünüyorsa:** `python robot.py teshis` motorları döndürmeden nedenini araştırır.
- **Ses:** USB ses kartı Pi'ye takılıyken `python robot.py ses` servisi kurar, kartı ve mikrofonu dener.
- **Sürüş arayüzü:** test 6 yerine `arayuz/` klasöründeki Windows programıyla da sürülebilir.
- **Pi–Pico bağlantısı USB'dir**, Pico gücünü de oradan alır. İleride UART'a dönülürse kod değişmez: dört tel
  (5 V, GND, Pi pin 8 → GP1, Pi pin 10 ← GP0) bağlanır, USB çıkarılır; köprü kendisi UART'a geçer.
  İki bağlantı aynı anda takılmaz.
- Fanlar 5 V'a doğrudan bağlıdır, yazılım istemez: güç gelince dönmeleri yeter.
- Pico'da MicroPython yoksa: BOOTSEL'e basılı tutarak USB'yi tak, açılan sürücüye
  <https://micropython.org/download/RPI_PICO/> sayfasındaki en son `.uf2` dosyasını sürükle.
