#!/usr/bin/env python3
"""Komut köprüsü (Raspberry Pi): PC <-UDP-> Pi <-USB ya da UART-> Pico.

PC'den gelen sürüş komutunu Pico'ya iletir, Pico'nun durumunu PC'ye döner.
PC'den 250 ms komut gelmezse Pico'ya "dur" yollar ve susar; ardından Pico'nun
kendi failsafe'i de devreye girer. Pico takılı olmasa da çalışır ve bekler.

Bağlantıyı kendi seçer: Pi'nin USB'sinde Pico varsa onu, yoksa UART'ı
(/dev/serial0) kullanır. USB sonradan takılıp çıkarılabilir.

UDP (PC -> Pi)      S,<sol>,<sag>,<led>            sol/sag -100..100, led 0..100
UDP (Pi -> PC)      T,<pico>,<failsafe>,<sol>,<sag>,<mV>,<sol mA>,<sag mA>
                    pico: 1 = Pico cevap veriyor; ölçülemeyen değer -1
                    H,<Pi>,<Pico>               sıcaklık, °C; bilinmeyen boş
Pico (iki yön)      aynı düzen, sonunda *XX sağlama toplamı:  S,50,50,0*1F
                    Durum sorusu: P*50 (100 ms'de bir)
                    Pico'dan gelen: T,<failsafe>,<sol>,<sag>,<mV>,<sol mA>,<sag mA>*XX
                                      C,<0,1 °C>*XX  (saniyede bir)

Kullanım:  python3 kopru.py            (normalde robot-kopru servisi çalıştırır)
"""
import argparse
import glob
import os
import select
import socket
import termios
import time
import tty

PC_ZAMAN_ASIMI = 0.25     # s, PC'den komut gelmezse dur
PICO_ZAMAN_ASIMI = 0.5    # s, Pico'dan telemetri gelmezse "yok" say
DURUM_ARALIGI = 0.1       # s, PC'ye durum gönderme aralığı
PORT_DENEME = 2.0         # s, Pico'nun portunu arama ve açma aralığı
ISI_ARALIGI = 1.0         # s, PC'ye sıcaklık gönderme aralığı
ISI_ZAMAN_ASIMI = 5.0     # s, Pico'dan sıcaklık gelmezse bilinmiyor say
SORU_ARALIGI = 0.1        # s, Pico'ya durum sorma aralığı
UART_PORTU = "/dev/serial0"
PI_ISI = "/sys/class/thermal/thermal_zone0/temp"
USB_URETICI = "2e8a"      # Raspberry Pi


def pi_isisi() -> str:
    """Pi'nin işlemci sıcaklığı, °C; okunamazsa boş."""
    try:
        with open(PI_ISI) as dosya:
            return f"{int(dosya.read()) / 1000:.1f}"
    except (OSError, ValueError):
        return ""


def pico_portu() -> str:
    """USB'de Pico varsa onun portu, yoksa UART."""
    for tty_yolu in sorted(glob.glob("/sys/class/tty/ttyACM*")):
        try:
            with open(f"{tty_yolu}/device/../idVendor") as dosya:
                if dosya.read().strip() == USB_URETICI:
                    return f"/dev/{os.path.basename(tty_yolu)}"
        except OSError:
            continue
    return UART_PORTU


def paketle(govde: str) -> bytes:
    toplam = 0
    for b in govde.encode():
        toplam ^= b
    return f"{govde}*{toplam:02X}\n".encode()


def coz(satir: bytes):
    """Sağlaması doğruysa alan listesini, değilse None döner."""
    govde, ayrac, toplam = satir.strip().rpartition(b"*")
    if not ayrac:
        return None
    hesap = 0
    for b in govde:
        hesap ^= b
    try:
        if int(toplam, 16) != hesap:
            return None
        return govde.decode("ascii").split(",")
    except ValueError:
        return None


def sinirla(deger: int, alt: int, ust: int) -> int:
    return max(alt, min(ust, deger))


def komut_oku(paket: bytes):
    """PC paketini (sol, sag, led) olarak döner; bozuksa None."""
    try:
        tur, sol, sag, led = paket.decode("ascii").strip().split(",")
        if tur != "S":
            return None
        return (sinirla(int(sol), -100, 100), sinirla(int(sag), -100, 100),
                sinirla(int(led), 0, 100))
    except ValueError:
        return None


