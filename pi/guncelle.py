#!/usr/bin/env python3
"""Pi'deki robot yazılımını yeniler. Arayüzdeki Güncelle düğmesi çalıştırır.

Program yeni dosyaları ~/pi.yeni-XXXXXX klasörüne koyup bu betiği oradan başlatır:

    python3 -u guncelle.py <sürüm> <PC'nin saati, Unix saniyesi>

Yeni klasör ~/pi ile tek adımda yer değiştirir. Servisler yeni dosyalarla ayakta
kalmazsa klasörler geri değiştirilir. Ardından Pico'nun ana kodu ve piyasa modunun
paketleri yenilenir; bunlar olmazsa robot çalışmaya devam eder, eksik surum.json'da görünür.
SSH bağlantısı ortada koparsa iş yine sonuna kadar gider.

Çıktı:  ADIM <yüzde> <metin>   HATA <metin>   SON
"""
import ctypes
import fcntl
import hashlib
import json
import os
import py_compile
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

YENI = Path(__file__).resolve().parent
EV = YENI.parent
PI = EV / "pi"
BIRIMLER = Path("/etc/systemd/system")
SERVISLER = ("robot-kamera", "robot-kopru", "robot-ses")
AYAKTA = 4                # s, servis bu süre yeniden başlamadan durmalı
BEKLEME = 25              # s, servislerin ayağa kalkması için


class Olmadi(Exception):
    pass


def yaz(*alan) -> None:
    try:
        print(*alan, flush=True)
    except OSError:       # bağlantı koptu, iş sürüyor
        pass


def calistir(*komut) -> tuple:
    """Komutu çalıştırır, satırlarını iletir. (başarılı mı, son satır) döner."""
    surec = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace")
    son = ""
    for satir in surec.stdout:
        if satir.strip():
            son = satir.strip()
            yaz(" ", son)
    return surec.wait() == 0, son


def yer_degistir(a: Path, b: Path) -> None:
    """İki klasörün adını tek adımda değiştirir; elektrik kesilse de ~/pi hep vardır."""
    os.sync()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 2):   # AT_FDCWD, EXCHANGE
        raise OSError(ctypes.get_errno(), "klasörler yer değiştiremedi")
    os.sync()


def surec_no(servis: str) -> str:
    return subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", servis],
                          capture_output=True, text=True).stdout.strip()


def ayaktakiler(servisler) -> set:
    """AYAKTA saniye boyunca aynı süreçle çalışan servisler."""
    once = {s: surec_no(s) for s in servisler}
    time.sleep(AYAKTA)
    return {s for s in servisler if once[s] not in ("", "0") and surec_no(s) == once[s]}


def surum_oku() -> dict:
    try:
        return dict(json.loads((PI / "surum.json").read_text()))
    except (OSError, ValueError, TypeError):
        return {}


def surum_yaz(bilgi: dict) -> None:
    gecici = PI / "surum.json.yeni"
    gecici.write_text(json.dumps(bilgi))
    gecici.replace(PI / "surum.json")


def denetle() -> None:
    for dosya in YENI.glob("*.py"):
        if dosya.name != "main.py":                      # Pico'nun kodu
            py_compile.compile(str(dosya), doraise=True)
    for dosya in YENI.glob("*.sh"):
        subprocess.run(["bash", "-n", str(dosya)], check=True)
    shutil.rmtree(YENI / "__pycache__", ignore_errors=True)
    if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode:
        raise Olmadi("Robot yönetici parolası istiyor, bu düğmeyle güncellenemiyor.")


