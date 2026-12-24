"""Test 3: iki INA219 bulunuyor mu, batarya gerilimini doğru okuyor mu."""
import time
from machine import I2C, Pin

TARAFLAR = ((0x40, "Sol"), (0x41, "Sağ"))

i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=100000, timeout=5000)


def gerilim(adres):
    bara = i2c.readfrom_mem(adres, 0x02, 2)
    return ((bara[0] << 8 | bara[1]) >> 3) * 0.004


bulunan = i2c.scan()
eksik = [adres for adres, _ in TARAFLAR if adres not in bulunan]
for adres, taraf in TARAFLAR:
    print("%s INA219 (0x%02x): %s" % (taraf, adres, "YOK" if adres in eksik else "VAR"))

if len(eksik) == 2:
    print("TEST 3 KALDI: ikisi de yok. 3V3, GND, SDA (A12) ve SCL (A13) tellerine bak.")
elif eksik == [0x41]:
    print("TEST 3 KALDI: sağ INA219 yok. Kartın üstündeki A0 köprüsü lehimli mi?")
    print("Lehimli değilse iki kart aynı adreste kalır.")
elif eksik == [0x40]:
    print("TEST 3 KALDI: sol INA219 yok. Bu kartta A0 köprüsü BOŞ olmalı.")
else:
    time.sleep(0.1)
    olcum = [gerilim(adres) for adres, _ in TARAFLAR]
    print("Sol: %.2f V   Sağ: %.2f V" % tuple(olcum))
    if max(olcum) < 1:
        print("TEST 3 GEÇTİ: iki sensör de bulundu. Batarya bağlı değilken 0 V normal.")
    elif min(olcum) > 9 and max(olcum) < 13:
        print("TEST 3 GEÇTİ: iki sensör de bulundu, iki tarafa da batarya gerilimi geliyor.")
    else:
        print("TEST 3 KALDI: iki taraf da 9-13 V olmalı. Düşük çıkan tarafın XT30'una ve")
        print("Vin+ / Vin- kablolarına bak.")
