#!/usr/bin/env python3
"""Ses servisi (Raspberry Pi): USB ses kartı <-TCP 5001-> PC.

Sürüş ve kameradan ayrı bir servistir; ses kartı takılı olmasa da çalışır, kart
sonradan takılıp çıkarılabilir. Ses 16 kHz, 16 bit, tek kanal ham PCM'dir ve
sistemdeki arecord/aplay ile okunup çalınır, ek paket gerekmez.

Paket (iki yön):  1 bayt tür, 2 bayt uzunluk (big endian), veri
  Pi -> PC   M  mikrofon sesi        D  durum, JSON (kart, mikrofon, cikis, hata)
  PC -> Pi   L  1/0: dinlemeyi aç/kapat        H  hoparlöre çalınacak ses
             P  1/0: piyasa modunu aç/kapat    G  müziği güçlendirme, 1 bayt (100-150)

Piyasa modu: robot Bluetooth hoparlör olur, telefondan gelen müzik BlueALSA'dan
okunur. Hoparlör tek kanala bağlı olduğu için sol ve sağ birleştirilir. Konuşma ve
korna önceliklidir, o sırada müzik susar. Paketleri "kur.sh piyasa" kurar.
Müzik burada kısılmaz (%100), sesi telefonun tuşları ayarlar; onu BlueALSA uygular.
Geliştirici modunda müzik %150'ye kadar güçlendirilir, tepeleri Ayar sınırlar.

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
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

TCP_PORTU = 5001
HIZ = 16000               # örnek/s
PARCA = HIZ // 50 * 2     # 20 ms, bayt
KART_ARALIGI = 1.0        # s, kartı arama ve durum gönderme aralığı
CIKIS_BEKLEME = 0.4       # s, ses gelmezse aplay kapatılır
YENIDEN = 2.0             # s, arecord kapanırsa yeniden deneme aralığı
MUZIK_BEKLEME = 1.0       # s, telefon susarsa kart bırakılır
MUZIK_ACILMA = 2.0        # s, müzik sıfırdan bu sürede yükselir
MUZIK_PARCA = 1024        # örnek, müzik bu boyda işlenir
EN_COK_GUC = 150          # %, müziği en çok bu kadar güçlendirir
TEPE = 32767              # 16 bitlik en büyük örnek, üstü cızırdar
KONUSMA_MIKSER, MUZIK_MIKSER = "85%", "100%"   # kartın kendi çıkış düzeyi
BT_ADI = "Enkaz Robotu"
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


def amixer(no: int, *komut) -> str:
    return subprocess.run(["amixer", "-c", str(no), *komut], capture_output=True,
                          text=True, errors="replace").stdout


def seviye_ayarla(no: int) -> list:
    """Mikrofonu açar, kazancı ve çıkışı ayarlar. Çıkış denetimlerinin adlarını döner."""
    cikislar = []
    for blok in amixer(no, "scontents").split("Simple mixer control ")[1:]:
        ad = blok.split("\n", 1)[0]                     # 'Mic',0
        kayit = "cvolume" in blok or "cswitch" in blok
        if kayit:
            amixer(no, "sset", ad, "capture", "85%")
            amixer(no, "sset", ad, "cap")
            if "pswitch" in blok:                       # mikrofon kendi hoparlörüne gitmesin
                amixer(no, "sset", ad, "playback", "mute")
        elif "pvolume" in blok:
            amixer(no, "sset", ad, "playback", KONUSMA_MIKSER)
            amixer(no, "sset", ad, "playback", "unmute")
            cikislar.append(ad)
        elif "'Auto Gain Control'" in ad:
            amixer(no, "sset", ad, "on")
    return cikislar


def baska_calan(bizim) -> str:
    """Kartlardan birinde ses.py'nin dışında ses çalan programın adını döner."""
    for yol in glob.glob("/proc/asound/card*/pcm*p/sub*/status"):
        try:
            with open(yol) as dosya:
                pid = re.search(r"^owner_pid\s*: (\d+)", dosya.read(), re.M)
            if not pid:
                continue
            with open(f"/proc/{pid.group(1)}/status") as dosya:      # kartı iş parçacığı açmış olabilir
                surec = re.search(r"^Tgid:\s*(\d+)", dosya.read(), re.M).group(1)
            if int(surec) != bizim:
                with open(f"/proc/{surec}/comm") as dosya:
                    return dosya.read().strip()
        except OSError:
            continue
    return ""


