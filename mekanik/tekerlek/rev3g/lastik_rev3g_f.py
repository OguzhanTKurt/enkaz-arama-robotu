# Lastik f (TPU): jant_rev3g_e'nin iki yan kenarı arasına tam sığacak en ve iç kenarlarında 45° pah.
# Eski lastik (15,4 eninde, düz iç) oturma yüzünde yalnız 14,4 mm yer buluyordu: iç kenardaki 45° koni
# ve dış kenar arasında 1 mm fazla kalıp dış kenarın üstüne (Ø128) çıkıyor, lastik dışa açılıyordu.
import os, cadquery as cq
import jant_rev3g_e as J
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
V = cq.Vector
R_DIS = 65.5                      # Ø131, eskisiyle aynı (aks 134, 3 mm boşluk)
R_ICI = J.R_OTURMA - 0.3          # Ø125: 0,3 mm gerilerek oturur (eskisiyle aynı sıkılık)
ARA = (J.Z_DIS - J.FL_T) - (J.Z_JANT + J.FL_T)   # iki yan kenar arası (r 64 üstü) = 15,6
EN = ARA - 0.4                    # 15,2: her iki yanda 0,2 pay
PAH = 1.6                         # iç kenar pahı (koni 1,2 + pay); iki yanda aynı, ters takılamaz

def lastik():
    prof = (cq.Workplane("XZ").polyline([(R_ICI + PAH, 0), (R_DIS, 0), (R_DIS, EN), (R_ICI + PAH, EN),
             (R_ICI, EN - PAH), (R_ICI, PAH)]).close().revolve(360, (0, 0, 0), (0, 1, 0)).val())
    n = 30
    for k in range(n):                                       # 1 mm derin enine yiv (eskisiyle aynı)
        g = cq.Workplane("XY").box(1.2, 2.4, EN + 2, centered=(False, True, False)).val().translate(V(R_DIS - 1.0, 0, -1))
        prof = prof.cut(g.rotate(V(0, 0, 0), V(0, 0, 1), 360.0 * k / n))
    return prof.clean()

if __name__ == "__main__":
    s = lastik(); bb = s.BoundingBox()
    print(f"ARA {ARA:.2f} EN {EN:.2f}  {bb.xlen:.2f} x {bb.ylen:.2f} x {bb.zlen:.2f}  hacim {s.Volume()/1000:.2f} cm3 valid={s.isValid()} solids={len(s.Solids())}")
    cq.exporters.export(cq.Workplane().add(s), os.path.join(OUT, "lastik_tpu_rev3g_f.stl"), tolerance=0.02, angularTolerance=0.1)
