"""Motor sürücü ve failsafe (Raspberry Pi Pico, MicroPython).

Pi'den UART ile gelen komutla 4 motoru sürer. 500 ms geçerli komut gelmezse
motorları frenler, ardından sürücüleri bekleme moduna alır. Kart üstündeki LED:
yanık = komut geliyor, sönük = failsafe.

UART0, 115200:  GP0 TX -> Pi pin 10,  GP1 RX <- Pi pin 8
Gelen:   S,<sol>,<sag>,<led>*XX        Giden:  T,<failsafe>,<sol>,<sag>*XX
"""
import time
from machine import Pin, PWM, UART

PWM_HZ = 20000
DONGU_MS = 10
RAMPA_ADIM = 5            # % / döngü: 0'dan 100'e 200 ms
FAILSAFE_MS = 500
BEKLEME_MS = 1000         # failsafe başladıktan sonra bu kadar frende kal
TELEMETRI_MS = 100

# (PWM, IN1, IN2, yön). Bir motor ters dönerse yönünü -1 yap.
SOL_MOTORLAR = ((2, 3, 4, 1), (5, 6, 7, 1))
SAG_MOTORLAR = ((8, 9, 10, 1), (11, 12, 13, 1))

stby = Pin(14, Pin.OUT, value=0)
kart_led = Pin("LED", Pin.OUT, value=0)


def pwm_ac(pin, hz):
    p = PWM(Pin(pin))
    p.freq(hz)
    p.duty_u16(0)
    return p


class Motor:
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
    sol_m = [Motor(*m) for m in SOL_MOTORLAR]
    sag_m = [Motor(*m) for m in SAG_MOTORLAR]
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
        for m in sol_m:
            m.sur(sol)
        for m in sag_m:
            m.sur(sag)
        if not failsafe:
            stby.value(1)
        kart_led.value(0 if failsafe else 1)

        if time.ticks_diff(basla, son_telemetri) >= TELEMETRI_MS:
            son_telemetri = basla
            govde = "T,%d,%d,%d" % (failsafe, sol, sag)
            uart.write("%s*%02X\n" % (govde, saglama(govde.encode())))

        kalan = DONGU_MS - time.ticks_diff(time.ticks_ms(), basla)
        if kalan > 0:
            time.sleep_ms(kalan)


try:
    calis()
finally:                                   # hata ya da Ctrl+C: sürücüleri kapat
    stby.value(0)
    kart_led.value(0)