def alsa(program: str, no: int, aygit: int, hiz: int = HIZ, tampon_ms: int = 120) -> list:
    return [program, "-q", "-D", f"plughw:{no},{aygit}", "-t", "raw", "-f", "S16_LE",
            "-r", str(hiz), "-c", "1", f"--buffer-time={tampon_ms * 1000}", "--period-time=20000"]


class Ayar:
    """Müziği tek kanala indirir, istenirse kırpılmadan güçlendirir.

    Parçalar bir parça geriden çıkar: sonraki parçanın tepesi önceden görülür, kazanç
    oraya varmadan iner. Böylece güçlendirilen müzik TEPE'yi geçmez, cızırdamaz."""

    def __init__(self, hiz: int, kanal: int):
        self.hiz, self.kanal = hiz, kanal
        self.kalan = b""
        self.bekleyen = array.array("h")
        self.kazanc = self.acilma = 0.0

    @staticmethod
    def sinir(ornek) -> float:
        return TEPE / max(max(ornek), -min(ornek), 1) if ornek else math.inf

    def ekle(self, veri: bytes, hedef: float):
        """Gelen sesten çalınmaya hazır parçaları üretir. hedef: 1.0 = %100."""
        self.kalan += veri
        boy = MUZIK_PARCA * 2 * self.kanal
        while len(self.kalan) >= boy:
            ornek, self.kalan = array.array("h", self.kalan[:boy]), self.kalan[boy:]
            if self.kanal == 2:
                ornek = array.array("h", [(a + b) >> 1 for a, b in zip(ornek[::2], ornek[1::2])])
            self.acilma = min(1.0, self.acilma + MUZIK_PARCA / self.hiz / MUZIK_ACILMA)
            istenen = min(hedef * self.acilma, self.kazanc + 0.05)   # iniş hemen, çıkış yumuşak
            yeni = min(istenen, self.sinir(self.bekleyen), self.sinir(ornek))
            cikan, self.bekleyen = self.bekleyen, ornek
            if cikan:
                yield self.carp(cikan, self.kazanc, yeni)
            self.kazanc = yeni

    @staticmethod
    def carp(ornek, bas: float, son: float) -> bytes:
        """Kazancı parça boyunca bas'tan son'a götürür, basamak duyulmaz."""
        adim, cikti = 32, array.array("h")
        for i in range(0, len(ornek), adim):
            k = int((bas + (son - bas) * i / len(ornek)) * 65536)
            cikti.extend([a * k >> 16 for a in ornek[i:i + adim]])
        return cikti.tobytes()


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


