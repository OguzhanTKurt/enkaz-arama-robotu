# Lastik jantta gerilmiş hâlde (iç r = oturma r 62,8): jant ile çakışma, eski ve yeni lastik.
import cadquery as cq, jant_rev3g_e as J, lastik_rev3g_f as F
V = cq.Vector
jant = J.jant() if hasattr(J, "jant") else None
F.R_ICI = J.R_OTURMA
yeni = F.lastik()
def cyl(r, z0, z1): return cq.Solid.makeCylinder(r, z1 - z0, V(0, 0, z0))
eski = cyl(65.5, 0, 15.4).cut(cyl(J.R_OTURMA, -1, 20))
z0 = J.Z_JANT + J.FL_T
for ad, t, z in (("eski, iç kenara dayalı", eski, z0), ("yeni, ortada", yeni, z0 + 0.2),
                 ("yeni, içe dayalı", yeni, z0), ("yeni, dışa dayalı", yeni, z0 + 0.4)):
    v = jant.intersect(t.translate(V(0, 0, z))).Volume()
    print(f"{ad:24s} z {z:.2f}..{z+t.BoundingBox().zlen:.2f}  çakışma {v:.1f} mm3")
