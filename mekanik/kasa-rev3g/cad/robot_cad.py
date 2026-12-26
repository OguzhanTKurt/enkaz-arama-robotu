# -*- coding: utf-8 -*-
"""
Enkaz altı arama kurtarma robotu - ince "sandviç" kasa (rev 2)

Eksenler: X = boy (ön +X), Y = en (sol +Y), Z = yukarı. Tabanın altı z = 0.
Motor ekseni kasanın tam orta yüksekliğinde: tekerlekler kasanın altından ve
üstünden eşit taşar, araç ters dönünce de aynı şekilde yürür.

Tüm ölçüler mm. Bir ölçüyü değiştirip `python robot_cad.py` ile yeniden üret.
"""
import math, os, sys
import cadquery as cq

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- parametreler
L, W = 210.0, 164.0          # kasa dış boyu / eni
T = 3.0                      # duvar kalınlığı
FLOOR = 2.5                  # taban kalınlığı
H_TUB = 35.0                 # gövde (tava) yüksekliği, taban dahil
LID = 3.0                    # kapak kalınlığı
H = H_TUB + LID              # toplam kasa kalınlığı = 38
R_OUT = 6.0                  # köşe yarıçapı
AXLE_X = 67.0                # aks konumu (±)
AXLE_Z = H / 2               # 19: motor ekseni tam ortada

# JGA25-370
GB_D, GB_LEN = 25.0, 21.0    # redüktör çapı / boyu
MOT_D, MOT_LEN = 24.4, 31.0  # motor gövdesi
TERM_LEN = 3.0               # arka uçlar
BUSH_D = 7.0                 # mil burcu
SHAFT_D, SHAFT_OUT = 4.0, 12.0  # D mil, redüktör yüzünden çıkan boy
MOT_HOLE_SP = 15.0           # ön yüzdeki 2xM3 arası (kullanıcı ölçtü)

# Tekerlek
WHEEL_D = 100.0
RIM_D = 84.0
WHEEL_W = 26.0
WHEEL_GAP = 1.5              # tekerlek iç yüzü ile duvar arası

# Isıl somun (M3)
INSERT_HOLE_D = 4.0
INSERT_DEPTH = 6.0

IN_X = L / 2 - T             # 102
IN_Y = W / 2 - T             # 79

# ---------------------------------------------------------------- yardımcılar
V = cq.Vector


def bx(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, p, d, h):
    return cq.Solid.makeCylinder(r, h, V(*p), V(*d))


def cone(r1, r2, p, d, h):
    return cq.Solid.makeCone(r1, r2, h, V(*p), V(*d))


def comp(shapes):
    return cq.Compound.makeCompound(shapes)


def rrect(cx, cy, w, h, r, z0, z1):
    """XY düzleminde yuvarlatılmış dikdörtgen prizma."""
    return (cq.Workplane("XY").workplane(offset=z0).center(cx, cy)
            .rect(w, h).extrude(z1 - z0).edges("|Z").fillet(r).val())


def csk_hole(p, d, depth=20.0):
    """M3 havşa başlı vida deliği: p yüzeyde, d içeri doğru."""
    hole = cyl(1.7, p, d, depth)
    head = cone(3.3, 1.7, p, d, 1.7)
    return hole.fuse(head)


def hex_grid(cx, cy, rmax, pitch):
    pts = []
    n = int(rmax / pitch) + 2
    for j in range(-n, n + 1):
        y = j * pitch * math.sqrt(3) / 2
        off = (pitch / 2) if j % 2 else 0
        for i in range(-n, n + 1):
            x = i * pitch + off
            if math.hypot(x, y) <= rmax:
                pts.append((cx + x, cy + y))
    return pts


# ---------------------------------------------------------------- yerleşim
# Raspberry Pi 4 (85x56): portlar arkaya (-X) bakar, Ethernet arka aks
# boşluğuna denk gelir -> Cat6 arka duvardan dümdüz Pi'ye girer.
PI_X0, PI_Y0 = 35.0, -36.0   # SD kart kenarı x=35, alt kenar y=-36
PI_HOLES = [(PI_X0 - u, PI_Y0 + v) for u in (3.5, 61.5) for v in (3.5, 52.5)]
PI_STANDOFF = 3.0
# Batarya 65x57x22 (BMS dahil, tahmini)
BAT = (-48.0, 17.0, 21.5, 78.5)
# XL4015 (51x26)
XL = (22.0, 48.0, 26.0, 77.0)
# Pico (51x21), UART ile Pi'ye bağlı
PICO = (-48.0, 3.0, -62.5, -41.5)
PICO_HOLES = [(PICO[0] + 2.0, -52 + s * 5.7) for s in (-1, 1)] + \
             [(PICO[1] - 2.0, -52 + s * 5.7) for s in (-1, 1)]