class SeriPort:
    """Standart kütüphaneyle 115200 8N1; hata olursa kapanır, sonra yeniden açılır."""

    def __init__(self, sabit_yol=None):
        self.sabit_yol = sabit_yol
        self.yol = None
        self.fd = None
        self.tampon = b""
        self.son_deneme = -PORT_DENEME
        self.hata_yazildi = False

    def ac(self, simdi: float) -> None:
        """Doğru port açık değilse açar; USB takılıp çıkarılınca hattı değiştirir."""
        if simdi - self.son_deneme < PORT_DENEME:
            return
        self.son_deneme = simdi
        yol = self.sabit_yol or pico_portu()
        if self.fd is not None:
            if yol == self.yol:
                return
            self.kapat()
        self.yol = yol
        fd = None
        try:
            fd = os.open(self.yol, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            tty.setraw(fd)
            ayar = termios.tcgetattr(fd)
            ayar[2] |= termios.CLOCAL | termios.CREAD
            ayar[4] = ayar[5] = termios.B115200
            termios.tcsetattr(fd, termios.TCSANOW, ayar)
        except (OSError, termios.error) as hata:
            if fd is not None:
                os.close(fd)
            if not self.hata_yazildi:
                print(f"Seri port açılamadı ({hata}), denemeye devam ediliyor", flush=True)
                self.hata_yazildi = True
            return
        self.fd, self.tampon, self.hata_yazildi = fd, b"", False
        print(f"Seri port açıldı: {self.yol} ({self.tur()})", flush=True)

    def tur(self) -> str:
        return "UART" if self.yol == UART_PORTU else "USB"

    def kapat(self) -> None:
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
            print("Seri port kapandı", flush=True)

    def yaz(self, veri: bytes) -> None:
        if self.fd is None:
            return
        try:
            os.write(self.fd, veri)
        except BlockingIOError:
            pass                       # tampon dolu: bu komutu atla, yenisi geliyor
        except OSError:
            self.kapat()

    def satirlar(self):
        try:
            veri = os.read(self.fd, 1024)
        except BlockingIOError:
            return []
        except OSError:
            veri = b""
        if not veri:
            self.kapat()
            return []
        *tam, self.tampon = (self.tampon + veri).split(b"\n")
        self.tampon = self.tampon[-128:]   # satır sonu gelmeyen gürültü birikmesin
        return tam


def main() -> None:
    p = argparse.ArgumentParser(description="PC <-> Pico komut köprüsü")
    p.add_argument("--seri", help="portu elle seç (verilmezse kendisi bulur)")
    p.add_argument("--port", type=int, default=5006, help="UDP portu")
    a = p.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", a.port))
    sock.setblocking(False)
    seri = SeriPort(a.seri)
    print(f"Köprü hazır: UDP {a.port}", flush=True)

    pc = None                 # son komutu gönderen PC adresi
    son_komut = 0.0
    surus_acik = False
    led = 0
    pico = ("1", "0", "0", "-1", "-1", "-1")   # failsafe, sol, sag, mV, mA, mA
    pico_var = False
    son_pico = -PICO_ZAMAN_ASIMI
    pico_isi, son_pico_isi = "", 0.0
    son_durum = son_soru = son_isi = 0.0

    while True:
        seri.ac(time.monotonic())
        okunacak = [sock] + ([seri.fd] if seri.fd is not None else [])
        hazir, _, _ = select.select(okunacak, [], [], 0.05)
        simdi = time.monotonic()

        if sock in hazir:
            komut = None
            while True:       # birikmiş paketlerden yalnızca en yenisini uygula
                try:
                    paket, adres = sock.recvfrom(256)
                except OSError:
                    break
                yeni = komut_oku(paket)
                if yeni:
                    komut, pc = yeni, adres
            if komut:
                if not surus_acik:
                    print(f"PC bağlandı: {pc[0]}", flush=True)
                son_komut, surus_acik, led = simdi, True, komut[2]
                seri.yaz(paketle("S,%d,%d,%d" % komut))

        if seri.fd is not None and seri.fd in hazir:
            for satir in seri.satirlar():
                alan = coz(satir)
                if alan and alan[0] == "T" and len(alan) == 7:
                    pico, son_pico = tuple(alan[1:]), simdi
                elif alan and alan[0] == "C" and len(alan) == 2 and alan[1].lstrip("-").isdigit():
                    pico_isi, son_pico_isi = f"{int(alan[1]) / 10:.1f}", simdi

        if pico_var != (simdi - son_pico < PICO_ZAMAN_ASIMI):
            pico_var = not pico_var
            print(f"Pico bağlandı ({seri.tur()})" if pico_var else "Pico'dan cevap kesildi", flush=True)

        if surus_acik and simdi - son_komut > PC_ZAMAN_ASIMI:
            surus_acik = False
            seri.yaz(paketle(f"S,0,0,{led}"))   # ışık açıksa açık kalsın
            print("PC'den komut kesildi, dur gönderildi", flush=True)

        if simdi - son_soru >= SORU_ARALIGI:
            son_soru = simdi
            seri.yaz(paketle("P"))

        if surus_acik and simdi - son_durum >= DURUM_ARALIGI:
            son_durum = simdi
            try:
                sock.sendto(f"T,{int(pico_var)},{','.join(pico)}".encode(), pc)
                if simdi - son_isi >= ISI_ARALIGI:
                    son_isi = simdi
                    taze = simdi - son_pico_isi < ISI_ZAMAN_ASIMI
                    sock.sendto(f"H,{pi_isisi()},{pico_isi if taze else ''}".encode(), pc)
            except OSError:
                pass


if __name__ == "__main__":
    main()
