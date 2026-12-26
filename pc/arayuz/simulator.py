"""Donanımsız geliştirme için yerel Raspberry Pi 4 + Pico simülatörü.

Gerçek UDP kontrol/telemetri protokolünü (varsayılan 127.0.0.1:5006) ve
TCP test kamera yayınını (varsayılan 127.0.0.1:5000) çalıştırır.

Simüle edilen donanım davranışları:
  - Pico yumuşak kalkış (PWM rampası) ve acil durdurma (STBY)
  - Pico 500 ms failsafe (komut gelmezse motorları keser)
  - 2 × INA219 (sol/sağ akım ve batarya gerilimi) + takılma tespiti (>= %40, >= 300 ms)
  - 3S Li-ion batarya gerilim düşümü ve 9,9 V kritik kapatma
  - ADXL345 eğim (pitch/roll) ve >= 35° devrilme uyarısı
  - 2 × 3 W LED PWM parlaklığına duyarlı enkaz kamerası yayını
"""
from __future__ import annotations

import math
import random
import socket
import struct
import threading
import time
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from .protokol import (
    BATARYA_KRITIK_V,
    DEVRILME_ACISI_DERECE,
    FAILSAFE_SURESI_MS,
    TAKILMA_ARTIS_ORANI,
    TAKILMA_SURESI_MS,
    VARSAYILAN_KAMERA_PORT,
    VARSAYILAN_KOMUT_PORT,
    VARSAYILAN_SIM_HOST,
    KomutPaketi,
    TelemetriPaketi,
    sinirla,
)

KAMERA_SIHIRLI = b"ENKZ"
KAMERA_BASLIK = struct.Struct("!4sdI")  # sihirli(4), zaman_ms(double), boyut(uint32)


