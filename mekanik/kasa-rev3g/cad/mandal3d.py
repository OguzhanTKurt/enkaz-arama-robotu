# -*- coding: utf-8 -*-
"""Ön mandallar ve arka menteşe: 3B parçalar ve kasa/kapak üzerindeki karşılıkları.
Ölçüler ve 2B süpürme kontrolü mandal.py'de. Mekanizma fikri: rvmanager, Thingiverse 5251983 (CC BY 4.0).
"""
import math
import numpy as np
import cadquery as cq
import mandal as M

V = cq.Vector


def bx(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def poly_to_solid(poly, x_of_u, y0, y1):
    """shapely (u,z) çokgeni -> XZ düzleminde çizilip y0..y1 arası uzatılmış katı."""
    poly = poly.simplify(0.02)
    pts = [(x_of_u(u), z) for (u, z) in list(poly.exterior.coords)[:-1]]
    wp = cq.Workplane("XZ", origin=(0, y0, 0)).polyline(pts).close()
    s = wp.extrude(-(y1 - y0)).val()       # XZ normali -Y: negatif uzatma +Y yönüne
    for hole in poly.interiors:
        hp = [(x_of_u(u), z) for (u, z) in list(hole.coords)[:-1]]
        s = s.cut(cq.Workplane("XZ", origin=(0, y0 - 1, 0)).polyline(hp).close().extrude(-(y1 - y0 + 2)).val())
    return s


def tear_y(x, z, r, y0, y1, up=(0, 1)):
    """y yönünde yatay delik, baskıda üste bakan 45° damla ucuyla (up: (ux, uz) baskıda yukarı yönü)."""
    c = cq.Solid.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))
    ux, uz = up
    # damla ucu: merkezden up yönünde r*sqrt2
    tip = (x + ux * r * math.sqrt(2), z + uz * r * math.sqrt(2))
    px, pz = -uz, ux
    a = (x + px * r / math.sqrt(2) + ux * r / math.sqrt(2), z + pz * r / math.sqrt(2) + uz * r / math.sqrt(2))
    b = (x - px * r / math.sqrt(2) + ux * r / math.sqrt(2), z - pz * r / math.sqrt(2) + uz * r / math.sqrt(2))
    tri = cq.Workplane("XZ", origin=(0, y0, 0)).polyline([(x, z), a, tip, b]).close().extrude(-(y1 - y0)).val()
    return c.fuse(tri)


P = M.profiles()


def main_solid(sh):
    """birleşik şekildeki en büyük katı (sıfır hacimli artıkları atar)"""
    sols = sh.Solids()
    return max(sols, key=lambda s: s.Volume()) if len(sols) > 1 else (sols[0] if sols else sh)


# ---------------------------------------------------------------- mandal: kasa ve kapak tarafı (vidalı)
# Kasada yalnız cep + 4 dişli delik; gövde kulağı ayrı "mandal tabanı" parçasında (4x M3x8 ile cebe vidalanır).
# Kapakta yalnız 2 delik + kanca yuvaları; kapak kulağı ayrı parça (2x M3x8, baş kapak üstünde).
REC = 4.7                 # mandal tabanı kalınlığı (cebin içinde, ön yüzü eski cep tabanı hizasında)
WB = 4.0                  # tabanın arkasındaki duvar (vida burada diş açar)
BASE_Z = (9.0, 32.0)
BASE_Y = 10.8
BASE_SCREWS = [(s * 7.5, z) for s in (-1, 1) for z in (12.5, 28.5)]   # (y, z)
CB_D, CB_H = 6.2, 2.8     # baş havşası
ARM_Z = (33.3, HT_ := 36.0)
BLK = (81.5, 89.5, 5.5, 30.0)       # kapak kulağının vida bloğu: x0, x1, |y|, z alt
LID_EAR_SCREWS = [(85.5, s * 2.8) for s in (-1, 1)]                     # (x, dy)


def pocket_floor_u():
    return M.POCKET_U - REC - 0.2


def tub_latch(tub, L, y0, IX, FLOOR, HT):
    tub = main_solid(tub)
    xu = lambda u: L / 2 + u
    uf = pocket_floor_u()
    tub = tub.fuse(bx(xu(uf) - WB, IX + 0.01, y0 - M.Y_POCKET - 3.0, y0 + M.Y_POCKET + 3.0, FLOOR - 0.01, HT))
    tub = tub.cut(bx(xu(uf), L / 2 + 3, y0 - M.Y_POCKET, y0 + M.Y_POCKET, M.POCKET_ZB, HT + 1))
    # kapak kulağı kolunun geçtiği yarık
    tub = tub.cut(bx(xu(uf) - WB - 1, xu(uf) + 0.5, y0 - 3.4, y0 + 3.4, ARM_Z[0] - 0.3, HT + 1))
    for (dy, z) in BASE_SCREWS:
        tub = tub.cut(tear_x(xu(uf) - WB - 3, xu(uf) + 0.1, y0 + dy, z, M.M3_TAP / 2))
    return tub