def pi_yenile() -> None:
    if not PI.is_dir():
        raise Olmadi("Robotta yazılım kurulu değil. Önce bir kez: python robot.py kur")
    yaz("ADIM 10 Yeni dosyalar hazırlanıyor")
    denetle()
    for eski in PI.iterdir():                            # yeni pakette olmayanlar korunur
        hedef = YENI / eski.name
        if eski.name == "__pycache__" or hedef.exists():
            continue
        if eski.is_dir():
            shutil.copytree(eski, hedef, symlinks=True)
        else:
            shutil.copy2(eski, hedef, follow_symlinks=False)
    YENI.chmod(0o755)
    calisan = ayaktakiler(SERVISLER)
    birim = {s: (BIRIMLER / f"{s}.service").read_text() for s in SERVISLER
             if (BIRIMLER / f"{s}.service").exists()}

    yaz("ADIM 30 Robotun programları yenileniyor")
    yer_degistir(YENI, PI)                               # YENI artık eski sürüm
    try:
        oldu, son = calistir("bash", str(PI / "kur.sh"), "guncelle")
        if not oldu:
            raise Olmadi(f"Yeni programlar kurulamadı ({son}).")
        yaz("ADIM 45 Robotun programları deneniyor")
        bitis = time.monotonic() + BEKLEME
        while eksik := calisan - ayaktakiler(calisan):
            if time.monotonic() > bitis:
                raise Olmadi(f"Yeni programlar çalışmadı ({', '.join(sorted(eksik))}).")
    except Exception as hata:
        yer_degistir(YENI, PI)
        for ad, metin in birim.items():
            subprocess.run(["sudo", "tee", str(BIRIMLER / f"{ad}.service")], input=metin,
                           text=True, stdout=subprocess.DEVNULL)
        subprocess.run(["sudo", "systemctl", "daemon-reload"])
        subprocess.run(["sudo", "systemctl", "restart", *birim])
        raise Olmadi(f"{hata} Robot eski sürüme geri döndü.") from hata


def main() -> int:
    surum, saat = sys.argv[1], int(sys.argv[2])
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    signal.signal(signal.SIGPIPE, signal.SIG_IGN)
    kilit = open(EV / ".robot-guncelleme.kilit", "w")
    try:
        fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        yaz("HATA Önceki güncelleme hâlâ sürüyor. 1 dakika sonra tekrar dene.")
        shutil.rmtree(YENI, ignore_errors=True)
        return 1
    try:
        pi_yenile()
    except Exception as hata:
        yaz("HATA", hata)
        return 1
    finally:
        for artik in EV.glob("pi.yeni-*"):
            shutil.rmtree(artik, ignore_errors=True)

    onceki = surum_oku()
    bilgi = {"surum": surum, "pico": onceki.get("pico", ""), "piyasa": onceki.get("piyasa", False)}
    surum_yaz(bilgi)
    eksik = []

    ana_kod = hashlib.sha256((PI / "main.py").read_bytes()).hexdigest()
    if bilgi["pico"] != ana_kod:
        yaz("ADIM 60 Motor kartı (Pico) güncelleniyor")
        oldu, son = calistir("python3", "-u", str(PI / "pico_calistir.py"), "yukle")
        if oldu:
            bilgi["pico"] = ana_kod
            surum_yaz(bilgi)
        else:
            eksik.append(f"Motor kartı güncellenmedi: {son}")

    if not bilgi["piyasa"]:
        yaz("ADIM 75 Piyasa modu kuruluyor (Bluetooth paketleri iniyor)")
        # Pi'nin saati internetsiz geri kalır, paket imzaları geçersiz görünür
        if abs(time.time() - saat) > 300:
            subprocess.run(["sudo", "date", "-u", "-s", f"@{saat}"], stdout=subprocess.DEVNULL)
        oldu, son = calistir("bash", str(PI / "kur.sh"), "piyasa")
        if oldu:
            bilgi["piyasa"] = True
            surum_yaz(bilgi)
        else:
            neden = "" if son.startswith("HATA:") else "Bilgisayar internete bağlı mı? "
            eksik.append(f"Piyasa modu kurulamadı. {neden}Robotun cevabı: {son}")
    os.sync()
    if eksik:
        yaz("HATA", "Robotun programları yenilendi ama eksik kaldı. " + " ".join(eksik))
        return 1
    yaz("SON")
    return 0


if __name__ == "__main__":
    sys.exit(main())
