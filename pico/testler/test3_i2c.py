"""Test 3: I2C hattındaki üç kart: iki INA219 (akım, gerilim) ve ADXL345 (eğim).

Robot masada düz dururken çalıştırılır.
"""
import struct
import time
from machine import I2C, Pin

TARAFLAR = ((0x40, "Sol"), (0x41, "Sağ"))
ADXL = 0x53

i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=100000, timeout=5000)


def gerilim(adres):
    bara = i2c.readfrom_mem(adres, 0x02, 2)
    return ((bara[0] << 8 | bara[1]) >> 3) * 0.004


def adxl_testi():
    """Kimliği ve yerçekimini kontrol eder; geçtiyse True."""
    if ADXL not in bulunan:
        print("ADXL345 (0x53): YOK")
        if 0x1D in bulunan:
            print("  Kart 0x1D adresinde: SDO pini GND'ye bağlı değil.")
        else:
            print("  VCC ve CS 3V3'te, GND ve SDO GND'de mi? SDA ve SCL tellerine de bak.")
        return False
    if i2c.readfrom_mem(ADXL, 0x00, 1)[0] != 0xE5:
        print("ADXL345 (0x53): başka bir kart cevap veriyor")
        return False
    i2c.writeto_mem(ADXL, 0x31, b"\x08")       # tam çözünürlük, 256 = 1 g
    i2c.writeto_mem(ADXL, 0x2D, b"\x08")       # ölçümü başlat
    time.sleep(0.1)
    x, y, z = (v / 256 for v in struct.unpack("<hhh", i2c.readfrom_mem(ADXL, 0x32, 6)))
    print("ADXL345 (0x53): VAR   x %.2f  y %.2f  z %.2f g" % (x, y, z))
    if not 0.8 < (x * x + y * y + z * z) ** 0.5 < 1.2:
        print("  Toplam 1 g olmalıydı. Robot kıpırdamadan dururken tekrar dene.")
        return False
    if abs(z) < 0.8:
        print("  Uyarı: kart yatay durmuyor, ters dönme algısı için düz takılmalı.")
    return True


def ina_testi():
    """İki INA219'u ve bara gerilimlerini kontrol eder; geçtiyse True."""
    eksik = [adres for adres, _ in TARAFLAR if adres not in bulunan]
    for adres, taraf in TARAFLAR:
        print("%s INA219 (0x%02x): %s" % (taraf, adres, "YOK" if adres in eksik else "VAR"))
    if len(eksik) == 2:
        print("  3V3, GND, SDA (A12) ve SCL (A13) tellerine bak.")
    elif eksik == [0x41]:
        print("  Sağ kartın A0 köprüsü lehimli mi? Değilse iki kart aynı adreste kalır.")
    elif eksik == [0x40]:
        print("  Sol kartın A0 köprüsü BOŞ olmalı.")
    if eksik:
        return False
    time.sleep(0.1)
    olcum = [gerilim(adres) for adres, _ in TARAFLAR]
    print("  Sol: %.2f V   Sağ: %.2f V" % tuple(olcum))
    if max(olcum) < 1:
        print("  Batarya bağlı değilken 0 V normal.")
    elif not (min(olcum) > 9 and max(olcum) < 13):
        print("  İki taraf da 9-13 V olmalı. Düşük çıkan tarafın XT30'una ve")
        print("  Vin+ / Vin- kablolarına bak.")
        return False
    return True


bulunan = i2c.scan()
ina_tamam = ina_testi()
adxl_tamam = adxl_testi()
if ina_tamam and adxl_tamam:
    print("TEST 3 GEÇTİ: üç kart da çalışıyor.")
else:
    print("TEST 3 KALDI: yukarıdaki notlara bak.")
