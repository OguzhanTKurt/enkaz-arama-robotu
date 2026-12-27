import sys; sys.argv = [sys.argv[0]]
import cadquery as cq, kasa3_cad as K, mandal3d as MD, kapak_derin as KD
from robot_cad import bx, rrect
old = K.make_lid(); new = KD.make_lid_derin()
HT, H, IX, IY = K.HT, K.H, K.IX, K.IY
# 1) kasaya oturan kısım: z < HT bölgesi, dudak iç çizgisinin dışı + menteşe burçları + mandal köşeleri
S = bx(-200, 200, -200, 200, HT - 10, HT).cut(rrect(0, 0, 2 * IX - 4.8, 2 * IY - 4.8, 0.6, HT - 11, HT + 1))
for y0 in MD.HINGE_Y: S = S.fuse(bx(-IX - 1, -95.0, y0 - 10, y0 + 10, HT - 10, HT))
for y in K.LATCH_Y:
    ya, yb = MD.lid_lip_clear(y); S = S.fuse(bx(IX - 14, IX + 1, ya, yb, HT - 10, HT))
A, B = old.intersect(S), new.intersect(S)
print(f"oturma bölgesi: eski {A.Volume():.1f} mm3, yeni {B.Volume():.1f} mm3, eski-yeni {A.cut(B).Volume():.3f}, yeni-eski {B.cut(A).Volume():.3f}")
# 2) alt yüz z = HT (kasa üst kenarına basan yüz): ince dilim
D = bx(-200, 200, -200, 200, HT - 0.05, HT + 0.05).cut(rrect(0, 0, 2 * IX - 0.8, 2 * IY - 0.8, 2.6, HT - 1, HT + 1))
print(f"kenar alt yüz dilimi: eski {old.intersect(D).Volume():.2f}, yeni {new.intersect(D).Volume():.2f}, fark {old.intersect(D).cut(new).Volume():.3f}/{new.intersect(D).cut(old).Volume():.3f}")
# 3) parçalarla: menteşe kapak yaprağı ve kapak kulakları kapakla çakışmasın, değsin
for y0 in MD.HINGE_Y:
    lf = MD.make_lid_leaf(K.L, K.H, y0)
    print(f"menteşe kapak yaprağı {y0:+.1f}: kesişim yeni {lf.intersect(new).Volume():.3f} (eski {lf.intersect(old).Volume():.3f}); altına 0,1 mm dilimde temas yeni {lf.translate(cq.Vector(0,0,-0.1)).intersect(new).Volume():.2f} eski {lf.translate(cq.Vector(0,0,-0.1)).intersect(old).Volume():.2f}")
for y in K.LATCH_Y:
    e = MD.make_lid_ear(K.L, y, K.HT)
    print(f"kapak kulağı {y:+.0f}: kesişim yeni {e.intersect(new).Volume():.3f} (eski {e.intersect(old).Volume():.3f}); 0,1 mm yukarıda temas yeni {e.translate(cq.Vector(0,0,0.1)).intersect(new).Volume():.2f} eski {e.translate(cq.Vector(0,0,0.1)).intersect(old).Volume():.2f}")
d = A.cut(B)
for so in d.Solids():
    bb = so.BoundingBox(); print(f"  eskide olup yenide olmayan: x {bb.xmin:.1f}..{bb.xmax:.1f} y {bb.ymin:.1f}..{bb.ymax:.1f} z {bb.zmin:.1f}..{bb.zmax:.1f} {so.Volume():.1f} mm3")
