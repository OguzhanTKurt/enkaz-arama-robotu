#!/usr/bin/env python3
"""Pi'ye USB ile takılı Pico'yu sökmeden günceller ya da üzerinde test çalıştırır.

Köprüyü durdurur, işi yapar, sonra Pico'yu ve köprüyü yeniden başlatır. İş
sürerken Pico'nun ana kodu kesilmiştir, motor sürücüleri kapalıdır.
Normalde bilgisayardaki robot.py çağırır; dosyaları bu klasörde arar.

    python3 pico_calistir.py calistir teshis_akim.py   bir kez çalıştırır, dosya yazmaz
    python3 pico_calistir.py yukle                     main.py (yoksa ayar.py de)
    python3 pico_calistir.py cevir sol|sag             ayar.py'deki yönü çevirir
"""
import argparse
import binascii
import os
import re
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

import kopru

KLASOR = Path(__file__).resolve().parent
TEST_SURESI = 60          # s, ekrana yazan testin en uzun süresi


class PicoHatasi(Exception):
    pass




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
        if not select.select([], [fd], [], 5)[1]:
            raise TimeoutError
        veri = veri[os.write(fd, veri[:128]):]
        time.sleep(0.01)


def ham_repl(fd: int) -> None:
    """Çalışan ana kodu keser, Pico'yu dışarıdan kod alacak hâle getirir."""
    gonder(fd, b"\r\x03")
    time.sleep(0.3)
    gonder(fd, b"\x03\r\x01")
    oku(fd, b"raw REPL; CTRL-B to exit\r\n>", 5)
    kos(fd, b"from machine import Pin\nPin(14, Pin.OUT, value=0)")   # sürücüler kapalı


def kos(fd: int, kod: bytes, yaz: bool = False) -> bytes:
    """Kodu Pico'da çalıştırıp çıktısını döner."""
    gonder(fd, kod + b"\x04")
    oku(fd, b"OK", 5)
    # Önce çıktı, sonra hata metni gelir; ikisi de \x04 ile biter
    cikti = oku(fd, b"\x04", TEST_SURESI if yaz else 10, yaz)
    hata = oku(fd, b"\x04", 5)
    if hata:
        raise PicoHatasi(hata.decode(errors="replace"))
    return cikti


def dosya_oku(fd: int, ad: str):
    """Pico'daki dosyanın içeriğini, dosya yoksa None döner."""
    cikti = kos(fd, f"""import os, binascii
if {ad!r} in os.listdir():
    with open({ad!r}, 'rb') as f:
        while True:
            b = f.read(256)
            if not b:
                break
            print(binascii.hexlify(b).decode())
else:
    print('YOK')
""".encode())
    return None if cikti.strip() == b"YOK" else binascii.unhexlify(b"".join(cikti.split()))


def dosya_yaz(fd: int, ad: str, veri: bytes) -> None:
    """Önce geçici dosyaya yazar, geri okuyup doğrular, en son eskisinin yerine koyar."""
    gecici = ad + ".yeni"
    satirlar = [f"f = open({gecici!r}, 'wb')"]
    satirlar += [f"f.write({veri[i:i + 256]!r})" for i in range(0, len(veri), 256)]
    kos(fd, "\n".join(satirlar + ["f.close()"]).encode())
    if dosya_oku(fd, gecici) != veri:
        raise PicoHatasi(f"{ad} doğru yazılamadı.")
    kos(fd, f"import os\nos.rename({gecici!r}, {ad!r})".encode())
    if dosya_oku(fd, ad) != veri:
        raise PicoHatasi(f"{ad} yerine konamadı.")
    print(f"{ad} Pico'ya yazıldı ve doğrulandı.", flush=True)


def yonler(metin: str) -> tuple:
    return tuple(int(re.search(rf"^{ad}_YON = (-?1)\b", metin, re.M).group(1))
                 for ad in ("SOL", "SAG"))


def yukle(fd: int):
    """main.py'yi yeniler. Değiştirdiyse önceki içeriği, değiştirmediyse None döner."""
    ayar = KLASOR / "ayar.py"                   # arayüzden güncellerken bulunmayabilir
    if ayar.exists() and dosya_oku(fd, "ayar.py") is None:   # varsa Pico'daki yönler korunur
        dosya_yaz(fd, "ayar.py", ayar.read_bytes())
    eski, yeni = dosya_oku(fd, "main.py"), (KLASOR / "main.py").read_bytes()
    if eski == yeni:
        print("Pico'daki ana kod zaten güncel.", flush=True)
        return None
    dosya_yaz(fd, "main.py", yeni)
    return eski