def tear_x(x0, x1, y, z, r):
    """x yönünde yatay delik, damla ucu yukarı."""
    c = cq.Solid.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))
    a = r / math.sqrt(2)
    tri = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline([(y, z), (y + a, z + a), (y, z + r * math.sqrt(2)), (y - a, z + a)]).close().extrude(x1 - x0).val()
    return c.fuse(tri)


def make_latch_base(L, y0):
    """gövde tarafı mandal tabanı (montaj konumunda)."""
    xu = lambda u: L / 2 + u
    uf = pocket_floor_u()
    base = bx(xu(uf), xu(M.POCKET_U), y0 - BASE_Y, y0 + BASE_Y, *BASE_Z)
    ear = poly_to_solid(P["govde_kulak"], xu, y0 - M.Y_EAR_TUB, y0 + M.Y_EAR_TUB)
    base = base.fuse(ear)
    base = base.cut(tear_y(xu(M.PT[0]), M.PT[1], M.M3_TAP / 2, y0 - 5, y0 + 5, up=(1, 0)))   # baskıda arka yüz tablada
    for (dy, z) in BASE_SCREWS:
        base = base.cut(tear_x(xu(uf) - 1, xu(M.POCKET_U) + 1, y0 + dy, z, M.M3_CLR / 2))
        base = base.cut(tear_x(xu(M.POCKET_U) - CB_H, xu(M.POCKET_U) + 1, y0 + dy, z, CB_D / 2))
    return base.clean()


def lid_latch(lid, L, y0, HT, H):
    lid = main_solid(lid)
    xu = lambda u: L / 2 + u
    for s in (-1, 1):   # kanca yuvaları
        ya, yb = sorted((y0 + s * (M.Y_HOOK[0] - 0.3), y0 + s * (M.Y_POCKET - 2.7)))
        lid = lid.cut(bx(xu(M.NOTCH_U), L / 2 + 3, ya, yb, HT - 6, H + 1))
    for (x, dy) in LID_EAR_SCREWS:
        lid = lid.cut(cq.Solid.makeCylinder(M.M3_CLR / 2, 10, V(x, y0 + dy, HT - 5), V(0, 0, 1)))
    return lid


def make_lid_ear(L, y0, HT):
    """kapak tarafı mandal kulağı (montaj konumunda): kulak + kol + vida bloğu."""
    xu = lambda u: L / 2 + u
    ear = poly_to_solid(P["kapak_kulak"], xu, y0 - M.Y_EAR_LID, y0 + M.Y_EAR_LID)
    arm = bx(BLK[0], xu(M.POCKET_U + 0.3) + 0.5, y0 - M.Y_EAR_LID, y0 + M.Y_EAR_LID, ARM_Z[0], HT)
    blk = bx(BLK[0], BLK[1], y0 - BLK[2], y0 + BLK[2], BLK[3], HT)
    e = ear.fuse(arm).fuse(blk).intersect(bx(0, 200, y0 - 20, y0 + 20, 0, HT))
    e = e.cut(tear_y(xu(M.B[0]), M.B[1], M.M3_TAP / 2, y0 - 5, y0 + 5, up=(0, -1)))
    for (x, dy) in LID_EAR_SCREWS:
        e = e.cut(cq.Solid.makeCylinder(M.M3_TAP / 2, 10, V(x, y0 + dy, BLK[3] - 1), V(0, 0, 1)))
    return e.clean()


def lid_lip_clear(y0):
    return (y0 - M.Y_POCKET - 3.5, y0 + M.Y_POCKET + 3.5)


# ---------------------------------------------------------------- mandal parçaları
def make_lever():
    xu = lambda u: u
    parts = [poly_to_solid(P["kol_sirt"], xu, -M.Y_HOOK[0], M.Y_HOOK[0])]
    for s in (-1, 1):
        y_a, y_b = sorted((s * M.Y_HOOK[0], s * M.Y_CHEEK[0]))
        parts.append(poly_to_solid(P["kol_kanca"], xu, y_a, y_b))
        y_a, y_b = sorted((s * M.Y_CHEEK[0], s * M.Y_CHEEK[1]))
        parts.append(poly_to_solid(P["kol_yanak"], xu, y_a, y_b))
    lev = parts[0]
    for p in parts[1:]:
        lev = lev.fuse(p)
    # PK deliği (yanaklarda boşluklu), baskıda sırt tablada: yukarı = -u
    lev = lev.cut(tear_y(M.PK[0], M.PK[1], M.M3_CLR / 2, -M.Y_LEVER - 1, M.Y_LEVER + 1, up=(-1, 0)))
    return lev.clean()