# kapak vida kolonları
COL_R = 5.0
COLS = [(sx * (IN_X - 4.5), sy * (IN_Y - 4.5)) for sx in (-1, 1) for sy in (-1, 1)]
COLS += [(49.0, -(IN_Y - 4.5)), (-49.0, -(IN_Y - 4.5))]

# ön panel ve erzak bölmesi bağlantı noktaları (duvardan ısıl somun)
FRONT_PTS = [(y, z) for y in (-57.0, 57.0) for z in (10.0, 26.0)]
POD_Y = (-75.0, -11.0)
POD_PTS = [(y, z) for y in (-65.0, -21.0) for z in (10.0, 26.0)]
CAT6_Y = 10.0
USBC_Y = 60.0              # Type-C şarj girişi (arka duvar)

FAN1 = (6.0, -4.0)           # Pi işlemcisinin üstü (emme)
FAN2 = (67.0, 0.0)           # ön aks boşluğu, sürücünün üstü (atma)
SPK = (-20.0, -54.0)         # hoparlör, Pico bölgesinin üstü
FAN_HOLE_SP = 24.0


# ---------------------------------------------------------------- gövde (tava)
def make_tub():
    outer = rrect(0, 0, L, W, R_OUT, 0, H_TUB)
    inner = rrect(0, 0, 2 * IN_X, 2 * IN_Y, R_OUT - T, FLOOR, H_TUB + 1)
    tub = outer.cut(inner)

    add = []
    # kapak kolonları
    for (x, y) in COLS:
        add.append(cyl(COL_R, (x, y, 0.5), (0, 0, 1), H_TUB - 0.5))
    # motor beşikleri (motor gövdesinin altında)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ax = sx * AXLE_X
            yc = sy * (IN_Y - GB_LEN - MOT_LEN / 2)
            add.append(bx(ax - 17, ax + 17, yc - 6, yc + 6, 0.5, AXLE_Z))
    # Pi ve Pico ayakları
    for (x, y) in PI_HOLES:
        add.append(cyl(3.0, (x, y, 0.5), (0, 0, 1), FLOOR + PI_STANDOFF - 0.5))
    for (x, y) in PICO_HOLES:
        add.append(cyl(2.5, (x, y, 0.5), (0, 0, 1), FLOOR + 3.0 - 0.5))
    # ön panel ısıl somun yuvaları (ön duvarın içinde)
    for (y, z) in FRONT_PTS:
        add.append(cyl(4.0, (IN_X + 0.5, y, z), (-1, 0, 0), 6.5))
    # erzak bölmesi ısıl somun yuvaları (arka duvarın içinde)
    for (y, z) in POD_PTS:
        add.append(cyl(4.0, (-IN_X - 0.5, y, z), (1, 0, 0), 6.5))
    # Cat6 kablo bağı köprüsü (gerilme önleyici)
    xb = -IN_X + 10
    add.append(bx(xb - 3, xb + 3, CAT6_Y - 9, CAT6_Y - 6, 0.5, FLOOR + 5))
    add.append(bx(xb - 3, xb + 3, CAT6_Y + 6, CAT6_Y + 9, 0.5, FLOOR + 5))
    add.append(bx(xb - 3, xb + 3, CAT6_Y - 9, CAT6_Y + 9, FLOOR + 5, FLOOR + 7))
    for s in add:
        tub = tub.fuse(s)

    cut = []
    # motor beşiklerinin yuvası + kablo bağı kanalları
    for sx in (-1, 1):
        for sy in (-1, 1):
            ax = sx * AXLE_X
            yc = sy * (IN_Y - GB_LEN - MOT_LEN / 2)
            cut.append(cyl(MOT_D / 2 + 0.3, (ax, yc - 10, AXLE_Z), (0, 1, 0), 20))
            tie = bx(ax - 15.7, ax + 15.7, yc - 2.6, yc + 2.6, FLOOR - 1.2, FLOOR + 1.2)
            for s2 in (-1, 1):
                tie = tie.fuse(bx(ax + s2 * 14.5 - 1.2, ax + s2 * 14.5 + 1.2,
                                  yc - 2.6, yc + 2.6, FLOOR - 1.2, AXLE_Z + 1))
            cut.append(tie)
    # yan duvarlar: mil burcu + 2x M3 havşa
    for sx in (-1, 1):
        for sy in (-1, 1):
            ax = sx * AXLE_X
            cut.append(cyl(BUSH_D / 2 + 0.3, (ax, sy * (W / 2 + 1), AXLE_Z),
                           (0, -sy, 0), T + 2))
            for s2 in (-1, 1):
                cut.append(csk_hole((ax + s2 * MOT_HOLE_SP / 2, sy * W / 2, AXLE_Z),
                                    (0, -sy, 0), T + 1))
    # kapak kolonlarına ısıl somun deliği
    for (x, y) in COLS:
        cut.append(cyl(INSERT_HOLE_D / 2, (x, y, H_TUB - INSERT_DEPTH), (0, 0, 1),
                       INSERT_DEPTH + 1))
    # Pi (M2.5) ve Pico (M2) delikleri, alttan vida
    for (x, y) in PI_HOLES:
        cut.append(cyl(1.4, (x, y, -1), (0, 0, 1), 10))
    for (x, y) in PICO_HOLES:
        cut.append(cyl(1.15, (x, y, -1), (0, 0, 1), 10))
    # batarya cırt kayışı yuvaları (2 kayış, 15 mm)
    for x in (BAT[0] - 2.5, BAT[1] + 2.5):
        for y in (36.0, 64.0):
            cut.append(rrect(x, y, 3.2, 17, 1.5, -1, FLOOR + 1))
    # 10 mm aralıklı M3 montaj ızgarası (sürücüler, INA219, PAM8403, XL4015)
    grid = []
    for x in range(-45, 50, 10):          # alt şerit: INA219 x2, PAM8403
        for y in (-75, -65, -55, -45):
            if not (PICO[0] - 3 <= x <= PICO[1] + 3 and PICO[2] - 3 <= y <= PICO[3] + 3):
                grid.append((x, y))
    for x in (57, 67, 77):                 # ön aks boşluğu: TB6612 (ön)
        for y in (-15, -5, 5, 15):
            grid.append((x, y))
    for x in (-57, -67, -77):              # arka aks boşluğu: TB6612 (arka)
        for y in (-18, -8):
            grid.append((x, y))
    for x in (25, 35, 45):                 # XL4015
        for y in (30, 40, 50, 60, 70):
            grid.append((x, y))
    for x in (-95, -85):                   # arka bölme
        for y in (25, 35, 45, 55, 65):
            grid.append((x, y))
    for (x, y) in grid:
        cut.append(cyl(1.65, (x, y, -1), (0, 0, 1), FLOOR + 2))
    # ön duvar: panel penceresi + ısıl somun delikleri
    cut.append(cq.Workplane("YZ").workplane(offset=IN_X - 1).center(0, 18)
               .rect(100, 24).extrude(T + 2).edges("|X").fillet(3).val())
    for (y, z) in FRONT_PTS:
        cut.append(cyl(INSERT_HOLE_D / 2, (L / 2 + 1, y, z), (-1, 0, 0),
                       INSERT_DEPTH + 1))
    # arka duvar: Cat6 (RJ45 fişi geçer), Type-C şarj, erzak bölmesi somunları
    cut.append(cq.Workplane("YZ").workplane(offset=-L / 2 - 1).center(CAT6_Y, AXLE_Z)
               .rect(13.5, 16.5).extrude(T + 2).edges("|X").fillet(2).val())
    # Type-C: fiş kılıfı 12.4 x 6.5 geçsin diye 13 x 7 oval, içte kart için 16 x 10 cep
    usbc = (cq.Workplane("YZ").workplane(offset=-L / 2 - 1).center(USBC_Y, AXLE_Z)
            .slot2D(13.0, 7.0, 0).extrude(T + 2).val())
    cut.append(usbc.fuse(bx(-IN_X - 1.0, -IN_X + 1, USBC_Y - 8.0, USBC_Y + 8.0,
                  AXLE_Z - 5.0, AXLE_Z + 5.0)))
    for (y, z) in POD_PTS:
        cut.append(cyl(INSERT_HOLE_D / 2, (-L / 2 - 1, y, z), (1, 0, 0),
                       INSERT_DEPTH + 1))
    tub = tub.cut(comp(cut))
    return tub.clean()


