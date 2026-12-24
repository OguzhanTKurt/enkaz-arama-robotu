"""Test 4: önce LED, sonra motorlar.

Sol ileri, sol geri, sağ ileri, sağ geri (2'şer saniye, %40).

Tekerlekler havada olmalı. Acil durumda XT60 çekilir.
"""
import time
from machine import I2C, Pin, PWM

try:
    from ayar import SAG_YON, SOL_YON      # robot.py testten önce yükler
except ImportError:
    SOL_YON = SAG_YON = 1

HIZ = 40                  # %
AKIM_SINIRI = 2.0         # A, taraf başına; aşılırsa test durur

stby = Pin(14, Pin.OUT, value=0)
i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=100000, timeout=5000)
# (PWM, IN1, IN2, INA219 adresi, yön)
TARAFLAR = {"SOL": (2, 3, 4, 0x40, SOL_YON), "SAĞ": (8, 9, 10, 0x41, SAG_YON)}


def olc(adres):
    """(V, A) döner; sensör cevap vermezse None."""
    try:
        sont = i2c.readfrom_mem(adres, 0x01, 2)
        bara = i2c.readfrom_mem(adres, 0x02, 2)
    except OSError:
        return None
    ham = sont[0] << 8 | sont[1]
    if ham > 32767:
        ham -= 65536
    return ((bara[0] << 8 | bara[1]) >> 3) * 0.004, abs(ham) * 0.0001


def dondur(taraf, ileri):
    """Bir tarafı 2 s döndürür. Akım sınırı aşılırsa False döner."""
    pwm_no, in1, in2, adres, yon = TARAFLAR[taraf]
    print("%s taraf %s" % (taraf, "İLERİ" if ileri else "GERİ"))
    pwm = PWM(Pin(pwm_no))
    pwm.freq(20000)
    pwm.duty_u16(0)
    duz = ileri == (yon > 0)
    Pin(in1, Pin.OUT, value=1 if duz else 0)
    Pin(in2, Pin.OUT, value=0 if duz else 1)
    akimlar = []
    try:
        stby.value(1)
        for adim in range(40):             # 40 x 50 ms; ilk 0,5 s rampa
            pwm.duty_u16(min(adim + 1, 10) * HIZ * 65535 // 1000)
            time.sleep_ms(50)
            olcum = olc(adres)
            if olcum is None:
                continue
            if olcum[1] > AKIM_SINIRI:
                print("TEST 4 KALDI: akım %.1f A, motor durduruldu." % olcum[1])
                print("Tekerlek sıkışmış ya da motor telleri birbirine değiyor olabilir.")
                return False
            if adim >= 15:
                akimlar.append(olcum[1])
    finally:
        pwm.duty_u16(0)
        stby.value(0)
    if akimlar:
        akim = sum(akimlar) / len(akimlar)
        uyari = "   <-- bu taraf akım çekmiyor" if akim < 0.02 else ""
        print("   akım: %.2f A%s" % (akim, uyari))
    else:
        print("   akım ölçülemedi, INA219 cevap vermiyor")
    time.sleep(1)
    return True


def led_testi():
    led = PWM(Pin(15))
    led.freq(1000)
    try:
        for yuzde in (25, 100):
            print("LED %%%d yanıyor" % yuzde)
            led.duty_u16(yuzde * 65535 // 100)
            time.sleep(2)
    finally:
        led.duty_u16(0)
    print("   (LED henüz bağlı değilse yanmaması normal)")


def test():
    for taraf in ("SOL", "SAĞ"):
        olcum = olc(TARAFLAR[taraf][3])
        if olcum and olcum[0] < 9:
            print("TEST 4 BAŞLAMADI: %s tarafa batarya gelmiyor (%.1f V)." % (taraf, olcum[0]))
            print("XT60 ve iki XT30 takılı mı?")
            return
    led_testi()
    for kalan in (3, 2, 1):
        print("Motorlar başlıyor: %d" % kalan)
        time.sleep(1)
    for taraf in ("SOL", "SAĞ"):
        for ileri in (True, False):
            if not dondur(taraf, ileri):
                return
    print("TEST 4 BİTTİ. İLERİ yazarken o tarafın iki tekerleği de robotu öne")
    print("götürecek yöne döndüyse geçti. Değilse:")
    print("  - Bir tarafın iki tekerleği de ters: python robot.py cevir sol  (ya da sag)")
    print("  - Yalnız bir tekerlek ters: XT60'ı çek, o motorun iki telini değiştir.")
    print("Sonra testi tekrarla.")


try:
    test()
finally:
    stby.value(0)
