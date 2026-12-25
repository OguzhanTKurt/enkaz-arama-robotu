#!/usr/bin/env python3
"""Pi'ye USB ile bağlı Pico'da bir MicroPython dosyasını bir kez çalıştırır.

Köprüyü durdurur, çıktıyı ekrana yazar, sonra Pico'nun ana kodunu ve köprüyü
yeniden başlatır. Pico'ya hiçbir dosya yazmaz.

Kullanım:  python3 pico_calistir.py teshis_akim.py
"""
import os
import select
import signal
import subprocess
import sys
import time

import kopru

SURE_SINIRI = 60          # s


_artan = b""              # okunmuş ama henüz kullanılmamış baytlar


def oku(fd: int, bitis: bytes, sure: float, yaz: bool = False) -> bytes:
    """bitis gelene kadar okur, öncesini döner; yaz ise geldikçe ekrana da basar."""
    global _artan
    veri, _artan = _artan, b""
    yazilan, son = 0, time.monotonic() + sure
    while True:
        metin, bulundu, sonrasi = veri.partition(bitis)
        if yaz:
            sys.stdout.buffer.write(metin[yazilan:])
            sys.stdout.flush()
            yazilan = len(metin)
        if bulundu:
            _artan = sonrasi
            return metin
        kalan = son - time.monotonic()
        if kalan <= 0 or not select.select([fd], [], [], kalan)[0]:
            raise TimeoutError
        yeni = os.read(fd, 1024)
        if not yeni:
            raise TimeoutError
        veri += yeni


def gonder(fd: int, veri: bytes) -> None:
    while veri:
        veri = veri[os.write(fd, veri[:128]):]
        time.sleep(0.01)


def calistir(fd: int, kod: bytes) -> int:
    gonder(fd, b"\r\x03")                    # çalışan ana kodu kes
    time.sleep(0.3)
    gonder(fd, b"\x03\r\x01")                # ham REPL
    oku(fd, b"raw REPL; CTRL-B to exit\r\n>", 5)
    gonder(fd, kod + b"\x04")
    oku(fd, b"OK", 5)
    # Önce çıktı, sonra hata metni gelir; ikisi de \x04 ile biter
    oku(fd, b"\x04", SURE_SINIRI, yaz=True)
    hata = oku(fd, b"\x04", 5)
    if hata:
        print(hata.decode(errors="replace"))
    return 1 if hata else 0


def main() -> int:
    with open(sys.argv[1], "rb") as dosya:
        kod = dosya.read()
    if kopru.pico_portu() == kopru.UART_PORTU:
        print("Pico, Pi'nin USB'sinde görünmüyor. USB kablosuna bak.")
        return 1
    # Bağlantı koparsa da finally çalışsın, köprü kapalı kalmasın
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(1))
    subprocess.run(["sudo", "systemctl", "stop", "robot-kopru"], check=True)
    seri = kopru.SeriPort()
    try:
        seri.ac(time.monotonic())
        if seri.fd is None:
            return 1
        try:
            return calistir(seri.fd, kod)
        except (TimeoutError, OSError):
            print("Pico cevap vermedi. XT60'ı çekip tak, 1 dakika sonra tekrar dene.")
            return 1
        finally:
            gonder(seri.fd, b"\x03\x02\x04")   # yeniden başlat: main.py açılır
            time.sleep(0.5)
    finally:
        if seri.fd is not None:
            os.close(seri.fd)
        subprocess.run(["sudo", "systemctl", "start", "robot-kopru"])


if __name__ == "__main__":
    sys.exit(main())