# ---------------------------------------------------------------- kapaklar
def lid_outline(z0, z1):
    return rrect(0, 0, L, W, R_OUT, z0, z1)


def lid_common_cuts(acrylic):
    cut = []
    for (x, y) in COLS:
        if acrylic:
            cut.append(cyl(1.7, (x, y, H_TUB - 1), (0, 0, 1), LID + 2))
        else:
            cut.append(csk_hole((x, y, H), (0, 0, -1), LID + 5))
    for (fx, fy) in (FAN1, FAN2):
        for sx in (-1, 1):
            for sy in (-1, 1):
                cut.append(cyl(1.6, (fx + sx * FAN_HOLE_SP / 2,
                                     fy + sy * FAN_HOLE_SP / 2, H_TUB - 4),
                               (0, 0, 1), LID + 6))
        if acrylic:
            cut.append(cyl(14.0, (fx, fy, H_TUB - 4), (0, 0, 1), LID + 6))
        else:
            for (x, y) in hex_grid(fx, fy, 12.5, 4.2):
                cut.append(cyl(1.6, (x, y, H_TUB - 4), (0, 0, 1), LID + 6))
    if acrylic:
        cut.append(cyl(17.0, (SPK[0], SPK[1], H_TUB - 4), (0, 0, 1), LID + 6))
    else:
        for (x, y) in hex_grid(SPK[0], SPK[1], 15.5, 3.8):
            cut.append(cyl(1.3, (x, y, H_TUB - 4), (0, 0, 1), LID + 6))
    return cut


