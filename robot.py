#!/usr/bin/env python3
"""Robotun kurulum, test ve sürüş komutları tek yerden (operatör PC).

    python robot.py kur      Pi'ye yazılımı kurar, açılışta kendiliğinden başlatır
    python robot.py yukle    Ana kodu Pico'ya yükler (Pico bilgisayarın USB'sinde)
    python robot.py cevir sol   Ters dönen tarafı çevirir (sol ya da sag), Pico'ya yükler
    python robot.py test1    Pi'nin durumu ve kamera görüntüsü
    python robot.py test2    Pico: LED, kısa devre araması, ana kodun yüklenmesi
    python robot.py test3    INA219'lar, batarya gerilimi ve ADXL345
    python robot.py test4    LED ve motorlar (tekerlekler havada)
    python robot.py test5    Pi ile Pico konuşuyor mu
    python robot.py teshis   Dururken görünen akımı araştırır (Pico Pi'ye takılı kalır)
    python robot.py sur      Kamera görüntüsü ve sürüş penceresi
"""
import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
KAMERA_PORTU = 5000
FPS = 30


def dur(mesaj: str) -> None:
    sys.exit(f"\nHATA: {mesaj}")


def calistir(*komut) -> int:
    try:
        return subprocess.call([str(k) for k in komut])
    except FileNotFoundError:
        dur(f"{komut[0]} bulunamadı.")


def pi_bekle(pi: str) -> None:
    sayac = "-n" if sys.platform == "win32" else "-c"
    sonuc = subprocess.run(["ping", sayac, "2", pi], capture_output=True)
    if sonuc.returncode != 0:
        dur(f"Pi'ye ulaşılamıyor ({pi}). Pi açık mı, Cat6 iki ucunda takılı mı? "
            "Yeni açıldıysa 1 dakika bekleyip tekrar dene.")


def pico_portu() -> str:
    """Bilgisayara takılı Pico'nun COM portu (Raspberry Pi USB kimliği 2E8A)."""
    try:
        import mpremote  # noqa: F401
    except ImportError:
        print("mpremote kuruluyor (yalnız ilk seferde)...")
        if calistir(sys.executable, "-m", "pip", "install", "--quiet", "mpremote"):
            dur("mpremote kurulamadı. İnternet bağlantısına bak.")
    from serial.tools import list_ports
    for port in list_ports.comports():
        if port.vid == 0x2E8A:
            return port.device
    dur("Pico bulunamadı. USB kablosunun veri taşıdığından emin ol. Pico'da MicroPython "
        "yoksa önce onu kur: https://micropython.org/download/RPI_PICO/")


def mpremote(port: str, *komut) -> int:
    return calistir(sys.executable, "-m", "mpremote", "connect", port, *komut)


def pico_testi(port: str, dosya: str) -> int:
    return mpremote(port, "soft-reset", "run", KLASOR / "pico" / "testler" / dosya)


def ayar_yukle(port: str) -> None:
    if mpremote(port, "fs", "cp", KLASOR / "pico" / "ayar.py", ":ayar.py"):
        dur("Pico'ya yüklenemedi. Pico'yu çıkarıp tak, tekrar dene.")


def ana_kod_yukle(port: str) -> None:
    ayar_yukle(port)
    if mpremote(port, "fs", "cp", KLASOR / "pico" / "main.py", ":main.py"):
        dur("Ana kod yüklenemedi. Pico'yu çıkarıp tak, tekrar dene.")
    mpremote(port, "reset")
    print("Ana kod Pico'ya yüklendi. LED'in şimdi sönük kalması normal.")


def goruntu_ac(pi: str) -> subprocess.Popen:
    """ffplay penceresini açar; kamera henüz hazır değilse birkaç kez dener."""
    komut = ["ffplay", "-hide_banner", "-loglevel", "error",
             "-f", "h264", "-framerate", str(FPS), "-fflags", "nobuffer",
             "-flags", "low_delay", "-framedrop", "-sync", "ext", "-vf", "setpts=0",
             "-window_title", "Enkaz Robotu - Kamera", f"tcp://{pi}:{KAMERA_PORTU}"]
    for _ in range(5):
        try:
            surec = subprocess.Popen(komut, stdin=subprocess.DEVNULL)
        except FileNotFoundError:
            dur("ffplay bulunamadı. Kur: winget install --id Gyan.FFmpeg -e "
                "(sonra PowerShell'i kapatıp aç)")
        time.sleep(4)
        if surec.poll() is None:
            return surec
        print("Görüntü gelmedi, yeniden deneniyor...")
    dur("Kamera görüntüsü gelmiyor. Önce: python robot.py test1")


