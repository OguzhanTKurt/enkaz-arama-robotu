#!/usr/bin/env python3
"""Robotun kurulum, test ve sürüş komutları tek yerden (operatör PC).

    python robot.py kur      Pi'ye yazılımı kurar, açılışta kendiliğinden başlatır
    python robot.py yukle    Ana kodu Pico'ya yükler (Pico bilgisayarda ya da Pi'de takılı)
    python robot.py cevir sol   Ters dönen tarafı çevirir (sol ya da sag), Pico'ya yükler
    python robot.py test1    Pi'nin durumu ve kamera görüntüsü
    python robot.py test2    Pico: LED, kısa devre araması, ana kodun yüklenmesi
    python robot.py test3    INA219'lar, batarya gerilimi ve ADXL345
    python robot.py test4    LED ve motorlar (tekerlekler havada)
    python robot.py test5    Pi ile Pico konuşuyor mu
    python robot.py teshis   Dururken görünen akımı araştırır (Pico Pi'ye takılı kalır)
    python robot.py ses      Ses servisini kurar, ses kartını ve mikrofonu dener
    python robot.py piyasa   Piyasa modunu kurar: telefondan Bluetooth ile müzik (internet gerekir)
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


def pico_portu(zorunlu: bool = True):
    """Bilgisayara takılı Pico'nun COM portu (Raspberry Pi USB kimliği 2E8A).

    zorunlu değilse, Pico bilgisayarda yokken None döner (Pi'ye takılı olabilir)."""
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
    if not zorunlu:
        return None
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


def pi_uzerinden(pi: str, *komut) -> None:
    """Pi'deki pico_calistir.py ile, Pi'ye takılı Pico'da işi yapar.

    Pico'nun yönleri değiştiyse, iş sonra yarıda kalsa bile ayar.py'ye de yazar."""
    pi_bekle(pi)
    if calistir("scp", KLASOR / "pi" / "pico_calistir.py", KLASOR / "pico" / "main.py",
                KLASOR / "pico" / "ayar.py", KLASOR / "pico" / "testler" / "teshis_akim.py",
                f"pi@{pi}:pi/"):
        dur("Dosyalar Pi'ye kopyalanamadı.")
    surec = subprocess.Popen(["ssh", f"pi@{pi}", "cd ~/pi && python3 -u pico_calistir.py "
                              + " ".join(komut)], stdout=subprocess.PIPE)
    for satir in surec.stdout:
        metin = satir.decode("utf-8", "replace").rstrip()
        print(metin, flush=True)
        yeni = re.match(r"Yeni yönler: sol (-?1), sağ (-?1)", metin)
        if yeni:
            ayar_degistir(int(yeni.group(1)), int(yeni.group(2)))
    if surec.wait():
        dur("İş tamamlanmadı, yukarıda yazana bak.")


def yukle(pi: str) -> None:
    port = pico_portu(zorunlu=False)
    if port:
        ana_kod_yukle(port)
    else:
        print("Pico bilgisayarda değil, Pi üzerinden yükleniyor.")
        pi_uzerinden(pi, "yukle")


def ayar_degistir(sol: int, sag: int) -> None:
    dosya = KLASOR / "pico" / "ayar.py"
    metin = dosya.read_text(encoding="utf-8")
    for ad, deger in (("SOL_YON", sol), ("SAG_YON", sag)):
        metin = re.sub(rf"^{ad} = -?1$", f"{ad} = {deger}", metin, flags=re.M)
    dosya.write_text(metin, encoding="utf-8")


def cevir(pi: str, taraf: str) -> None:
    """Bir tarafın yönünü Pico'da ve bilgisayardaki ayar.py'de ters çevirir."""
    port = pico_portu(zorunlu=False)
    if not port:
        print("Pico bilgisayarda değil, Pi üzerinden çevriliyor.")
        pi_uzerinden(pi, "cevir", taraf)
        print(f"{taraf} tarafın yönü çevrildi. Şimdi: python robot.py sur")
        return
    metin = (KLASOR / "pico" / "ayar.py").read_text(encoding="utf-8")
    yon = {ad: int(re.search(rf"^{ad}_YON = (-?1)$", metin, re.M).group(1))
           for ad in ("SOL", "SAG")}
    print(f"Şimdiki yönler: sol {yon['SOL']}, sağ {yon['SAG']}")
    yon[taraf.upper()] *= -1
    ayar_degistir(yon["SOL"], yon["SAG"])
    ana_kod_yukle(port)
    print(f"Yeni yönler: sol {yon['SOL']}, sağ {yon['SAG']}. Şimdi: python robot.py test4")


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
    pi_uzerinden(pi, "calistir", "teshis_akim.py")


def ses(pi: str) -> None:
    """Yalnız ses servisini kurar ya da günceller, sonra kartı ve mikrofonu dener."""
    pi_bekle(pi)
    if calistir("scp", KLASOR / "pi" / "ses.py", KLASOR / "pi" / "kur.sh",
                KLASOR / "pi" / "kontrol.sh", f"pi@{pi}:pi/"):
        dur("Dosyalar Pi'ye kopyalanamadı.")
    if calistir("ssh", "-t", f"pi@{pi}", "bash ~/pi/kur.sh ses && python3 ~/pi/ses.py --test"):
        dur("Ses testi geçmedi, yukarıdaki SONUÇ satırına bak.")


def piyasa(pi: str) -> None:
    """Bluetooth hoparlör paketlerini kurar. Pi'nin interneti yoksa PC'ninkini kullanır."""
    pi_bekle(pi)
    if calistir("scp", KLASOR / "pi" / "ses.py", KLASOR / "pi" / "kur.sh",
                KLASOR / "pi" / "kontrol.sh", f"pi@{pi}:pi/"):
        dur("Dosyalar Pi'ye kopyalanamadı.")
    # Pi'nin saati internetsiz geri kalır, paket imzaları geçersiz görünür: saati PC'den al
    saat = f"sudo date -u -s @{int(time.time())} >/dev/null"
    # -R 1080: Pi, bu bağlantı boyunca PC'nin internetinden çıkabilir
    if calistir("ssh", "-t", "-R", "127.0.0.1:1080", f"pi@{pi}", f"{saat}; bash ~/pi/kur.sh piyasa"):
        dur("Kurulum tamamlanmadı. Bilgisayarın internete bağlı olduğundan emin ol, komutu tekrarla.")
    print("\nArayüzde Piyasa modu düğmesine bas, telefonun Bluetooth'undan Enkaz Robotu'nu seç.")


def sur(pi: str) -> None:
    pi_bekle(pi)
    goruntu = goruntu_ac(pi)
    calistir(sys.executable, KLASOR / "pc" / "surus.py", "--pi", pi)
    goruntu.terminate()


def main() -> None:
    komutlar = {"kur": kur, "yukle": yukle, "cevir": cevir, "test1": test1, "test2": test2,
                "test3": test3, "test4": test4, "test5": durum, "teshis": teshis,
                "ses": ses, "piyasa": piyasa, "sur": sur}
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
        if a.taraf:
            cevir(a.pi, a.taraf)
        else:
            komutlar[a.komut](a.pi)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