def make_lid_opaque():
    lid = lid_outline(H_TUB, H)
    # içe giren merkezleme dudağı (kapağı sertleştirir, kaymayı önler)
    lip_o = rrect(0, 0, 2 * IN_X - 0.8, 2 * IN_Y - 0.8, R_OUT - T - 0.4,
                  H_TUB - 3, H_TUB + 0.5)
    lip_i = rrect(0, 0, 2 * IN_X - 4.8, 2 * IN_Y - 4.8, max(R_OUT - T - 2.4, 0.5),
                  H_TUB - 4, H_TUB + 1)
    lip = lip_o.cut(lip_i)
    lip = lip.cut(comp([cyl(COL_R + 0.8, (x, y, H_TUB - 5), (0, 0, 1), 6)
                        for (x, y) in COLS]))
    # ön panel ısıl somun yuvalarının üstü boş kalsın (lip zaten üstte)
    lid = lid.fuse(lip)
    lid = lid.cut(comp(lid_common_cuts(False)))
    return lid.clean()


def make_lid_acrylic():
    lid = lid_outline(H_TUB, H)
    lid = lid.cut(comp(lid_common_cuts(True)))
    return lid.clean()


# ---------------------------------------------------------------- ön panel
PANEL_T = 3.0


def make_front_panel():
    x0 = L / 2
    p = (cq.Workplane("YZ").workplane(offset=x0).center(0, 18)
         .rect(126, 30).extrude(PANEL_T).edges("|X").fillet(4).val())
    add = []
    # kamera (Pi Camera v2, 25x24, M2 delikler 21 x 12.5): 4 ayak, panelden içe
    cam_holes = [(sy * 10.5, AXLE_Z + sz * 6.25) for sy in (-1, 1) for sz in (-1, 1)]
    for (y, z) in cam_holes:
        add.append(cyl(2.3, (x0 + 0.5, y, z), (-1, 0, 0), 5.5))
    LED_Y = 30.0   # LED kartı: pencere + 2x M3 (32 mm ara, naylon aralayıcıyla)
    for s in add:
        p = p.fuse(s)
    cut = []
    for (y, z) in cam_holes:
        cut.append(cyl(0.9, (x0 + PANEL_T + 1, y, z), (-1, 0, 0), 12))
    # objektif penceresi (dikey oval, kart varyantlarına tolerans)
    cut.append(cq.Workplane("YZ").workplane(offset=x0 - 6).center(0, AXLE_Z + 1)
               .slot2D(16, 10, 90).extrude(PANEL_T + 8).val())
    # LED penceresi
    cut.append(cq.Workplane("YZ").workplane(offset=x0 - 1).center(LED_Y, AXLE_Z)
               .rect(22, 16).extrude(PANEL_T + 2).edges("|X").fillet(2).val())
    for s in (-1, 1):
        cut.append(cyl(1.65, (x0 + PANEL_T + 1, LED_Y + s * 16, AXLE_Z), (-1, 0, 0), 9))
    # mikrofon deliği
    cut.append(cyl(2.5, (x0 + PANEL_T + 1, -33, AXLE_Z), (-1, 0, 0), PANEL_T + 3))
    # panel vida delikleri (havşa)
    for (y, z) in FRONT_PTS:
        cut.append(csk_hole((x0 + PANEL_T, y, z), (-1, 0, 0), PANEL_T + 2))
    p = p.cut(comp(cut))
    return p.clean()


