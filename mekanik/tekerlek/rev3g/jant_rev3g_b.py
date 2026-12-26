# Jant b (PETG, daha rijit) + TPU lastik, kasa rev3g için. Aks aralığı 134 (taslak.py AX=67).
# Ön ve arka lastik arası BOSLUK mm kalacak şekilde lastik dış çapı = 134 - BOSLUK.
import math, os, sys
import cadquery as cq
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
V = cq.Vector
AKS = 134.0; BOSLUK = 3.0
LASTIK_T = 3.0                       # TPU kalınlığı (ince: kolay basılsın)
R_DIS = (AKS - BOSLUK) / 2           # 65,5 -> Ø131
R_OTURMA = R_DIS - LASTIK_T + 0.3    # jant oturma yüzü r 62,8 (lastik iç r 62,5: 0,3 mm gerilerek oturur)
R_FLANS = 64.0                       # yan kenarlar lastiğin 1,5 mm altında
FL_T = 1.2; G = 18.0                 # flanş kalınlığı, jant genişliği
R_IC = R_OTURMA - 2.8                # jant çemberi 2,8 mm
DISK_T = 3.0; GOBEK_R = 9.0
KOL_N, KOL_W, KAB_H, KAB_T = 6, 10.0, 14.0, 3.5   # 6 kol, 10 mm geniş; kaburga 3,5 mm kalın, z 14'e kadar (b: 9 -> 14, yanal sertlik)
VIDA_A = 30.0                        # sıkma vidası iki kolun tam ortasında (kollar 0°, 60°, ...)
MIL_R, MIL_DUZ = 2.175, 1.75         # D mil Ø4 (düz yüz merkezden 1,5): delik Ø4,35, düz 1,75 -> pay, vida sıkar
VIDA_Z = G - 5.0                     # motor yüzünden 5 mm (mil teker içinde ~7,5 mm): M3 sıkma vidası (Ø2,6 diş açar)
CEP = (4.6, 13.0, 1.5)               # motor yüzünde redüktör vida başları için halka cep (r iç, r dış, derinlik)

def cyl(r, z0, z1): return cq.Solid.makeCylinder(r, z1 - z0, V(0, 0, z0))
def tear_x(r, z, x0, x1):            # +x yönünde yatay damla delik (tepesi yukarı)
    c = cq.Solid.makeCylinder(r, x1 - x0, V(x0, 0, z), V(1, 0, 0))
    a = r / math.sqrt(2)
    t = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline([(-a, z + a), (0, z + r * math.sqrt(2)), (a, z + a)]).close().extrude(x1 - x0).val()
    w = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline([(-a, z + a), (a, z + a), (a, z - a + 0.01), (-a, z - a + 0.01)]).close().extrude(x1 - x0).val()
    return c.fuse(t).fuse(w)

def jant():
    j = cyl(R_OTURMA, 0, G).cut(cyl(R_IC, -1, G + 1))
    j = j.fuse(cyl(R_FLANS, 0, FL_T).cut(cyl(R_IC + 0.5, -1, 2)))
    ust = cq.Solid.makeCone(R_OTURMA, R_FLANS, R_FLANS - R_OTURMA, V(0, 0, G - FL_T - (R_FLANS - R_OTURMA)))   # 45° alt yüz
    j = j.fuse(ust.cut(cyl(R_IC + 0.5, 0, G + 1))).fuse(cyl(R_FLANS, G - FL_T, G).cut(cyl(R_IC + 0.5, 0, G + 1)))
    disk = cyl(R_IC + 0.5, 0, DISK_T)
    # kollar arası pencereler
    pen = None
    for k in range(KOL_N):
        a0 = 2 * math.pi * k / KOL_N
        pts = []
        for r in (16.0, R_IC - 4.0):
            h = math.asin((KOL_W / 2) / r)
            pts.append((r, h))
        r1, h1 = pts[0]; r2, h2 = pts[1]; span = 2 * math.pi / KOL_N
        poly = [(r1 * math.cos(a0 + h1), r1 * math.sin(a0 + h1))]
        n = 24
        for i in range(n + 1):
            a = a0 + h2 + (span - 2 * h2) * i / n
            poly.append((r2 * math.cos(a), r2 * math.sin(a)))
        poly.append((r1 * math.cos(a0 + span - h1), r1 * math.sin(a0 + span - h1)))
        w = cq.Workplane("XY").workplane(offset=-1).polyline(poly).close().extrude(DISK_T + 2).edges("|Z").fillet(3.0).val()
        pen = w if pen is None else pen.fuse(w)
    disk = disk.cut(pen)
    j = j.fuse(disk).fuse(cyl(GOBEK_R, 0, G))
    for k in range(KOL_N):                                   # kaburgalar (kol ortasında)
        rib = cq.Workplane("XY").box(R_IC + 0.5 - GOBEK_R + 1, KAB_T, KAB_H, centered=(False, True, False)).val().translate(V(GOBEK_R - 0.5, 0, 0))
        j = j.fuse(rib.rotate(V(0, 0, 0), V(0, 0, 1), 360.0 * k / KOL_N))
    # D mil deliği, düz yüzü ve sıkma vidası VIDA_A yönünde (iki kol arasındaki boşluğa bakar)
    k = cq.Solid.makeCylinder(MIL_R, G + 2, V(0, 0, -1)).cut(cq.Workplane("XY").box(5, 10, G + 4, centered=(False, True, False)).val().translate(V(MIL_DUZ, 0, -2)))
    k = k.fuse(tear_x(1.3, VIDA_Z, 0.5, GOBEK_R + 1))
    k = k.fuse(cq.Solid.makeCylinder(3.1, R_FLANS + 2 - R_IC, V(R_IC - 1, 0, VIDA_Z), V(1, 0, 0)))   # Ø6,2 çember deliği: yuvarlak baş geçer
    j = j.cut(k.rotate(V(0, 0, 0), V(0, 0, 1), VIDA_A))
    j = j.cut(cyl(CEP[1], G - CEP[2], G + 1).cut(cyl(CEP[0], G - CEP[2] - 1, G + 2)))
    return j.clean()

def lastik():
    t = cyl(R_DIS, 0, G - 2 * FL_T - 0.2).cut(cyl(R_OTURMA - 0.3, -1, G))
    n = 30
    for k in range(n):                                       # 1 mm derin enine yiv (tutuş)
        g = cq.Workplane("XY").box(1.2, 2.4, G, centered=(False, True, False)).val().translate(V(R_DIS - 1.0, 0, -1))
        t = t.cut(g.rotate(V(0, 0, 0), V(0, 0, 1), 360.0 * k / n))
    return t.clean()

if __name__ == "__main__":
    for ad, s in (("jant_rev3g_b", jant()), ("lastik_tpu_rev3g", lastik())):
        bb = s.BoundingBox()
        print(f"{ad:18s} {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f}  hacim {s.Volume()/1000:.1f} cm3  valid={s.isValid()} solids={len(s.Solids())}")
        cq.exporters.export(cq.Workplane().add(s), os.path.join(OUT, ad + ".stl"), tolerance=0.02, angularTolerance=0.1)
