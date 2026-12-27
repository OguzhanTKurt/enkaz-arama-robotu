# -*- coding: utf-8 -*-
"""
Kapak rev3g "derin": basılı rev3g kasaya, menteşe ve mandal parçalarına birebir oturan, içi 4 mm daha yüksek ve daha rijit kapak.
(Oğuzhan 27 Ara: "Kapağın kalın halini yap", "3 milim 5 milim derinlik ver", "Oturduğu yerler birebir aynı olsun".)

Değişmeyenler (rev3g make_lid ile aynı kod/ölçü): dış çevre 214 x 210 ve köşe R6, kasaya oturan alt yüz z = HT,
dudak (z HT-2,5..HT+0,5, aynı boşluklar), arka menteşe: kapak yaprağı z = H yüzüne oturur, vidalar ve kapak altındaki
burçlar aynı; ön mandal: kapak kulağı kapağın alt yüzüne (z = HT) oturur, kanca yuvaları aynı yerde, M3x8 başı yine z = H'de.

Değişenler: üst yüz H -> H + 4,4 (RAISE 4 + üst plaka 2,4). Kapağın içi dudak çizgisinin içinde 4 mm yukarı açıldı.
Kenarda 5,4 mm kalın, 6,4 mm yüksek çerçeve + 2,4 mm üst plaka + kaburgalar (2,5 mm) -> sığ kutu, düz levhadan çok daha rijit.
Menteşe yaprağının oturduğu yer ve kulak vidaları üstten cep (yaprak ve vida başı eski yükseklikte kalır).
Fan ve hoparlör kapağın altına asılı: 4 mm yukarı çıkar.
Baskı: üst yüz tablada (düz), destek yok.
"""
import sys
sys.argv = [sys.argv[0]]
import cadquery as cq
import kasa3_cad as K
import mandal3d as MD
import mandal as M
from robot_cad import bx, cyl, comp, rrect, hex_grid

L, W, IX, IY, HT, H, T, R_OUT = K.L, K.W, K.IX, K.IY, K.HT, K.H, K.T, K.R_OUT
RAISE, TOP = 4.0, 2.4
ZC = HT + RAISE            # yeni iç tavan (eskiden HT)
ZT = ZC + TOP              # yeni üst yüz (eskiden H)
RIB_H = 2.5
V = cq.Vector