# ---------------------------------------------------------------- erzak bölmesi
POD_DEPTH = 32.0
POD_WALL = 2.0


def make_pod():
    y0, y1 = POD_Y
    x1 = -L / 2
    x0 = x1 - POD_DEPTH
    z0, z1 = 0.0, H - 2.0     # kapak dahil kasa kalınlığını aşmasın
    body = (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False)
            .translate((x0, y0, z0)).edges("|Z").fillet(4).val())
    inner = (cq.Workplane("XY").box(x1 - x0 - 2 * POD_WALL, y1 - y0 - 2 * POD_WALL,
                                     z1 - z0, centered=False)
             .translate((x0 + POD_WALL, y0 + POD_WALL, POD_WALL))
             .edges("|Z").fillet(2).val())
    body = body.cut(inner)
    zt = z1 - 2.0                         # gövde üstü, kapak zt..z1
    body = body.cut(bx(x0 - 1, x1 + 1, y0 - 1, y1 + 1, zt, z1 + 1))
    # kapak için 2 ısıl somun kolonu
    pcs = [(x0 + 5.5, y0 + 5.5), (x1 - 5.5, y1 - 5.5)]
    for (x, y) in pcs:
        body = body.fuse(cyl(4.0, (x, y, 0.5), (0, 0, 1), zt - 0.5))
    cut = []
    for (x, y) in pcs:
        cut.append(cyl(INSERT_HOLE_D / 2, (x, y, zt - INSERT_DEPTH), (0, 0, 1), 10))
    # kasaya bağlantı: içeriden 4x M3
    for (y, z) in POD_PTS:
        cut.append(cyl(1.7, (x1 + 1, y, z), (-1, 0, 0), POD_WALL + 2))
    body = body.cut(comp(cut))
    lidp = (cq.Workplane("XY").box(x1 - x0, y1 - y0, 2.0, centered=False)
            .translate((x0, y0, zt)).edges("|Z").fillet(4).val())
    lidp = lidp.cut(comp([cyl(1.7, (x, y, zt - 1), (0, 0, 1), 4) for (x, y) in pcs]))
    return body.clean(), lidp.clean()


# ---------------------------------------------------------------- tekerlek
def make_rim():
    """Eksen +Z, iç yüz (gövdeye bakan, göbek tarafı) z=0."""
    w = WHEEL_W
    ring = cyl(RIM_D / 2, (0, 0, 0), (0, 0, 1), w).cut(
        cyl(RIM_D / 2 - 3.5, (0, 0, -1), (0, 0, 1), w + 2))
    fl1 = cyl(RIM_D / 2 + 2.5, (0, 0, 0), (0, 0, 1), 1.6).cut(
        cyl(RIM_D / 2 - 1, (0, 0, -1), (0, 0, 1), 4))
    fl2 = cyl(RIM_D / 2 + 2.5, (0, 0, w - 1.6), (0, 0, 1), 1.6).cut(
        cyl(RIM_D / 2 - 1, (0, 0, w - 3), (0, 0, 1), 4))
    hub = cyl(8.5, (0, 0, 0), (0, 0, 1), w)
    web = cyl(RIM_D / 2 - 2, (0, 0, w - 3), (0, 0, 1), 3)
    rim = ring.fuse(fl1).fuse(fl2).fuse(hub).fuse(web)
    for k in range(5):
        a = 2 * math.pi * k / 5
        sp = (cq.Workplane("XY").workplane(offset=11)
              .center((RIM_D / 4) * math.cos(a), (RIM_D / 4) * math.sin(a))
              .rect(RIM_D / 2 - 6, 5).extrude(w - 11).val()
              .rotate(V((RIM_D / 4) * math.cos(a), (RIM_D / 4) * math.sin(a), 0),
                      V((RIM_D / 4) * math.cos(a), (RIM_D / 4) * math.sin(a), 1),
                      math.degrees(a)))
        rim = rim.fuse(sp)
    cut = []
    # ağ diskinde hafifletme delikleri (kollar arası)
    for k in range(5):
        a = 2 * math.pi * (k + 0.5) / 5
        cut.append(cyl(9.0, (24 * math.cos(a), 24 * math.sin(a), w - 4), (0, 0, 1), 6))
    # D mil deliği (4 mm, düz yüz 0.5 mm) - boydan boya
    bore = cyl(SHAFT_D / 2 + 0.1, (0, 0, -1), (0, 0, 1), w + 2).cut(
        bx(-5, -(SHAFT_D / 2 - 0.4), -5, 5, -2, w + 3))
    cut.append(bore)
    # M3 sıkma vidası (düz yüze), z = 4.5, + kare somun yuvası (iç yüzden açık)
    cut.append(cyl(1.6, (0, 0, 4.5), (-1, 0, 0), 12))
    cut.append(bx(-6.2, -3.6, -3.0, 3.0, -1, 7.8))
    for c_ in cut:
        rim = rim.cut(c_)          # tek tek: üst üste binen kesiciler bileşikte bozuk yüzey bırakıyordu
    return rim.clean()


