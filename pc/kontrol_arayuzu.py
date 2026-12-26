#!/usr/bin/env python3
"""Enkaz Arama Robotu — Operatör PC Kontrol Arayüzü başlatıcısı.

Kullanım:
    python pc/kontrol_arayuzu.py                     # Yerel simülatörle anında başlar
    python pc/kontrol_arayuzu.py --mod gercek        # Gerçek Raspberry Pi 4 (192.168.50.2)
    python pc/kontrol_arayuzu.py --host 192.168.50.2 --port 5006 --cam-port 5000
"""
import argparse
import sys

from PyQt6.QtWidgets import QApplication

from arayuz.ana_pencere import AnaPencere
from arayuz.protokol import VARSAYILAN_KAMERA_PORT, VARSAYILAN_KOMUT_PORT


def main() -> None:
    parser = argparse.ArgumentParser(description="Enkaz Arama Robotu Operatör Arayüzü")
    parser.add_argument(
        "--mod",
        choices=("sim", "gercek"),
        default="sim",
        help="Çalışma modu (varsayılan: sim)",
    )
    parser.add_argument("--host", default=None, help="Pi veya simülatör IP adresi")
    parser.add_argument("--port", type=int, default=VARSAYILAN_KOMUT_PORT, help="UDP komut portu")
    parser.add_argument("--cam-port", type=int, default=VARSAYILAN_KAMERA_PORT, help="TCP kamera portu")
    parser.add_argument("--manuel", action="store_true", help="Açılışta otomatik bağlanma")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    app.setApplicationName("Enkaz Arama Robotu")
    pencere = AnaPencere(
        baslangic_mod=args.mod,
        host=args.host,
        komut_port=args.port,
        kamera_port=args.cam_port,
        otomatik_baglan=not args.manuel,
    )
    pencere.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
