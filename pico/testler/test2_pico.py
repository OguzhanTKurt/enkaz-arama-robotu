"""Test 2: Pico çalışıyor mu, pertinaksta kısa devre var mı.

Pertinaksta YALNIZ Pico takılıyken çalıştırılır; INA219'lar, ADXL345, TB6612'ler,
AOD4184 (LED), Pi fişi ve batarya ayrı olmalı. Kısa devreyi bulur, kopuk ya da yanlış yere giden teli bulamaz.
"""
import time
from machine import Pin

# GP numarası: (pertinaks deliği, görevi)
PINLER = {
    0: ("H31", "Pi RX"), 1: ("H30", "Pi TX"), 2: ("H28", "sol PWM"),
    3: ("H27", "sol IN1"), 4: ("H26", "sol IN2"), 5: ("H25", "boş"),
    6: ("H23", "boş"), 7: ("H22", "boş"), 8: ("H21", "sağ PWM"),
    9: ("H20", "sağ IN1"), 10: ("H18", "sağ IN2"), 11: ("H17", "boş"),
    12: ("H16", "boş"), 13: ("H15", "boş"), 14: ("H13", "STBY"),
    15: ("H12", "LED"), 16: ("A12", "SDA"), 17: ("A13", "SCL"),
}


def ad(gp):
    return "%s (GP%d, %s)" % (PINLER[gp][0], gp, PINLER[gp][1])


def hepsi_giris(cekme):
    for gp in PINLER:
        Pin(gp, Pin.IN, cekme)
    time.sleep_ms(5)


def kisa_devreler():
    hatalar = []
    hepsi_giris(Pin.PULL_UP)
    for gp in PINLER:
        if Pin(gp).value() == 0:
            hatalar.append(ad(gp) + " GND'ye değiyor")
    hepsi_giris(Pin.PULL_DOWN)
    for gp in PINLER:
        if Pin(gp).value() == 1:
            hatalar.append(ad(gp) + " 3V3'e ya da 5 V'a değiyor")
    if hatalar:                # beslemeye kısa devre varken pin sürülmez
        return hatalar
    hepsi_giris(Pin.PULL_UP)
    for gp in PINLER:
        Pin(gp, Pin.OUT, value=0)
        time.sleep_ms(2)
        for diger in PINLER:
            if diger > gp and Pin(diger).value() == 0:
                hatalar.append(ad(gp) + " ile " + ad(diger) + " birbirine değiyor")
        Pin(gp, Pin.IN, Pin.PULL_UP)
        time.sleep_ms(2)
    return hatalar


print("Pico bağlandı. Üstündeki LED 5 kez yanıp sönecek.")
led = Pin("LED", Pin.OUT)
for _ in range(5):
    led.value(1)
    time.sleep(0.2)
    led.value(0)
    time.sleep(0.2)

hatalar = kisa_devreler()
for gp in PINLER:
    Pin(gp, Pin.IN, None)

if hatalar:
    print("TEST 2 KALDI:")
    for h in hatalar:
        print("  -", h)
    print("Pertinaksta Pico'dan başka kart ya da AOD4184 takılıysa çıkarıp tekrar dene.")
    print("Değilse yukarıdaki deliklerin lehimine bak.")
    raise RuntimeError("kısa devre")
print("TEST 2 GEÇTİ: Pico çalışıyor, kısa devre yok.")
