# -*- coding: utf-8 -*-
"""Asıl ince kasa rev 3 taslak yerleşimi + çakışma kontrolü + üstten/yandan çizim."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch
plt.rcParams["font.family"] = "DejaVu Sans"

L, W, T, FL, LID = float(os.environ.get("KASA_L", "214")), float(os.environ.get("KASA_W", "210")), 3.0, 2.0, 2.0   # 206 -> 196: yan yana pertinaks 70 + Pi 56 + batarya 55   # hafifletme: taban 2, kapak 2 + kaburga
HT = float(os.environ.get("KASA_HT", "36"))   # gövde yüksekliği (karar bekliyor: 35 -> 38 toplam, 41 -> 44)
HUMP = False                                  # ADXL kapağa 1 mm'den yakınsa kapakta cep (aşağıda hesaplanır)
H = HT + LID; AXZ = H / 2; AX = 67.0; WD = 90.0; WW = 18.0; GAP = 1.5
IX, IY = L / 2 - T, W / 2 - T
DXF = IX - 102.0   # rev3g: boy 214, ön ve arka duvara yaslı parçalar duvarla birlikte kayar
DYB = 4.5   # rev3g: batarya tarafı Pi ile 8 mm
DYP = 1.5   # rev3f: Pi ve yanındakiler +3 y (Pi ile pertinaks 5, Pi ile batarya 5 mm; Oğuzhan 25 Ara)
MLEN = 56.0   # ölçüldü (mil altındaki dil hariç)
PERT_H = 1.6 + 27.0   # izin verilen üst sınır: kart + 27 mm (ölçülecek)
B = {}  # ad: (x0,x1,y0,y1,z0,z1, renk, etiket?)
for sx, sn in ((1, "ön"), (-1, "arka")):
    for sy, yn in ((1, "sol"), (-1, "sağ")):
        a, b = sorted((sy * IY, sy * (IY - MLEN)))
        B[f"Motor {yn} {sn}"] = (sx * AX - 12.5, sx * AX + 12.5, a, b, AXZ - 12.5, AXZ + 12.5, "#8c8c8c")
B["Raspberry Pi 4"] = (-50, 35, -20 + DYP, 36 + DYP, FL + 3, FL + 3 + 1.6 + 3.5, "#1b7a35")
B["Pi USB/Ethernet yuvaları"] = (-52, -32.5, -20 + DYP, 19 + DYP, FL + 4.6, FL + 4.6 + 16, "#1b7a35")
B["Pi Ethernet yuvası"] = (-52, -28.5, 19 + DYP, 36 + DYP, FL + 4.6, FL + 4.6 + 13.5, "#1b7a35")
B["Pi ses jakı"] = (-22, -16, 30 + DYP, 38.5 + DYP, FL + 4.6, FL + 4.6 + 6, "#1b7a35")
B["Pi GPIO + teller"] = (-23, 28, -20 + DYP, -14 + DYP, FL + 4.6, FL + 4.6 + 18, "#1b7a35")
B["Pi fişleri (Cat6+USB)"] = (-80, -50, -20 + DYP, 36 + DYP, FL + 5, FL + 22, "#9fd3a9")
B["Pi Type-C fişi"] = (18, 30, 36 + DYP, 68 + DYP, FL + 5, FL + 14, "#9fd3a9")
B["Batarya 3S+BMS"] = (-49.5, 15.5, 41 + DYB, 96 + DYB, FL, FL + 25, "#d6b400")   # Pi ses jakı +3, duvar 1; arkada bant payı 1,5
B["XL4015"] = (56, 82, -13, 38, FL + 3, FL + 17, "#2f56c7")
# --- pertinaks: sürücüler (1. sıra) öne, Pico (A-H) Pi tarafında, Pico USB'si arkaya
PX0, PY0 = 45.0, -IY + 5.5 + 70.0  # kartın ön-sol köşesi; INA219 kartın kenarından 2,3-3 mm taşar (Oğuzhan ölçtü 26 Ara), duvara ~2,5 kalır
MR, MC, PT = (90 - 31 * 2.54) / 2, (70 - 26 * 2.54) / 2, 2.54
PERT_UNDER = float(os.environ.get("PERT_UNDER", "6"))   # kart altı tel boşluğu (5-6 ölçüldü)
BZ = FL + PERT_UNDER + 1.6        # kart üst yüzü
def cell(c, r):                    # c: 0=A .. 25=Z, r: 1..31
    return PX0 - MR - (r - 0.5) * PT, PY0 - MC - (c + 0.5) * PT
def mod(c0, c1, r0, r1, h, ext=(0, 0, 0, 0)):  # ext: (ön, arka, sol, sağ) taşma
    xa, ya = cell(c0, r0); xb, yb = cell(c1, r1)
    return (xb - 1.27 - ext[1], xa + 1.27 + ext[0], yb - 1.27 - ext[3], ya + 1.27 + ext[2], BZ, BZ + h)
B["Pertinaks kartı"] = (PX0 - 90, PX0, PY0 - 70, PY0, BZ - 1.6, BZ, "#c56a2d")
B["Pertinaks altı teller"] = (PX0 - 88, PX0 - 2, PY0 - 68, PY0 - 2, FL + 0.5, BZ - 1.6, "#e8b48a")
pc = cell(3.5, 21.5)
B["Pico (dişi header üstünde)"] = (pc[0] - 25.5, pc[0] + 25.5, pc[1] - 10.5, pc[1] + 10.5, BZ, BZ + 12.5, "#2a8a4a")
B["Sol TB6612"] = mod(0, 6, 1, 8, 12, (1, 1, 1, 1)) + ("#a33",)
B["Sağ TB6612"] = mod(10, 16, 1, 8, 12, (1, 1, 1, 1)) + ("#a33",)
B["Sağ INA219 (klemens önde)"] = mod(19, 24, 1, 10, 21, (0, 0, 2, 2)) + ("#5a2ca0",)
B["Sol INA219 (klemens önde)"] = mod(19, 24, 12, 21, 21, (0, 0, 2, 2)) + ("#5a2ca0",)
for _n in ("Sağ INA219 (klemens önde)", "Sol INA219 (klemens önde)"):   # fotoğraf: kartın duvar kenarından ~7,5 mm taşar
    _b = B[_n]; B[_n] = (_b[0], _b[1], PY0 - 70 - 3.0, _b[3]) + _b[4:]
B["ADXL345 (dik)"] = mod(18, 25, 30, 30, 22, (0, 0, 0, 0)) + ("#0aa",)   # kart yüzeyinden 22 (ölçüldü)
HUMP = B["ADXL345 (dik)"][5] > HT - 1.0
uy = pc[1]
B["Pico USB fişi"] = (pc[0] - 25.5 - 35, pc[0] - 25.5, uy - 5.5, uy + 5.5, BZ + 8, BZ + 16, "#f2c09a")   # fiş + 25 mm düz
B["Pico kablosu dönüşü (Pi USB'sine)"] = (-86.5, -74, uy - 5, -10 + DYP, FL + 4, FL + 22, "#f2c09a")
B["Motor kabloları (öne çıkar)"] = (PX0, PX0 + 6, PY0 - 46, PY0 - 2, BZ, BZ + 8, "#f2c09a")
B["AOD4184 (HW-532)"] = (38, 55, 5, 35, FL + 3, FL + 13, "#7a3fa0")
B["Kamera"] = (95 + DXF, 101 + DXF, -12.5, 12.5, AXZ - 12, AXZ + 12, "#0c5a24")
B["LED kartı Ø31"] = (96 + DXF, 102 + DXF, 16.5, 47.5, AXZ - 15.5, AXZ + 15.5, "#e0e0e0")
B["Fan 1 (kapakta, Pi üstü)"] = (17, 47, 3, 33, HT - 10, HT, "#222222")
B["Hoparlör Ø40 (kapakta)"] = (-26, 14, -7, 33, HT - 18, HT, "#444444")
B["Fan 2 (kapakta, XL4015 üstü)"] = (54, 84, -10, 20, HT - 10, HT, "#222222")
B["Sigorta yuvası"] = (-100 - DXF, -84 - DXF, 66, 100, FL, FL + 14, "#bbbbbb")
B["Amfi PAM8403"] = (-100, -82, -102, -80, FL + 3, FL + 13, "#7a3fa0")      # sağ ön köşeye taşındı
B["USB ses kartı (dik)"] = (-101 - DXF, -89 - DXF, -19, 23, FL, FL + 23, "#555599")
B["Cat6 kablosu"] = (-102 - DXF, -80 - DXF, 26 + DYP, 38 + DYP, FL + 3, FL + 21, "#9fd3a9")
SW_DEPTH = float(os.environ.get("SW_DEPTH", "30"))   # kabloyla 30 mm (ölçüldü)
SW_CUP = 10.0                                        # ön duvarda gömme yuva derinliği
SW_YC = -28.3                                        # sağ ön motor ile kamera rayı arasında
B["Anahtar Ø20 (ön duvar, gömme)"] = (IX - SW_CUP - SW_DEPTH, IX - SW_CUP, SW_YC - 10, SW_YC + 10, AXZ - 10, AXZ + 10, "#e6e600")
B["Anahtar yuvası (gömme kap)"] = (IX - SW_CUP, IX, SW_YC - 15.5, SW_YC + 15.5, AXZ - 15.5, AXZ + 15.5, "#c9a400")
B["XT60 batarya fişi (içte)"] = (18, 38, 70.5 + DYB, 90.5 + DYB, FL, FL + 9, "#e6e600")
skip = {("Anahtar Ø20 (ön duvar, gömme)", "Anahtar yuvası (gömme kap)"), ("Pi fişleri (Cat6+USB)", "Cat6 kablosu"), ("Pi fişleri (Cat6+USB)", "Pico kablosu dönüşü (Pi USB'sine)"), ("Raspberry Pi 4", "Pi fişleri (Cat6+USB)"), ("Pico USB fişi", "Pico kablosu dönüşü (Pi USB'sine)"), ("Raspberry Pi 4", "Pi Type-C fişi"), ("Raspberry Pi 4", "Pi USB/Ethernet yuvaları"), ("Raspberry Pi 4", "Pi Ethernet yuvası"), ("Raspberry Pi 4", "Pi ses jakı"), ("Pi Ethernet yuvası", "Pi fişleri (Cat6+USB)"), ("Pi USB/Ethernet yuvaları", "Pi Ethernet yuvası"), ("Raspberry Pi 4", "Pi GPIO + teller"), ("Pi USB/Ethernet yuvaları", "Pi fişleri (Cat6+USB)"), ("Pi USB/Ethernet yuvaları", "Pi GPIO + teller"), ("Pertinaks (Pico, 2xTB6612,\n2xINA219, ADXL345)", "Pico USB fişi")}
PIN = {"Pertinaks altı teller", "Pertinaks kartı", "Pico (dişi header üstünde)", "Sol TB6612", "Sağ TB6612", "Sağ INA219 (klemens önde)", "Sol INA219 (klemens önde)", "ADXL345 (dik)", "Pico USB fişi", "Motor kabloları (öne çıkar)"}
for a_ in PIN:
    for b_ in PIN: skip.add((a_, b_))
LIM = HT - BZ
for n_ in PIN:
    if B[n_][5] > HT and not (HUMP and n_.startswith("ADXL")): print("YÜKSEKLİK AŞIMI", n_)
print("kart üstü izin:", round(LIM, 1), "mm; en uzun varsayım:", max(B[n_][5] - BZ for n_ in PIN))
names = list(B); bad = []; tight = []
for i in range(len(names)):
    for j in range(i + 1, len(names)):
        a, c = B[names[i]], B[names[j]]
        if (names[i], names[j]) in skip: continue
        o = [min(a[1], c[1]) - max(a[0], c[0]), min(a[3], c[3]) - max(a[2], c[2]), min(a[5], c[5]) - max(a[4], c[4])]
        if all(v > 0 for v in o): bad.append((names[i], names[j]))
        elif o[2] > 0:
            dx = max(-o[0], 0); dy = max(-o[1], 0); g = max(dx, dy) if (dx == 0 or dy == 0) else (dx*dx+dy*dy)**.5
            if g < 3: tight.append((round(g, 1), names[i], names[j]))
for n, a in B.items():
    if a[0] < -IX - 0.01 or a[1] > IX + 0.01 or a[2] < -IY - .01 or a[3] > IY + .01 or a[4] < FL - .01 or a[5] > HT + .01:
        if "Anahtar yuvası" in n or (HUMP and n.startswith("ADXL")): continue   # duvara gömülü
        bad.append((n, "kasa sınırı"))
print("ÇAKIŞMA:", bad); print("DAR:", sorted(tight))

# ---------- çizim
fig = plt.figure(figsize=(10, 15.5), dpi=120)
ax = fig.add_axes([0.03, 0.30, 0.94, 0.62]); ax.set_aspect("equal"); ax.axis("off")
P = lambda x, y: (-y, x)
ax.set_xlim(-135, 135); ax.set_ylim(-128, 148)
for sx in (-1, 1):
    for sy in (-1, 1):
        y0, y1 = sorted((sy * (W/2 + GAP), sy * (W/2 + GAP + WW)))
        ax.add_patch(Rectangle((-y1, sx*AX - 50), y1 - y0, 100, fc="#333", ec="k"))
ax.add_patch(FancyBboxPatch((-W/2, -L/2), W, L, boxstyle="round,pad=0,rounding_size=6", fc="#f3a35c", ec="#a0521c", lw=3))
ax.add_patch(Rectangle((-IY, -IX), 2*IY, 2*IX, fc="#f9c995", ec="#a0521c", lw=1))
short = {"Pertinaks (Pico, 2xTB6612,\n2xINA219, ADXL345)": "Pertinaks 70×90\nPico, 2×TB6612,\n2×INA219, ADXL345"}
for n, a in B.items():
    if "kapakta" in n:
        ax.add_patch(Rectangle((-a[3], a[0]), a[3]-a[2], a[1]-a[0], fc="none", ec="k", ls="--", lw=2, zorder=6)); continue
    ax.add_patch(Rectangle((-a[3], a[0]), a[3]-a[2], a[1]-a[0], fc=a[6], ec="k", lw=1.2,
                           hatch="//" if "fiş" in n else None, alpha=0.9))
fs = {"Raspberry Pi 4": 16, "Batarya 3S+BMS": 15}
lab = {"Raspberry Pi 4": "Raspberry\nPi 4", "Batarya 3S+BMS": "Batarya\n3S+BMS", "XL4015": "",
       "Pico (dişi header üstünde)": "Pico", "Sol TB6612": "TB\nsol", "Sağ TB6612": "TB\nsağ",
       "Sağ INA219 (klemens önde)": "INA\nsağ", "Sol INA219 (klemens önde)": "INA\nsol", "ADXL345 (dik)": "ADXL",
       "Pi fişleri (Cat6+USB)": "Pi\nfişleri", "Motor sol ön": "Motor\nsol ön", "Motor sağ ön": "Motor\nsağ ön",
       "Motor sol arka": "Motor\nsol arka", "Motor sağ arka": "Motor\nsağ arka", "AOD4184 (HW-532)": "LED\nsürücü",
       "Sigorta yuvası": "Sigorta", "Amfi PAM8403": "Amfi", "USB ses kartı (dik)": "Ses\nkartı", "Pico USB fişi": "Pico\nUSB", "Pi Type-C fişi": "Pi\nType-C"}
for n, t in lab.items():
    a = B[n]; c = "black" if n in ("Batarya 3S+BMS", "Pi fişleri (Cat6+USB)", "Sigorta yuvası", "Pico USB fişi", "Pi Type-C fişi", "ADXL345 (dik)") else "white"
    ax.text(-(a[2]+a[3])/2, (a[0]+a[1])/2, t, ha="center", va="center", fontsize=fs.get(n, 11), color=c, fontweight="bold")
for n, t, dx, dy in (("Fan 1 (kapakta, Pi üstü)", "Fan 1 (kapakta)", 0, 17), ("Fan 2 (kapakta, XL4015 üstü)", "Fan 2 (kapakta)", 0, 17), ("Hoparlör Ø40 (kapakta)", "Hoparlör (kapakta)", 0, -8)):
    a = B[n]; ax.text(-(a[2]+a[3])/2 + dx, (a[0]+a[1])/2 + dy, t, ha="center", va="center", fontsize=10, zorder=7,
                      bbox=dict(fc="white", ec="k", alpha=0.8))
for n, t, xy in (("Kamera", "Kamera", (25, 114)), ("LED kartı Ø31", "LED Ø31", (-55, 114)), ("Anahtar yuvası (gömme kap)", "Anahtar (gömme,\nacil durdurma)", (95, 125)), ("XT60 batarya fişi (içte)", "XT60 (batarya\ndeğişimi için)", (-118, 55)), ):
    a = B[n]; ax.annotate(t, xy=P((a[0]+a[1])/2, (a[2]+a[3])/2), xytext=xy, ha="center", fontsize=11, fontweight="bold",
                          arrowprops=dict(arrowstyle="-", lw=1.2))
ax.annotate("XL4015", xy=P(62, 20), xytext=(-55, 72), ha="center", fontsize=11, fontweight="bold", arrowprops=dict(arrowstyle="-", lw=1.2))
ax.annotate("Pertinaks 70×90", xy=P(-30, -94), xytext=(118, -60), ha="center", fontsize=10, fontweight="bold", rotation=90, arrowprops=dict(arrowstyle="-", lw=1.2))
ax.annotate("Cat6 girişi", xy=P(-L/2, 22), xytext=(-15, -122), ha="center", fontsize=11, fontweight="bold", arrowprops=dict(arrowstyle="-", lw=1.2))
ax.annotate("", xy=(0, 146), xytext=(0, 128), arrowprops=dict(arrowstyle="-|>", lw=4, color="#d22"))
ax.text(8, 137, "ÖN", fontsize=20, color="#d22", fontweight="bold", va="center")
ax.text(-130, 137, "SOL", fontsize=14, fontweight="bold"); ax.text(130, 137, "SAĞ", fontsize=14, fontweight="bold", ha="right")
fig.text(0.5, 0.975, f"Kasa rev 3g: yerleşim (mandal ve menteşe vidalı ayrı parça)", ha="center", fontsize=20, fontweight="bold")
fig.text(0.5, 0.955, f"Kasa {L:.0f} × {W:.0f} × {H:.0f} mm, tekerlek Ø{WD:.0f}, toplam genişlik ≈ {W + 2*(GAP+WW):.0f} mm", ha="center", fontsize=13)
# yandan (sol yüz kesit, x boyunca)
ax2 = fig.add_axes([0.06, 0.05, 0.9, 0.22]); ax2.set_aspect("equal"); ax2.set_xlim(-125, 125); ax2.set_ylim(-40, 80); ax2.axis("off")
# rev3g: ön mandallar ve arka menteşe (yalnız çizim)
for yl in (-86.0, 86.0):
    ax.add_patch(Rectangle((-(yl + 11), L/2 - 9.6), 22, 9.6 + 4.4, fc="#222", ec="k", lw=1, zorder=7))
    ax.text(-yl, L/2 + 7, "mandal", ha="center", fontsize=9, fontweight="bold", zorder=8)
for yh in (-53.5, 53.5):
    ax.add_patch(Rectangle((-(yh + 9.9), -L/2 - 2.2), 19.8, 7.2, fc="#222", ec="k", lw=1, zorder=7))
    ax.text(-yh, -L/2 - 9, "menteşe", ha="center", fontsize=9, fontweight="bold", zorder=8)
ax2.add_patch(Rectangle((-L/2, 0), L, HT, fc="#f9c995", ec="#a0521c", lw=2)); ax2.add_patch(Rectangle((-L/2, HT), L, LID, fc="#f3a35c", ec="#a0521c", lw=2))
for sx in (-1, 1): ax2.add_patch(Circle((sx*AX, AXZ), WD/2, fc="none", ec="#333", lw=3, ls="--"))
ax2.plot([-125, 125], [AXZ - WD/2]*2, color="k", lw=2); ax2.plot([-125, 125], [AXZ + WD/2]*2, color="#999", lw=1)
PK = "Sağ INA219 (klemens önde)"
for n, t, col in ((PK, "", "#5a2ca0"), ("Pertinaks kartı", "", "#c56a2d"), ("Batarya 3S+BMS", "", "#d6b400"), ("Raspberry Pi 4", "", "#1b7a35")):
    a = B[n]; ax2.add_patch(Rectangle((a[0], a[4]), a[1]-a[0], a[5]-a[4], fc=col, ec="k", alpha=0.6))
for sx in (-1, 1): ax2.add_patch(Circle((sx*AX, AXZ), 12.5, fc="#8c8c8c", ec="k"))
ax2.plot([-L/2, L/2], [HT, HT], color="r", lw=1)
for txt, xy, xt in (("INA219 ~21 mm", (B[PK][0], B[PK][5]), (-122, 58)), ("Batarya 25 mm", (B["Batarya 3S+BMS"][0] + 5, 10), (-122, -20)),
                    ("Pi (USB yuvası üstü 23 mm)", (B["Raspberry Pi 4"][1] - 5, B["Raspberry Pi 4"][5]), (40, -25)), ("kapak altı", (L/2 - 10, HT), (95, 58))):
    ax2.annotate(txt, xy=xy, xytext=xt, fontsize=10, fontweight="bold", arrowprops=dict(arrowstyle="-", lw=1))
ax2.text(-122, 72, f"Yandan: iç yükseklik {HT-FL:.1f} mm. Pertinaks üstü izin {int(LIM)} mm; dik ADXL >30 mm{" -> kapakta kabarık cep" if HUMP else ""}.\nTekerlek altta ve üstte {WD/2-H/2:.0f} mm taşar.", fontsize=11)
fig.savefig("kasa_rev3_taslak.png", dpi=120)
