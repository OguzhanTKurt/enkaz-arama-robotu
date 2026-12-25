"""Teşhis: motorlar dururken görünen akım gerçek mi, nereden geliyor.

Motorları döndürmez (PWM hep 0). Her durumda iki tarafın akımını ve gerilimini ölçer;
bir taraf AKIM_SINIRI'nı geçerse sürücüleri kapatır.
"""
import time
from machine import I2C, Pin, PWM

AKIM_SINIRI = 2.2         # A
SONT = 0.1                # ohm
SURUS_AYARI = b"\x3E\xEF"  # main.py'nin kullandığı ölçüm ayarı
TEST4_AYARI = b"\x39\x9F"  # INA219'un açılış ayarı (test 4 bunu kullanır)

stby = Pin(14, Pin.OUT, value=0)
pwmler = []
for gp in (2, 8):
    p = PWM(Pin(gp))
    p.freq(20000)
    p.duty_u16(0)
    pwmler.append(p)
SOL = (Pin(3, Pin.OUT, value=0), Pin(4, Pin.OUT, value=0))
SAG = (Pin(9, Pin.OUT, value=0), Pin(10, Pin.OUT, value=0))


def hat(hiz, ayar):
    i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=hiz, timeout=5000)
    for adres in (0x40, 0x41):
        i2c.writeto_mem(adres, 0x00, ayar)
    time.sleep_ms(60)
    for ad, adres in (("sol", 0x40), ("sağ", 0x41)):
        geri = i2c.readfrom_mem(adres, 0x00, 2)
        print("[%d kHz, %s INA219 ayarı: yazılan %02X%02X, okunan %02X%02X]" % (
            hiz // 1000, ad, ayar[0], ayar[1], geri[0], geri[1]))
    return i2c


def olc(i2c, adres):
    sont = i2c.readfrom_mem(adres, 0x01, 2)
    bara = i2c.readfrom_mem(adres, 0x02, 2)
    ham = sont[0] << 8 | sont[1]
    if ham > 32767:
        ham -= 65536
    # Şöntün bir adımı 10 uV
    return ham * 0.00001 / SONT, ((bara[0] << 8 | bara[1]) >> 3) * 0.004


def durum(ad, acik, sol, sag, i2c):
    """Pinleri kurar, 0,6 s ölçer, sürücüleri kapatır. (sol A, sol V, sağ A, sağ V) döner."""
    for (in1, in2), (a, b) in ((SOL, sol), (SAG, sag)):
        in1.value(a)
        in2.value(b)
    stby.value(acik)
    toplam = [0, 0, 0, 0]
    sayi = 0
    kesildi = False
    try:
        for tur in range(12):
            time.sleep_ms(50)
            deger = olc(i2c, 0x40) + olc(i2c, 0x41)
            if max(abs(deger[0]), abs(deger[2])) > AKIM_SINIRI:
                kesildi = True
                toplam, sayi = list(deger), 1
                break
            if tur >= 2:                   # ilk 100 ms'yi sayma
                toplam = [t + d for t, d in zip(toplam, deger)]
                sayi += 1
    finally:
        stby.value(0)
    sonuc = [t / sayi for t in toplam]
    print("%s\n    sol %+.2f A  %.2f V (ham %+d)    sağ %+.2f A  %.2f V (ham %+d)%s" % (
        ad, sonuc[0], sonuc[1], round(sonuc[0] * SONT / 0.00001),
        sonuc[2], sonuc[3], round(sonuc[2] * SONT / 0.00001),
        "   SINIR AŞILDI, KESİLDİ" if kesildi else ""))
    time.sleep_ms(400)
    return sonuc


def yorum(i, kapali, serbest, tek, fren, fren2, test4):
    """i: 0 sol, 2 sağ. tek: yalnız bu tarafın frende olduğu ölçüm."""
    if abs(kapali[i]) > 0.1:
        return "sürücü KAPALIYKEN bile akım okunuyor (%+.2f A)" % kapali[i]
    if abs(serbest[i]) > 0.1:
        return "sürücü açılınca, fren yokken de akım var (%+.2f A)" % serbest[i]
    if abs(fren[i]) < 0.1:
        return "dururken akım yok, sorun bu testte görülmedi"
    akim = tek[i]
    if abs(akim) < 0.1:
        return "akım yalnız iki taraf birden frendeyken var (%+.2f A)" % fren[i]
    # Gerçek akım şöntte en az akım x 0,1 ohm düşürür. Öbür tarafa göre bakılır ki
    # bataryanın kendi gerilim oynaması sonucu etkilemesin.
    oteki = 2 - i
    dusus = (kapali[i + 1] - kapali[oteki + 1]) - (tek[i + 1] - tek[oteki + 1])
    if dusus > abs(akim) * SONT * 0.6:
        sonuc = "akım GERÇEK"
    elif akim < 0:
        sonuc = "belirsiz (akım eksi)"
    else:
        sonuc = "ÖLÇÜM HATASI gibi"
    metin = "yalnız frende %+.2f A, gerilim farkı %.2f V: %s" % (akim, dusus, sonuc)
    if abs(test4[i]) < 0.1:
        metin += "; test 4'ün ölçüm ayarıyla kayboluyor"
    if abs(fren2[i]) < 0.1:
        metin += "; öbür fren yönteminde akım yok"
    return metin


def teshis():
    i2c = hat(400000, SURUS_AYARI)
    kapali = durum("1) Sürücüler kapalı", 0, (0, 0), (0, 0), i2c)
    if kapali[1] < 9 or kapali[3] < 9:
        print("SONUÇ: bir tarafa batarya gelmiyor, XT60 ve XT30'lara bak.")
        return
    serbest = durum("2) Açık, fren yok", 1, (0, 0), (0, 0), i2c)
    tek_sol = durum("3) Yalnız sol frende", 1, (1, 1), (0, 0), i2c)
    tek_sag = durum("4) Yalnız sağ frende", 1, (0, 0), (1, 1), i2c)
    fren = durum("5) İkisi de frende (sürüş kodunun duruşu)", 1, (1, 1), (1, 1), i2c)
    fren2 = durum("6) Öbür fren yöntemi (PWM 0)", 1, (1, 0), (1, 0), i2c)
    i2c = hat(100000, TEST4_AYARI)
    test4 = durum("7) 5'in aynısı, test 4'ün ölçüm ayarıyla", 1, (1, 1), (1, 1), i2c)
    print("SONUÇ")
    for taraf, i, tek in (("Sol", 0, tek_sol), ("Sağ", 2, tek_sag)):
        print("  %s: %s" % (taraf, yorum(i, kapali, serbest, tek, fren, fren2, test4)))


try:
    teshis()
except OSError:
    print("SONUÇ: INA219'lardan biri cevap vermedi, ölçüm yarım kaldı.")
finally:
    stby.value(0)
    for p in pwmler:
        p.duty_u16(0)
    for pin in SOL + SAG:
        pin.value(0)
