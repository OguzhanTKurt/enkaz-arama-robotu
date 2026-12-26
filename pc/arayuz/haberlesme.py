"""PC ↔ Pi UDP haberleşme istemcisi, canlı RTT/jitter/kayıp ölçümü ve CSV kaydı."""
from __future__ import annotations

import csv
import math
import os
import socket
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from .protokol import (
    FAILSAFE_SURESI_MS,
    HEDEF_KAYIP_YUZDE,
    HEDEF_RTT_P95_MS,
    KOMUT_FREKANSI_HZ,
    KomutPaketi,
    TelemetriPaketi,
)


def _yuzdelik(sirali: List[float], p: float) -> float:
    if not sirali:
        return 0.0
    k = (len(sirali) - 1) * p / 100.0
    alt, ust = math.floor(k), math.ceil(k)
    if alt == ust:
        return sirali[int(k)]
    return sirali[alt] + (sirali[ust] - sirali[alt]) * (k - alt)


@dataclass
class AgIstatistik:
    """Canlı ağ kalitesi özeti."""

    gonderilen: int = 0
    alinan: int = 0
    kayip: int = 0
    kayip_yuzde: float = 0.0
    son_rtt_ms: float = 0.0
    ort_rtt_ms: float = 0.0
    p95_rtt_ms: float = 0.0
    maks_rtt_ms: float = 0.0
    jitter_ms: float = 0.0
    baglanti_aktif: bool = False
    son_yanit_gecen_ms: float = 0.0


