"""Enkaz Arama Robotu — Ana Operatör Kontrol Penceresi (PyQt6)."""
from __future__ import annotations

import os
from datetime import datetime
from typing import List, Optional, Set

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtGui import QColor, QKeyEvent
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .bilesenler import (
    AgGrafikWidget,
    EgimGostergesiWidget,
    KameraHUDWidget,
    SesVuMetreWidget,
)
from .gamepad import GamepadOkuyucu
from .haberlesme import AgIstatistik, RobotIstemcisi
from .kamera import KameraIstemcisi
from .protokol import (
    BATARYA_DOLU_V,
    BATARYA_KRITIK_V,
    BATARYA_UYARI_V,
    BMS_LIMIT_A,
    HEDEF_KAYIP_YUZDE,
    HEDEF_RTT_P95_MS,
    VARSAYILAN_KAMERA_PORT,
    VARSAYILAN_KOMUT_PORT,
    VARSAYILAN_PI_HOST,
    VARSAYILAN_SIM_HOST,
    TelemetriPaketi,
    sinirla,
)
from .simulator import YerelRobotSimulatoru

STIL_SAYFASI = """
QMainWindow, QWidget {
    background-color: #0f141c;
    color: #eaf0f6;
    font-family: "Segoe UI", sans-serif;
    font-size: 12px;
}
QLabel {
    background-color: transparent;
}
QLabel#AlanEtiket {
    color: #8da2b8;
    font-size: 11px;
    font-weight: 600;
    padding-left: 4px;
}
QFrame#Kart {
    background-color: #161e2a;
    border: 1px solid #283548;
    border-radius: 9px;
}
QFrame#SimKart {
    background-color: #191f2a;
    border: 1px solid #594626;
    border-radius: 9px;
}
QFrame#UstBar {
    background-color: #131a24;
    border-bottom: 1px solid #263345;
}
QLabel#KartBaslik {
    color: #7cc4fa;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.45px;
}
QLabel#SimBaslik {
    color: #e8b85c;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.45px;
}
QLabel#Soluk {
    color: #94a5b8;
    font-size: 11px;
}
QLabel#Deger {
    color: #edf3f8;
    font-family: "Consolas", monospace;
    font-size: 12px;
    font-weight: 700;
}
QLabel#Rozet {
    background-color: #111722;
    border: 1px solid #2c3b50;
    border-radius: 10px;
    padding: 3px 9px;
    font-family: "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #111722;
    border: 1px solid #2e3e54;
    border-radius: 6px;
    padding: 4px 8px;
    color: #eaf0f6;
    selection-background-color: #1f74ab;
}
QLineEdit:hover, QSpinBox:hover, QComboBox:hover {
    border-color: #466080;
    background-color: #172030;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #4cc2ff;
}
QComboBox {
    padding: 4px 10px;
}
QComboBox QAbstractItemView {
    background-color: #161e2a;
    border: 1px solid #354963;
    color: #eaf0f6;
    selection-background-color: #1d6fa5;
}
QPushButton {
    background-color: #1e2a3a;
    border: 1px solid #33465e;
    border-radius: 6px;
    padding: 6px 11px;
    color: #e6eef5;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #27374c;
    border-color: #4a6688;
}
QPushButton:pressed, QPushButton:checked {
    background-color: #1b6d9e;
    border-color: #56b8ee;
    color: #f4f9fd;
}
QPushButton#Birincil {
    background-color: #1d6fa5;
    border-color: #4caae0;
    color: #f5faff;
}
QPushButton#Birincil:hover {
    background-color: #2482bf;
}
QPushButton#AcilDur {
    background-color: #962934;
    border: 1.5px solid #dd5b68;
    color: #fff2f3;
    font-size: 13px;
    font-weight: 700;
    padding: 9px;
}
QPushButton#AcilDur:hover {
    background-color: #ad313d;
}
QPushButton#AcilDur:checked {
    background-color: #c43644;
    border: 2px solid #f7a6ae;
}
QPushButton#UyariButon:checked {
    background-color: #8f5e1c;
    border-color: #eab04d;
    color: #fff9ef;
}
QPushButton#TehlikeButon:checked {
    background-color: #9e2d39;
    border-color: #e8727e;
    color: #fff2f3;
}
QProgressBar {
    background-color: #111722;
    border: 1px solid #28364a;
    border-radius: 5px;
    text-align: center;
    font-family: "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
    color: #edf3f8;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #34c785;
    border-radius: 4px;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #223042;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #4cc2ff;
    border: 1px solid #d4f0ff;
    width: 14px;
    margin: -4px 0;
    border-radius: 7px;
}
QTextEdit {
    background-color: #111722;
    border: 1px solid #243143;
    border-radius: 6px;
    font-family: "Consolas", monospace;
    font-size: 11px;
    color: #d6e1ec;
}
QScrollArea {
    border: none;
    background-color: transparent;
}
"""


