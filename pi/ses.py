#!/usr/bin/env python3
"""Ses servisi (Raspberry Pi): USB ses kartı <-TCP 5001-> PC.

Sürüş ve kameradan ayrı bir servistir; ses kartı takılı olmasa da çalışır, kart
sonradan takılıp çıkarılabilir. Ses 16 kHz, 16 bit, tek kanal ham PCM'dir ve
sistemdeki arecord/aplay ile okunup çalınır, ek paket gerekmez.

Paket (iki yön):  1 bayt tür, 2 bayt uzunluk (big endian), veri
  Pi -> PC   M  mikrofon sesi        D  durum, JSON (kart, mikrofon, cikis, hata)
  PC -> Pi   L  1/0: dinlemeyi aç/kapat        H  hoparlöre çalınacak ses

Hoparlörün takılı olup olmadığı anlaşılamaz: kart yalnız kendi çıkışını bildirir.

    python3 ses.py          servis (normalde robot-ses çalıştırır)
    python3 ses.py --test   kart görünüyor mu, mikrofon ses alıyor mu
"""
import array
import glob
import json
import math
import os
import re
import select
import socket
import struct
import subprocess
import sys
import time

TCP_PORTU = 5001
HIZ = 16000               # örnek/s
PARCA = HIZ // 50 * 2     # 20 ms, bayt
KART_ARALIGI = 1.0        # s, kartı arama ve durum gönderme aralığı
CIKIS_BEKLEME = 0.4       # s, ses gelmezse aplay kapatılır
YENIDEN = 2.0             # s, arecord kapanırsa yeniden deneme aralığı
GIDEN_SINIR = 64 * 1024   # bayt (2 s); PC yetişemezse eski ses atılır


def kart_bul():
    """USB ses kartını (no, ad, kayıt aygıtı, çıkış aygıtı) döner, yoksa None."""
    try:
        with open("/proc/asound/cards", encoding="utf-8", errors="replace") as dosya:
            metin = dosya.read()
    except OSError:
        return None
    for no, ad in re.findall(r"^\s*(\d+) \[.*?\]: USB-Audio - (.*)$", metin, re.M):
        def aygit(yon):
            yollar = sorted(glob.glob(f"/proc/asound/card{no}/pcm*{yon}"))
            return int(re.search(r"pcm(\d+)", yollar[0]).group(1)) if yollar else None
        return int(no), ad.strip(), aygit("c"), aygit("p")
    return None


def seviye_ayarla(no: int) -> None:
    """Mikrofonu açar, kazancı ve çıkışı ayarlar. Karttan karta denetim adları değişir."""
    def amixer(*komut):
        return subprocess.run(["amixer", "-c", str(no), *komut], capture_output=True,
                              text=True, errors="replace").stdout
    for blok in amixer("scontents").split("Simple mixer control ")[1:]:
        ad = blok.split("\n", 1)[0]                     # 'Mic',0
        kayit = "cvolume" in blok or "cswitch" in blok
        if kayit:
            amixer("sset", ad, "capture", "85%")
            amixer("sset", ad, "cap")
            if "pswitch" in blok:                       # mikrofon kendi hoparlörüne gitmesin
                amixer("sset", ad, "playback", "mute")
        elif "pvolume" in blok:
            amixer("sset", ad, "playback", "85%")
            amixer("sset", ad, "playback", "unmute")
        elif "'Auto Gain Control'" in ad:
            amixer("sset", ad, "on")


def alsa(program: str, no: int, aygit: int) -> list:
    return [program, "-q", "-D", f"plughw:{no},{aygit}", "-t", "raw", "-f", "S16_LE",
            "-r", str(HIZ), "-c", "1", "--buffer-time=120000", "--period-time=20000"]


def paket(tur: bytes, veri: bytes) -> bytes:
    return struct.pack(">cH", tur, len(veri)) + veri


