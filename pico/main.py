"""Motor sürücü ve failsafe (Raspberry Pi Pico, MicroPython).

Pi'den gelen komutla motorları sürer. Aynı taraftaki iki motor sürücünün
dibinde köprülüdür; her taraf tek bir PWM + yön üçlüsüyle sürülür. 500 ms geçerli komut gelmezse
motorları frenler, ardından sürücüleri bekleme moduna alır. Kart üstündeki LED:
yanık = komut geliyor, sönük = failsafe.

İki bağlantı da her zaman dinlenir, cevap sorunun geldiği yerden verilir:
  USB:            Pico'nun USB'si <-> Pi'nin USB portu
  UART0, 115200:  GP0 TX -> Pi pin 10,  GP1 RX <- Pi pin 8
Gelen:   S,<sol>,<sag>,<led>*XX   sürüş komutu
         P*50                     durum sorusu (motorları çalışır tutmaz)
Giden:  T,<failsafe>,<sol>,<sag>,<mV>,<sol mA>,<sag mA>*XX
        C,<Pico'nun sıcaklığı, 0,1 °C>*XX       saniyede bir
Pico yalnız sorulunca yazar; okuyan yokken USB yazması döngüyü bekletebilir.
(INA219 cevap vermiyorsa değeri -1 olur; sürüş bundan etkilenmez.)
"""
import select
import sys
import time
from machine import ADC, I2C, Pin, PWM, UART

try:
    from ayar import SAG_YON, SOL_YON
except ImportError:
    SOL_YON = SAG_YON = 1

PWM_HZ = 20000
DONGU_MS = 10
RAMPA_ADIM = 5            # % / döngü: 0'dan 100'e 200 ms
FAILSAFE_MS = 500
BEKLEME_MS = 1000         # failsafe başladıktan sonra bu kadar frende kal
SICAKLIK_MS = 1000
TELEMETRI_MS = 90         # köprü 100 ms'de bir sorar

# (PWM, IN1, IN2, yön). Tek motor ters dönüyorsa o motorun iki teli değiştirilir;
# bir taraftaki iki motor birden ters dönüyorsa ayar.py'deki yön çevrilir.
SOL_TARAF = (2, 3, 4, SOL_YON)
SAG_TARAF = (8, 9, 10, SAG_YON)

INA_SOL = 0x40
INA_SAG = 0x41            # A0 köprülü
# 32 V, 320 mV, ortalamasız sürekli ölçüm (açılış ayarı). Kartın kendi ortalaması (3EEF) ve
# 400 kHz I2C birlikteyken sürücüler kapalıyken bile 2 A okundu; ortalama burada alınır.
INA_AYAR = b"\x39\x9F"
I2C_HZ = 100000
INA_YENIDEN_MS = 2000     # cevap vermeyen sensörü yeniden deneme aralığı

stby = Pin(14, Pin.OUT, value=0)
kart_led = Pin("LED", Pin.OUT, value=0)


def pwm_ac(pin, hz):
    p = PWM(Pin(pin))
    p.freq(hz)
    p.duty_u16(0)
    return p