class AnaPencere(QMainWindow):
    """Operatör PC kontrol merkezi."""

    def __init__(
        self,
        baslangic_mod: str = "sim",
        host: Optional[str] = None,
        komut_port: int = VARSAYILAN_KOMUT_PORT,
        kamera_port: int = VARSAYILAN_KAMERA_PORT,
        otomatik_baglan: bool = True,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Enkaz Arama Robotu — Operatör Kontrol Arayüzü")
        self.resize(1380, 840)
        self.setMinimumSize(1120, 700)
        self.setStyleSheet(STIL_SAYFASI)

        # Proje kök yolları
        self._proje_kok = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        self._olcum_klasor = os.path.join(self._proje_kok, "olcumler")
        self._kayit_klasor = os.path.join(self._proje_kok, "pc", "kayitlar")

        # Arka plan servisleri
        self._simulator: Optional[YerelRobotSimulatoru] = None
        self._istemci = RobotIstemcisi(self)
        self._kamera: Optional[KameraIstemcisi] = None
        self._eski_kameralar: List[KameraIstemcisi] = []
        self._gamepad = GamepadOkuyucu()

        # Sürüş ve kontrol durumu
        self._basili_tuslar: Set[int] = set()
        self._fare_surus: Optional[tuple[float, float]] = None
        self._hiz_carpani: float = 0.65
        self._acil_dur: bool = False
        self._bagli: bool = False
        self._son_led_seviye: int = 65
        self._son_uyari_imzasi: str = ""
        self._baslangic_host = host
        self._baslangic_komut_port = komut_port
        self._baslangic_kamera_port = kamera_port
        self._aktif_host = host or VARSAYILAN_SIM_HOST
        self._aktif_udp_port = komut_port
        self._aktif_cam_port = kamera_port

        self._arayuz_kur(baslangic_mod)
        self._sinyalleri_bagla()

        # Klavye olaylarını odak nerede olursa olsun yakala (metin kutusu hariç)
        uyg = QApplication.instance()
        if uyg is not None:
            uyg.installEventFilter(self)
        else:
            self.installEventFilter(self)

        # Sürüş ve gamepad tarama zamanlayıcısı (25 Hz)
        self._surus_timer = QTimer(self)
        self._surus_timer.setInterval(40)
        self._surus_timer.timeout.connect(self._surus_guncelle)
        self._surus_timer.start()

        if otomatik_baglan:
            QTimer.singleShot(200, self._baglan_veya_kes)

    # ------------------------------------------------------------------
    # Arayüz yerleşimi
    # ------------------------------------------------------------------

    def _arayuz_kur(self, baslangic_mod: str) -> None:
        merkez = QWidget()
        self.setCentralWidget(merkez)
        ana_duzen = QVBoxLayout(merkez)
        ana_duzen.setContentsMargins(0, 0, 0, 0)
        ana_duzen.setSpacing(0)

        ana_duzen.addWidget(self._ust_bar_olustur(baslangic_mod))

        govde = QSplitter(Qt.Orientation.Horizontal)
        govde.setHandleWidth(6)
        govde.setChildrenCollapsible(False)

        # --- SOL TARAF: Kamera HUD + Alt Ağ/Günlük Paneli ---
        sol_panel = QWidget()
        sol_duzen = QVBoxLayout(sol_panel)
        sol_duzen.setContentsMargins(10, 10, 5, 10)
        sol_duzen.setSpacing(10)

        self.kamera_widget = KameraHUDWidget()
        sol_duzen.addWidget(self.kamera_widget, stretch=5)

        alt_satir = QHBoxLayout()
        alt_satir.setSpacing(10)
        alt_satir.addWidget(self._ag_karti_olustur(), stretch=3)
        alt_satir.addWidget(self._gunluk_karti_olustur(), stretch=2)
        sol_duzen.addLayout(alt_satir, stretch=2)

        # --- SAĞ TARAF: Kaydırılabilir Kontrol ve Telemetri Sütunu ---
        sag_scroll = QScrollArea()
        sag_scroll.setWidgetResizable(True)
        sag_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sag_scroll.setMinimumWidth(445)
        sag_scroll.setMaximumWidth(560)

        sag_icerik = QWidget()
        sag_duzen = QVBoxLayout(sag_icerik)
        sag_duzen.setContentsMargins(6, 10, 12, 10)
        sag_duzen.setSpacing(10)

        sag_duzen.addWidget(self._telemetri_karti_olustur())
        sag_duzen.addWidget(self._surus_karti_olustur())
        sag_duzen.addWidget(self._led_ses_karti_olustur())
        self.sim_kart = self._sim_test_karti_olustur()
        sag_duzen.addWidget(self.sim_kart)
        sag_duzen.addStretch(1)

        sag_scroll.setWidget(sag_icerik)

        govde.addWidget(sol_panel)
        govde.addWidget(sag_scroll)
        govde.setStretchFactor(0, 3)
        govde.setStretchFactor(1, 2)
        govde.setSizes([890, 480])
        ana_duzen.addWidget(govde, stretch=1)

        self._mod_degisti(self.mod_combo.currentIndex())

    def _ust_bar_olustur(self, baslangic_mod: str) -> QFrame:
        bar = QFrame()
        bar.setObjectName("UstBar")
        duzen = QHBoxLayout(bar)
        duzen.setContentsMargins(12, 8, 12, 8)
        duzen.setSpacing(8)

        baslik = QLabel("ENKAZ ARAMA ROBOTU")
        baslik.setStyleSheet(
            "background: transparent; font-size: 14px; font-weight: 800; "
            "color: #5cc8ff; letter-spacing: 0.6px; padding-right: 6px;"
        )
        duzen.addWidget(baslik)

        self.mod_combo = QComboBox()
        self.mod_combo.addItem("Simülasyon (Yerel Pi+Pico)", "sim")
        self.mod_combo.addItem("Gerçek Robot (Pi 4 Cat6)", "gercek")
        secim_idx = 1 if baslangic_mod == "gercek" else 0
        self.mod_combo.setCurrentIndex(secim_idx)
        self.mod_combo.currentIndexChanged.connect(self._mod_degisti)
        duzen.addWidget(self.mod_combo)

        ip_lbl = QLabel("IP")
        ip_lbl.setObjectName("AlanEtiket")
        duzen.addWidget(ip_lbl)
        self.host_edit = QLineEdit(self._baslangic_host or VARSAYILAN_SIM_HOST)
        self.host_edit.setFixedWidth(112)
        self.host_edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.host_edit.setToolTip("Robot veya simülatör IP adresi (Enter ile yeniden bağlan)")
        self.host_edit.returnPressed.connect(self._ayar_degisikligini_uygula)
        duzen.addWidget(self.host_edit)

        udp_lbl = QLabel("UDP")
        udp_lbl.setObjectName("AlanEtiket")
        duzen.addWidget(udp_lbl)
        self.udp_port_spin = QSpinBox()
        self.udp_port_spin.setRange(1024, 65535)
        self.udp_port_spin.setValue(self._baslangic_komut_port)
        self.udp_port_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.udp_port_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.udp_port_spin.setFixedWidth(60)
        self.udp_port_spin.setToolTip("UDP komut/telemetri portu (fare tekerleği veya klavye ile değiştirilebilir)")
        self.udp_port_spin.editingFinished.connect(self._ayar_degisikligini_uygula)
        duzen.addWidget(self.udp_port_spin)

        cam_lbl = QLabel("KAMERA")
        cam_lbl.setObjectName("AlanEtiket")
        duzen.addWidget(cam_lbl)
        self.cam_port_spin = QSpinBox()
        self.cam_port_spin.setRange(1024, 65535)
        self.cam_port_spin.setValue(self._baslangic_kamera_port)
        self.cam_port_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.cam_port_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cam_port_spin.setFixedWidth(60)
        self.cam_port_spin.setToolTip("TCP kamera yayın portu (fare tekerleği veya klavye ile değiştirilebilir)")
        self.cam_port_spin.editingFinished.connect(self._ayar_degisikligini_uygula)
        duzen.addWidget(self.cam_port_spin)

        self.baglan_btn = QPushButton("Bağlan")
        self.baglan_btn.setObjectName("Birincil")
        self.baglan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.baglan_btn.clicked.connect(self._baglan_veya_kes)
        duzen.addWidget(self.baglan_btn)

        duzen.addStretch(1)

        self.durum_rozet = QLabel("BAĞLI DEĞİL")
        self.durum_rozet.setObjectName("Rozet")
        duzen.addWidget(self.durum_rozet)

        self.rtt_rozet = QLabel("RTT: -- ms")
        self.rtt_rozet.setObjectName("Rozet")
        duzen.addWidget(self.rtt_rozet)

        self.gamepad_btn = QPushButton("KOL: YOK")
        self.gamepad_btn.setToolTip("Bağlı oyun kolunu yeniden taramak için tıklayın")
        self.gamepad_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gamepad_btn.clicked.connect(self._gamepad_yeniden_tara)
        duzen.addWidget(self.gamepad_btn)

        self.hud_btn = QPushButton("HUD")
        self.hud_btn.setCheckable(True)
        self.hud_btn.setChecked(True)
        self.hud_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hud_btn.setToolTip("Kamera üzerindeki taktik HUD katmanını aç/kapat")
        duzen.addWidget(self.hud_btn)

        ekran_btn = QPushButton("Kare Kaydet")
        ekran_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ekran_btn.setToolTip("Anlık kamera görüntüsünü PNG olarak kaydet")
        ekran_btn.clicked.connect(self._ekran_goruntusu_kaydet)
        duzen.addWidget(ekran_btn)

        return bar

    def _telemetri_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("Kart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(12, 10, 12, 10)
        duzen.setSpacing(8)

        ust = QHBoxLayout()
        baslik = QLabel("GÜVENLİK & TELEMETRİ")
        baslik.setObjectName("KartBaslik")
        ust.addWidget(baslik)
        ust.addStretch(1)
        self.failsafe_rozet = QLabel("FAILSAFE: HAZIR")
        self.failsafe_rozet.setObjectName("Rozet")
        ust.addWidget(self.failsafe_rozet)
        duzen.addLayout(ust)

        # Batarya & Toplam Akım
        guc_izgara = QGridLayout()
        guc_izgara.setHorizontalSpacing(8)
        guc_izgara.setVerticalSpacing(6)

        guc_izgara.addWidget(QLabel("Batarya 3S:"), 0, 0)
        self.batarya_bar = QProgressBar()
        self.batarya_bar.setRange(960, 1260)  # 9,6 V .. 12,6 V
        self.batarya_bar.setValue(1210)
        self.batarya_bar.setFormat("12.10 V")
        guc_izgara.addWidget(self.batarya_bar, 0, 1)

        guc_izgara.addWidget(QLabel("Akım (8A):"), 1, 0)
        self.toplam_akim_bar = QProgressBar()
        self.toplam_akim_bar.setRange(0, int(BMS_LIMIT_A * 100))
        self.toplam_akim_bar.setValue(95)
        self.toplam_akim_bar.setFormat("0.95 A")
        guc_izgara.addWidget(self.toplam_akim_bar, 1, 1)
        duzen.addLayout(guc_izgara)

        # INA219 Sol/Sağ + ADXL345 Eğim Göstergesi yan yana
        orta = QHBoxLayout()
        orta.setSpacing(10)

        sol_kolon = QVBoxLayout()
        sol_kolon.setSpacing(6)

        self.ina_sol_etiket = QLabel("SOL (0x40): 0.00 A · %0")
        self.ina_sol_etiket.setObjectName("Deger")
        sol_kolon.addWidget(self.ina_sol_etiket)

        self.takilma_sol_rozet = QLabel("SOL: NORMAL")
        self.takilma_sol_rozet.setObjectName("Rozet")
        sol_kolon.addWidget(self.takilma_sol_rozet)

        self.ina_sag_etiket = QLabel("SAĞ (0x41): 0.00 A · %0")
        self.ina_sag_etiket.setObjectName("Deger")
        sol_kolon.addWidget(self.ina_sag_etiket)

        self.takilma_sag_rozet = QLabel("SAĞ: NORMAL")
        self.takilma_sag_rozet.setObjectName("Rozet")
        sol_kolon.addWidget(self.takilma_sag_rozet)

        self.pi_durum_etiket = QLabel("Pi 4: 47.0 °C  ·  throttled: 0x0")
        self.pi_durum_etiket.setObjectName("Soluk")
        sol_kolon.addWidget(self.pi_durum_etiket)

        orta.addLayout(sol_kolon, stretch=1)

        egim_kolon = QVBoxLayout()
        egim_kolon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        egim_kolon.setSpacing(4)
        self.egim_widget = EgimGostergesiWidget()
        egim_kolon.addWidget(self.egim_widget, alignment=Qt.AlignmentFlag.AlignCenter)
        self.egim_etiket = QLabel("P: +0.0°  R: +0.0°")
        self.egim_etiket.setObjectName("Soluk")
        self.egim_etiket.setAlignment(Qt.AlignmentFlag.AlignCenter)
        egim_kolon.addWidget(self.egim_etiket)
        orta.addLayout(egim_kolon)

        duzen.addLayout(orta)
        return kart

    def _surus_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("Kart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(12, 10, 12, 10)
        duzen.setSpacing(8)

        ust = QHBoxLayout()
        baslik = QLabel("SÜRÜŞ KONTROLÜ")
        baslik.setObjectName("KartBaslik")
        ust.addWidget(baslik)
        ust.addStretch(1)
        self.hiz_etiket = QLabel("HIZ: %65")
        self.hiz_etiket.setObjectName("Rozet")
        ust.addWidget(self.hiz_etiket)
        duzen.addLayout(ust)

        # Yön pedi + Hız kademeleri
        pad_satir = QHBoxLayout()
        pad_satir.setSpacing(10)

        yon_izgara = QGridLayout()
        yon_izgara.setSpacing(5)

        self.btn_ileri = self._yon_butonu("▲\nW", (1.0, 1.0))
        self.btn_sol = self._yon_butonu("◀\nA", (-0.85, 0.85))
        self.btn_dur = QPushButton("■\nDUR")
        self.btn_dur.setFixedSize(52, 40)
        self.btn_dur.clicked.connect(self._yumusak_dur)
        self.btn_sag = self._yon_butonu("▶\nD", (0.85, -0.85))
        self.btn_geri = self._yon_butonu("▼\nS", (-1.0, -1.0))

        yon_izgara.addWidget(self.btn_ileri, 0, 1)
        yon_izgara.addWidget(self.btn_sol, 1, 0)
        yon_izgara.addWidget(self.btn_dur, 1, 1)
        yon_izgara.addWidget(self.btn_sag, 1, 2)
        yon_izgara.addWidget(self.btn_geri, 2, 1)
        pad_satir.addLayout(yon_izgara)

        # Hız kademeleri ve kısayol ipucu
        sag_sutun = QVBoxLayout()
        sag_sutun.setSpacing(6)
        kademe_etiket = QLabel("Hız Kademesi:")
        kademe_etiket.setObjectName("Soluk")
        sag_sutun.addWidget(kademe_etiket)

        self.hiz_butonlari: List[tuple[QPushButton, float]] = []
        kademe_satir = QHBoxLayout()
        kademe_satir.setSpacing(4)
        for ad, oran in (("Hassas", 0.35), ("Normal", 0.65), ("Tam", 1.0)):
            b = QPushButton(f"{ad}\n%{int(oran * 100)}")
            b.setMinimumWidth(0)
            b.setStyleSheet("padding: 4px 4px; font-size: 11px;")
            b.setCheckable(True)
            b.setChecked(abs(oran - self._hiz_carpani) < 0.01)
            b.clicked.connect(lambda _c, o=oran: self._hiz_kademesi_sec(o))
            kademe_satir.addWidget(b)
            self.hiz_butonlari.append((b, oran))
        sag_sutun.addLayout(kademe_satir)

        ipucu = QLabel("WASD: Sürüş · ↑↓: Hız · ←→: LED · Q: Işık · SPACE: Acil Dur · V: Ses")
        ipucu.setObjectName("Soluk")
        ipucu.setWordWrap(True)
        sag_sutun.addWidget(ipucu)
        sag_sutun.addStretch(1)

        pad_satir.addLayout(sag_sutun, stretch=1)
        duzen.addLayout(pad_satir)

        self.acil_dur_btn = QPushButton("ACİL DURDUR [SPACE]")
        self.acil_dur_btn.setObjectName("AcilDur")
        self.acil_dur_btn.setCheckable(True)
        self.acil_dur_btn.toggled.connect(self._acil_dur_degisti)
        duzen.addWidget(self.acil_dur_btn)
        return kart

    def _yon_butonu(self, metin: str, vektor: tuple[float, float]) -> QPushButton:
        btn = QPushButton(metin)
        btn.setFixedSize(52, 40)
        btn.pressed.connect(lambda v=vektor: self._fare_surus_baslat(v))
        btn.released.connect(self._fare_surus_bitir)
        return btn

    def _led_ses_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("Kart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(12, 10, 12, 10)
        duzen.setSpacing(8)

        baslik = QLabel("LED AYDINLATMA & ÇİFT YÖNLÜ SES")
        baslik.setObjectName("KartBaslik")
        duzen.addWidget(baslik)

        # LED kontrolü
        led_satir = QHBoxLayout()
        led_satir.addWidget(QLabel("LED:"))
        self.led_slider = QSlider(Qt.Orientation.Horizontal)
        self.led_slider.setRange(0, 100)
        self.led_slider.setValue(35)
        self.led_slider.valueChanged.connect(self._led_degisti)
        led_satir.addWidget(self.led_slider, stretch=1)

        self.led_deger_etiket = QLabel("%35")
        self.led_deger_etiket.setObjectName("Deger")
        self.led_deger_etiket.setFixedWidth(38)
        led_satir.addWidget(self.led_deger_etiket)

        for yuzde in (0, 50, 100):
            b = QPushButton(f"%{yuzde}")
            b.setFixedWidth(40)
            b.clicked.connect(lambda _c, y=yuzde: self.led_slider.setValue(y))
            led_satir.addWidget(b)
        duzen.addLayout(led_satir)

        # Mikrofon (Robot → PC)
        mic_satir = QHBoxLayout()
        self.mic_btn = QPushButton("Mikrofon: AÇIK")
        self.mic_btn.setCheckable(True)
        self.mic_btn.setChecked(True)
        self.mic_btn.toggled.connect(self._mic_degisti)
        mic_satir.addWidget(self.mic_btn)

        self.vu_metre = SesVuMetreWidget()
        mic_satir.addWidget(self.vu_metre, stretch=1)
        duzen.addLayout(mic_satir)

        # Hoparlör (PC → Robot Bas-Konuş)
        hop_satir = QHBoxLayout()
        self.ptt_btn = QPushButton("Bas-Konuş [V]")
        self.ptt_btn.setCheckable(True)
        self.ptt_btn.toggled.connect(self._ptt_degisti)
        hop_satir.addWidget(self.ptt_btn)

        hop_satir.addWidget(QLabel("Kazanç:"))
        self.kazanc_slider = QSlider(Qt.Orientation.Horizontal)
        self.kazanc_slider.setRange(0, 100)
        self.kazanc_slider.setValue(70)
        self.kazanc_slider.valueChanged.connect(self._kazanc_degisti)
        hop_satir.addWidget(self.kazanc_slider, stretch=1)
        self.kazanc_etiket = QLabel("%70")
        self.kazanc_etiket.setObjectName("Soluk")
        self.kazanc_etiket.setFixedWidth(34)
        hop_satir.addWidget(self.kazanc_etiket)
        duzen.addLayout(hop_satir)

        return kart

    def _sim_test_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("SimKart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(12, 10, 12, 10)
        duzen.setSpacing(7)

        baslik = QLabel("SİMÜLASYON ARIZA TESTİ")
        baslik.setObjectName("SimBaslik")
        duzen.addWidget(baslik)

        izgara = QGridLayout()
        izgara.setSpacing(6)

        self.sim_kablo_btn = QPushButton("Kablo Çek (500ms)")
        self.sim_kablo_btn.setObjectName("TehlikeButon")
        self.sim_kablo_btn.setCheckable(True)
        self.sim_kablo_btn.toggled.connect(self._sim_kablo_degisti)

        self.sim_batarya_btn = QPushButton("Düşük Batarya (9,8V)")
        self.sim_batarya_btn.setObjectName("TehlikeButon")
        self.sim_batarya_btn.setCheckable(True)
        self.sim_batarya_btn.toggled.connect(lambda a: self._sim_olay_gonder({"dusuk_batarya": a}, "Düşük batarya testi", a))

        self.sim_takilma_sol_btn = QPushButton("Sol Takılma")
        self.sim_takilma_sol_btn.setObjectName("UyariButon")
        self.sim_takilma_sol_btn.setCheckable(True)
        self.sim_takilma_sol_btn.toggled.connect(lambda a: self._sim_olay_gonder({"takilma_sol": a}, "Sol palet takılma testi", a))

        self.sim_takilma_sag_btn = QPushButton("Sağ Takılma")
        self.sim_takilma_sag_btn.setObjectName("UyariButon")
        self.sim_takilma_sag_btn.setCheckable(True)
        self.sim_takilma_sag_btn.toggled.connect(lambda a: self._sim_olay_gonder({"takilma_sag": a}, "Sağ palet takılma testi", a))

        self.sim_devrilme_btn = QPushButton("Devrilme (> 35°)")
        self.sim_devrilme_btn.setObjectName("UyariButon")
        self.sim_devrilme_btn.setCheckable(True)
        self.sim_devrilme_btn.toggled.connect(lambda a: self._sim_olay_gonder({"devrilme": a}, "Devrilme eğim testi", a))

        self.sim_ag_kusur_btn = QPushButton("Ağ Gecikme + Kayıp")
        self.sim_ag_kusur_btn.setObjectName("UyariButon")
        self.sim_ag_kusur_btn.setCheckable(True)
        self.sim_ag_kusur_btn.toggled.connect(self._sim_ag_kusur_degisti)

        izgara.addWidget(self.sim_kablo_btn, 0, 0)
        izgara.addWidget(self.sim_batarya_btn, 0, 1)
        izgara.addWidget(self.sim_takilma_sol_btn, 1, 0)
        izgara.addWidget(self.sim_takilma_sag_btn, 1, 1)
        izgara.addWidget(self.sim_devrilme_btn, 2, 0)
        izgara.addWidget(self.sim_ag_kusur_btn, 2, 1)
        duzen.addLayout(izgara)

        not_etiket = QLabel("Gerçek donanıma erişim yokken failsafe, takılma, eğim ve ağ hedeflerini doğrulamak içindir.")
        not_etiket.setObjectName("Soluk")
        not_etiket.setWordWrap(True)
        duzen.addWidget(not_etiket)
        return kart

    def _ag_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("Kart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(10, 8, 10, 8)
        duzen.setSpacing(6)

        ust = QHBoxLayout()
        baslik = QLabel("CANLI AĞ KALİTESİ (RTT · JİTTER · KAYIP)")
        baslik.setObjectName("KartBaslik")
        ust.addWidget(baslik)
        ust.addStretch(1)

        self.hedef_rozet = QLabel("HEDEFLER: --")
        self.hedef_rozet.setObjectName("Rozet")
        ust.addWidget(self.hedef_rozet)

        csv_btn = QPushButton("CSV Kaydet")
        csv_btn.clicked.connect(self._csv_kaydet)
        ust.addWidget(csv_btn)
        duzen.addLayout(ust)

        self.ag_grafik = AgGrafikWidget()
        duzen.addWidget(self.ag_grafik, stretch=1)

        alt = QHBoxLayout()
        self.ag_ozet_etiket = QLabel(
            "Son: -- ms  ·  Ort: -- ms  ·  p95: -- ms  ·  Jitter: -- ms  ·  Kayıp: %0.000 (0/0)"
        )
        self.ag_ozet_etiket.setObjectName("Soluk")
        alt.addWidget(self.ag_ozet_etiket)
        duzen.addLayout(alt)
        return kart

    def _gunluk_karti_olustur(self) -> QFrame:
        kart = QFrame()
        kart.setObjectName("Kart")
        duzen = QVBoxLayout(kart)
        duzen.setContentsMargins(10, 8, 10, 8)
        duzen.setSpacing(6)

        ust = QHBoxLayout()
        baslik = QLabel("OLAY VE UYARI GÜNLÜĞÜ")
        baslik.setObjectName("KartBaslik")
        ust.addWidget(baslik)
        ust.addStretch(1)
        temizle_btn = QPushButton("Temizle")
        temizle_btn.clicked.connect(lambda: self.gunluk_metin.clear())
        ust.addWidget(temizle_btn)
        duzen.addLayout(ust)

        self.gunluk_metin = QTextEdit()
        self.gunluk_metin.setReadOnly(True)
        duzen.addWidget(self.gunluk_metin, stretch=1)
        return kart

    # ------------------------------------------------------------------
    # Sinyaller ve bağlantı yaşam döngüsü
    # ------------------------------------------------------------------

    def _sinyalleri_bagla(self) -> None:
        self.hud_btn.toggled.connect(self.kamera_widget.hud_ayarla)
        self._istemci.telemetri_geldi.connect(self._telemetri_isle)
        self._istemci.ag_guncellendi.connect(self._ag_istatistik_isle)
        self._istemci.baglanti_degisti.connect(self._baglanti_durumu_isle)
        self._istemci.olay_kaydi.connect(self._gunluge_ekle)

    def _mod_degisti(self, _index: int) -> None:
        mod = self.mod_combo.currentData()
        sim_modu = mod == "sim"
        self.sim_kart.setVisible(sim_modu)

        yeni_host = (self._baslangic_host or VARSAYILAN_SIM_HOST) if sim_modu else VARSAYILAN_PI_HOST
        self.host_edit.setText(yeni_host)

        # Zaten bağlıysa yeni moda tek tıkla geçiş yap
        if self._istemci.calisiyor:
            self._oturumu_durdur()
            self._oturumu_baslat()

    def _ayar_degisikligini_uygula(self) -> None:
        """IP veya port değiştiğinde aktif oturumu yeni ayarlarla yeniden başlatır."""
        if not self._istemci.calisiyor:
            return
        yeni_host = self.host_edit.text().strip() or VARSAYILAN_SIM_HOST
        yeni_udp = int(self.udp_port_spin.value())
        yeni_cam = int(self.cam_port_spin.value())
        if (
            yeni_host == self._aktif_host
            and yeni_udp == self._aktif_udp_port
            and yeni_cam == self._aktif_cam_port
        ):
            return
        self._gunluge_ekle("BILGI", f"Bağlantı ayarları güncellendi → {yeni_host} (UDP:{yeni_udp}, Kamera:{yeni_cam})")
        self._oturumu_durdur()
        self._oturumu_baslat()

    def _gamepad_yeniden_tara(self) -> None:
        self._gamepad._kol_tara()
        gp = self._gamepad.oku()
        if gp.bagli:
            self._gunluge_ekle("BILGI", f"Oyun kolu algılandı: {gp.isim}")
        else:
            self._gunluge_ekle("BILGI", "Bağlı oyun kolu bulunamadı.")

    def _baglan_veya_kes(self) -> None:
        if self._istemci.calisiyor:
            self._oturumu_durdur()
        else:
            self._oturumu_baslat()

    def _oturumu_baslat(self) -> None:
        mod = self.mod_combo.currentData()
        host = self.host_edit.text().strip() or VARSAYILAN_SIM_HOST
        udp_port = int(self.udp_port_spin.value())
        cam_port = int(self.cam_port_spin.value())
        self._aktif_host = host
        self._aktif_udp_port = udp_port
        self._aktif_cam_port = cam_port

        # Simülasyon modunda yerleşik simülatörü otomatik başlat
        if mod == "sim" and host in ("127.0.0.1", "localhost"):
            self._simulator_durdur()
            try:
                self._simulator = YerelRobotSimulatoru(
                    host=host,
                    komut_port=udp_port,
                    kamera_port=cam_port,
                    fps=30,
                )
                self._simulator.baslat()
                self._gunluge_ekle(
                    "BILGI",
                    f"Yerel Pi+Pico simülatörü başlatıldı (UDP:{udp_port}, Kamera TCP:{cam_port})",
                )
            except OSError as exc:
                self._simulator = None
                self._gunluge_ekle(
                    "UYARI",
                    f"Port zaten kullanımda ({exc}); harici simülatöre bağlanılıyor.",
                )

        self._istemci.led_ayarla(self.led_slider.value())
        self._istemci.acil_dur_ayarla(self._acil_dur)
        self._istemci.ses_ayarla(
            mic=self.mic_btn.isChecked(),
            hoparlor=self.ptt_btn.isChecked(),
            kazanc=self.kazanc_slider.value(),
        )
        self._istemci.baglan(host, udp_port)

        # Kamera akışını başlat
        self._kamera_durdur()
        kaynak_tipi = "sim" if mod == "sim" else "tcp_h264"
        self._kamera = KameraIstemcisi(kaynak_tipi=kaynak_tipi, host=host, port=cam_port, parent=self)
        self._kamera.kare_geldi.connect(self.kamera_widget.kare_guncelle)
        self._kamera.durum_degisti.connect(self.kamera_widget.durum_guncelle)
        self._kamera.start()

        self.baglan_btn.setText("Bağlantıyı Kes")

    def _oturumu_durdur(self) -> None:
        self._istemci.kes()
        self._kamera_durdur()
        self._simulator_durdur()

        # Simülasyon test düğmelerini sıfırla
        for btn in (
            self.sim_kablo_btn,
            self.sim_batarya_btn,
            self.sim_takilma_sol_btn,
            self.sim_takilma_sag_btn,
            self.sim_devrilme_btn,
            self.sim_ag_kusur_btn,
        ):
            btn.blockSignals(True)
            btn.setChecked(False)
            btn.blockSignals(False)

        self.baglan_btn.setText("Bağlan")
        self.kamera_widget.durum_guncelle("Bağlantı kapatıldı.")

    def _kamera_durdur(self) -> None:
        if self._kamera is not None:
            eski = self._kamera
            self._kamera = None
            try:
                eski.kare_geldi.disconnect()
                eski.durum_degisti.disconnect()
            except TypeError:
                pass
            eski.durdur()
            if eski.isRunning():
                # Bloklu akış kapanana kadar nesneyi güvenle canlı tut
                self._eski_kameralar.append(eski)
                eski.finished.connect(lambda t=eski: self._eski_kamera_temizle(t))
            else:
                eski.deleteLater()

    def _eski_kamera_temizle(self, thread: KameraIstemcisi) -> None:
        if thread in self._eski_kameralar:
            self._eski_kameralar.remove(thread)
        thread.deleteLater()

    def _simulator_durdur(self) -> None:
        if self._simulator is not None:
            self._simulator.durdur()
            self._simulator = None

    # ------------------------------------------------------------------
    # Telemetri & Ağ güncellemeleri
    # ------------------------------------------------------------------

    def _telemetri_isle(self, tel: TelemetriPaketi) -> None:
        self.kamera_widget.telemetri_guncelle(tel, self._bagli)

        # Batarya çubuğu (9,6 V .. 12,6 V)
        bat_int = int(sinirla(tel.batarya_v * 100.0, 960, 1260))
        self.batarya_bar.setValue(bat_int)
        yuzde_bat = int(sinirla((tel.batarya_v - BATARYA_KRITIK_V) / (BATARYA_DOLU_V - BATARYA_KRITIK_V) * 100, 0, 100))
        self.batarya_bar.setFormat(f"{tel.batarya_v:.2f} V  (%{yuzde_bat})")
        if tel.batarya_v <= BATARYA_KRITIK_V:
            bat_renk = "#e55b69"
        elif tel.batarya_v <= BATARYA_UYARI_V:
            bat_renk = "#eab04d"
        else:
            bat_renk = "#34c785"
        self.batarya_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {bat_renk}; border-radius: 4px; }}")

        # Toplam akım (BMS 8 A)
        akim_int = int(sinirla(tel.akim_toplam_a * 100.0, 0, BMS_LIMIT_A * 100))
        self.toplam_akim_bar.setValue(akim_int)
        self.toplam_akim_bar.setFormat(f"{tel.akim_toplam_a:.2f} A / {BMS_LIMIT_A:.0f} A")
        akim_renk = "#e55b69" if tel.akim_toplam_a >= 6.5 else ("#eab04d" if tel.akim_toplam_a >= 4.5 else "#4cc2ff")
        self.toplam_akim_bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {akim_renk}; border-radius: 4px; }}")

        # INA219 sol / sağ akım & PWM & takılma
        self.ina_sol_etiket.setText(
            f"SOL (0x40): {tel.akim_sol_a:.2f} A · %{int(round(tel.motor_sol_pwm * 100)):+d}"
        )
        self.ina_sag_etiket.setText(
            f"SAĞ (0x41): {tel.akim_sag_a:.2f} A · %{int(round(tel.motor_sag_pwm * 100)):+d}"
        )
        self._rozet_renklendir(
            self.takilma_sol_rozet,
            "SOL: TAKILMA!" if tel.takilma_sol else "SOL: NORMAL",
            "#e55b69" if tel.takilma_sol else "#34c785",
        )
        self._rozet_renklendir(
            self.takilma_sag_rozet,
            "SAĞ: TAKILMA!" if tel.takilma_sag else "SAĞ: NORMAL",
            "#e55b69" if tel.takilma_sag else "#34c785",
        )

        # ADXL345 eğim ve Pi durumu
        self.egim_widget.guncelle(tel.egim_pitch, tel.egim_roll, tel.devrilme_uyari)
        self.egim_etiket.setText(f"P: {tel.egim_pitch:+.1f}°   R: {tel.egim_roll:+.1f}°")
        self.egim_etiket.setStyleSheet("color: #e55b69; font-weight: 700;" if tel.devrilme_uyari else "color: #94a5b8;")
        self.pi_durum_etiket.setText(f"Pi 4: {tel.pi_sicaklik_c:.1f} °C  ·  throttled: {tel.pi_throttled}")

        # Failsafe rozeti
        if tel.failsafe:
            self._rozet_renklendir(
                self.failsafe_rozet,
                f"FAILSAFE AKTİF ({tel.failsafe_sure_ms:.0f} ms)",
                "#e55b69",
            )
        elif tel.acil_dur:
            self._rozet_renklendir(self.failsafe_rozet, "ACİL DURDURMA", "#e55b69")
        else:
            self._rozet_renklendir(self.failsafe_rozet, "FAILSAFE: HAZIR (500 ms)", "#34c785")

        # Mikrofon VU metre
        self.vu_metre.seviye_ayarla(tel.ses_mic_seviye)

        # Yeni uyarı varsa günlüğe bir kez yaz
        imza = "|".join(tel.uyarilar)
        if imza and imza != self._son_uyari_imzasi:
            self._gunluge_ekle("KRITIK", " · ".join(tel.uyarilar))
        elif not imza and self._son_uyari_imzasi:
            self._gunluge_ekle("BILGI", "Tüm güvenlik uyarıları normale döndü.")
        self._son_uyari_imzasi = imza

    def _ag_istatistik_isle(self, ist: AgIstatistik, gecmis: List[float]) -> None:
        self.ag_grafik.veri_guncelle(gecmis)
        self.ag_ozet_etiket.setText(
            f"Son: {ist.son_rtt_ms:5.2f} ms  ·  Ort: {ist.ort_rtt_ms:5.2f} ms  ·  "
            f"p95: {ist.p95_rtt_ms:5.2f} ms  ·  Jitter: {ist.jitter_ms:4.2f} ms  ·  "
            f"Kayıp: %{ist.kayip_yuzde:.3f} ({ist.kayip}/{ist.alinan + ist.kayip})"
        )

        rtt_ok = ist.p95_rtt_ms < HEDEF_RTT_P95_MS
        kayip_ok = ist.kayip_yuzde < HEDEF_KAYIP_YUZDE
        if ist.alinan == 0:
            self._rozet_renklendir(self.hedef_rozet, "HEDEFLER: VERİ BEKLENİYOR", "#7f92a8")
        elif rtt_ok and kayip_ok:
            self._rozet_renklendir(self.hedef_rozet, "HEDEFLER: OK (p95<50ms · <%0,1)", "#34c785")
        else:
            eksik = []
            if not rtt_ok:
                eksik.append(f"p95={ist.p95_rtt_ms:.1f}ms")
            if not kayip_ok:
                eksik.append(f"kayıp=%{ist.kayip_yuzde:.2f}")
            self._rozet_renklendir(self.hedef_rozet, "HEDEF AŞIMI: " + " · ".join(eksik), "#e55b69")

        rtt_renk = "#34c785" if ist.son_rtt_ms < HEDEF_RTT_P95_MS else "#e55b69"
        if not ist.baglanti_aktif:
            self._rozet_renklendir(self.rtt_rozet, f"KESİK ({ist.son_yanit_gecen_ms:.0f} ms)", "#e55b69")
        else:
            self._rozet_renklendir(self.rtt_rozet, f"RTT: {ist.son_rtt_ms:4.1f} ms", rtt_renk)

    def _baglanti_durumu_isle(self, aktif: bool, aciklama: str) -> None:
        self._bagli = aktif
        if aktif:
            mod_txt = "SİM" if self.mod_combo.currentData() == "sim" else "Pİ 4"
            self._rozet_renklendir(self.durum_rozet, f"BAĞLI · {mod_txt}", "#34c785")
        else:
            self._rozet_renklendir(self.durum_rozet, "BAĞLANTI YOK", "#e55b69")
            self._rozet_renklendir(self.failsafe_rozet, "FAILSAFE BEKLENİYOR (>500ms)", "#e55b69")
            self.kamera_widget.telemetri_guncelle(TelemetriPaketi(failsafe=True), False)

    # ------------------------------------------------------------------
    # Sürüş, Klavye ve Gamepad girişleri
    # ------------------------------------------------------------------

    def eventFilter(self, obj, event: QEvent) -> bool:
        # IP / port yazarken WASD tuşlarını yakalama
        if isinstance(self.focusWidget(), (QLineEdit, QSpinBox)):
            return super().eventFilter(obj, event)

        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            tus = event.key()
            # Ok tuşları basılı tutulduğunda da akıcı artış/azalış yapsın
            if tus == Qt.Key.Key_Up:
                self._hiz_ayarla_adim(+0.05)
                return True
            if tus == Qt.Key.Key_Down:
                self._hiz_ayarla_adim(-0.05)
                return True
            if tus == Qt.Key.Key_Right:
                self.led_slider.setValue(min(100, self.led_slider.value() + 5))
                return True
            if tus == Qt.Key.Key_Left:
                self.led_slider.setValue(max(0, self.led_slider.value() - 5))
                return True

            if event.isAutoRepeat():
                return True
            if tus == Qt.Key.Key_Space:
                self.acil_dur_btn.toggle()
                return True
            if tus == Qt.Key.Key_Q:
                self._led_ac_kapa()
                return True
            if tus == Qt.Key.Key_R and self._acil_dur:
                self.acil_dur_btn.setChecked(False)
                return True
            if tus == Qt.Key.Key_V:
                self.ptt_btn.setChecked(True)
                return True
            if tus in (Qt.Key.Key_W, Qt.Key.Key_A, Qt.Key.Key_S, Qt.Key.Key_D):
                self._basili_tuslar.add(tus)
                return True

        elif event.type() == QEvent.Type.KeyRelease and isinstance(event, QKeyEvent):
            if event.isAutoRepeat():
                return True
            tus = event.key()
            if tus == Qt.Key.Key_V:
                self.ptt_btn.setChecked(False)
                return True
            if tus in self._basili_tuslar:
                self._basili_tuslar.discard(tus)
                return True

        return super().eventFilter(obj, event)

    def _surus_guncelle(self) -> None:
        # 1) Gamepad kontrolü
        gp = self._gamepad.oku()
        if gp.bagli:
            self._buton_rozet_renklendir(self.gamepad_btn, "KOL: BAĞLI", "#34c785")
            if gp.acil_dur_basildi:
                self.acil_dur_btn.toggle()
            if gp.led_degistir_basildi:
                self._led_ac_kapa()
            if gp.hiz_artir_basildi:
                self._hiz_kademesi_degistir(+1)
            if gp.hiz_azalt_basildi:
                self._hiz_kademesi_degistir(-1)
        else:
            self._buton_rozet_renklendir(self.gamepad_btn, "KOL: YOK", "#7f92a8")

        # 2) Klavye vektörü (WASD)
        ileri_basili = Qt.Key.Key_W in self._basili_tuslar
        geri_basili = Qt.Key.Key_S in self._basili_tuslar
        sol_basili = Qt.Key.Key_A in self._basili_tuslar
        sag_basili = Qt.Key.Key_D in self._basili_tuslar

        # Yön düğmelerinde görsel vurgulama
        self.btn_ileri.setDown(ileri_basili)
        self.btn_geri.setDown(geri_basili)
        self.btn_sol.setDown(sol_basili)
        self.btn_sag.setDown(sag_basili)

        ileri = float(ileri_basili) - float(geri_basili)
        donus = float(sag_basili) - float(sol_basili)

        if self._acil_dur:
            sol, sag = 0.0, 0.0
        elif self._fare_surus is not None:
            sol = self._fare_surus[0] * self._hiz_carpani
            sag = self._fare_surus[1] * self._hiz_carpani
        elif abs(ileri) > 0.01 or abs(donus) > 0.01:
            # Yerinde dönüş yumuşaklığı için dönüş katsayısı 0,85
            sol = sinirla(ileri + donus * 0.85, -1.0, 1.0) * self._hiz_carpani
            sag = sinirla(ileri - donus * 0.85, -1.0, 1.0) * self._hiz_carpani
        elif gp.bagli and gp.aktif_girdi:
            sol = gp.sol * self._hiz_carpani
            sag = gp.sag * self._hiz_carpani
        else:
            sol, sag = 0.0, 0.0

        self._istemci.surus_ayarla(sol, sag)

    def _fare_surus_baslat(self, vektor: tuple[float, float]) -> None:
        self._fare_surus = vektor

    def _fare_surus_bitir(self) -> None:
        self._fare_surus = None

    def _yumusak_dur(self) -> None:
        self._basili_tuslar.clear()
        self._fare_surus = None
        self._istemci.surus_ayarla(0.0, 0.0)

    def _hiz_kademesi_sec(self, oran: float) -> None:
        self._hiz_carpani = round(sinirla(oran, 0.10, 1.0), 2)
        self.hiz_etiket.setText(f"HIZ: %{int(round(self._hiz_carpani * 100))}")
        for btn, b_oran in self.hiz_butonlari:
            btn.setChecked(abs(b_oran - self._hiz_carpani) < 0.015)

    def _hiz_ayarla_adim(self, fark: float) -> None:
        self._hiz_kademesi_sec(self._hiz_carpani + fark)

    def _hiz_kademesi_degistir(self, adim: int) -> None:
        oranlar = [o for _, o in self.hiz_butonlari]
        mevcut_idx = min(range(len(oranlar)), key=lambda i: abs(oranlar[i] - self._hiz_carpani))
        yeni_idx = max(0, min(len(oranlar) - 1, mevcut_idx + adim))
        self._hiz_kademesi_sec(oranlar[yeni_idx])

    def _acil_dur_degisti(self, aktif: bool) -> None:
        self._acil_dur = aktif
        self._istemci.acil_dur_ayarla(aktif)
        if aktif:
            self.acil_dur_btn.setText("ACİL DUR AKTİF — SIFIRLAMAK İÇİN TIKLA [R]")
            self._gunluge_ekle("KRITIK", "ACİL DURDURMA etkinleştirildi! Motor PWM sıfırlandı.")
        else:
            self.acil_dur_btn.setText("ACİL DURDUR [SPACE]")
            self._gunluge_ekle("BILGI", "Acil durdurma mandalı sıfırlandı.")

    # ------------------------------------------------------------------
    # LED, Ses ve Simülasyon Arıza Testleri
    # ------------------------------------------------------------------

    def _led_degisti(self, deger: int) -> None:
        if deger > 0:
            self._son_led_seviye = deger
        self.led_deger_etiket.setText(f"%{deger}")
        self._istemci.led_ayarla(deger)

    def _led_ac_kapa(self) -> None:
        """Q tuşu (veya gamepad Y) ile LED aydınlatmayı açıp kapatır."""
        if self.led_slider.value() > 0:
            self._son_led_seviye = self.led_slider.value()
            self.led_slider.setValue(0)
            self._gunluge_ekle("BILGI", "LED aydınlatma kapatıldı (%0)")
        else:
            hedef = self._son_led_seviye if self._son_led_seviye > 0 else 65
            self.led_slider.setValue(hedef)
            self._gunluge_ekle("BILGI", f"LED aydınlatma açıldı (%{hedef})")

    def _mic_degisti(self, acik: bool) -> None:
        self.mic_btn.setText(f"Mikrofon: {'AÇIK' if acik else 'KAPALI'}")
        self._istemci.ses_ayarla(mic=acik)

    def _ptt_degisti(self, acik: bool) -> None:
        self.ptt_btn.setText("Bas-Konuş: YAYIN" if acik else "Bas-Konuş [V]")
        self._istemci.ses_ayarla(hoparlor=acik)

    def _kazanc_degisti(self, deger: int) -> None:
        self.kazanc_etiket.setText(f"%{deger}")
        self._istemci.ses_ayarla(kazanc=deger)

    def _sim_olay_gonder(self, olay: dict, aciklama: str, aktif: bool) -> None:
        self._istemci.sim_olay_guncelle(olay)
        self._gunluge_ekle("UYARI" if aktif else "BILGI", f"{aciklama}: {'AÇIK' if aktif else 'KAPALI'}")

    def _sim_kablo_degisti(self, kopuk: bool) -> None:
        # Kablo çekme simülasyonu: PC çıkışını durdur → Pico 500 ms içinde failsafe'e geçer
        self._istemci.gonderim_duraklat_ayarla(kopuk)
        if self._simulator is not None:
            # Simülatör tarafında kamera yayını da kesilsin
            self._simulator.fizik.ariza_kablo_kopuk = kopuk
        if kopuk:
            self._gunluge_ekle(
                "KRITIK",
                "Kablo çekme testi başlatıldı! PC paket gönderimi durduruldu (≤ 500 ms failsafe bekleniyor).",
            )
        else:
            self._gunluge_ekle("BILGI", "Kablo bağlantısı yeniden takıldı.")

    def _sim_ag_kusur_degisti(self, aktif: bool) -> None:
        olay = (
            {"ek_gecikme_ms": 48.0, "jitter_ms": 22.0, "kayip_yuzde": 3.5}
            if aktif
            else {"ek_gecikme_ms": 0.0, "jitter_ms": 0.0, "kayip_yuzde": 0.0}
        )
        self._sim_olay_gonder(olay, "Ağ gecikme/kayıp enjeksiyonu (48ms + %3,5)", aktif)

    # ------------------------------------------------------------------
    # Kayıt ve Yardımcılar
    # ------------------------------------------------------------------

    def _ekran_goruntusu_kaydet(self) -> None:
        kare = self.kamera_widget.son_kare()
        if kare is None or kare.isNull():
            self._gunluge_ekle("UYARI", "Kaydedilecek aktif kamera görüntüsü yok.")
            return
        os.makedirs(self._kayit_klasor, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d_%H%M%S")
        yol = os.path.join(self._kayit_klasor, f"kamera_{damga}.png")
        # HUD açıksa kamera üzerindeki OSD bilgileriyle birlikte kaydet
        if self.hud_btn.isChecked():
            self.kamera_widget.grab().save(yol, "PNG")
        else:
            kare.save(yol, "PNG")
        self._gunluge_ekle("BILGI", f"Ekran görüntüsü kaydedildi: {yol}")

    def _csv_kaydet(self) -> None:
        ana, _ozet = self._istemci.csv_kaydet(self._olcum_klasor)
        self._gunluge_ekle("BILGI", f"CSV dışa aktarıldı → {os.path.basename(ana)}")

    def _gunluge_ekle(self, seviye: str, mesaj: str) -> None:
        saat = datetime.now().strftime("%H:%M:%S")
        renk = {"BILGI": "#7cc4fa", "UYARI": "#eab04d", "KRITIK": "#e55b69"}.get(seviye, "#a9b9cb")
        self.gunluk_metin.append(
            f'<span style="color:#6d8096">[{saat}]</span> '
            f'<span style="color:{renk}; font-weight:700">[{seviye}]</span> '
            f'<span style="color:#dde6f0">{mesaj}</span>'
        )

    @staticmethod
    def _rozet_renklendir(etiket: QLabel, metin: str, renk: str) -> None:
        if etiket.text() != metin:
            etiket.setText(metin)
        if etiket.property("_son_renk") != renk:
            etiket.setProperty("_son_renk", renk)
            etiket.setStyleSheet(
                f"background-color: #111722; border: 1px solid {renk}; "
                f"border-radius: 10px; padding: 3px 9px; color: {renk}; "
                f"font-family: Consolas, monospace; font-size: 11px; font-weight: 700;"
            )

    @staticmethod
    def _buton_rozet_renklendir(buton: QPushButton, metin: str, renk: str) -> None:
        if buton.text() != metin:
            buton.setText(metin)
        if buton.property("_son_renk") != renk:
            buton.setProperty("_son_renk", renk)
            buton.setStyleSheet(
                f"QPushButton {{ background-color: #1a2433; border: 1px solid {renk}; "
                f"border-radius: 6px; padding: 5px 9px; color: {renk}; "
                f"font-family: Consolas, monospace; font-size: 11px; font-weight: 700; }}"
                f"QPushButton:hover {{ background-color: #233145; }}"
            )

    def closeEvent(self, event) -> None:
        uyg = QApplication.instance()
        if uyg is not None:
            uyg.removeEventFilter(self)
        self._surus_timer.stop()
        self._oturumu_durdur()
        self._gamepad.kapat()
        super().closeEvent(event)