def make_link():
    xu = lambda u: u
    parts = [poly_to_solid(P["bag_blok"], xu, -M.Y_LINK[0], M.Y_LINK[0])]
    for s in (-1, 1):
        y_a, y_b = sorted((s * M.Y_LINK[0], s * M.Y_LINK[1]))
        parts.append(poly_to_solid(P["bag_plaka"], xu, y_a, y_b))
    ln = parts[0]
    for p in parts[1:]:
        ln = ln.fuse(p)
    d = (M.PT - M.PK) / np.linalg.norm(M.PT - M.PK)
    nrm = (d[1], -d[0])          # düz uzun kenara dik (baskıda yukarı)
    ln = ln.cut(tear_y(M.PT[0], M.PT[1], M.M3_CLR / 2, -7, 7, up=nrm))
    ln = ln.cut(tear_y(M.PK[0], M.PK[1], M.M3_TAP / 2, -7, 7, up=nrm))
    return ln.clean(), nrm


def make_sleeve():
    return (cq.Solid.makeCylinder(M.SLV_R, M.Y_SLV[1] - M.Y_SLV[0], V(0, 0, 0), V(0, 0, 1))
            .cut(cq.Solid.makeCylinder(M.SLV_RI, 10, V(0, 0, -1), V(0, 0, 1))))


# ---------------------------------------------------------------- arka menteşe (vidalı, iki yaprak)
# Gövde yaprağı arka duvarın dış yüzüne 3x M3x8, kapak yaprağı kapağın üstüne 2x M3x12 ile vidalanır.
# Eksen duvarın dışında, kapak üstü hizasında.
HR, HCLR = 3.6, 4.0
HINGE_Y = (-53.5, 53.5)
SEG_T, SEG_L, GAP = 5.3, 8.0, 0.3
LEAF_T = 2.5
HX_OUT = 3.9                      # eksen, duvar dış yüzünün 3,9 arkasında
LUG_A, LUG_R = (175.0, 185.0), 5.5   # kapak yaprağında durdurucu (~100°'de gövde yaprağına dayanır)
TUB_LEAF_Y, TUB_LEAF_Z = 15.5, (17.0, None)
TUB_LEAF_SCREWS = [(-13.0, 28.0), (13.0, 28.0), (0.0, 21.0)]          # (dy, z)
LID_LEAF_X0, LID_LEAF_Y = -93.0, 9.0
LID_LEAF_SCREWS = [(-100.0, s * 5.5) for s in (-1, 1)]               # (x, dy)
LID_REAR_TRIM = 0.3


def hinge_axis(L, H):
    return (-L / 2 - HX_OUT, H)


def _cyl_y(x, z, r, y0, y1):
    return cq.Solid.makeCylinder(r, y1 - y0, V(x, y0, z), V(0, 1, 0))


def hinge_bands(y0):
    a = (y0 - SEG_L / 2 - GAP - SEG_T, y0 - SEG_L / 2 - GAP)
    b = (y0 + SEG_L / 2 + GAP, y0 + SEG_L / 2 + GAP + SEG_T)
    c = (y0 - SEG_L / 2, y0 + SEG_L / 2)
    return a, c, b


