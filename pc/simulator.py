#!/usr/bin/env python3
"""Bağımsız yerel Raspberry Pi 4 + Pico simülatör başlatıcısı.

Kullanım:
    python pc/simulator.py
    python pc/simulator.py --host 127.0.0.1 --port 5006 --cam-port 5000 --fps 30
"""
import argparse
import signal
import sys
import time

from arayuz.protokol import (
    VARSAYILAN_KAMERA_PORT,
    VARSAYILAN_KOMUT_PORT,
    VARSAYILAN_SIM_HOST,
)
from arayuz.simulator import YerelRobotSimulatoru


def main() -> None:
    parser = argparse.ArgumentParser(description="Enkaz Arama Robotu yerel simülatörü")
    parser.add_argument("--host", default=VARSAYILAN_SIM_HOST, help="Dinlenecek IP adresi")
    parser.add_argument("--port", type=int, default=VARSAYILAN_KOMUT_PORT, help="UDP komut portu")
    parser.add_argument("--cam-port", type=int, default=VARSAYILAN_KAMERA_PORT, help="TCP kamera portu")
    parser.add_argument("--fps", type=int, default=30, help="Simüle kamera kare hızı")
    args = parser.parse_args()

    sim = YerelRobotSimulatoru(
        host=args.host,
        komut_port=args.port,
        kamera_port=args.cam_port,
        fps=args.fps,
    )
    sim.baslat()
    print(
        f"Enkaz Robotu Simülatörü çalışıyor · UDP {args.host}:{args.port} · "
        f"Kamera TCP {args.host}:{args.cam_port} ({args.fps} FPS) — Çıkmak için Ctrl+C"
    )

    calis = True

    def durdur_handler(_sig, _frame) -> None:
        nonlocal calis
        calis = False

    signal.signal(signal.SIGINT, durdur_handler)
    signal.signal(signal.SIGTERM, durdur_handler)

    try:
        while calis:
            time.sleep(0.25)
    finally:
        sim.durdur()
        print("Simülatör durduruldu.")


if __name__ == "__main__":
    main()
