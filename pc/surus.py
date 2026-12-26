#!/usr/bin/env python3
"""Klavyeyle sürüş penceresi (operatör PC). Ek paket gerekmez.

W/A/S/D ya da ok tuşları: sür    1-5: hız kademesi    L: ışık    Boşluk: dur
Pencere arka plana geçince ya da kapanınca robot durur.

Kullanım:  python surus.py
           python surus.py --pi 192.168.50.2 --port 5006
"""
import argparse
import socket
import time
import tkinter as tk

GONDERME_MS = 50          # 20 Hz
DUSUK_BATARYA_MV = 9900   # 3S: hücre başına 3,3 V
KADEMELER = {"1": 20, "2": 40, "3": 60, "4": 80, "5": 100}
TUSLAR = {"w": "ileri", "up": "ileri", "s": "geri", "down": "geri",
          "a": "sol", "left": "sol", "d": "sag", "right": "sag"}


def tekerlek_hizi(yonler, hiz):
    """Basılı yönlerden (sol, sag) tekerlek yüzdesi."""
    ileri = ("ileri" in yonler) - ("geri" in yonler)
    donus = ("sag" in yonler) - ("sol" in yonler)
    if ileri and donus:                    # giderken dönüş: iç taraf yavaşlar
        dis, ic = ileri * hiz, ileri * hiz // 3
        return (dis, ic) if donus > 0 else (ic, dis)
    if donus:                              # yerinde dönüş
        return donus * hiz, -donus * hiz
    return ileri * hiz, ileri * hiz


def amper(ma):
    return "?" if ma < 0 else f"{ma / 1000:.2f} A"


class Surus:
    def __init__(self, kok, hedef):
        self.kok, self.hedef = kok, hedef
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)
        self.basili = set()
        self.hiz, self.led = 40, 0
        self.son_cevap, self.durum = None, None

        kok.title("Enkaz Robotu - Sürüş")
        kok.configure(bg="#16191d", padx=24, pady=18)
        self.satirlar = {}
        for ad in ("Köprü", "Pico", "Motorlar", "Batarya", "Akım", "Hız", "Işık"):
            cerceve = tk.Frame(kok, bg="#16191d")
            cerceve.pack(fill="x", pady=3)
            tk.Label(cerceve, text=ad, width=10, anchor="w", font=("Segoe UI", 13),
                     bg="#16191d", fg="#9aa4af").pack(side="left")
            deger = tk.Label(cerceve, text="-", width=26, anchor="w",
                             font=("Segoe UI", 13, "bold"), bg="#16191d", fg="white")
            deger.pack(side="left")
            self.satirlar[ad] = deger
        tk.Label(kok, text="W/A/S/D: sür   1-5: hız   L: ışık   Boşluk: dur",
                 font=("Segoe UI", 10), bg="#16191d", fg="#9aa4af").pack(pady=(12, 0))

        kok.bind("<KeyPress>", self.bas)
        kok.bind("<KeyRelease>", lambda e: self.basili.discard(e.keysym.lower()))
        kok.bind("<FocusOut>", lambda e: self.basili.clear())
        kok.protocol("WM_DELETE_WINDOW", self.kapat)
        self.dongu()

    def bas(self, olay):
        tus = olay.keysym.lower()
        if tus in TUSLAR:
            self.basili.add(tus)
        elif tus in KADEMELER:
            self.hiz = KADEMELER[tus]
        elif tus == "space":
            self.basili.clear()
        elif tus == "l":
            self.led = 0 if self.led else 100

    def gonder(self, sol, sag):
        try:
            self.sock.sendto(f"S,{sol},{sag},{self.led}".encode(), self.hedef)
        except OSError:
            pass                           # kablo çekili; bağlantı satırı gösterir

    def cevap_oku(self):
        for _ in range(20):
            try:
                alan = self.sock.recv(256).decode("ascii").split(",")
                if alan[0] == "T" and len(alan) == 8:
                    self.durum = [int(x) for x in alan[1:]]
                    self.son_cevap = time.monotonic()
            except BlockingIOError:
                return
            except (OSError, ValueError):
                continue

    def yaz(self, ad, metin, renk="white"):
        self.satirlar[ad].config(text=metin, fg=renk)

    def dongu(self):
        self.gonder(*tekerlek_hizi({TUSLAR[t] for t in self.basili}, self.hiz))
        self.cevap_oku()
        yesil, kirmizi = "#5fd38d", "#ff6b6b"
        bagli = self.son_cevap is not None and time.monotonic() - self.son_cevap < 0.5
        self.yaz("Köprü", "VAR" if bagli else "YOK", yesil if bagli else kirmizi)
        if bagli and self.durum[0]:
            _, failsafe, sol, sag, mv, ma_sol, ma_sag = self.durum
            self.yaz("Pico", "FAILSAFE" if failsafe else "VAR", kirmizi if failsafe else yesil)
            self.yaz("Motorlar", f"sol %{sol}   sağ %{sag}")
            if mv < 0:
                self.yaz("Batarya", "ölçülemiyor", kirmizi)
            elif mv < DUSUK_BATARYA_MV:
                self.yaz("Batarya", f"{mv / 1000:.1f} V  DÜŞÜK, şarj et", kirmizi)
            else:
                self.yaz("Batarya", f"{mv / 1000:.1f} V", yesil)
            self.yaz("Akım", f"sol {amper(ma_sol)}   sağ {amper(ma_sag)}")
        else:
            self.yaz("Pico", "YOK" if bagli else "-", kirmizi if bagli else "white")
            for ad in ("Motorlar", "Batarya", "Akım"):
                self.yaz(ad, "-")
        self.yaz("Hız", f"%{self.hiz}")
        self.yaz("Işık", "AÇIK" if self.led else "kapalı")
        self.kok.after(GONDERME_MS, self.dongu)

    def kapat(self):
        self.gonder(0, 0)
        self.kok.destroy()


def main() -> None:
    p = argparse.ArgumentParser(description="Klavyeyle sürüş")
    p.add_argument("--pi", default="192.168.50.2")
    p.add_argument("--port", type=int, default=5006)
    a = p.parse_args()
    kok = tk.Tk()
    Surus(kok, (a.pi, a.port))
    kok.mainloop()


if __name__ == "__main__":
    main()