class RobotFizikModeli:
    """Raspberry Pi Pico + sensör + güç hattı fiziksel durum modeli."""

    def __init__(self) -> None:
        self._kilit = threading.Lock()
        simdi = time.monotonic()

        # Hedef ve gerçek motor PWM değerleri (-1.0 .. 1.0)
        self.hedef_sol = 0.0
        self.hedef_sag = 0.0
        self.motor_sol = 0.0
        self.motor_sag = 0.0
        self.led_pwm = 35
        self.acil_dur = False
        self.ses_mic = True
        self.ses_hoparlor = False
        self.ses_kazanc = 70

        # Failsafe zamanlayıcısı
        self.son_komut_zamani = simdi
        self.komut_alindi_mi = False
        self.failsafe = False
        self.failsafe_sure_ms = 0.0

        # Güç ve sensörler
        self.batarya_acik_devre_v = 12.15
        self.batarya_v = 12.15
        self.batarya_kritik = False
        self.akim_sol_a = 0.04
        self.akim_sag_a = 0.04
        self.akim_toplam_a = 0.95

        # Takılma tespiti (INA219: >= %40 artış, >= 300 ms)
        self.takilma_sol = False
        self.takilma_sag = False
        self._takilma_sol_baslangic: Optional[float] = None
        self._takilma_sag_baslangic: Optional[float] = None

        # ADXL345 eğim ve sanal konum (kamera paralaksı için)
        self.egim_pitch = 1.5
        self.egim_roll = -0.8
        self.devrilme_uyari = False
        self.konum_ileri = 0.0
        self.yon_radyan = 0.0
        self.pi_sicaklik_c = 47.2
        self.ses_mic_seviye = 0.08

        # Arıza enjeksiyon bayrakları (arayüzden tetiklenebilir)
        self.ariza_takilma_sol = False
        self.ariza_takilma_sag = False
        self.ariza_dusuk_batarya = False
        self.ariza_devrilme = False
        self.ariza_kablo_kopuk = False
        self.ag_ek_gecikme_ms = 0.0
        self.ag_jitter_ms = 0.0
        self.ag_kayip_yuzde = 0.0

    def komut_uygula(self, komut: KomutPaketi) -> None:
        """Gelen geçerli UDP komutunu işler."""
        with self._kilit:
            # Simülasyon arıza ayarlarını önce işle (kablo kopukluk ayarı dahil)
            if komut.sim_olay:
                self._sim_olay_isle_kilitsiz(komut.sim_olay)

            if self.ariza_kablo_kopuk:
                return

            self.son_komut_zamani = time.monotonic()
            self.komut_alindi_mi = True
            self.failsafe = False
            self.failsafe_sure_ms = 0.0

            self.acil_dur = komut.acil_dur
            self.led_pwm = komut.led
            self.ses_mic = komut.ses_mic
            self.ses_hoparlor = komut.ses_hoparlor
            self.ses_kazanc = komut.ses_kazanc

            if self.acil_dur or self.batarya_kritik:
                self.hedef_sol = 0.0
                self.hedef_sag = 0.0
            else:
                self.hedef_sol = komut.sol
                self.hedef_sag = komut.sag

    def _sim_olay_isle_kilitsiz(self, olay: Dict[str, object]) -> None:
        if "takilma_sol" in olay:
            self.ariza_takilma_sol = bool(olay["takilma_sol"])
        if "takilma_sag" in olay:
            self.ariza_takilma_sag = bool(olay["takilma_sag"])
        if "dusuk_batarya" in olay:
            self.ariza_dusuk_batarya = bool(olay["dusuk_batarya"])
        if "devrilme" in olay:
            self.ariza_devrilme = bool(olay["devrilme"])
        if "kablo_kopuk" in olay:
            self.ariza_kablo_kopuk = bool(olay["kablo_kopuk"])
        if "ek_gecikme_ms" in olay:
            self.ag_ek_gecikme_ms = sinirla(float(olay["ek_gecikme_ms"]), 0.0, 250.0)
        if "jitter_ms" in olay:
            self.ag_jitter_ms = sinirla(float(olay["jitter_ms"]), 0.0, 80.0)
        if "kayip_yuzde" in olay:
            self.ag_kayip_yuzde = sinirla(float(olay["kayip_yuzde"]), 0.0, 50.0)

    def adim(self, dt: float) -> None:
        """Fizik ve güvenlik döngüsünü dt saniye ilerletir (~50 Hz)."""
        simdi = time.monotonic()
        with self._kilit:
            # 1) Pico 500 ms failsafe kontrolü
            gecen_ms = (simdi - self.son_komut_zamani) * 1000.0
            if self.komut_alindi_mi and gecen_ms >= FAILSAFE_SURESI_MS:
                self.failsafe = True
                self.failsafe_sure_ms = gecen_ms
                self.hedef_sol = 0.0
                self.hedef_sag = 0.0
            elif self.komut_alindi_mi:
                self.failsafe_sure_ms = gecen_ms

            # 2) Motor PWM yumuşak kalkış rampası (acil dur / failsafe anında keser)
            if self.acil_dur or self.failsafe or self.batarya_kritik:
                self.motor_sol = 0.0
                self.motor_sag = 0.0
            else:
                rampa_hizi = 2.6  # tam gaz ~385 ms rampa
                maks_degisim = rampa_hizi * dt
                for ad in ("sol", "sag"):
                    mevcut = self.motor_sol if ad == "sol" else self.motor_sag
                    hedef = self.hedef_sol if ad == "sol" else self.hedef_sag
                    fark = hedef - mevcut
                    if abs(fark) <= maks_degisim:
                        yeni = hedef
                    else:
                        yeni = mevcut + math.copysign(maks_degisim, fark)
                    if ad == "sol":
                        self.motor_sol = yeni
                    else:
                        self.motor_sag = yeni

            # 3) Sanal hareket (kamera görüntüsü için)
            dogrusal_hiz = 0.5 * (self.motor_sol + self.motor_sag)
            acisal_hiz = 0.5 * (self.motor_sol - self.motor_sag)
            if not (self.ariza_takilma_sol and self.ariza_takilma_sag):
                self.konum_ileri += dogrusal_hiz * dt * 1.4
                self.yon_radyan += acisal_hiz * dt * 1.2

            # 4) INA219 akım modeli (her tarafta 2 × JGA25-370, nominal ~0,32 A/motor)
            gurultu_sol = random.uniform(-0.02, 0.02)
            gurultu_sag = random.uniform(-0.02, 0.02)
            beklenen_sol = 0.04 + abs(self.motor_sol) * 0.64
            beklenen_sag = 0.04 + abs(self.motor_sag) * 0.64

            # Takılma enjeksiyonu: kilitli motor akım sıçraması (~1,8–2,3 A / taraf)
            if self.ariza_takilma_sol:
                gercek_sol = max(beklenen_sol * 2.1, 1.75) + gurultu_sol
            else:
                gercek_sol = beklenen_sol + gurultu_sol

            if self.ariza_takilma_sag:
                gercek_sag = max(beklenen_sag * 2.1, 1.75) + gurultu_sag
            else:
                gercek_sag = beklenen_sag + gurultu_sag

            self.akim_sol_a = max(0.0, gercek_sol)
            self.akim_sag_a = max(0.0, gercek_sag)

            # Takılma tespiti algoritması: beklenen akımdan >= %40 fazla, >= 300 ms
            esik_sol = max(0.35, beklenen_sol * (1.0 + TAKILMA_ARTIS_ORANI))
            if self.akim_sol_a >= esik_sol:
                if self._takilma_sol_baslangic is None:
                    self._takilma_sol_baslangic = simdi
                elif (simdi - self._takilma_sol_baslangic) * 1000.0 >= TAKILMA_SURESI_MS:
                    self.takilma_sol = True
            else:
                self._takilma_sol_baslangic = None
                self.takilma_sol = False

            esik_sag = max(0.35, beklenen_sag * (1.0 + TAKILMA_ARTIS_ORANI))
            if self.akim_sag_a >= esik_sag:
                if self._takilma_sag_baslangic is None:
                    self._takilma_sag_baslangic = simdi
                elif (simdi - self._takilma_sag_baslangic) * 1000.0 >= TAKILMA_SURESI_MS:
                    self.takilma_sag = True
            else:
                self._takilma_sag_baslangic = None
                self.takilma_sag = False

            # 5) Toplam 12 V hat akımı ve 3S Li-ion batarya gerilimi
            pi_ve_fan_a = 0.92 + (0.08 if self.ses_hoparlor else 0.0)
            led_a = 0.36 * (self.led_pwm / 100.0)
            self.akim_toplam_a = pi_ve_fan_a + led_a + self.akim_sol_a + self.akim_sag_a

            if self.ariza_dusuk_batarya:
                hedef_v = 9.78
                self.batarya_v += (hedef_v - self.batarya_v) * min(1.0, dt * 3.5)
            else:
                # Yük altında hafif iç direnç düşümü ve çok yavaş deşarj
                self.batarya_acik_devre_v = max(10.6, self.batarya_acik_devre_v - 0.00008 * dt)
                hedef_v = self.batarya_acik_devre_v - self.akim_toplam_a * 0.075
                self.batarya_v += (hedef_v - self.batarya_v) * min(1.0, dt * 4.0)

            self.batarya_kritik = self.batarya_v <= BATARYA_KRITIK_V

            # 6) ADXL345 eğim modeli (enkazda hareket titreşimi + devrilme testi)
            if self.ariza_devrilme:
                hedef_pitch = 19.5 + math.sin(simdi * 2.5) * 1.2
                hedef_roll = 41.0 + math.cos(simdi * 3.1) * 1.5
            else:
                enkaz_salinim = abs(dogrusal_hiz) * 4.5 + abs(acisal_hiz) * 2.5
                hedef_pitch = 2.0 + math.sin(self.konum_ileri * 2.3) * (1.8 + enkaz_salinim)
                hedef_roll = -0.6 + math.cos(self.konum_ileri * 1.7 + self.yon_radyan) * (1.4 + enkaz_salinim)

            self.egim_pitch += (hedef_pitch - self.egim_pitch) * min(1.0, dt * 5.0)
            self.egim_roll += (hedef_roll - self.egim_roll) * min(1.0, dt * 5.0)
            self.devrilme_uyari = (
                abs(self.egim_pitch) >= DEVRILME_ACISI_DERECE
                or abs(self.egim_roll) >= DEVRILME_ACISI_DERECE
            )

            # 7) Pi sıcaklığı ve mikrofon ses seviyesi
            hedef_sicaklik = 46.5 + self.akim_toplam_a * 1.6 + math.sin(simdi * 0.2) * 0.4
            self.pi_sicaklik_c += (hedef_sicaklik - self.pi_sicaklik_c) * min(1.0, dt * 0.5)

            if self.ses_mic:
                motor_sesi = 0.28 * (abs(self.motor_sol) + abs(self.motor_sag))
                ortam = 0.06 + random.uniform(0.0, 0.05)
                # Ara sıra enkaz içinden hafif tıkırtı darbesi simüle et
                darbe = 0.35 if (int(simdi * 2) % 13 == 0 and random.random() < 0.35) else 0.0
                self.ses_mic_seviye = sinirla(ortam + motor_sesi + darbe, 0.0, 1.0)
            else:
                self.ses_mic_seviye = 0.0

    def telemetri_olustur(self, sira: int, yanki_zaman_ms: float) -> TelemetriPaketi:
        """Güncel robot durumundan TelemetriPaketi üretir."""
        with self._kilit:
            uyarilar: List[str] = []
            if self.acil_dur:
                uyarilar.append("ACİL DURDURMA AKTİF")
            if self.failsafe:
                uyarilar.append(f"FAILSAFE TETİKLENDİ ({self.failsafe_sure_ms:.0f} ms)")
            if self.batarya_kritik:
                uyarilar.append(f"KRİTİK BATARYA ({self.batarya_v:.2f} V <= 9,9 V)")
            if self.takilma_sol:
                uyarilar.append("SOL PALET TAKILMA TESPİT EDİLDİ")
            if self.takilma_sag:
                uyarilar.append("SAĞ PALET TAKILMA TESPİT EDİLDİ")
            if self.devrilme_uyari:
                uyarilar.append(
                    f"DEVRİLME RİSKİ (P:{self.egim_pitch:+.1f}° R:{self.egim_roll:+.1f}°)"
                )

            return TelemetriPaketi(
                sira=sira,
                yanki_zaman_ms=yanki_zaman_ms,
                batarya_v=round(self.batarya_v, 2),
                akim_sol_a=round(self.akim_sol_a, 2),
                akim_sag_a=round(self.akim_sag_a, 2),
                akim_toplam_a=round(self.akim_toplam_a, 2),
                egim_pitch=round(self.egim_pitch, 1),
                egim_roll=round(self.egim_roll, 1),
                devrilme_uyari=self.devrilme_uyari,
                takilma_sol=self.takilma_sol,
                takilma_sag=self.takilma_sag,
                batarya_kritik=self.batarya_kritik,
                failsafe=self.failsafe,
                failsafe_sure_ms=round(self.failsafe_sure_ms, 1),
                acil_dur=self.acil_dur,
                motor_sol_pwm=round(self.motor_sol, 3),
                motor_sag_pwm=round(self.motor_sag, 3),
                led_pwm=self.led_pwm,
                pi_sicaklik_c=round(self.pi_sicaklik_c, 1),
                pi_throttled="0x0" if not self.batarya_kritik else "0x50005",
                mod="SIM",
                ses_mic_seviye=round(self.ses_mic_seviye, 2),
                ses_hoparlor_aktif=self.ses_hoparlor,
                uyarilar=uyarilar,
            )

    def kamera_durumu(self) -> Tuple[float, float, float, float, int, float, float, bool]:
        """Kamera üreticisinin ihtiyaç duyduğu anlık robot durumunu döndürür."""
        with self._kilit:
            return (
                self.konum_ileri,
                self.yon_radyan,
                self.egim_pitch,
                self.egim_roll,
                self.led_pwm,
                self.motor_sol,
                self.motor_sag,
                self.ariza_kablo_kopuk,
            )

    def ag_kusurlari(self) -> Tuple[float, float, float, bool]:
        with self._kilit:
            return (
                self.ag_ek_gecikme_ms,
                self.ag_jitter_ms,
                self.ag_kayip_yuzde,
                self.ariza_kablo_kopuk,
            )