def kur(pi: str) -> None:
    pi_bekle(pi)
    if calistir("scp", "-r", KLASOR / "pi", f"pi@{pi}:"):
        dur("Dosyalar Pi'ye kopyalanamadı.")
    if calistir("ssh", "-t", f"pi@{pi}", "bash ~/pi/kur.sh"):
        dur("Kurulum tamamlanmadı.")
    calistir("ssh", f"pi@{pi}", "sudo reboot")
    print("\nKuruldu, Pi yeniden başlıyor. 1 dakika sonra: python robot.py test1")


def durum(pi: str) -> None:
    pi_bekle(pi)
    if calistir("ssh", f"pi@{pi}", "bash ~/pi/kontrol.sh"):
        dur("Pi'nin durumu okunamadı. Kurulum yapıldı mı? python robot.py kur")


def test1(pi: str) -> None:
    durum(pi)
    print("\nGörüntü penceresi açılıyor. Kapatmak için pencerede q'ya bas.")
    goruntu_ac(pi).wait()


def test2(pi: str) -> None:
    port = pico_portu()
    if pico_testi(port, "test2_pico.py"):
        dur("Test 2 geçmedi, ana kod yüklenmedi.")
    ana_kod_yukle(port)


def yukle(pi: str) -> None:
    ana_kod_yukle(pico_portu())


def cevir(taraf: str) -> None:
    """ayar.py'de bir tarafın yönünü ters çevirir ve Pico'ya yükler."""
    port = pico_portu()
    dosya = KLASOR / "pico" / "ayar.py"
    ad = f"{taraf.upper()}_YON"
    metin = dosya.read_text(encoding="utf-8")
    yeni = -int(re.search(rf"^{ad} = (-?1)$", metin, re.M).group(1))
    dosya.write_text(re.sub(rf"^{ad} = -?1$", f"{ad} = {yeni}", metin, flags=re.M),
                     encoding="utf-8")
    ana_kod_yukle(port)
    print(f"{taraf} tarafın yönü çevrildi. Şimdi: python robot.py test4")


def test3(pi: str) -> None:
    pico_testi(pico_portu(), "test3_i2c.py")


def test4(pi: str) -> None:
    port = pico_portu()
    print("Tekerlekler havada olmalı.")
    print("Bir şey ters giderse XT60'ı çek. Ctrl+C motorları durdurmaz.")
    if input("Hazırsan e yazıp Enter'a bas: ").strip().lower() != "e":
        dur("Test başlatılmadı.")
    ayar_yukle(port)
    try:
        pico_testi(port, "test4_motor.py")
    except KeyboardInterrupt:          # Pico'daki testi de kes, sürücüler kapansın
        mpremote(port, "soft-reset")


def teshis(pi: str) -> None:
    """Pi üzerinden Pico'da akım teşhisini çalıştırır; motorları döndürmez."""
    pi_bekle(pi)
    if calistir("scp", KLASOR / "pi" / "pico_calistir.py",
                KLASOR / "pico" / "testler" / "teshis_akim.py", f"pi@{pi}:pi/"):
        dur("Dosyalar Pi'ye kopyalanamadı.")
    if calistir("ssh", "-t", f"pi@{pi}", "cd ~/pi && python3 pico_calistir.py teshis_akim.py"):
        dur("Teşhis tamamlanmadı.")


def sur(pi: str) -> None:
    pi_bekle(pi)
    goruntu = goruntu_ac(pi)
    calistir(sys.executable, KLASOR / "pc" / "surus.py", "--pi", pi)
    goruntu.terminate()


def main() -> None:
    komutlar = {"kur": kur, "yukle": yukle, "cevir": cevir, "test1": test1, "test2": test2,
                "test3": test3, "test4": test4, "test5": durum, "teshis": teshis, "sur": sur}
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("komut", choices=komutlar)
    p.add_argument("taraf", nargs="?", choices=("sol", "sag"), help="yalnız cevir için")
    p.add_argument("--pi", default="192.168.50.2")
    a = p.parse_args()
    if (a.komut == "cevir") != bool(a.taraf):
        p.error("cevir için taraf yaz: python robot.py cevir sol  (ya da sag)")
    if sys.platform == "win32":        # Pico'dan gelen Türkçe harfler düzgün görünsün
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
    try:
        komutlar[a.komut](a.taraf if a.komut == "cevir" else a.pi)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
