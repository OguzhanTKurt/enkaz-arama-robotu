# Gerçek şekillerle 3B çakışma kontrolü: her parça gövde ve kapağa karşı, bilerek temaslar adıyla.
import sys, math; sys.argv = [sys.argv[0]]
import kasa3_cad as K, cadquery as cq
from robot_cad import cyl, cone, bx
K.SLOTS.clear()
import kapak_derin as KD
tub, lid = K.make_tub(), KD.make_lid_derin()
# kelepçe yuvası geçiş testi: yuvanın içi ve üstü (taban üstünden 6 mm) boş olmalı
print(f"{len(K.SLOTS)} kelepçe yuvası test ediliyor")
for (x, y, w, h) in K.SLOTS:
    col = bx(x - w / 2 + 0.3, x + w / 2 - 0.3, y - h / 2 + 0.3, y + h / 2 - 0.3, -0.5, K.FLOOR + 6)
    v = tub.intersect(col).Volume()
    if v > 1.0: print(f"YUVA KAPALI: ({x:.1f}, {y:.1f}) {w}x{h}: {v:.1f} mm3 dolu")
P = {}
SCREW_L = 8.0   # M3x8 havşa (DIN 7991), boy başı da kapsar
for sx in (-1, 1):
    for sy in (-1, 1):
        ax = sx * K.AX; yw = sy * K.IY; d = (0, -sy, 0)
        nm = f"{'ön' if sx > 0 else 'arka'} {'sol' if sy > 0 else 'sağ'}"
        P[f"motor {nm} redüktör"] = cyl(K.GB_D / 2, (ax, yw, K.AXZ), d, K.GB_LEN)
        P[f"motor {nm} gövde+uçlar"] = cyl(K.MOT_D / 2, (ax, yw - sy * K.GB_LEN, K.AXZ), d, K.MOT_LEN + 3)
        P[f"motor {nm} mil"] = cyl(2.0, (ax, sy * (K.W / 2 + 14), K.AXZ), d, 14 + K.T)
        for s2 in (-1, 1):
            sp = K.MOT_HOLE_SP or 17.0
            p = (ax + s2 * sp / 2, sy * K.W / 2, K.AXZ)
            ph = (p[0], sy * (K.W / 2 + 2.4), p[2])
            P[f"vida {nm} {'+' if s2 > 0 else '-'}"] = cyl(1.5, p, d, SCREW_L).fuse(cyl(2.8, ph, d, 2.4))   # yuvarlak baş Ø5,6x2,4
        y0 = sy * (K.W / 2 + K.TS.GAP)
        P[f"tekerlek {nm}"] = cyl(K.TS.WD / 2, (ax, y0, K.AXZ), (0, sy, 0), K.TS.WW).cut(cyl(13.0, (ax, y0 - sy, K.AXZ), (0, sy, 0), 2.5).cut(cyl(5.0, (ax, y0 - 2 * sy, K.AXZ), (0, sy, 0), 5)))
