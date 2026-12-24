"""Motor sürücü ve failsafe (Raspberry Pi Pico, MicroPython).

Pi'den UART ile gelen komutla motorları sürer. Aynı taraftaki iki motor sürücünün
dibinde köprülüdür; her taraf tek bir PWM + yön üçlüsüyle sürülür. 500 ms geçerli komut gelmezse
motorları frenler, ardından sürücüleri bekleme moduna alır. Kart üstündeki LED:
yanık = komut geliyor, sönük = failsafe.

UART0, 115200:  GP0 TX -> Pi pin 10,  GP1 RX <- Pi pin 8
Gelen:   S,<sol>,<sag>,<led>*XX        Giden:  T,<failsafe>,<sol>,<sag>,<mV>,<sol mA>,<sag mA>*XX
(INA219 cevap vermiyorsa değeri -1 olur; sürüş bundan etkilenmez.)
"""
import time
from machine import I2C, Pin, PWM, UART

PWM_HZ = 20000
DONGU_MS = 10
RAMPA_ADIM = 5            # % / döngü: 0'dan 100'e 200 ms
FAILSAFE_MS = 500
BEKLEME_MS = 1000         # failsafe başladıktan sonra bu kadar frende kal
TELEMETRI_MS = 100

# (PWM, IN1, IN2, yön). Tek motor ters dönüyorsa o motorun iki teli değiştirilir;
# bir taraftaki iki motor birden ters dönüyorsa o tarafın yönünü -1 yapmak yeter.
SOL_TARAF = (2, 3, 4, 1)
SAG_TARAF = (8, 9, 10, 1)

INA_SOL = 0x40
INA_SAG = 0x41            # A0 köprülü
INA_AYAR = b"\x3E\xEF"    # 32 V, 320 mV, 32 örnek ortalaması, sürekli ölçüm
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

    def oku(self):
        simdi = time.ticks_ms()
        if not self.hazir and time.ticks_diff(simdi, self.son_deneme) < INA_YENIDEN_MS:
            return
        self.son_deneme = simdi
        try:
            if not self.hazir:
                self.i2c.writeto_mem(self.adres, 0x00, INA_AYAR)
                self.hazir = True
                return                     # ilk ölçüm bir sonraki turda hazır
            sont = self.i2c.readfrom_mem(self.adres, 0x01, 2)
            bara = self.i2c.readfrom_mem(self.adres, 0x02, 2)
        except OSError:
            self.hazir = False
            self.mv = self.ma = -1
            return
        ham = sont[0] << 8 | sont[1]
        if ham > 32767:
            ham -= 65536
        self.ma = abs(ham) // 10           # 10 uV / 0,1 ohm = 0,1 mA
        self.mv = ((bara[0] << 8 | bara[1]) >> 3) * 4


def saglama(veri):
    t = 0
    for b in veri:
        t ^= b
    return t


def komut_coz(satir):
    """(sol, sag, led) döner; bozuk satırda None."""
    try:
        govde, toplam = satir.strip().split(b"*")
        if int(toplam, 16) != saglama(govde):
            return None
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
    uart = UART(0, baudrate=115200, tx=Pin(0), rx=Pin(1), rxbuf=512)
    sol_taraf = Taraf(*SOL_TARAF)
    sag_taraf = Taraf(*SAG_TARAF)
    # timeout: arızalı I2C hattı sürüş döngüsünü en fazla birkaç ms bekletsin
    i2c = I2C(0, sda=Pin(16), scl=Pin(17), freq=400000, timeout=2000)
    ina_sol = Ina219(i2c, INA_SOL)
    ina_sag = Ina219(i2c, INA_SAG)
    far = pwm_ac(15, 1000)

    hedef_sol = hedef_sag = sol = sag = 0
    failsafe = True                        # ilk komut gelene kadar sürücüler kapalı
    son_komut = son_telemetri = time.ticks_ms()
    tampon = b""

    while True:
        basla = time.ticks_ms()

        if uart.any():
            parcalar = (tampon + uart.read()).split(b"\n")
            tampon = parcalar.pop()[-64:]
            for satir in parcalar:
                komut = komut_coz(satir)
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

        if time.ticks_diff(basla, son_telemetri) >= TELEMETRI_MS:
            son_telemetri = basla
            ina_sol.oku()
            ina_sag.oku()
            govde = "T,%d,%d,%d,%d,%d,%d" % (
                failsafe, sol, sag, max(ina_sol.mv, ina_sag.mv), ina_sol.ma, ina_sag.ma)
            uart.write("%s*%02X\n" % (govde, saglama(govde.encode())))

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