def cevir(fd: int, taraf: str) -> None:
    veri = dosya_oku(fd, "ayar.py")
    if veri is None:                            # ayar yoksa ana kod ikisini de 1 sayar
        veri = (KLASOR / "ayar.py").read_bytes()
        metin = re.sub(r"_YON = -?1\b", "_YON = 1", veri.decode())
    else:
        metin = veri.decode()
    print("Pico'daki yönler: sol %d, sağ %d" % yonler(metin), flush=True)
    ad = f"{taraf.upper()}_YON"
    yeni = re.sub(rf"^{ad} = (-?1)\b", lambda m: f"{ad} = {-int(m.group(1))}", metin, flags=re.M)
    dosya_yaz(fd, "ayar.py", yeni.encode())
    # Bilgisayardaki robot.py bu satırı okuyup kendi ayar.py'sini eşitler
    print("Yeni yönler: sol %d, sağ %d" % yonler(yeni), flush=True)


def yeniden_baslat(fd: int) -> bool:
    """Ana kodu başlatır, durum sorusuna cevap verene kadar bekler."""
    global _artan
    gonder(fd, b"\x03\x02\x04")
    _artan = b""
    son = time.monotonic() + 8
    while time.monotonic() < son:
        gonder(fd, kopru.paketle("P"))
        try:
            while True:
                alan = kopru.coz(oku(fd, b"\n", 0.3))
                if alan and alan[0] == "T":
                    return True
        except TimeoutError:
            pass
    return False


def geri_al(fd: int, eski: bytes) -> bool:
    """Yeni ana kod cevap vermediyse öncekini geri koyar."""
    try:
        ham_repl(fd)
        dosya_yaz(fd, "main.py", eski)
        return yeniden_baslat(fd)
    except (PicoHatasi, TimeoutError, OSError):
        return False


def main() -> int:
    p = argparse.ArgumentParser(description="Pi üzerinden Pico'yu güncelle")
    alt = p.add_subparsers(dest="is_", required=True)
    alt.add_parser("calistir").add_argument("dosya")
    alt.add_parser("yukle")
    alt.add_parser("cevir").add_argument("taraf", choices=("sol", "sag"))
    a = p.parse_args()

    if kopru.pico_portu() == kopru.UART_PORTU:
        print("Pico, Pi'nin USB'sinde görünmüyor. USB kablosuna bak.")
        return 1
    # Bağlantı koparsa da finally çalışsın, köprü kapalı kalmasın
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(1))
    subprocess.run(["sudo", "systemctl", "stop", "robot-kopru"], check=True)
    seri = kopru.SeriPort()
    sonuc, eski = 1, None
    try:
        seri.ac(time.monotonic())
        if seri.fd is None:
            return 1
        try:
            ham_repl(seri.fd)
            if a.is_ == "calistir":
                kos(seri.fd, Path(a.dosya).read_bytes(), yaz=True)
            elif a.is_ == "yukle":
                eski = yukle(seri.fd)
            else:
                cevir(seri.fd, a.taraf)
            sonuc = 0
        except PicoHatasi as hata:
            print(f"Pico hata verdi: {hata}")
        except (TimeoutError, OSError):
            print("Pico cevap vermedi. XT60'ı çekip tak, 1 dakika sonra tekrar dene.")
        finally:
            if yeniden_baslat(seri.fd):
                print("Pico yeniden başladı, cevap veriyor.", flush=True)
            elif eski is not None and geri_al(seri.fd, eski):
                print("Yeni ana kod çalışmadı, Pico'ya eskisi geri kondu.", flush=True)
                sonuc = 1
            else:
                print("Pico yeniden başlamadı. XT60'ı çekip tak.", flush=True)
                sonuc = 1
    except OSError as hata:
        print(f"Pico bağlantısı koptu: {hata}")
        sonuc = 1
    finally:
        if seri.fd is not None:
            os.close(seri.fd)
        subprocess.run(["sudo", "systemctl", "start", "robot-kopru"])
    return sonuc


if __name__ == "__main__":
    sys.exit(main())