def make_lid_derin():
    lid = rrect(0, 0, L, W, R_OUT, HT, ZT)
    # iç boşluk: dudağın iç çizgisinde, 4 mm yukarı. Menteşe burçları (arka şerit) ve mandal kulakları (ön köşeler) altında eski tavan (HT) kalır
    cav = rrect(0, 0, 2 * IX - 4.8, 2 * IY - 4.8, 0.6, HT - 0.01, ZC)
    for y0 in MD.HINGE_Y:
        cav = cav.cut(bx(-IX - 1, MD.LID_LEAF_X0 + 2.0, y0 - 10.5, y0 + 10.5, HT - 1, ZC + 1))   # arka: menteşe burçları + yaprak cebinin altı
    for y in K.LATCH_Y:
        ya, yb = MD.lid_lip_clear(y)
        cav = cav.cut(bx(MD.BLK[0] - 1.5, IX + 1, ya, yb, HT - 1, ZC + 1))               # ön: kapak kulağı vida bloğu ve kolu
    lid = lid.cut(cav)
    # dudak (make_lid ile birebir)
    lip_o = rrect(0, 0, 2 * IX - 0.8, 2 * IY - 0.8, R_OUT - T - 0.4, HT - 2.5, HT + 0.5)
    lip_i = rrect(0, 0, 2 * IX - 4.8, 2 * IY - 4.8, 0.6, HT - 3.5, HT + 1)
    lip = lip_o.cut(lip_i)
    lip = lip.cut(bx(IX - 6, IX + 1, K.LED_Y - K.LED_D / 2 - 1.5, K.LED_Y + K.LED_D / 2 + 1.5, HT - 4, HT + 0.2))
    lip = lip.cut(bx(IX - K.SW_CUP - 2, IX + 1, K.SW_Y - 17.5, K.SW_Y + 17.5, HT - 4, HT + 0.2))
    for y in K.LATCH_Y:
        ya, yb = MD.lid_lip_clear(y)
        lip = lip.cut(bx(IX - 13.5, IX + 1, ya, yb, HT - 4, HT + 0.2))
    lip = lip.cut(bx(-IX - 1, -IX + 6, -IY - 1, IY + 1, HT - 4, HT + 0.2))
    lid = lid.fuse(lip)
    # hoparlör halkası: yeni tavana asılı (4 mm yukarıda)
    ring = cyl(K.SPK_D / 2 + 2.0, (K.SPK[0], K.SPK[1], ZC - 4), (0, 0, 1), 4.2).cut(cyl(K.SPK_D / 2 + 0.3, (K.SPK[0], K.SPK[1], ZC - 5), (0, 0, 1), 6))
    lid = lid.fuse(ring)
    # kaburgalar (eski yerlerinde, yeni tavanın altında)
    ribs = [bx(-IX + 2.4, 79, y - 0.8, y + 0.8, ZC - RIB_H, ZC + 0.1) for y in (-80.0, -45.0, 55.0, 85.0)]
    ribs += [bx(x - 0.8, x + 0.8, -IY + 2.4, IY - 2.4, ZC - RIB_H, ZC + 0.1) for x in (-85.0, -50.0, 50.0)]
    for r_ in ribs:
        lid = lid.fuse(r_)
    # ön mandal: kanca yuvaları ve kulak vidaları (MD.lid_latch ile aynı yerler) + yüksek kapakta yukarı uzatma ve vida başı cebi
    for y in K.LATCH_Y:
        lid = MD.lid_latch(lid, L, y, HT, H)
        for s in (-1, 1):
            ya, yb = sorted((y + s * (M.Y_HOOK[0] - 0.3), y + s * (M.Y_POCKET - 2.7)))
            lid = lid.cut(bx(L / 2 + M.NOTCH_U, L / 2 + 3, ya, yb, H, ZT + 1))
        for (x, dy) in MD.LID_EAR_SCREWS:
            lid = lid.cut(cyl(M.M3_CLR / 2, (x, y + dy, HT - 5), (0, 0, 1), ZT - HT + 6))
            lid = lid.cut(cyl(3.3, (x, y + dy, H), (0, 0, 1), ZT - H + 1))               # M3x8 başı eskisi gibi z = H'de
    # arka menteşe (MD.lid_hinge ile aynı) + yaprağın oturduğu cep (yaprak eskisi gibi z = H yüzünde)
    lid = MD.lid_hinge(lid, L, H, HT)
    lid = lid.cut(bx(-L / 2 - 1, -L / 2 + MD.LID_REAR_TRIM, -200, 200, H, ZT + 1))
    for y0 in MD.HINGE_Y:
        lid = lid.cut(bx(-L / 2 - 1, MD.LID_LEAF_X0 + 0.5, y0 - MD.LID_LEAF_Y - 0.5, y0 + MD.LID_LEAF_Y + 0.5, H, ZT + 1))
    # fanlar ve hoparlör: ızgara + fan vida delikleri (eski yerler, yeni kalınlıktan geçer)
    cut = []
    for (fx, fy) in (K.FAN1, K.FAN2):
        for sx in (-1, 1):
            for sy in (-1, 1):
                cut.append(cyl(1.7, (fx + sx * K.FAN_SP / 2, fy + sy * K.FAN_SP / 2, ZC - 4), (0, 0, 1), TOP + 6))
        for (x, y) in hex_grid(fx, fy, 12.5, 4.2):
            cut.append(cyl(1.6, (x, y, ZC - 4), (0, 0, 1), TOP + 6))
    for (x, y) in hex_grid(K.SPK[0], K.SPK[1], 16.0, 4.0):
        cut.append(cyl(1.4, (x, y, ZC - 4), (0, 0, 1), TOP + 6))
    lid = lid.cut(comp(cut))
    return MD.main_solid(lid).clean()


if __name__ == "__main__":
    import os
    lid = make_lid_derin()
    bb = lid.BoundingBox()
    print(f"kapak derin {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f}  z {bb.zmin:.1f}..{bb.zmax:.1f}  valid={lid.isValid()} solids={len(lid.Solids())} hacim {lid.Volume()/1000:.1f} cm3")
    cq.exporters.export(lid, os.path.join(K.OUT, "kapak_derin_yerinde.stl"), tolerance=0.05, angularTolerance=0.15)
    flip = lid.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    flip = flip.translate(V(0, 0, -flip.BoundingBox().zmin))
    cq.exporters.export(flip, os.path.join(K.OUT, "kapak_rev3g_derin.stl"), tolerance=0.05, angularTolerance=0.15)
