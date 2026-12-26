#!/usr/bin/env python3
"""Operatör kontrol arayüzü ve yerel simülatör otomatik testleri.

Çalıştırma:
    python -m unittest -v pc/test_arayuz.py
"""
from __future__ import annotations

import csv
import os
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PC_DIZIN = os.path.dirname(os.path.abspath(__file__))
if PC_DIZIN not in sys.path:
    sys.path.insert(0, PC_DIZIN)

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication

from arayuz.ana_pencere import AnaPencere
from arayuz.protokol import KomutPaketi, TelemetriPaketi
from arayuz.simulator import RobotFizikModeli


class TestProtokol(unittest.TestCase):
    """UDP komut ve telemetri paketlerinin kodlama/çözme doğrulaması."""

    def test_komut_kodla_coz_ve_sinirlama(self) -> None:
        komut = KomutPaketi(
            sira=42,
            zaman_ms=1234.5,
            sol=1.8,     # 1.0 ile sınırlanmalı
            sag=-2.5,    # -1.0 ile sınırlanmalı
            led=150,     # 100 ile sınırlanmalı
            acil_dur=True,
            ses_mic=False,
            ses_hoparlor=True,
            ses_kazanc=85,
        )
        cozulen = KomutPaketi.coz(komut.kodla())
        self.assertIsNotNone(cozulen)
        assert cozulen is not None
        self.assertEqual(cozulen.sira, 42)
        self.assertAlmostEqual(cozulen.sol, 1.0)
        self.assertAlmostEqual(cozulen.sag, -1.0)
        self.assertEqual(cozulen.led, 100)
        self.assertTrue(cozulen.acil_dur)
        self.assertFalse(cozulen.ses_mic)
        self.assertTrue(cozulen.ses_hoparlor)
        self.assertEqual(cozulen.ses_kazanc, 85)

    def test_telemetri_kodla_coz(self) -> None:
        tel = TelemetriPaketi(
            sira=7,
            yanki_zaman_ms=999.25,
            batarya_v=11.4,
            akim_sol_a=0.65,
            akim_sag_a=0.72,
            egim_pitch=12.5,
            egim_roll=-38.0,
            devrilme_uyari=True,
            takilma_sol=True,
            failsafe=False,
            uyarilar=["SOL PALET TAKILMA TESPİT EDİLDİ"],
        )
        cozulen = TelemetriPaketi.coz(tel.kodla())
        self.assertIsNotNone(cozulen)
        assert cozulen is not None
        self.assertEqual(cozulen.sira, 7)
        self.assertAlmostEqual(cozulen.batarya_v, 11.4)
        self.assertTrue(cozulen.devrilme_uyari)
        self.assertTrue(cozulen.takilma_sol)
        self.assertEqual(cozulen.uyarilar, ["SOL PALET TAKILMA TESPİT EDİLDİ"])

    def test_bozuk_paket_reddedilir(self) -> None:
        self.assertIsNone(KomutPaketi.coz(b"{bozuk"))
        self.assertIsNone(TelemetriPaketi.coz(b'{"tip":"komut"}'))


class TestRobotFizikVeGuvenlik(unittest.TestCase):
    """Pico failsafe, yumuşak kalkış, INA219 takılma, batarya ve ADXL345 doğrulaması."""

    def test_yumusak_kalkis_rampasi(self) -> None:
        fizik = RobotFizikModeli()
        fizik.komut_uygula(KomutPaketi(sira=1, sol=1.0, sag=1.0))
        fizik.adim(0.1)
        self.assertGreater(fizik.motor_sol, 0.1)
        self.assertLess(fizik.motor_sol, 0.5)

    def test_ina219_takilma_300ms_esigi(self) -> None:
        fizik = RobotFizikModeli()
        fizik.komut_uygula(KomutPaketi(sira=1, sol=0.8, sag=0.8, sim_olay={"takilma_sol": True}))
        fizik.adim(0.05)
        self.assertFalse(fizik.takilma_sol, "Takılma 300 ms dolmadan tetiklenmemeli")

        time.sleep(0.35)
        fizik.komut_uygula(KomutPaketi(sira=2, sol=0.8, sag=0.8))
        fizik.adim(0.02)
        self.assertTrue(fizik.takilma_sol, "Takılma >= 300 ms sonunda tetiklenmeli")

    def test_kritik_batarya_motor_keser(self) -> None:
        fizik = RobotFizikModeli()
        fizik.komut_uygula(KomutPaketi(sira=1, sol=0.9, sag=0.9, sim_olay={"dusuk_batarya": True}))
        for _ in range(40):
            fizik.adim(0.05)
        self.assertTrue(fizik.batarya_kritik)
        self.assertEqual(fizik.motor_sol, 0.0)
        self.assertEqual(fizik.motor_sag, 0.0)

    def test_adxl345_devrilme_uyarisi(self) -> None:
        fizik = RobotFizikModeli()
        fizik.komut_uygula(KomutPaketi(sira=1, sim_olay={"devrilme": True}))
        for _ in range(30):
            fizik.adim(0.05)
        self.assertTrue(fizik.devrilme_uyari)
        self.assertGreaterEqual(abs(fizik.egim_roll), 35.0)

    def test_500ms_failsafe_motor_keser(self) -> None:
        fizik = RobotFizikModeli()
        for i in range(25):
            fizik.komut_uygula(KomutPaketi(sira=i + 1, sol=0.75, sag=0.75))
            fizik.adim(0.04)
        self.assertGreater(fizik.motor_sol, 0.4)

        time.sleep(0.55)
        fizik.adim(0.02)
        self.assertTrue(fizik.failsafe)
        self.assertEqual(fizik.motor_sol, 0.0)
        self.assertEqual(fizik.motor_sag, 0.0)