class RobotIstemcisi(QObject):
    """20 Hz UDP sürüş komutu gönderir ve canlı telemetri + ağ metrikleri üretir."""

    telemetri_geldi = pyqtSignal(object)          # TelemetriPaketi
    ag_guncellendi = pyqtSignal(object, object)   # AgIstatistik, List[float] (RTT geçmişi)
    baglanti_degisti = pyqtSignal(bool, str)      # aktif, açıklama
    olay_kaydi = pyqtSignal(str, str)             # seviye ("BILGI"|"UYARI"|"KRITIK"), mesaj

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._host = "127.0.0.1"
        self._port = 5006
        self._soket: Optional[socket.socket] = None
        self._calisiyor = False
        self._alici_thread: Optional[threading.Thread] = None
        self._kilit = threading.Lock()

        # Gönderilecek güncel komut durumu
        self._sol = 0.0
        self._sag = 0.0
        self._led = 35
        self._acil_dur = False
        self._ses_mic = True
        self._ses_hoparlor = False
        self._ses_kazanc = 70
        self._sim_olay: Dict[str, Any] = {}
        self._gonderim_duraklat = False  # Gerçek PC-tarafı kablo kopma/failsafe testi

        # İstatistik ve oturum kayıtları
        self._sira = 0
        self._baslangic_t = time.perf_counter()
        self._son_yanit_t = 0.0
        self._onceki_bagli = False
        self._bekleyenler: Dict[int, float] = {}
        self._rtt_gecmis: Deque[float] = deque(maxlen=240)
        self._tum_rtt: List[float] = []
        self._jitter_ms = 0.0
        self._onceki_rtt: Optional[float] = None
        self._alinan = 0
        self._kayip = 0
        self._oturum_kayitlari: List[Dict[str, Any]] = []
        self._son_telemetri: Optional[TelemetriPaketi] = None

        self._zamanlayici = QTimer(self)
        self._zamanlayici.setInterval(int(1000 / KOMUT_FREKANSI_HZ))  # 50 ms = 20 Hz
        self._zamanlayici.timeout.connect(self._komut_dongusu)

    @property
    def calisiyor(self) -> bool:
        return self._calisiyor

    def baglan(self, host: str, port: int) -> None:
        """UDP haberleşme oturumunu başlatır."""
        self.kes()
        self._host = host
        self._port = port
        self._soket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._soket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
        self._soket.settimeout(0.1)

        with self._kilit:
            self._sira = 0
            self._baslangic_t = time.perf_counter()
            self._son_yanit_t = 0.0
            self._onceki_bagli = False
            self._bekleyenler.clear()
            self._rtt_gecmis.clear()
            self._tum_rtt.clear()
            self._jitter_ms = 0.0
            self._onceki_rtt = None
            self._alinan = 0
            self._kayip = 0
            self._oturum_kayitlari.clear()
            self._son_telemetri = None
            self._gonderim_duraklat = False

        self._calisiyor = True
        self._alici_thread = threading.Thread(
            target=self._alici_dongusu, name="RobotUDPAl", daemon=True
        )
        self._alici_thread.start()
        self._zamanlayici.start()
        self.olay_kaydi.emit("BILGI", f"UDP oturumu başlatıldı → {host}:{port} (20 Hz)")

    def kes(self) -> None:
        """UDP oturumunu güvenli biçimde sonlandırır."""
        if not self._calisiyor:
            return
        self._zamanlayici.stop()
        # Kapanmadan önce sıfır hız komutu gönder
        if self._soket is not None:
            try:
                dur_komutu = KomutPaketi(
                    sira=self._sira + 1,
                    zaman_ms=time.perf_counter() * 1000.0,
                    sol=0.0,
                    sag=0.0,
                    led=self._led,
                    acil_dur=self._acil_dur,
                )
                self._soket.sendto(dur_komutu.kodla(), (self._host, self._port))
            except OSError:
                pass

        self._calisiyor = False
        if self._soket is not None:
            try:
                self._soket.close()
            except OSError:
                pass
            self._soket = None
        if self._alici_thread is not None:
            self._alici_thread.join(timeout=1.0)
            self._alici_thread = None

        self.baglanti_degisti.emit(False, "Bağlantı kesildi")
        self.olay_kaydi.emit("BILGI", "UDP bağlantısı kapatıldı")

    # --- Durum güncelleyiciler (UI'dan çağrılır) ---

    def surus_ayarla(self, sol: float, sag: float) -> None:
        with self._kilit:
            self._sol = sol
            self._sag = sag

    def led_ayarla(self, yuzde: int) -> None:
        with self._kilit:
            self._led = max(0, min(100, int(yuzde)))

    def acil_dur_ayarla(self, aktif: bool) -> None:
        with self._kilit:
            self._acil_dur = bool(aktif)
            if aktif:
                self._sol = 0.0
                self._sag = 0.0

    def ses_ayarla(
        self,
        mic: Optional[bool] = None,
        hoparlor: Optional[bool] = None,
        kazanc: Optional[int] = None,
    ) -> None:
        with self._kilit:
            if mic is not None:
                self._ses_mic = bool(mic)
            if hoparlor is not None:
                self._ses_hoparlor = bool(hoparlor)
            if kazanc is not None:
                self._ses_kazanc = max(0, min(100, int(kazanc)))

    def sim_olay_guncelle(self, olay: Dict[str, Any]) -> None:
        with self._kilit:
            self._sim_olay.update(olay)

    def gonderim_duraklat_ayarla(self, duraklat: bool) -> None:
        """Failsafe testi için PC çıkış paketlerini durdurur/başlatır."""
        with self._kilit:
            self._gonderim_duraklat = bool(duraklat)

    # --- İç döngüler ---

    def _komut_dongusu(self) -> None:
        if not self._calisiyor or self._soket is None:
            return

        simdi_s = time.perf_counter()
        simdi_ms = simdi_s * 1000.0

        with self._kilit:
            duraklat = self._gonderim_duraklat
            if not duraklat:
                self._sira += 1
                sira = self._sira
                komut = KomutPaketi(
                    sira=sira,
                    zaman_ms=simdi_ms,
                    sol=0.0 if self._acil_dur else self._sol,
                    sag=0.0 if self._acil_dur else self._sag,
                    led=self._led,
                    acil_dur=self._acil_dur,
                    ses_mic=self._ses_mic,
                    ses_hoparlor=self._ses_hoparlor,
                    ses_kazanc=self._ses_kazanc,
                    sim_olay=dict(self._sim_olay) if self._sim_olay else None,
                )
                self._bekleyenler[sira] = simdi_s
            else:
                komut = None

            # 1 saniyeden uzun süredir dönmeyen paketleri kayıp say
            zaman_asimi = [k for k, t in self._bekleyenler.items() if (simdi_s - t) > 1.0]
            for k in zaman_asimi:
                t_gond = self._bekleyenler.pop(k)
                self._kayip += 1
                self._oturum_kayitlari.append(
                    {
                        "sira": k,
                        "gonderim_s": round(t_gond - self._baslangic_t, 4),
                        "rtt_ms": "",
                        "kayip": 1,
                        "batarya_v": "",
                        "akim_sol_a": "",
                        "akim_sag_a": "",
                        "egim_pitch": "",
                        "egim_roll": "",
                        "failsafe": "",
                    }
                )

        if komut is not None:
            try:
                self._soket.sendto(komut.kodla(), (self._host, self._port))
            except OSError as exc:
                self.olay_kaydi.emit("UYARI", f"UDP gönderim hatası: {exc}")

        self._istatistik_yayinla(simdi_s)

    def _alici_dongusu(self) -> None:
        while self._calisiyor and self._soket is not None:
            try:
                veri, _ = self._soket.recvfrom(8192)
            except socket.timeout:
                continue
            except OSError:
                break

            simdi_s = time.perf_counter()
            simdi_ms = simdi_s * 1000.0
            tel = TelemetriPaketi.coz(veri)
            if tel is None:
                continue

            with self._kilit:
                self._son_yanit_t = simdi_s
                self._son_telemetri = tel
                t_gond = self._bekleyenler.pop(tel.sira, None)
                if t_gond is not None and tel.yanki_zaman_ms > 0.0:
                    rtt = max(0.0, simdi_ms - tel.yanki_zaman_ms)
                    self._alinan += 1
                    self._rtt_gecmis.append(rtt)
                    self._tum_rtt.append(rtt)
                    if self._onceki_rtt is not None:
                        # RFC 3550 yumuşatılmış jitter (pc/rtt_test.py ile aynı)
                        self._jitter_ms += (abs(rtt - self._onceki_rtt) - self._jitter_ms) / 16.0
                    self._onceki_rtt = rtt

                    self._oturum_kayitlari.append(
                        {
                            "sira": tel.sira,
                            "gonderim_s": round(t_gond - self._baslangic_t, 4),
                            "rtt_ms": round(rtt, 3),
                            "kayip": 0,
                            "batarya_v": tel.batarya_v,
                            "akim_sol_a": tel.akim_sol_a,
                            "akim_sag_a": tel.akim_sag_a,
                            "egim_pitch": tel.egim_pitch,
                            "egim_roll": tel.egim_roll,
                            "failsafe": int(tel.failsafe),
                        }
                    )

            self.telemetri_geldi.emit(tel)

    def _istatistik_yayinla(self, simdi_s: float) -> None:
        with self._kilit:
            gecen_ms = (simdi_s - self._son_yanit_t) * 1000.0 if self._son_yanit_t > 0 else 9999.0
            aktif = self._son_yanit_t > 0 and gecen_ms < FAILSAFE_SURESI_MS
            tamamlanan = self._alinan + self._kayip
            kayip_yuzde = (100.0 * self._kayip / tamamlanan) if tamamlanan > 0 else 0.0
            gecmis_liste = list(self._rtt_gecmis)
            sirali = sorted(self._tum_rtt[-600:]) if self._tum_rtt else []

            ist = AgIstatistik(
                gonderilen=self._sira,
                alinan=self._alinan,
                kayip=self._kayip,
                kayip_yuzde=kayip_yuzde,
                son_rtt_ms=gecmis_liste[-1] if gecmis_liste else 0.0,
                ort_rtt_ms=(sum(sirali) / len(sirali)) if sirali else 0.0,
                p95_rtt_ms=_yuzdelik(sirali, 95.0),
                maks_rtt_ms=sirali[-1] if sirali else 0.0,
                jitter_ms=self._jitter_ms,
                baglanti_aktif=aktif,
                son_yanit_gecen_ms=gecen_ms,
            )

            durum_degisti = aktif != self._onceki_bagli
            self._onceki_bagli = aktif

        if durum_degisti:
            if aktif:
                self.baglanti_degisti.emit(True, f"Bağlı ({self._host}:{self._port})")
                self.olay_kaydi.emit("BILGI", f"Robot telemetri bağlantısı kuruldu ({self._host}:{self._port})")
            else:
                self.baglanti_degisti.emit(False, f"Bağlantı koptu ({gecen_ms:.0f} ms)")
                self.olay_kaydi.emit(
                    "KRITIK",
                    f"Telemetri zaman aşımı (> {FAILSAFE_SURESI_MS:.0f} ms) — Pico failsafe bekleniyor!",
                )

        self.ag_guncellendi.emit(ist, gecmis_liste)

    def csv_kaydet(self, klasor: str) -> Tuple[str, str]:
        """Oturumdaki RTT, kayıp ve telemetri verilerini CSV + özet CSV olarak kaydeder."""
        os.makedirs(klasor, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d_%H%M%S")
        ana_yol = os.path.join(klasor, f"oturum_{damga}.csv")
        ozet_yol = os.path.join(klasor, f"oturum_{damga}_ozet.csv")

        with self._kilit:
            satirlar = list(self._oturum_kayitlari)
            sirali = sorted(self._tum_rtt)
            toplam = self._alinan + self._kayip
            kayip_yuzde = (100.0 * self._kayip / toplam) if toplam else 0.0
            p95 = _yuzdelik(sirali, 95.0)
            p99 = _yuzdelik(sirali, 99.0)
            ort = (sum(sirali) / len(sirali)) if sirali else 0.0
            medyan = _yuzdelik(sirali, 50.0)
            jitter = self._jitter_ms
            alinan = self._alinan
            kayip = self._kayip

        alanlar = [
            "sira",
            "gonderim_s",
            "rtt_ms",
            "kayip",
            "batarya_v",
            "akim_sol_a",
            "akim_sag_a",
            "egim_pitch",
            "egim_roll",
            "failsafe",
        ]
        with open(ana_yol, "w", newline="", encoding="utf-8") as f:
            yazici = csv.DictWriter(f, fieldnames=alanlar)
            yazici.writeheader()
            yazici.writerows(satirlar)

        ozet = [
            ("host", self._host),
            ("port", self._port),
            ("frekans_hz", KOMUT_FREKANSI_HZ),
            ("tamamlanan_paket", toplam),
            ("alinan", alinan),
            ("kayip", kayip),
            ("kayip_yuzde", f"{kayip_yuzde:.3f}"),
            ("rtt_ort_ms", f"{ort:.3f}"),
            ("rtt_medyan_ms", f"{medyan:.3f}"),
            ("rtt_p95_ms", f"{p95:.3f}"),
            ("rtt_p99_ms", f"{p99:.3f}"),
            ("rtt_maks_ms", f"{(sirali[-1] if sirali else 0.0):.3f}"),
            ("jitter_ms", f"{jitter:.3f}"),
            ("hedef_rtt_p95", "OK" if p95 < HEDEF_RTT_P95_MS else "KALDI"),
            ("hedef_kayip", "OK" if kayip_yuzde < HEDEF_KAYIP_YUZDE else "KALDI"),
        ]
        with open(ozet_yol, "w", newline="", encoding="utf-8") as f:
            yazici = csv.writer(f)
            yazici.writerow(["metrik", "deger"])
            yazici.writerows(ozet)

        self.olay_kaydi.emit("BILGI", f"Oturum CSV kaydedildi: {ana_yol}")
        return ana_yol, ozet_yol