SWD = K.TS.SW_DEPTH  # anahtar panel arkası derinliği, ÖLÇÜLECEK
P["anahtar gövdesi Ø20 (+kablo)"] = cyl(9.9, (K.IX - K.SW_CUP, K.SW_Y, K.AXZ), (-1, 0, 0), SWD)
P["anahtar kapağı/düğmesi (kap içinde)"] = cyl(12.0, (K.IX - K.SW_CUP + 3.01, K.SW_Y, K.AXZ), (1, 0, 0), 9.5)
up = K.AXZ + 6.25
P["kamera kartı (oluğa giren)"] = bx(K.CAM_BX0 + 0.05, K.CAM_BX0 + 1.0, -12.5, 12.5, K.CAM_BOT + 0.05, K.CAM_TOP)
P["kamera arka bileşen+konnektör"] = bx(K.CAM_BX0 - 5.0, K.CAM_BX0, -10.6, 10.6, K.CAM_BOT, K.CAM_TOP)
P["kamera objektifi"] = bx(K.CAM_BX0 + 1.0, K.IX - 0.2, -4.25, 4.25, K.AXZ - 2.4 - 4.25, K.AXZ - 2.4 + 4.25)
P["kamera kilit kelepçesi"] = bx(K.CAM_BX0 - 0.6, K.CAM_BX0 + 1.6, -15, 15, K.CAM_TOP + 0.9, K.CAM_TOP + 2.3)
P["LED kartı Ø31 (+arka bileşen 4 mm)"] = cyl(15.5, (K.IX - 1.0, K.LED_Y, K.AXZ), (-1, 0, 0), 1.6).fuse(cyl(9, (K.IX - 2.6, K.LED_Y, K.AXZ), (-1, 0, 0), 4))
P["LED kartı ön yüz dirençleri (0,6)"] = cyl(15.5, (K.IX - 0.4, K.LED_Y, K.AXZ), (-1, 0, 0), 0.6).cut(cyl(12.0, (K.IX, K.LED_Y, K.AXZ), (-1, 0, 0), 1))
for dy in (-12, 12):
    yy = K.LED_Y + dy
    P[f"LED vida {dy:+}"] = cyl(1.5, (K.L / 2, yy, K.AXZ), (-1, 0, 0), 8).fuse(cyl(2.8, (K.L / 2 + 2.4, yy, K.AXZ), (-1, 0, 0), 2.4))
    P[f"LED somun {dy:+}"] = cyl(3.2, (K.IX - 2.6, yy, K.AXZ), (-1, 0, 0), 2.4)
P["XT60 dişi gövde"] = bx(20.0, 36.0, K.XY0C - 7.9, K.XY0C + 7.9, K.FLOOR, K.FLOOR + 8.1)
P["XT60 telleri"] = bx(36.0, 46.0, K.XY0C - 5, K.XY0C + 5, K.FLOOR + 3.5, K.FLOOR + 7.5)
P["hoparlör Ø40x18"] = cyl(20, (K.SPK[0], K.SPK[1], K.HT - 0.01), (0, 0, -1), 18)
for n in ("Fan 1 (kapakta, Pi üstü)", "Fan 2 (kapakta, XL4015 üstü)"):
    b = K.B[n]; P[n.split(" (")[0]] = bx(b[0], b[1], b[2], b[3], b[4], b[5] - 0.01)
# kartlar ve fişler (kutu) de gövde/kapağa karşı
for n, b in K.B.items():
    if n.startswith(("Motor", "Fan", "Kamera", "LED kartı", "Anahtar", "Hoparlör", "Pertinaks altı", "XT60")): continue
    P[n.splitlines()[0]] = bx(b[0] + .05, b[1] - .05, b[2] + .05, b[3] - .05, b[4] + .05, b[5] - .05)
print(f"{len(P)} parça kontrol ediliyor")
hits = []
for n, s in P.items():
    for pn, part in (("gövde", tub), ("kapak", lid)):
        v = part.intersect(s).Volume()
        if v > 0.05: hits.append((n, pn, v))
for h in hits: print(f"TEMAS/ÇAKIŞMA: {h[0]} <-> {h[1]}: {h[2]:.1f} mm3")
# parça-parça (kartlar hariç kutular taslak.py'de): motor/vida/tekerlek/anahtar/kamera/fan birbirine
names = [n for n in P if not n.startswith(tuple(K.B.keys()))]
keys = list(P)
for i in range(len(keys)):
    for j in range(i + 1, len(keys)):
        a, b = keys[i], keys[j]
        if a.split()[0:3] == b.split()[0:3] and a.startswith("motor"): continue
        bb1, bb2 = P[a].BoundingBox(), P[b].BoundingBox()
        if bb1.xmax < bb2.xmin or bb2.xmax < bb1.xmin or bb1.ymax < bb2.ymin or bb2.ymax < bb1.ymin or bb1.zmax < bb2.zmin or bb2.zmax < bb1.zmin: continue
        v = P[a].intersect(P[b]).Volume()
        if v > 0.05: print(f"PARÇA-PARÇA: {a} <-> {b}: {v:.1f} mm3")