class EnkazKameraUretici:
    """LED parlaklığı, hareket ve eğime tepki veren sentetik enkaz kamerası."""

    def __init__(self, genislik: int = 640, yukseklik: int = 360) -> None:
        self.w = genislik
        self.h = yukseklik
        self.kare_sayaci = 0

        # Ön hesaplanmış çift LED far aydınlatma haritası (0..1)
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        sol_far = np.exp(-(((xx - self.w * 0.36) / (self.w * 0.34)) ** 2 + ((yy - self.h * 0.54) / (self.h * 0.44)) ** 2))
        sag_far = np.exp(-(((xx - self.w * 0.64) / (self.w * 0.34)) ** 2 + ((yy - self.h * 0.54) / (self.h * 0.44)) ** 2))
        self._far_haritasi = np.clip(0.68 * sol_far + 0.68 * sag_far, 0.0, 1.0)[..., None]

        # Sabit enkaz blokları (derinlik z, yanal x, yükseklik y, boyut, renk tonu)
        rng = random.Random(42)
        self._bloklar = []
        for i in range(28):
            z = 1.5 + i * 0.55
            x = rng.uniform(-2.2, 2.2)
            if abs(x) < 0.55:
                x = math.copysign(0.7 + rng.uniform(0.0, 1.3), x if x != 0 else 1)
            y = rng.uniform(-0.8, 0.9)
            boyut = rng.uniform(0.25, 0.72)
            ton = rng.randint(75, 135)
            self._bloklar.append((z, x, y, boyut, ton))

    def kare_uret(
        self,
        konum_ileri: float,
        yon_radyan: float,
        pitch: float,
        roll: float,
        led_pwm: int,
    ) -> np.ndarray:
        """Güncel simülasyon durumuna göre BGR kamera karesi üretir."""
        self.kare_sayaci += 1
        img = np.full((self.h, self.w, 3), (26, 28, 32), dtype=np.uint8)

        ufuk_y = int(self.h * 0.48 + pitch * 3.2)
        kayma_x = int(math.sin(yon_radyan) * 140)
        cx = self.w // 2 + kayma_x // 4

        # Tünel duvarları ve zemin perspektifi
        tavan_renk = (38, 40, 44)
        zemin_renk = (58, 56, 52)
        cv2.rectangle(img, (0, 0), (self.w, max(0, ufuk_y)), tavan_renk, -1)
        cv2.rectangle(img, (0, max(0, ufuk_y)), (self.w, self.h), zemin_renk, -1)

        # Derinlik çizgileri (tünel hareket hissi)
        dongu_z = 14.0
        for halka in range(1, 10):
            z = (halka * 1.5 - (konum_ileri % 1.5))
            if z < 0.35:
                z += 13.5
            olcek = 1.0 / z
            rx = int(self.w * 0.55 * olcek)
            ry = int(self.h * 0.45 * olcek)
            renk_ton = int(sinirla(45 + olcek * 70, 35, 115))
            cv2.rectangle(
                img,
                (cx - rx, ufuk_y - ry),
                (cx + rx, ufuk_y + ry),
                (renk_ton, renk_ton - 2, renk_ton - 5),
                1,
            )

        # Beton enkaz parçaları ve demir donatı çubukları (uzaktan yakına sıralı)
        gorunur = []
        for z0, x0, y0, boyut, ton in self._bloklar:
            z = (z0 - konum_ileri) % dongu_z
            if z < 0.45:
                continue
            gorunur.append((z, x0, y0, boyut, ton))
        gorunur.sort(key=lambda item: item[0], reverse=True)

        for z, x0, y0, boyut, ton in gorunur:
            olcek = 1.35 / z
            sx = int(cx + (x0 - math.sin(yon_radyan) * 0.6) * self.w * 0.32 * olcek)
            sy = int(ufuk_y + y0 * self.h * 0.34 * olcek)
            bw = max(6, int(boyut * self.w * 0.24 * olcek))
            bh = max(5, int(boyut * self.h * 0.22 * olcek))
            sis = sinirla(1.0 - z / dongu_z, 0.15, 1.0)
            c = int(ton * sis)
            cv2.rectangle(
                img,
                (sx - bw // 2, sy - bh // 2),
                (sx + bw // 2, sy + bh // 2),
                (c, c - 3, c - 7),
                -1,
            )
            cv2.rectangle(
                img,
                (sx - bw // 2, sy - bh // 2),
                (sx + bw // 2, sy + bh // 2),
                (min(255, c + 24), min(255, c + 20), min(255, c + 14)),
                1,
            )

        # Enkaz içi simüle edilmiş 10 cm referans direği / donatı çubuğu
        rebar_z = (6.5 - konum_ileri) % dongu_z
        if rebar_z > 0.6:
            o = 1.3 / rebar_z
            rx = int(cx + 0.55 * self.w * 0.32 * o)
            cv2.line(img, (rx, ufuk_y - int(110 * o)), (rx + int(35 * o), ufuk_y + int(110 * o)), (70, 82, 110), 2)

        # Roll açısına göre hafif kamera eğimi
        if abs(roll) > 0.3:
            mat = cv2.getRotationMatrix2D((self.w / 2.0, self.h / 2.0), -roll * 0.65, 1.04)
            img = cv2.warpAffine(img, mat, (self.w, self.h), borderMode=cv2.BORDER_REPLICATE)

        # 2 × 3 W LED PWM aydınlatma simülasyonu
        led_oran = sinirla(led_pwm / 100.0, 0.0, 1.0)
        ortam_isik = 0.10
        isik = ortam_isik + led_oran * (0.28 + 1.45 * self._far_haritasi)
        img_f = img.astype(np.float32) * isik

        # Düşük ışıkta hafif kamera sensör gürültüsü
        gurultu_genlik = 10.0 * (1.0 - 0.65 * led_oran)
        gurultu = np.random.normal(0.0, gurultu_genlik, img.shape).astype(np.float32)
        img = np.clip(img_f + gurultu, 0, 255).astype(np.uint8)

        # Alt köşeye kamera kaynak damgası (gecikme doğrulama kronometresi)
        simdi_str = time.strftime("%H:%M:%S")
        ms = int((time.time() % 1.0) * 1000)
        cv2.putText(
            img,
            f"SIM OV5647 640x360  LED:{led_pwm:3d}%  {simdi_str}.{ms:03d}  #{self.kare_sayaci}",
            (12, self.h - 12),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (195, 220, 235),
            1,
            cv2.LINE_AA,
        )
        return img


class YerelRobotSimulatoru:
    """UDP komut/telemetri sunucusu + TCP kamera yayını + fizik döngüsü."""

    def __init__(
        self,
        host: str = VARSAYILAN_SIM_HOST,
        komut_port: int = VARSAYILAN_KOMUT_PORT,
        kamera_port: int = VARSAYILAN_KAMERA_PORT,
        fps: int = 30,
    ) -> None:
        self.host = host
        self.komut_port = komut_port
        self.kamera_port = kamera_port
        self.fps = fps

        self.fizik = RobotFizikModeli()
        self._dur = threading.Event()
        self._threadler: List[threading.Thread] = []
        self._udp_soket: Optional[socket.socket] = None
        self._cam_soket: Optional[socket.socket] = None
        self._calisiyor = False

    @property
    def calisiyor(self) -> bool:
        return self._calisiyor

    def baslat(self) -> None:
        """Simülatör iş parçacıklarını (fizik, UDP, kamera) başlatır."""
        if self._calisiyor:
            return
        self._dur.clear()

        self._udp_soket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._udp_soket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._udp_soket.bind((self.host, self.komut_port))
        self._udp_soket.settimeout(0.1)

        self._cam_soket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._cam_soket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._cam_soket.bind((self.host, self.kamera_port))
        self._cam_soket.listen(2)
        self._cam_soket.settimeout(0.2)

        self._threadler = [
            threading.Thread(target=self._fizik_dongusu, name="SimFizik", daemon=True),
            threading.Thread(target=self._udp_dongusu, name="SimUDP", daemon=True),
            threading.Thread(target=self._kamera_dongusu, name="SimKamera", daemon=True),
        ]
        self._calisiyor = True
        for t in self._threadler:
            t.start()

    def durdur(self) -> None:
        """Tüm soketleri ve iş parçacıklarını temiz biçimde kapatır."""
        if not self._calisiyor:
            return
        self._dur.set()
        self._calisiyor = False
        for soket in (self._udp_soket, self._cam_soket):
            if soket is not None:
                try:
                    soket.close()
                except OSError:
                    pass
        for t in self._threadler:
            t.join(timeout=1.5)
        self._threadler.clear()
        self._udp_soket = None
        self._cam_soket = None

    def _fizik_dongusu(self) -> None:
        son = time.monotonic()
        while not self._dur.is_set():
            simdi = time.monotonic()
            dt = min(0.1, max(0.005, simdi - son))
            son = simdi
            self.fizik.adim(dt)
            time.sleep(0.02)  # 50 Hz Pico döngüsü

    def _udp_dongusu(self) -> None:
        assert self._udp_soket is not None
        gecikmeli_kuyruk: List[Tuple[float, bytes, Tuple[str, int]]] = []
        son_istemci: Optional[Tuple[str, int]] = None
        son_kalp = time.monotonic()

        while not self._dur.is_set():
            simdi = time.monotonic()

            # Gecikmeli gönderim kuyruğunu boşalt
            kalan = []
            for gonder_t, payload, hedef in gecikmeli_kuyruk:
                if simdi >= gonder_t:
                    try:
                        self._udp_soket.sendto(payload, hedef)
                    except OSError:
                        pass
                else:
                    kalan.append((gonder_t, payload, hedef))
            gecikmeli_kuyruk = kalan

            try:
                veri, adres = self._udp_soket.recvfrom(8192)
            except socket.timeout:
                # Failsafe tetiklenirse ve kablo kopuk değilse istemciye durum bildir
                if son_istemci and (simdi - son_kalp) > 0.25:
                    _, _, _, kablo_kopuk = self.fizik.ag_kusurlari()
                    if not kablo_kopuk and self.fizik.failsafe:
                        tel = self.fizik.telemetri_olustur(sira=0, yanki_zaman_ms=0.0)
                        try:
                            self._udp_soket.sendto(tel.kodla(), son_istemci)
                        except OSError:
                            pass
                    son_kalp = simdi
                continue
            except OSError:
                break

            komut = KomutPaketi.coz(veri)
            if komut is None:
                continue

            son_istemci = adres
            self.fizik.komut_uygula(komut)

            ek_gecikme_ms, jitter_ms, kayip_yuzde, kablo_kopuk = self.fizik.ag_kusurlari()
            if kablo_kopuk:
                # Kablo çekilmiş gibi telemetri cevabını kes
                continue
            if kayip_yuzde > 0.0 and random.random() * 100.0 < kayip_yuzde:
                continue

            telemetri = self.fizik.telemetri_olustur(
                sira=komut.sira,
                yanki_zaman_ms=komut.zaman_ms,
            )
            payload = telemetri.kodla()
            toplam_gecikme_ms = ek_gecikme_ms + random.uniform(0.0, jitter_ms)
            if toplam_gecikme_ms <= 0.5:
                try:
                    self._udp_soket.sendto(payload, adres)
                except OSError:
                    pass
            else:
                gecikmeli_kuyruk.append((simdi + toplam_gecikme_ms / 1000.0, payload, adres))

    def _kamera_dongusu(self) -> None:
        assert self._cam_soket is not None
        uretici = EnkazKameraUretici(640, 360)
        kare_araligi = 1.0 / max(1, self.fps)

        while not self._dur.is_set():
            try:
                baglanti, _ = self._cam_soket.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            baglanti.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            baglanti.settimeout(2.0)
            try:
                while not self._dur.is_set():
                    t0 = time.monotonic()
                    konum, yon, pitch, roll, led_pwm, _, _, kablo_kopuk = self.fizik.kamera_durumu()
                    if kablo_kopuk:
                        time.sleep(0.1)
                        continue
                    kare = uretici.kare_uret(konum, yon, pitch, roll, led_pwm)
                    basarili, jpeg = cv2.imencode(
                        ".jpg",
                        kare,
                        [int(cv2.IMWRITE_JPEG_QUALITY), 78],
                    )
                    if not basarili:
                        continue
                    veri = jpeg.tobytes()
                    zaman_ms = time.time() * 1000.0
                    baslik = KAMERA_BASLIK.pack(KAMERA_SIHIRLI, zaman_ms, len(veri))
                    baglanti.sendall(baslik + veri)
                    gecen = time.monotonic() - t0
                    uyku = kare_araligi - gecen
                    if uyku > 0:
                        time.sleep(uyku)
            except OSError:
                pass
            finally:
                try:
                    baglanti.close()
                except OSError:
                    pass