class Taraf:
    def __init__(self, pwm, in1, in2, yon):
        self.pwm = pwm_ac(pwm, PWM_HZ)
        self.in1 = Pin(in1, Pin.OUT, value=0)
        self.in2 = Pin(in2, Pin.OUT, value=0)
        self.yon = yon

    def sur(self, hiz):
        hiz *= self.yon
        if hiz == 0:                       # iki giriş 1: kısa devre freni
            self.pwm.duty_u16(0)
            self.in1.value(1)
            self.in2.value(1)
            return
        self.in1.value(1 if hiz > 0 else 0)
        self.in2.value(0 if hiz > 0 else 1)
        self.pwm.duty_u16(abs(hiz) * 65535 // 100)


class Ina219:
    """Akım (0,1 ohm şönt) ve bara gerilimi. Sensör yoksa değerler -1."""

    def __init__(self, i2c, adres):
        self.i2c = i2c
        self.adres = adres
        self.hazir = False
        self.son_deneme = time.ticks_add(time.ticks_ms(), -INA_YENIDEN_MS)
        self.mv = self.ma = -1
        self.toplam = self.sayi = 0        # son durum bilgisinden beri okunan akımlar

    def oku16(self, yazmac):
        veri = self.i2c.readfrom_mem(self.adres, yazmac, 2)
        return veri[0] << 8 | veri[1]

    def yok(self):
        self.hazir = False
        self.mv = self.ma = -1
        self.toplam = self.sayi = 0

    def ornekle(self):
        """Bir akım örneği alır (100 kHz'de ~0,5 ms)."""
        simdi = time.ticks_ms()
        if not self.hazir and time.ticks_diff(simdi, self.son_deneme) < INA_YENIDEN_MS:
            return
        self.son_deneme = simdi
        try:
            if not self.hazir:
                self.i2c.writeto_mem(self.adres, 0x00, INA_AYAR)
                self.hazir = True
                return                     # ilk ölçüm bir sonraki turda hazır
            ham = self.oku16(0x01)
        except OSError:
            self.yok()
            return
        self.toplam += ham - 65536 if ham > 32767 else ham
        self.sayi += 1

    def ozetle(self):
        """Gerilimi okur, biriken örneklerin ortalamasını akım olarak yazar."""
        if not self.sayi:
            return
        try:
            self.mv = (self.oku16(0x02) >> 3) * 4
        except OSError:
            self.yok()
            return
        self.ma = abs(self.toplam) // (self.sayi * 10)   # 10 uV / 0,1 ohm = 0,1 mA
        self.toplam = self.sayi = 0


def sicaklik(adc):
    """Pico'nun iç sensörü, 0,1 °C. Yaklaşıktır, birkaç derece şaşabilir."""
    ham = sum(adc.read_u16() for _ in range(16)) / 16
    return round((27 - (ham * 3.3 / 65535 - 0.706) / 0.001721) * 10)


def saglama(veri):
    t = 0
    for b in veri:
        t ^= b
    return t


def paketle(govde):
    return "%s*%02X\n" % (govde, saglama(govde.encode()))


class UartHat:
    def __init__(self):
        self.uart = UART(0, baudrate=115200, tx=Pin(0), rx=Pin(1), rxbuf=512)
        self.tampon = b""

    def oku(self):
        return self.uart.read() if self.uart.any() else b""

    def yaz(self, metin):
        self.uart.write(metin)


class UsbHat:
    def __init__(self):
        self.giris = select.poll()
        self.giris.register(sys.stdin, select.POLLIN)
        self.tampon = b""

    def oku(self):
        veri = b""
        while len(veri) < 128 and self.giris.poll(0):
            veri += sys.stdin.buffer.read(1)
        return veri

    def yaz(self, metin):
        sys.stdout.write(metin)


def satirlar(hat):
    """Hattan gelen tamamlanmış satırlar; yarım kalan satır sonraki tura kalır."""
    veri = hat.oku()
    if not veri:
        return ()
    parcalar = (hat.tampon + veri).split(b"\n")
    hat.tampon = parcalar.pop()[-64:]
    return parcalar


def komut_coz(satir):
    """Sürüş komutunda (sol, sag, led), durum sorusunda (), bozuk satırda None."""
    try:
        govde, toplam = satir.strip().split(b"*")
        if int(toplam, 16) != saglama(govde):
            return None
        if govde == b"P":
            return ()
        tur, sol, sag, led = govde.decode().split(",")
        if tur != "S":
            return None
        return (max(-100, min(100, int(sol))), max(-100, min(100, int(sag))),
                max(0, min(100, int(led))))
    except (ValueError, UnicodeError):
        return None


def yaklas(simdiki, hedef):
    if hedef > simdiki:
        return min(hedef, simdiki + RAMPA_ADIM)
    return max(hedef, simdiki - RAMPA_ADIM)


def calis():
    hatlar = (UsbHat(), UartHat())
    soran = None                           # son geçerli satırın geldiği hat
    sol_taraf = Taraf(*SOL_TARAF)
    sag_taraf = Taraf(*SAG_TARAF)
    # timeout: arızalı I2C hattı sürüş döngüsünü en fazla birkaç ms bekletsin
    i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=I2C_HZ, timeout=2000)
    ina_sol = Ina219(i2c, INA_SOL)
    ina_sag = Ina219(i2c, INA_SAG)
    ina_sira = [ina_sol, ina_sag]
    far = pwm_ac(15, 1000)
    isi = ADC(4)                           # 4: çipin iç sıcaklık sensörü

    hedef_sol = hedef_sag = sol = sag = 0
    failsafe = True                        # ilk komut gelene kadar sürücüler kapalı
    son_komut = son_telemetri = son_isi = time.ticks_ms()

    while True:
        basla = time.ticks_ms()

        for hat in hatlar:
            for satir in satirlar(hat):
                komut = komut_coz(satir)
                if komut is None:
                    continue
                soran = hat
                if komut:
                    hedef_sol, hedef_sag, isik = komut
                    far.duty_u16(isik * 65535 // 100)
                    son_komut = basla
                    failsafe = False

        gecen = time.ticks_diff(basla, son_komut)
        if not failsafe and gecen > FAILSAFE_MS:
            failsafe = True
        if failsafe:                       # rampa yok, hemen fren
            hedef_sol = hedef_sag = sol = sag = 0
            if stby.value() and gecen > FAILSAFE_MS + BEKLEME_MS:
                stby.value(0)
        else:
            sol = yaklas(sol, hedef_sol)
            sag = yaklas(sag, hedef_sag)
        sol_taraf.sur(sol)
        sag_taraf.sur(sag)
        if not failsafe:
            stby.value(1)
        kart_led.value(0 if failsafe else 1)

        ina_sira[0].ornekle()              # her turda tek sensör, döngü uzamasın
        ina_sira.reverse()

        if soran and time.ticks_diff(basla, son_telemetri) >= TELEMETRI_MS:
            son_telemetri = basla
            ina_sol.ozetle()
            ina_sag.ozetle()
            govde = "T,%d,%d,%d,%d,%d,%d" % (
                failsafe, sol, sag, max(ina_sol.mv, ina_sag.mv), ina_sol.ma, ina_sag.ma)
            soran.yaz(paketle(govde))
            if time.ticks_diff(basla, son_isi) >= SICAKLIK_MS:
                son_isi = basla
                soran.yaz(paketle("C,%d" % sicaklik(isi)))
            soran = None

        kalan = DONGU_MS - time.ticks_diff(time.ticks_ms(), basla)
        if kalan > 0:
            time.sleep_ms(kalan)


while True:
    try:
        calis()
    except Exception as hata:              # sürücüleri kapat, 1 s sonra yeniden başla
        stby.value(0)
        print("Hata:", hata)
        time.sleep(1)
    finally:                               # Ctrl+C (mpremote) buradan çıkar
        stby.value(0)
        kart_led.value(0)