def make_tire():
    """TPU lastik: iç Ø RIM_D (flanşlar arası), dış Ø WHEEL_D (tırnaklar dahil)."""
    w = WHEEL_W - 3.4
    base_r = WHEEL_D / 2 - 2.5
    t = cyl(base_r, (0, 0, 1.7), (0, 0, 1), w).cut(
        cyl(RIM_D / 2 - 0.3, (0, 0, 0), (0, 0, 1), w + 4))
    lugs = []
    n = 18
    for k in range(n):
        a = 360.0 * k / n
        for half, off in ((0, 0.0), (1, 180.0 / n)):
            z0 = 1.7 + half * w / 2
            lug = bx(base_r - 0.5, WHEEL_D / 2, -2.5, 2.5, z0 + 0.8, z0 + w / 2 - 0.8)
            lugs.append(lug.rotate(V(0, 0, 0), V(0, 0, 1), a + off))
    for lg in lugs:
        t = t.fuse(lg)
    return t.clean()


# ---------------------------------------------------------------- dışa aktarma
def export(shape, name):
    cq.exporters.export(shape, os.path.join(OUT, name + ".stl"),
                        tolerance=0.05, angularTolerance=0.15)


if __name__ == "__main__":
    parts = {}
    print("kasa...");          parts["kasa"] = make_tub()
    print("kapak_opak...");    parts["kapak_opak"] = make_lid_opaque()
    print("kapak_seffaf...");  parts["kapak_seffaf"] = make_lid_acrylic()
    print("on_panel...");      parts["on_panel"] = make_front_panel()
    print("erzak...");         parts["erzak_bolmesi"], parts["erzak_kapagi"] = make_pod()
    print("jant...");          parts["jant"] = make_rim()
    print("lastik...");        parts["lastik"] = make_tire()
    for k, s in parts.items():
        export(s, k)
        bb = s.BoundingBox()
        print(f"{k:16s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f}  valid={s.isValid()}")
    # akrilik kesim dosyası
    sec = cq.Workplane("XY").add(parts["kapak_seffaf"]).section(H_TUB + LID / 2)
    cq.exporters.export(sec, os.path.join(OUT, "kapak_seffaf_akrilik_3mm.dxf"))
    # STEP montajı
    asm = cq.Assembly()
    for k in ("kasa", "kapak_opak", "on_panel", "erzak_bolmesi", "erzak_kapagi"):
        asm.add(parts[k], name=k)
    for sx in (-1, 1):
        for sy in (-1, 1):
            loc = cq.Location(V(sx * AXLE_X, sy * (W / 2 + WHEEL_GAP), AXLE_Z),
                              V(1, 0, 0), -90 * sy)
            asm.add(parts["jant"], name=f"jant_{sx}_{sy}", loc=loc)
            asm.add(parts["lastik"], name=f"lastik_{sx}_{sy}", loc=loc)
    asm.save(os.path.join(OUT, "robot_montaj.step"))
    print("ok")