class Program:
    """arecord ya da aplay süreci; borusu bloklamaz."""

    def __init__(self, komut, kayit: bool):
        self.surec = subprocess.Popen(
            komut, stdin=subprocess.DEVNULL if kayit else subprocess.PIPE,
            stdout=subprocess.PIPE if kayit else subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.boru = self.surec.stdout if kayit else self.surec.stdin
        os.set_blocking(self.boru.fileno(), False)

    def calisiyor(self) -> bool:
        return self.surec.poll() is None

    def hata(self) -> str:
        satirlar = self.surec.stderr.read().decode(errors="replace").strip().splitlines()
        return satirlar[-1] if satirlar else ""

    def kapat(self, hemen: bool = True) -> None:
        try:
            self.boru.close()          # aplay kalanı çalıp kendisi kapanır
        except OSError:
            pass
        if hemen:
            self.surec.terminate()
        try:
            self.surec.wait(1)
        except subprocess.TimeoutExpired:
            self.surec.kill()
            self.surec.wait()
        self.surec.stderr.close()


class Servis:
    def __init__(self):
        self.dinleyici = socket.create_server(("0.0.0.0", TCP_PORTU))
        self.dinleyici.setblocking(False)
        self.pc = None
        self.gelen = self.giden = b""
        self.dinle = False
        self.kart = None
        self.kayit = self.cikis = None
        self.hata = ""
        self.son_kart = self.son_kayit = -YENIDEN
        self.son_ses = 0.0

    def pc_kapat(self) -> None:
        if self.pc:
            self.pc.close()
            print("PC ayrıldı", flush=True)
        self.pc, self.gelen, self.giden, self.dinle = None, b"", b"", False
        self.kayit_kapat()
        self.cikis_kapat()

    def kayit_kapat(self) -> None:
        if self.kayit:
            self.kayit.kapat()
            self.kayit = None

    def cikis_kapat(self, hemen: bool = True) -> None:
        if self.cikis:
            self.cikis.kapat(hemen)
            self.cikis = None

    def gonder(self, tur: bytes, veri: bytes) -> None:
        if self.pc and (tur == b"D" or len(self.giden) < GIDEN_SINIR):
            self.giden += paket(tur, veri)

    def kart_bak(self, simdi: float) -> None:
        if simdi - self.son_kart < KART_ARALIGI:
            return
        self.son_kart = simdi
        yeni = kart_bul()
        if yeni != self.kart:
            self.kayit_kapat()
            self.cikis_kapat()
            self.kart, self.hata, self.son_kayit = yeni, "", -YENIDEN
            print(f"Ses kartı: {yeni[1]}" if yeni else "Ses kartı yok", flush=True)
            if yeni:
                seviye_ayarla(yeni[0])
        self.gonder(b"D", json.dumps({
            "kart": self.kart[1] if self.kart else "",
            "mikrofon": bool(self.kart and self.kart[2] is not None),
            "cikis": bool(self.kart and self.kart[3] is not None),
            "hata": self.hata}).encode())

    def kayit_bak(self, simdi: float) -> None:
        if self.kayit and not self.kayit.calisiyor():
            self.hata = self.kayit.hata() or "arecord kapandı"
            print("Mikrofon hatası:", self.hata, flush=True)
            self.kayit_kapat()
        gerekli = self.dinle and self.kart and self.kart[2] is not None
        if not gerekli:
            self.kayit_kapat()
        elif not self.kayit and simdi - self.son_kayit >= YENIDEN:
            self.son_kayit = simdi
            self.kayit = Program(alsa("arecord", self.kart[0], self.kart[2]), True)

    def cal(self, veri: bytes, simdi: float) -> None:
        if not self.kart or self.kart[3] is None:
            return
        if self.cikis and not self.cikis.calisiyor():
            self.hata = self.cikis.hata() or "aplay kapandı"
            print("Hoparlör hatası:", self.hata, flush=True)
            self.cikis_kapat()
        if not self.cikis:
            self.cikis = Program(alsa("aplay", self.kart[0], self.kart[3]), False)
        self.son_ses = simdi
        try:
            os.write(self.cikis.boru.fileno(), veri)
        except OSError:
            pass                       # boru dolu ya da kart çıktı: bu parçayı atla

    def komutlar(self, simdi: float) -> None:
        while len(self.gelen) >= 3:
            tur, uzunluk = struct.unpack(">cH", self.gelen[:3])
            if len(self.gelen) < 3 + uzunluk:
                return
            veri, self.gelen = self.gelen[3:3 + uzunluk], self.gelen[3 + uzunluk:]
            if tur == b"L":
                self.dinle = veri == b"1"
                self.son_kayit = -YENIDEN
            elif tur == b"H" and uzunluk % 2 == 0:
                self.cal(veri, simdi)

    def adim(self) -> None:
        okunan = [self.dinleyici] + [x for x in (self.pc, self.kayit and self.kayit.boru) if x]
        yazilan = [self.pc] if self.pc and self.giden else []
        hazir, yazilir, _ = select.select(okunan, yazilan, [], 0.05)
        simdi = time.monotonic()
        if self.dinleyici in hazir:
            yeni, adres = self.dinleyici.accept()
            self.pc_kapat()            # yeni bağlanan eskisinin yerini alır
            yeni.setblocking(False)
            yeni.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            yeni.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            # Cat6 çekilirse kopuk bağlantı 5 s içinde bırakılsın
            yeni.setsockopt(socket.IPPROTO_TCP, socket.TCP_USER_TIMEOUT, 5000)
            self.pc, self.son_kart = yeni, -KART_ARALIGI
            print(f"PC bağlandı: {adres[0]}", flush=True)
            return
        if self.kayit and self.kayit.boru in hazir:
            veri = os.read(self.kayit.boru.fileno(), PARCA * 8)
            if veri:
                self.hata = ""
                self.gonder(b"M", veri)
        try:
            if self.pc in hazir:
                veri = self.pc.recv(65536)
                if not veri:
                    raise ConnectionError
                self.gelen += veri
                self.komutlar(simdi)
            if self.pc in yazilir:
                self.giden = self.giden[self.pc.send(self.giden):]
        except BlockingIOError:
            pass
        except OSError:
            self.pc_kapat()
        if self.cikis and simdi - self.son_ses > CIKIS_BEKLEME:
            self.cikis_kapat(hemen=False)
        self.kart_bak(simdi)
        self.kayit_bak(simdi)


def desibel(ornekler) -> float:
    """Sabit kayma çıkarılmış RMS, tam ölçeğe göre dB."""
    orta = sum(ornekler) / len(ornekler)
    rms = math.sqrt(sum((x - orta) ** 2 for x in ornekler) / len(ornekler))
    return 20 * math.log10(max(rms, 0.5) / 32768)


def test() -> int:
    kart = kart_bul()
    if not kart:
        print("Ses kartı: YOK. Kartı Pi'nin başka bir USB portuna tak, komutu tekrarla.")
        return 1
    no, ad, kayit, cikis = kart
    print(f"Ses kartı: {ad}")
    print(f"Mikrofon girişi: {'VAR' if kayit is not None else 'YOK'}")
    print(f"Hoparlör çıkışı: {'VAR' if cikis is not None else 'YOK'} (hoparlör takılı mı, kart bilemez)")
    if kayit is None:
        print("SONUÇ: Bu kart ses kaydedemiyor.")
        return 1
    seviye_ayarla(no)
    print("\n6 saniye mikrofona konuş:", flush=True)
    surec = subprocess.Popen(alsa("arecord", no, kayit) + ["-d", "6"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    duzeyler, kirpma = [], False
    while True:
        veri = surec.stdout.read(HIZ)          # yarım saniye
        if len(veri) < HIZ:
            break
        ornek = array.array("h", veri)
        db = desibel(ornek)
        duzeyler.append(db)
        kirpma |= max(map(abs, ornek)) > 32700
        print(f"  {db:6.1f} dB  {'#' * max(0, int((db + 80) / 2))}", flush=True)
    hata = surec.stderr.read().decode(errors="replace").strip()
    surec.wait()
    if not duzeyler:
        mesgul = "busy" in hata
        print(f"SONUÇ: Mikrofon açılamadı. {'Arayüzde Dinle açık, kapatıp tekrarla.' if mesgul else hata}")
        return 1
    duzeyler = duzeyler[1:] or duzeyler        # ilk yarım saniyede açılış tıkırtısı olur
    en_cok, en_az = max(duzeyler), min(duzeyler)
    if en_cok < -75:
        print("SONUÇ: Mikrofondan hiç ses gelmiyor. Fiş mikrofon yuvasında mı, mikrofonun anahtarı açık mı?")
        return 1
    if en_cok - en_az < 6:
        print("SONUÇ: Ses hep aynı düzeyde, konuşman ayırt edilmiyor. Konuştuysan fişe bak.")
        return 1
    print("SONUÇ: Mikrofon çalışıyor." + (" Ses çok yüksek, biraz uzaktan konuş." if kirpma else ""))
    return 0


def main() -> None:
    servis = Servis()
    print(f"Ses servisi hazır: TCP {TCP_PORTU}", flush=True)
    while True:
        servis.adim()


if __name__ == "__main__":
    sys.exit(test() if "--test" in sys.argv[1:] else main())
