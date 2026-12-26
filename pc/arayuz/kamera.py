"""Canlı kamera alıcı iş parçacığı (Simülatör TCP / Gerçek Pi H.264 TCP)."""
from __future__ import annotations

import os
import socket
import time
from typing import Optional

os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "timeout;1500000")

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QImage

from .simulator import KAMERA_BASLIK, KAMERA_SIHIRLI


def _tam_oku(soket: socket.socket, adet: int) -> Optional[bytes]:
    """TCP akışından tam olarak `adet` bayt okur."""
    tampon = bytearray()
    while len(tampon) < adet:
        parca = soket.recv(adet - len(tampon))
        if not parca:
            return None
        tampon.extend(parca)
    return bytes(tampon)


class KameraIstemcisi(QThread):
    """Arka planda video akışını okuyup QImage kareleri yayınlar."""

    kare_geldi = pyqtSignal(QImage, float, float)  # kare, fps, gecikme_ms
    durum_degisti = pyqtSignal(str)

    def __init__(
        self,
        kaynak_tipi: str = "sim",
        host: str = "127.0.0.1",
        port: int = 5000,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.kaynak_tipi = kaynak_tipi  # "sim" veya "tcp_h264"
        self.host = host
        self.port = port
        self._dur = False

    def durdur(self) -> None:
        self._dur = True

    def run(self) -> None:
        self._dur = False
        if self.kaynak_tipi == "sim":
            self._sim_dongusu()
        else:
            self._opencv_dongusu(f"tcp://{self.host}:{self.port}")

    def _sim_dongusu(self) -> None:
        while not self._dur:
            self.durum_degisti.emit(f"Simülatör kamerasına bağlanılıyor ({self.host}:{self.port})...")
            soket: Optional[socket.socket] = None
            try:
                soket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                soket.settimeout(2.0)
                soket.connect((self.host, self.port))
                soket.settimeout(1.5)
                self.durum_degisti.emit("Simülasyon akışı aktif")

                kare_sayisi = 0
                fps_t0 = time.monotonic()
                fps = 0.0

                while not self._dur:
                    baslik = _tam_oku(soket, KAMERA_BASLIK.size)
                    if baslik is None:
                        break
                    sihirli, zaman_ms, boyut = KAMERA_BASLIK.unpack(baslik)
                    if sihirli != KAMERA_SIHIRLI or boyut <= 0 or boyut > 4_000_000:
                        break
                    jpeg_veri = _tam_oku(soket, boyut)
                    if jpeg_veri is None:
                        break

                    dizi = np.frombuffer(jpeg_veri, dtype=np.uint8)
                    bgr = cv2.imdecode(dizi, cv2.IMREAD_COLOR)
                    if bgr is None:
                        continue

                    gecikme_ms = max(1.0, time.time() * 1000.0 - zaman_ms)
                    kare_sayisi += 1
                    simdi = time.monotonic()
                    if simdi - fps_t0 >= 0.5:
                        fps = kare_sayisi / (simdi - fps_t0)
                        kare_sayisi = 0
                        fps_t0 = simdi

                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
                    self.kare_geldi.emit(qimg, fps, gecikme_ms)
            except OSError:
                self.durum_degisti.emit("Kamera akışı kesildi, yeniden deneniyor...")
                time.sleep(0.6)
            finally:
                if soket is not None:
                    try:
                        soket.close()
                    except OSError:
                        pass

    def _opencv_dongusu(self, kaynak: str) -> None:
        while not self._dur:
            self.durum_degisti.emit(f"Kamera bağlanıyor: {kaynak}")
            cap = cv2.VideoCapture(kaynak, cv2.CAP_FFMPEG)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            if not cap.isOpened():
                self.durum_degisti.emit("Kamera açılamadı, yeniden deneniyor...")
                cap.release()
                time.sleep(1.0)
                continue

            self.durum_degisti.emit("Canlı kamera akışı aktif")
            kare_sayisi = 0
            fps_t0 = time.monotonic()
            fps = 0.0

            try:
                while not self._dur:
                    t0 = time.monotonic()
                    ok, bgr = cap.read()
                    if not ok or bgr is None:
                        break
                    okuma_ms = (time.monotonic() - t0) * 1000.0
                    kare_sayisi += 1
                    simdi = time.monotonic()
                    if simdi - fps_t0 >= 0.5:
                        fps = kare_sayisi / (simdi - fps_t0)
                        kare_sayisi = 0
                        fps_t0 = simdi

                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
                    self.kare_geldi.emit(qimg, fps, okuma_ms)
            finally:
                cap.release()

            if not self._dur:
                self.durum_degisti.emit("Akış koptu, yeniden bağlanılıyor...")
                time.sleep(0.8)
