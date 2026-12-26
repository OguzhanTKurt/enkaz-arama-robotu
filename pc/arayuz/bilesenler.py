"""Özel QPainter tabanlı operatör arayüzü bileşenleri.

İçerik:
  - KameraHUDWidget: Canlı görüntü + taktik HUD (nişangah, yapay ufuk, gecikme, uyarılar)
  - EgimGostergesiWidget: ADXL345 eğim ve devrilme göstergesi
  - AgGrafikWidget: Canlı RTT grafiği ve 50 ms hedef çizgisi
  - SesVuMetreWidget: Robot mikrofon seviye göstergesi
"""
from __future__ import annotations

import math
from typing import List, Optional

import cv2
import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QSizePolicy, QWidget

from .protokol import (
    BATARYA_DOLU_V,
    BATARYA_KRITIK_V,
    BATARYA_UYARI_V,
    DEVRILME_ACISI_DERECE,
    HEDEF_GORUNTU_GECIKME_MS,
    HEDEF_RTT_P95_MS,
    TelemetriPaketi,
    sinirla,
)


class KameraHUDWidget(QWidget):
    """Canlı kamera görüntüsü üzerinde düşük gecikmeli taktik HUD çizer."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(640, 360)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self._son_kare: Optional[QImage] = None
        self._fps: float = 0.0
        self._gecikme_ms: float = 0.0
        self._durum_metni: str = "Kamera bağlantısı bekleniyor..."
        self._hud_acik: bool = True
        self._bagli: bool = False
        self._telemetri = TelemetriPaketi()

    def kare_guncelle(self, kare: QImage, fps: float, gecikme_ms: float) -> None:
        self._son_kare = kare
        self._fps = fps
        self._gecikme_ms = gecikme_ms
        self.update()

    def durum_guncelle(self, metin: str) -> None:
        self._durum_metni = metin
        self.update()

    def telemetri_guncelle(self, tel: TelemetriPaketi, bagli: bool) -> None:
        self._telemetri = tel
        self._bagli = bagli
        self.update()

    def hud_ayarla(self, acik: bool) -> None:
        self._hud_acik = acik
        self.update()

    def son_kare(self) -> Optional[QImage]:
        return self._son_kare

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        rect = self.rect()
        p.fillRect(rect, QColor("#0d121a"))

        if self._son_kare is not None and not self._son_kare.isNull():
            cizilecek = self._son_kare
            if self._hud_acik:
                cizilecek = self._kamera_osd_isle(cizilecek)
            pix = QPixmap.fromImage(cizilecek)
            olcekli = pix.scaled(
                rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (rect.width() - olcekli.width()) // 2
            y = (rect.height() - olcekli.height()) // 2
            video_rect = QRectF(x, y, olcekli.width(), olcekli.height())
            p.drawPixmap(int(x), int(y), olcekli)
        else:
            video_rect = QRectF(rect)
            p.setPen(QColor("#64748b"))
            p.setFont(QFont("Segoe UI", 12, QFont.Weight.DemiBold))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._durum_metni)

        if self._hud_acik:
            self._hud_ciz(p, video_rect)

        # İnce dış çerçeve
        p.setPen(QPen(QColor("#283548"), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 8, 8)
        p.end()

    def _kamera_osd_isle(self, kare: QImage) -> QImage:
        """Sol üst (FPS/gecikme) ve sağ alt (BAT/PI) bilgisini SIM OV5647 ile aynı OpenCV OSD fontuyla yazar."""
        rgb_img = kare.convertToFormat(QImage.Format.Format_RGB888)
        h, w = rgb_img.height(), rgb_img.width()
        ptr = rgb_img.bits()
        ptr.setsize(h * rgb_img.bytesPerLine())
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, rgb_img.bytesPerLine()))
        img = arr[:, : w * 3].reshape((h, w, 3)).copy()

        tel = self._telemetri
        olcek = 0.46 * (h / 360.0)
        kalinlik = max(1, int(round(h / 360.0)))
        kenar = max(10, int(round(12 * h / 360.0)))
        osd_rgb = (235, 220, 195)  # simulator.py BGR (195, 220, 235) ile birebir aynı
        uyari_rgb = (234, 176, 77)
        kritik_rgb = (229, 91, 105)
        yesil_rgb = (52, 199, 133)

        # Sol üst: bağlantı noktası + SIM/PI4 + FPS + gecikme (ms)
        ust_y = int(round(22 * h / 360.0))
        nokta_r = max(3, int(round(3.5 * h / 360.0)))
        cv2.circle(
            img,
            (kenar + nokta_r, ust_y - nokta_r - 1),
            nokta_r,
            yesil_rgb if self._bagli else kritik_rgb,
            -1,
            cv2.LINE_AA,
        )
        mod_etiket = "SIM" if tel.mod == "SIM" else "PI4"
        sol_ust_metin = f"{mod_etiket}  {self._fps:4.1f} FPS  "
        sol_ust_x = kenar + nokta_r * 2 + 6
        cv2.putText(
            img,
            sol_ust_metin,
            (sol_ust_x, ust_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            olcek,
            osd_rgb,
            kalinlik,
            cv2.LINE_AA,
        )
        (tw_sol, _), _ = cv2.getTextSize(sol_ust_metin, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
        gecikme_iyi = self._gecikme_ms < HEDEF_GORUNTU_GECIKME_MS
        cv2.putText(
            img,
            f"{self._gecikme_ms:.0f} ms",
            (sol_ust_x + tw_sol, ust_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            olcek,
            osd_rgb if gecikme_iyi else uyari_rgb,
            kalinlik,
            cv2.LINE_AA,
        )

        # Sağ alt: BAT:%xx  PI:xx.xC — sol alttaki SIM OV5647 ile birebir aynı font, renk ve hiza
        bat_yuzde = int(
            round(
                sinirla(
                    (tel.batarya_v - BATARYA_KRITIK_V)
                    / (BATARYA_DOLU_V - BATARYA_KRITIK_V)
                    * 100.0,
                    0.0,
                    100.0,
                )
            )
        )
        if tel.batarya_v <= BATARYA_KRITIK_V:
            bat_rgb = kritik_rgb
        elif tel.batarya_v <= BATARYA_UYARI_V:
            bat_rgb = uyari_rgb
        else:
            bat_rgb = osd_rgb

        bat_metin = f"BAT:{bat_yuzde:3d}%"
        pi_on = f"  PI:{tel.pi_sicaklik_c:4.1f}"
        pi_son = "C"
        (tw_bat, _), _ = cv2.getTextSize(bat_metin, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
        (tw_pi_on, th_pi), _ = cv2.getTextSize(pi_on, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
        (tw_pi_son, _), _ = cv2.getTextSize(pi_son, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
        derece_bosluk = max(5, int(round(6 * h / 360.0)))
        toplam_w = tw_bat + tw_pi_on + derece_bosluk + tw_pi_son

        alt_y = h - kenar
        bas_x = max(kenar, w - kenar - toplam_w)
        cv2.putText(
            img,
            bat_metin,
            (bas_x, alt_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            olcek,
            bat_rgb,
            kalinlik,
            cv2.LINE_AA,
        )
        pi_x = bas_x + tw_bat
        cv2.putText(
            img,
            pi_on,
            (pi_x, alt_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            olcek,
            osd_rgb,
            kalinlik,
            cv2.LINE_AA,
        )
        # Küçük derece (°) halkası
        derece_r = max(2, int(round(2.0 * h / 360.0)))
        derece_cx = pi_x + tw_pi_on + derece_bosluk // 2
        derece_cy = alt_y - th_pi + derece_r + 1
        cv2.circle(img, (derece_cx, derece_cy), derece_r, osd_rgb, kalinlik, cv2.LINE_AA)
        cv2.putText(
            img,
            pi_son,
            (pi_x + tw_pi_on + derece_bosluk, alt_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            olcek,
            osd_rgb,
            kalinlik,
            cv2.LINE_AA,
        )

        return QImage(img.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()

    @staticmethod
    def _osd_metin_ciz(
        p: QPainter,
        alan: QRectF,
        hiza: Qt.AlignmentFlag,
        metin: str,
        renk: QColor,
    ) -> None:
        """Kamera görüntüsü üzerine kutusuz, gölgeli OSD metni çizer."""
        p.setPen(QColor(0, 0, 0, 215))
        p.drawText(alan.translated(1.2, 1.2), hiza, metin)
        p.setPen(renk)
        p.drawText(alan, hiza, metin)

    def _hud_ciz(self, p: QPainter, vr: QRectF) -> None:
        tel = self._telemetri
        cx = vr.center().x()
        cy = vr.center().y()

        # 1) Merkez nişangah ve ADXL345 yapay ufuk çizgisi
        p.save()
        p.translate(cx, cy)
        p.rotate(-tel.egim_roll)
        pitch_px = max(-55.0, min(55.0, tel.egim_pitch * 2.0))

        ufuk_renk = QColor("#e55b69") if tel.devrilme_uyari else QColor(76, 194, 255, 190)
        p.setPen(QPen(ufuk_renk, 1.5))
        p.drawLine(QPointF(-78, pitch_px), QPointF(-24, pitch_px))
        p.drawLine(QPointF(24, pitch_px), QPointF(78, pitch_px))
        p.drawLine(QPointF(-24, pitch_px), QPointF(-24, pitch_px + 7))
        p.drawLine(QPointF(24, pitch_px), QPointF(24, pitch_px + 7))
        p.restore()

        # Sabit merkez nişangah
        p.setPen(QPen(QColor(234, 240, 246, 170), 1.3))
        p.drawLine(QPointF(cx - 12, cy), QPointF(cx - 4, cy))
        p.drawLine(QPointF(cx + 4, cy), QPointF(cx + 12, cy))
        p.drawLine(QPointF(cx, cy - 12), QPointF(cx, cy - 4))
        p.drawLine(QPointF(cx, cy + 4), QPointF(cx, cy + 12))
        p.drawEllipse(QPointF(cx, cy), 2.2, 2.2)

        # 2) Sol ve sağ palet PWM çubukları (kenarlarda dikey)
        self._palet_cubugu_ciz(p, vr.left() + 16, cy, tel.motor_sol_pwm, "SOL", tel.takilma_sol)
        self._palet_cubugu_ciz(p, vr.right() - 28, cy, tel.motor_sag_pwm, "SAĞ", tel.takilma_sag)

        # 3) Kritik güvenlik uyarı bandı (varsa)
        aktif_uyarilar = list(tel.uyarilar)
        if not self._bagli and not any("FAILSAFE" in u for u in aktif_uyarilar):
            aktif_uyarilar.insert(0, "TELEMETRİ BAĞLANTISI YOK — FAILSAFE DURUMU")

        if aktif_uyarilar:
            band_w = min(vr.width() - 40, 520)
            band = QRectF(cx - band_w / 2.0, vr.top() + 44, band_w, 30)
            p.setBrush(QColor(158, 42, 53, 215))
            p.setPen(QPen(QColor("#f08a94"), 1.2))
            p.drawRoundedRect(band, 6, 6)
            p.setPen(QColor("#fdf2f3"))
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            p.drawText(band, Qt.AlignmentFlag.AlignCenter, "  •  ".join(aktif_uyarilar[:2]))

    def _palet_cubugu_ciz(
        self, p: QPainter, x: float, cy: float, deger: float, etiket: str, takilma: bool
    ) -> None:
        yuk = 110.0
        gen = 10.0
        kutu = QRectF(x, cy - yuk / 2.0, gen, yuk)
        p.setBrush(QColor(15, 20, 28, 95))
        p.setPen(QPen(QColor("#e55b69") if takilma else QColor(180, 198, 216, 110), 1.0))
        p.drawRoundedRect(kutu, 4, 4)

        # Orta çizgi
        p.setPen(QPen(QColor(180, 198, 216, 140), 1))
        p.drawLine(QPointF(x, cy), QPointF(x + gen, cy))

        # Doluluk
        oran = max(-1.0, min(1.0, deger))
        if abs(oran) > 0.01:
            dol_h = abs(oran) * (yuk / 2.0 - 2)
            renk = QColor("#e55b69") if takilma else (QColor("#34c785") if oran > 0 else QColor("#eab04d"))
            p.setBrush(renk)
            p.setPen(Qt.PenStyle.NoPen)
            if oran > 0:
                p.drawRoundedRect(QRectF(x + 2, cy - dol_h, gen - 4, dol_h), 2, 2)
            else:
                p.drawRoundedRect(QRectF(x + 2, cy, gen - 4, dol_h), 2, 2)

        p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self._osd_metin_ciz(
            p,
            QRectF(x - 10, cy + yuk / 2.0 + 4, gen + 20, 16),
            Qt.AlignmentFlag.AlignCenter,
            etiket,
            QColor("#f399a2") if takilma else QColor("#d6e2ee"),
        )


class EgimGostergesiWidget(QWidget):
    """ADXL345 için dairesel yapay ufuk (pitch / roll) ve devrilme göstergesi."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(106, 106)
        self._pitch = 0.0
        self._roll = 0.0
        self._uyari = False

    def guncelle(self, pitch: float, roll: float, uyari: bool) -> None:
        self._pitch = pitch
        self._roll = roll
        self._uyari = uyari
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        r = min(w, h) / 2.0 - 6.0

        # Daire maskesi
        klip = QPainterPath()
        klip.addEllipse(QPointF(cx, cy), r, r)
        p.save()
        p.setClipPath(klip)

        p.translate(cx, cy)
        p.rotate(-self._roll)
        pitch_px = max(-r * 0.75, min(r * 0.75, self._pitch * 1.15))

        # Üst (gök/boşluk) ve alt (zemin) bölgeleri
        p.fillRect(QRectF(-r * 1.6, -r * 1.6, r * 3.2, r * 1.6 + pitch_px), QColor("#1b334b"))
        p.fillRect(QRectF(-r * 1.6, pitch_px, r * 3.2, r * 1.6 - pitch_px), QColor("#362b22"))

        # Ufuk çizgisi
        p.setPen(QPen(QColor("#e55b69") if self._uyari else QColor("#4cc2ff"), 1.8))
        p.drawLine(QPointF(-r * 1.4, pitch_px), QPointF(r * 1.4, pitch_px))

        # Pitch kademeleri
        p.setPen(QPen(QColor(210, 222, 235, 125), 1))
        for derece in (-20, -10, 10, 20):
            y = pitch_px + derece * 1.15
            p.drawLine(QPointF(-14, y), QPointF(14, y))
        p.restore()

        # 35° devrilme eşik işaretleri
        p.setPen(QPen(QColor("#e55b69"), 1.8))
        for aci in (-DEVRILME_ACISI_DERECE, DEVRILME_ACISI_DERECE):
            rad = math.radians(aci - 90.0)
            p1 = QPointF(cx + (r - 7) * math.cos(rad), cy + (r - 7) * math.sin(rad))
            p2 = QPointF(cx + (r + 1) * math.cos(rad), cy + (r + 1) * math.sin(rad))
            p.drawLine(p1, p2)

        # Sabit robot silueti
        p.setPen(QPen(QColor("#eaf0f6"), 1.8))
        p.drawLine(QPointF(cx - 16, cy), QPointF(cx - 5, cy))
        p.drawLine(QPointF(cx + 5, cy), QPointF(cx + 16, cy))
        p.drawEllipse(QPointF(cx, cy), 2.5, 2.5)

        # Dış halka
        halka_renk = QColor("#e55b69") if self._uyari else QColor("#35475e")
        p.setPen(QPen(halka_renk, 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.end()


class AgGrafikWidget(QWidget):
    """Canlı UDP RTT (ms) zaman grafiği ve 50 ms hedef eşiği."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._veriler: List[float] = []

    def veri_guncelle(self, rtt_listesi: List[float]) -> None:
        self._veriler = rtt_listesi[-180:]
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = self.rect()
        p.fillRect(rect, QColor("#111722"))

        pad_l, pad_r, pad_t, pad_b = 38, 10, 10, 18
        grafik = QRectF(
            pad_l,
            pad_t,
            max(10, rect.width() - pad_l - pad_r),
            max(10, rect.height() - pad_t - pad_b),
        )

        # Arka plan ızgara
        maks_y = max(65.0, (max(self._veriler) * 1.15) if self._veriler else 65.0)
        p.setPen(QPen(QColor("#202c3d"), 1))
        p.setFont(QFont("Consolas", 8))
        for oran in (0.0, 0.5, 1.0):
            y = grafik.bottom() - grafik.height() * oran
            p.drawLine(QPointF(grafik.left(), y), QPointF(grafik.right(), y))
            p.setPen(QColor("#7e92a8"))
            p.drawText(QRectF(2, y - 7, pad_l - 6, 14), Qt.AlignmentFlag.AlignRight, f"{maks_y * oran:.0f}")
            p.setPen(QPen(QColor("#202c3d"), 1))

        # 50 ms hedef çizgisi
        hedef_y = grafik.bottom() - grafik.height() * min(1.0, HEDEF_RTT_P95_MS / maks_y)
        hedef_kalem = QPen(QColor("#eab04d"), 1.2, Qt.PenStyle.DashLine)
        p.setPen(hedef_kalem)
        p.drawLine(QPointF(grafik.left(), hedef_y), QPointF(grafik.right(), hedef_y))
        p.setPen(QColor("#eab04d"))
        p.drawText(
            QRectF(grafik.right() - 88, hedef_y - 14, 84, 14),
            Qt.AlignmentFlag.AlignRight,
            "Hedef 50 ms",
        )

        # RTT eğrisi
        if len(self._veriler) >= 2:
            n = len(self._veriler)
            adim_x = grafik.width() / max(1, n - 1)
            yol = QPainterPath()
            dolgu = QPainterPath()

            for i, val in enumerate(self._veriler):
                x = grafik.left() + i * adim_x
                y = grafik.bottom() - grafik.height() * min(1.0, max(0.0, val) / maks_y)
                if i == 0:
                    yol.moveTo(x, y)
                    dolgu.moveTo(x, grafik.bottom())
                    dolgu.lineTo(x, y)
                else:
                    yol.lineTo(x, y)
                    dolgu.lineTo(x, y)

            dolgu.lineTo(grafik.left() + (n - 1) * adim_x, grafik.bottom())
            dolgu.closeSubpath()

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(76, 194, 255, 38))
            p.drawPath(dolgu)

            son_yuksek = self._veriler[-1] >= HEDEF_RTT_P95_MS
            p.setPen(QPen(QColor("#e55b69") if son_yuksek else QColor("#4cc2ff"), 1.9))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(yol)
        else:
            p.setPen(QColor("#6a7d94"))
            p.drawText(grafik, Qt.AlignmentFlag.AlignCenter, "RTT verisi bekleniyor...")

        p.setPen(QPen(QColor("#283548"), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(0, 0, -1, -1), 6, 6)
        p.end()


class SesVuMetreWidget(QWidget):
    """Robot mikrofon sesi için parçalı yatay VU metre."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(16)
        self._seviye = 0.0

    def seviye_ayarla(self, seviye: float) -> None:
        self._seviye = max(0.0, min(1.0, float(seviye)))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        parca_sayisi = 20
        bosluk = 2.0
        gen = (self.width() - bosluk * (parca_sayisi - 1)) / parca_sayisi
        aktif_adet = int(round(self._seviye * parca_sayisi))

        for i in range(parca_sayisi):
            x = i * (gen + bosluk)
            if i < aktif_adet:
                if i < 12:
                    renk = QColor("#34c785")
                elif i < 16:
                    renk = QColor("#eab04d")
                else:
                    renk = QColor("#e55b69")
            else:
                renk = QColor("#1e2938")
            p.fillRect(QRectF(x, 2, gen, self.height() - 4), renk)
        p.end()