class Piyasa(threading.Thread):
    """Bluetooth'u açıp kapatır ve bağlanan telefonun ses kaynağını bulur.

    Komutlar yavaş olabildiği için ayrı iş parçacığındadır; ses akışı Servis'tedir."""

    def __init__(self):
        super().__init__(daemon=True)
        self.istek = self.acik = False
        self.uyan = threading.Event()
        self.telefon = self.hata = ""
        self.sapan = ""                 # bağlı ama sesi bize gelmeyen telefon
        self.pcm = None                 # (yol, örnek/s, kanal)
        self.telefon_ses = None         # %, telefonun ses tuşlarıyla ayarlanan
        self.ajan = None
        self.gorunur = False

    @staticmethod
    def kurulu() -> bool:
        return all(map(shutil.which, ("bluetoothctl", "bluealsa-cli", "bt-agent")))

    @staticmethod
    def komut(*k) -> str:
        try:
            s = subprocess.run(k, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, errors="replace", timeout=8)
            return s.stdout
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def durum(self) -> dict:
        return {"kurulu": self.kurulu(), "acik": self.istek, "hazir": self.acik,
                "telefon": self.telefon, "telefonSes": self.telefon_ses, "sapan": self.sapan, "hata": self.hata}

    def iste(self, acik: bool) -> None:
        self.istek = acik
        self.uyan.set()

    def ayarla(self, ozellik: str, deger: str) -> bool:
        return "succeeded" in self.komut("bluetoothctl", ozellik, deger)

    def ajan_bak(self) -> None:
        if not self.ajan or self.ajan.poll() is not None:     # eşleşmeyi PIN sormadan kabul eder
            self.ajan = subprocess.Popen(["bt-agent", "-c", "NoInputNoOutput"], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ac(self) -> None:
        if not self.ayarla("power", "on"):
            self.hata = "Bluetooth açılamadı"
            return
        self.ayarla("system-alias", BT_ADI)
        self.ayarla("discoverable-timeout", "0")
        self.ajan_bak()
        self.acik, self.hata = True, ""
        print("Piyasa modu açık", flush=True)

    def kapat(self) -> None:
        self.pcm, self.telefon, self.sapan = None, "", ""
        if self.ajan:
            self.ajan.kill()            # SIGTERM ile kapanmıyor
            self.ajan.wait()
            self.ajan = None
        kapandi = self.ayarla("power", "off")
        self.hata = "" if kapandi else "Bluetooth kapatılamadı"
        self.gorunur = False
        if kapandi and self.acik:
            print("Piyasa modu kapalı", flush=True)
        self.acik = not kapandi

    def telefona_bak(self) -> None:
        self.ajan_bak()
        yollar = re.findall(r"^/\S+/dev_(\w+)/a2dpsnk/source$", self.komut("bluealsa-cli", "list-pcms"), re.M)
        if not yollar:
            self.pcm, self.telefon = None, ""
        elif not self.pcm or f"dev_{yollar[0]}/" not in self.pcm[0]:
            yol = re.search(rf"^/\S+/dev_{yollar[0]}/a2dpsnk/source$",
                            self.komut("bluealsa-cli", "list-pcms"), re.M)
            bilgi = self.komut("bluealsa-cli", "info", yol.group(0)) if yol else ""
            hiz = re.search(r"^(?:Rate|Sampling): (\d+)", bilgi, re.M)
            kanal = re.search(r"^Channels: ([12])$", bilgi, re.M)
            if hiz and kanal and "Format: S16_LE" in bilgi:
                self.hata = ""
                self.komut("bluealsa-cli", "soft-volume", yol.group(0), "on")   # telefonun ses tuşu
                ad = re.search(r"^\s*Alias: (.+)$",
                               self.komut("bluetoothctl", "info", yollar[0].replace("_", ":")), re.M)
                self.telefon = ad.group(1) if ad else "telefon"
                self.pcm = (yol.group(0), int(hiz.group(1)), int(kanal.group(1)))
                print(f"Telefon bağlandı, {self.pcm[1]} Hz", flush=True)
            elif bilgi:
                self.hata = "Telefonun ses biçimi desteklenmiyor"
        bagli = None if self.telefon else re.search(r"^Device \S+ (.+)$", self.komut("bluetoothctl", "devices", "Connected"), re.M)
        self.sapan = bagli.group(1) if bagli else ""
        ses = self.pcm and re.search(r"^Volume: (?:L: )?(\d+)",
                                     self.komut("bluealsa-cli", "volume", self.pcm[0]), re.M)
        self.telefon_ses = round(int(ses.group(1)) / 1.27) if ses else None
        # Bir telefon bağlıyken robot başkalarına görünmesin
        if self.gorunur != (not self.telefon):
            deger = "off" if self.telefon else "on"
            if self.ayarla("pairable", deger) and self.ayarla("discoverable", deger):
                self.gorunur = not self.telefon

    def run(self) -> None:
        ilk = True                      # Pi, Bluetooth'u açık başlatır: istenene kadar kapalı dursun
        while True:
            self.uyan.wait(1)
            self.uyan.clear()
            if not self.kurulu():
                continue
            try:
                if self.istek and not self.acik:
                    self.ac()
                elif not self.istek and (self.acik or ilk):
                    self.kapat()
                    ilk = bool(self.hata)
                if self.acik and self.istek:
                    self.telefona_bak()
            except OSError as h:
                self.hata = str(h)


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
        self.cikis_muzik = False       # açık aplay müzik mi, konuşma mı
        self.piyasa = Piyasa()
        self.piyasa.start()
        self.muzik = self.muzik_pcm = None
        self.guc, self.ayar, self.muzik_tepe = 100, None, 0
        self.mikser, self.mikser_duzeyi, self.calan = [], KONUSMA_MIKSER, ""
        self.son_muzik = -YENIDEN

    def pc_kapat(self) -> None:
        if self.pc:
            self.pc.close()
            print("PC ayrıldı", flush=True)
        self.pc, self.gelen, self.giden, self.dinle = None, b"", b"", False
        self.kayit_kapat()
        if not self.cikis_muzik:
            self.cikis_kapat()

    def kayit_kapat(self) -> None:
        if self.kayit:
            self.kayit.kapat()
            self.kayit = None

    def cikis_kapat(self, hemen: bool = True) -> None:
        if self.cikis:
            self.cikis.kapat(hemen)
            self.cikis = None
        self.cikis_muzik = False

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
                self.mikser, self.mikser_duzeyi = seviye_ayarla(yeni[0]), KONUSMA_MIKSER
        if self.piyasa.istek:
            calan = baska_calan(self.cikis and self.cikis.surec.pid)
            if calan and calan != self.calan:
                print(f"Kartta başka program ses çalıyor: {calan}", flush=True)
            self.calan = calan
        else:
            self.calan = ""
        self.gonder(b"D", json.dumps({
            "kart": self.kart[1] if self.kart else "",
            "mikrofon": bool(self.kart and self.kart[2] is not None),
            "cikis": bool(self.kart and self.kart[3] is not None),
            "hata": self.hata,
            "piyasa": {**self.piyasa.durum(), "calan": self.calan, "guc": self.guc,
                       "cikan": round(self.muzik_tepe / 327.67) if self.cikis_muzik else 0}}).encode())
        self.muzik_tepe = 0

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

    def cikis_ac(self, muzik: bool) -> bool:
        """Hoparlörü konuşma ya da müzik için hazırlar. Kartı aynı anda tek program açabilir."""
        if not self.kart or self.kart[3] is None:
            return False
        if self.cikis and not self.cikis.calisiyor():
            self.hata = self.cikis.hata() or "aplay kapandı"
            if "busy" in self.hata:
                self.hata = f"kartı başka bir program kullanıyor ({baska_calan(self.cikis.surec.pid) or 'bilinmiyor'})"
            print("Hoparlör hatası:", self.hata, flush=True)
            self.cikis_kapat()
        if self.cikis and self.cikis_muzik != muzik:
            if muzik:
                return False           # konuşma ve korna bitene kadar müzik susar
            self.cikis_kapat()
        if not self.cikis:
            duzey = MUZIK_MIKSER if muzik else KONUSMA_MIKSER
            if duzey != self.mikser_duzeyi:
                self.mikser_duzeyi = duzey
                for ad in self.mikser:
                    amixer(self.kart[0], "sset", ad, "playback", duzey)
            ek = (self.muzik_pcm[1], 300) if muzik else ()
            self.cikis = Program(alsa("aplay", self.kart[0], self.kart[3], *ek), False)
            self.cikis_muzik = muzik
            if muzik:
                self.ayar = Ayar(*self.muzik_pcm[1:])
        return True

    def cal(self, veri: bytes, simdi: float) -> None:
        if not self.cikis_ac(False):
            return
        self.son_ses = simdi
        try:
            os.write(self.cikis.boru.fileno(), veri)
        except OSError:
            pass                       # boru dolu ya da kart çıktı: bu parçayı atla

    def muzik_bak(self, simdi: float) -> None:
        """Telefon bağlanınca sesini okumaya başlar, ayrılınca bırakır."""
        pcm = self.piyasa.pcm
        if self.muzik and (pcm != self.muzik_pcm or not self.muzik.calisiyor()):
            self.muzik.kapat()
            self.muzik = None
            if self.cikis_muzik:
                self.cikis_kapat()
        if pcm and not self.muzik and simdi - self.son_muzik >= YENIDEN:
            self.son_muzik, self.muzik_pcm = simdi, pcm
            self.muzik = Program(["bluealsa-cli", "open", pcm[0]], True)

    def muzik_cal(self, veri: bytes, simdi: float) -> None:
        if not veri or not self.cikis_ac(True):
            return
        self.son_ses = simdi
        for parca in self.ayar.ekle(veri, self.guc / 100):   # PIPE_BUF'tan küçük: yarım yazılmaz
            ornek = array.array("h", parca)
            self.muzik_tepe = max(self.muzik_tepe, max(ornek), -min(ornek))
            try:
                os.write(self.cikis.boru.fileno(), parca)
            except OSError:
                pass                   # boru dolu: bu parçayı atla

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
            elif tur == b"P":
                self.piyasa.iste(veri == b"1")
            elif tur == b"G" and uzunluk == 1:
                self.guc = max(100, min(EN_COK_GUC, veri[0]))

    def adim(self) -> None:
        okunan = [self.dinleyici] + [x for x in (self.pc, self.kayit and self.kayit.boru,
                                                 self.muzik and self.muzik.boru) if x]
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
        if self.muzik and self.muzik.boru in hazir:
            self.muzik_cal(os.read(self.muzik.boru.fileno(), 32768), simdi)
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
        if self.cikis and simdi - self.son_ses > (MUZIK_BEKLEME if self.cikis_muzik else CIKIS_BEKLEME):
            self.cikis_kapat(hemen=False)
        self.kart_bak(simdi)
        self.kayit_bak(simdi)
        self.muzik_bak(simdi)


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
