# Mandal parçalarını baskı yönünde STL olarak verir.
import math, os, sys
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cadquery as cq
import mandal as M, mandal3d as MD
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
V = cq.Vector


def to_bed(s):
    bb = s.BoundingBox()
    return s.translate(V(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def exp(s, name):
    cq.exporters.export(s, os.path.join(OUT, name + ".stl"), tolerance=0.02, angularTolerance=0.1)
    bb = s.BoundingBox()
    print(f"{name:18s} {bb.xlen:5.1f} x {bb.ylen:5.1f} x {bb.zlen:5.1f}  {s.Volume()/1000*1.24:.1f} g dolu  valid={s.isValid()} solids={len(s.Solids())}")


if __name__ == "__main__":
    lev = MD.make_lever()
    exp(to_bed(lev.rotate(V(0, 0, 0), V(0, 1, 0), 90)), "mandal_kol")          # sırt tablada (-u yukarı)
    ln, nrm = MD.make_link()
    ang = math.degrees(math.atan2(-nrm[0], nrm[1]))                             # nrm (u,z) -> +z
    exp(to_bed(ln.rotate(V(0, 0, 0), V(0, 1, 0), ang)), "mandal_baglanti")
    exp(to_bed(MD.make_sleeve()), "mandal_kilif")
    import kasa3_cad as K
    y = K.LATCH_Y[1]; h = MD.HINGE_Y[1]
    exp(to_bed(MD.make_latch_base(K.L, y).rotate(V(0, 0, 0), V(0, 1, 0), -90)), "mandal_tabani")   # arka yüz tablada (+u yukarı)
    exp(to_bed(MD.make_lid_ear(K.L, y, K.HT).rotate(V(0, 0, 0), V(1, 0, 0), 180)), "kapak_kulagi")  # kapağa değen yüz tablada
    exp(to_bed(MD.make_tub_leaf(K.L, K.H, h)), "mentese_govde_yapragi")                          # dik, kullanıldığı gibi
    exp(to_bed(MD.make_lid_leaf(K.L, K.H, h).rotate(V(0, 0, 0), V(1, 0, 0), 180)), "mentese_kapak_yapragi")