print(f"kapalı kapak <-> gövde: {lid.intersect(tub).Volume():.2f} mm3")
# kapak dudağı ile motor üstü
print("motor üstü z =", K.AXZ + K.GB_D / 2, " kapak dudağı alt z =", K.HT - 2.5)
# vidanın redüktöre giren boyu
print("vida redüktöre giren:", SCREW_L - K.T, "mm (sınır 6); mil tekerleğe giren:", 12.0 - K.T - K.TS.GAP, "mm")
# vidalı mandal/menteşe parçaları takılı hâlde
import mandal3d as MD, mandal as MM
tubA, lidA = tub, lid
fixed = {}
for y in K.LATCH_Y:
    fixed[f"mandal tabanı {y:+.0f}"] = ("t", MD.make_latch_base(K.L, y))
    fixed[f"kapak kulağı {y:+.0f}"] = ("l", MD.make_lid_ear(K.L, y, K.HT))
for y in MD.HINGE_Y:
    fixed[f"gövde yaprağı {y:+.0f}"] = ("t", MD.make_tub_leaf(K.L, K.H, y))
    fixed[f"kapak yaprağı {y:+.0f}"] = ("l", MD.make_lid_leaf(K.L, K.H, y))
for n, (w, p) in fixed.items():
    other = lid if w == "t" else tub
    own = tub if w == "t" else lid
    print(f"VİDALI {n}: kendi gövdesiyle {p.intersect(own).Volume():.2f}, karşısıyla {p.intersect(other).Volume():.2f} mm3")
    if w == "t": tubA = tubA.fuse(p)
    else: lidA = lidA.fuse(p)
fk = list(fixed)
for i_ in range(len(fk)):
    for j_ in range(i_ + 1, len(fk)):
        v = fixed[fk[i_]][1].intersect(fixed[fk[j_]][1]).Volume()
        if v > 0.01: print(f"VİDALI {fk[i_]} <-> {fk[j_]}: {v:.2f} mm3")
for n, (w, p) in fixed.items():
    for pn, pp in P.items():
        v = p.intersect(pp).Volume()
        if v > 0.01: print(f"VİDALI {n} <-> {pn}: {v:.2f} mm3")
print(f"kapalı kapak (parçalarla) <-> gövde (parçalarla): {lidA.intersect(tubA).Volume():.2f} mm3")
xa, za = MD.hinge_axis(K.L, K.H)
piv = cq.Vector(xa, 0, za)
for ang in (1, 2, 5, 10, 20, 30, 45, 60, 75, 90, 95, 100, 105, 110):
    r = lidA.rotate(piv, piv + cq.Vector(0, 1, 0), -ang)
    v = r.intersect(tubA).Volume()
    print(f"kapak {ang:3d}° açıkken gövdeyle kesişim: {v:.1f} mm3")
lev = MD.make_lever(); lnk, _ = MD.make_link(); slv = MD.make_sleeve()
mp = {}
for y in K.LATCH_Y:
    mp[f"kol {y:+.0f}"] = lev.translate(cq.Vector(K.L / 2, y, 0))
    mp[f"bağlantı {y:+.0f}"] = lnk.translate(cq.Vector(K.L / 2, y, 0))
    for s_ in (-1, 1):
        z0 = MM.Y_SLV[0] if s_ > 0 else -MM.Y_SLV[1]
        mp[f"kılıf {y:+.0f} {s_:+d}"] = slv.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -90).translate(cq.Vector(K.L / 2 + MM.B[0], y + z0, MM.B[1]))
for n, p in mp.items():
    print(f"MANDAL {n} <-> gövde: {p.intersect(tubA).Volume():.2f}  kapak: {p.intersect(lidA).Volume():.2f} mm3")
ks = list(mp)
for i_ in range(len(ks)):
    for j_ in range(i_ + 1, len(ks)):
        v = mp[ks[i_]].intersect(mp[ks[j_]]).Volume()
        if v > 0.01: print(f"MANDAL {ks[i_]} <-> {ks[j_]}: {v:.2f} mm3")
for n, p in mp.items():
    for pn, pp in P.items():
        v = p.intersect(pp).Volume()
        if v > 0.01: print(f"MANDAL {n} <-> {pn}: {v:.2f} mm3")