class TestArayuzUcUca(unittest.TestCase):
    """PyQt6 arayüz, yerleşik simülatör, kısayollar, kamera OSD ve CSV kaydı testi."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self.pencere = AnaPencere(
            baslangic_mod="sim",
            host="127.0.0.1",
            komut_port=16006,
            kamera_port=16000,
            otomatik_baglan=False,
        )
        self.pencere.show()
        self.pencere._oturumu_baslat()
        self._olay_islet(1.2)

    def tearDown(self) -> None:
        self.pencere.close()
        self.app.processEvents()

    def _olay_islet(self, sure_s: float) -> None:
        bitis = time.monotonic() + sure_s
        while time.monotonic() < bitis:
            self.app.processEvents()
            time.sleep(0.02)

    def _tus_bas(self, tus: Qt.Key) -> None:
        olay = QKeyEvent(QEvent.Type.KeyPress, tus, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(self.pencere, olay)
        self.app.processEvents()

    def test_baglanti_kamera_ve_ust_bar_etkilesimi(self) -> None:
        self.assertTrue(self.pencere._bagli)
        self.assertIsNotNone(self.pencere.kamera_widget.son_kare())
        self.assertGreater(self.pencere._istemci._alinan, 5)
        self.assertEqual(self.pencere.mod_combo.count(), 2)
        # Bağlıyken üst bar kontrolleri kilitlenmemeli
        self.assertTrue(self.pencere.mod_combo.isEnabled())
        self.assertTrue(self.pencere.host_edit.isEnabled())
        self.assertTrue(self.pencere.udp_port_spin.isEnabled())
        self.assertTrue(self.pencere.cam_port_spin.isEnabled())

    def test_kisayol_tuslari_q_oklar_ve_acil_dur(self) -> None:
        # Q tuşu LED'i kapatıp önceki parlaklığına geri açmalı
        self.pencere.led_slider.setValue(70)
        self._tus_bas(Qt.Key.Key_Q)
        self.assertEqual(self.pencere.led_slider.value(), 0)
        self._tus_bas(Qt.Key.Key_Q)
        self.assertEqual(self.pencere.led_slider.value(), 70)

        # Sağ / sol oklar LED parlaklığını %5 artırmalı/azaltmalı
        self._tus_bas(Qt.Key.Key_Right)
        self.assertEqual(self.pencere.led_slider.value(), 75)
        self._tus_bas(Qt.Key.Key_Left)
        self.assertEqual(self.pencere.led_slider.value(), 70)

        # Yukarı / aşağı oklar hızı %5 artırmalı/azaltmalı
        baslangic_hiz = self.pencere._hiz_carpani
        self._tus_bas(Qt.Key.Key_Up)
        self.assertAlmostEqual(self.pencere._hiz_carpani, baslangic_hiz + 0.05, places=2)
        self._tus_bas(Qt.Key.Key_Down)
        self.assertAlmostEqual(self.pencere._hiz_carpani, baslangic_hiz, places=2)

        # SPACE acil durdurma, R sıfırlama
        self._tus_bas(Qt.Key.Key_Space)
        self.assertTrue(self.pencere._acil_dur)
        self._tus_bas(Qt.Key.Key_R)
        self.assertFalse(self.pencere._acil_dur)

    def test_csv_kayit_ve_kamera_osd_cizimi(self) -> None:
        # Kamera OSD çizimi hatasız çalışmalı
        goruntu = self.pencere.kamera_widget.grab()
        self.assertFalse(goruntu.isNull())

        with tempfile.TemporaryDirectory() as gecici:
            ana_csv, ozet_csv = self.pencere._istemci.csv_kaydet(gecici)
            self.assertTrue(os.path.isfile(ana_csv))
            self.assertTrue(os.path.isfile(ozet_csv))
            with open(ana_csv, encoding="utf-8") as f:
                satirlar = list(csv.DictReader(f))
            self.assertGreater(len(satirlar), 3)
            self.assertIn("rtt_ms", satirlar[0])
            self.assertIn("batarya_v", satirlar[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