def make_tub_leaf(L, H, y0):
    xa, za = hinge_axis(L, H)
    a, c, b = hinge_bands(y0)
    x0, x1 = -L / 2 - LEAF_T, -L / 2
    leaf = bx(x0, x1, y0 - TUB_LEAF_Y, y0 + TUB_LEAF_Y, TUB_LEAF_Z[0], za - HCLR)
    for (ya, yb), tapped in ((a, False), (b, True)):
        leaf = leaf.fuse(bx(x0, x1 - 0.3, ya, yb, za - HCLR - 0.1, za))
        k = tear_y(xa, za, HR, ya, yb, up=(0, -1))
        k = k.fuse(cq.Workplane("XZ", origin=(0, ya, 0)).polyline([(xa, za), (xa + HR, za), (x1 - 0.3, za - HCLR - 0.1), (x0, za - HCLR - 0.1), (x0, za - HR * 0.7071 - (x0 - xa + HR * 0.7071)), (xa - HR * 0.7071, za - HR * 0.7071)]).close().extrude(-(yb - ya)).val())   # dış alt yüz 45° (dik basılır)
        leaf = leaf.fuse(k)
    # kapak topuzu bandında süpürme boşluğu
    leaf = leaf.cut(_cyl_y(xa, za, HCLR, c[0] - GAP, c[1] + GAP))
    leaf = leaf.cut(tear_y(xa, za, M.M3_CLR / 2, a[0] - 0.1, a[1] + 0.1, up=(0, 1)))
    leaf = leaf.cut(tear_y(xa, za, 3.0, a[0] - 0.1, a[0] + 2.0, up=(0, 1)))        # baş havşası
    leaf = leaf.cut(tear_y(xa, za, M.M3_TAP / 2, b[0] - 0.1, b[1] + 0.1, up=(0, 1)))
    for (dy, z) in TUB_LEAF_SCREWS:
        leaf = leaf.cut(tear_x(x0 - 1, x1 + 1, y0 + dy, z, M.M3_CLR / 2))
    return leaf.clean()


def tub_hinge(tub, L, H, HT):
    tub = main_solid(tub)
    for y0 in HINGE_Y:
        for (dy, z) in TUB_LEAF_SCREWS:
            boss = cq.Solid.makeCylinder(3.5, 5.5, V(-L / 2 + 2.0, y0 + dy, z), V(1, 0, 0))
            a = 3.5 / math.sqrt(2)                       # alt yüz 45° damla (baskıda desteksiz)
            boss = boss.fuse(cq.Workplane("YZ", origin=(-L / 2 + 2.0, 0, 0)).polyline(
                [(y0 + dy, z), (y0 + dy + a, z - a), (y0 + dy, z - 3.5 * math.sqrt(2)), (y0 + dy - a, z - a)]).close().extrude(5.5).val())
            tub = tub.fuse(boss)
            tub = tub.cut(tear_x(-L / 2 - 1, -L / 2 + 7.0, y0 + dy, z, M.M3_TAP / 2))
    return tub


def make_lid_leaf(L, H, y0):
    xa, za = hinge_axis(L, H)
    a, c, b = hinge_bands(y0)
    top = za + HR
    leaf = bx(xa + HCLR + 0.4, LID_LEAF_X0, y0 - LID_LEAF_Y, y0 + LID_LEAF_Y, H, top)
    leaf = leaf.fuse(bx(xa, LID_LEAF_X0, c[0], c[1], H, top))
    leaf = leaf.fuse(_cyl_y(xa, za, HR, c[0], c[1]))
    a0, a1 = (math.radians(t) for t in LUG_A)
    pts = [(xa + HR * 0.9 * math.cos(a0), za + HR * 0.9 * math.sin(a0)),
           (xa + LUG_R * math.cos(a0), za + LUG_R * math.sin(a0)),
           (xa + LUG_R * math.cos(a1), za + LUG_R * math.sin(a1)),
           (xa + LUG_R * math.cos(a1), top), (xa, top)]
    lug = cq.Workplane("XZ", origin=(0, c[0], 0)).polyline(pts).close().extrude(-(c[1] - c[0])).val()
    leaf = leaf.fuse(lug)
    leaf = leaf.cut(tear_y(xa, za, M.M3_CLR / 2, c[0] - 0.1, c[1] + 0.1, up=(0, -1)))
    for (x, dy) in LID_LEAF_SCREWS:
        leaf = leaf.cut(cq.Solid.makeCylinder(M.M3_CLR / 2, 10, V(x, y0 + dy, H - 1), V(0, 0, 1)))
    return leaf.clean()


def lid_hinge(lid, L, H, HT):
    lid = main_solid(lid)
    lid = lid.cut(bx(-L / 2 - 1, -L / 2 + LID_REAR_TRIM, -200, 200, HT - 8, H + 1))
    for y0 in HINGE_Y:
        for (x, dy) in LID_LEAF_SCREWS:
            lid = lid.fuse(cq.Solid.makeCylinder(3.5, 6.0, V(x, y0 + dy, HT - 6.0), V(0, 0, 1)))
            lid = lid.cut(cq.Solid.makeCylinder(M.M3_CLR / 2, 4, V(x, y0 + dy, HT - 0.5), V(0, 0, 1)))
            lid = lid.cut(cq.Solid.makeCylinder(M.M3_TAP / 2, 7, V(x, y0 + dy, HT - 6.5), V(0, 0, 1)))
    return lid
