# Jant e (PETG): somun, redüktör vida başlarının döndüğü halkanın (r 5,75-11,25) dışında, r 12-14,7'de; M3x16.
# (d'de somun r 3,8-6,4'teydi, jant sonuna kadar itilince vida başlarına değiyordu.)
# Jant d (PETG): c + sıkma vidasına M3 somun yuvası (Oğuzhan 27 Ara: plastiğe diş açan vida güvenli değil).
# Jant c (PETG), kasa rev3g. Lastik dosyası (lastik_tpu_rev3g) değişmedi: oturma Ø125,6, kenarlar Ø128 x 1,2, arası 15,6.
# Koordinat: z = yan duvarın DIŞ yüzünden uzaklık (z=0 duvar). Mil: burç duvarla aynı yüzde, mil burçtan sonra 9 mm (z 0..9).
# Duvarın dışında redüktör vidalarının yuvarlak başları: milin iki yanında 8,5 mm, Ø5,5 x ~2,4.
# Düzeltilen (Oğuzhan 27 Ara): cep 1,5 mm sığdı -> teker vida başlarına dayanıp mile tam girmiyordu; kollar dış yüzdeydi, mil göbeğin
# yalnız iç kısmını tutuyordu. Burada kollar tam derin (z 1..20,5), mil göbekte 8 mm (z 1..9), cep 3,8 mm derin.
# Baskı: DIŞ yüz tablada (düz, boyamaya hazır), destek yok.
import math, os, sys
import cadquery as cq
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
V = cq.Vector
AKS = 134.0; BOSLUK = 3.0; LASTIK_T = 3.0
R_DIS = (AKS - BOSLUK) / 2                 # 65,5 (lastik dışı)
R_OTURMA = R_DIS - LASTIK_T + 0.3          # 62,8
R_FLANS, FL_T = 64.0, 1.2
G = 18.0                                   # jant çemberi eni (lastik 15,4 + 2 kenar)
Z_GOBEK = 1.0                              # göbek yüzü duvardan 1 mm (burca sürtmez)
Z_JANT = 2.5                               # çember iç kenarı duvardan 2,5 mm (salgıya pay)
Z_DIS = Z_JANT + G                         # 20,5: dış yüz
R_IC = R_OTURMA - 2.8                      # 60: çember iç yarıçapı
MIL_R, MIL_DUZ, MIL_UC = 2.175, 1.75, 9.0  # D delik Ø4,35, düz yüz 1,75 (b'de oturdu); mil ucu z 9
CEP_R0, CEP_R1, CEP_Z = 4.6, 13.6, Z_GOBEK + 3.8   # vida başı cebi: r 4,6..13,6 (başlar r 5,75..11,25), z 4,8'e kadar (baş 2,4 + 2,4 pay)
GOBEK_R = 9.5
KOL_N, KOL_W, BACAK_W, CATAL_R = 5, 5.0, 4.0, 36.0   # 5 Y kol: gövde 5 mm, r 36'da ikiye ayrılır, bacaklar 4 mm
BACAK_A = 13.0                             # bacakların çembere vardığı açı (kol ekseninden ±)
VIDA_Z = 6.0                               # sıkma vidası: Ø3,3 delik z 4,35..7,65 -> cep tabanına (4,8) açılır, ince et kalmaz; mil z 1..9
SOMUN_AF, SOMUN_T = 5.5 + 0.2, 2.4 + 0.25     # M3 somun yuvası (anahtar ağzı 5,5, kalınlık 2,4) + baskı payı
SOMUN_R0 = 12.0                            # somun r 12..14,65: vida başı halkası en çok r 11,25 (Ø6 başta 11,5)
SEDIR_R = SOMUN_R0 + SOMUN_T + 2.4           # 17,05: baş oturma yüzü (somunla arası 2,4 mm); M3x16 ucu r 1,05'e iner
VIDA_L = 16.0
ERISIM_R = 2.8                             # çemberdeki tornavida deliği Ø5,6, yalnız oturma yüzeyine kadar (kenar flanşı kesilmez)
VIDA_A = 36.0                              # iki kolun arası
KAPAK_R, KAPAK_D = 7.0, 5.0                # dış yüzde göbek kapağı yuvası Ø14 x 5

def cyl(r, z0, z1): return cq.Solid.makeCylinder(r, z1 - z0, V(0, 0, z0))
def ring(r0, r1, z0, z1): return cyl(r1, z0, z1).cut(cyl(r0, z0 - 1, z1 + 1))
def shp_to_solid(poly, z0, z1):
    ext = list(poly.exterior.coords)[:-1]
    w = cq.Workplane("XY").workplane(offset=z0).polyline(ext).close().extrude(z1 - z0)
    s = w.val()
    for h in poly.interiors:
        s = s.cut(cq.Workplane("XY").workplane(offset=z0 - 1).polyline(list(h.coords)[:-1]).close().extrude(z1 - z0 + 2).val())
    return s

def kollar_2d():
    parts = []
    for k in range(KOL_N):
        a = math.radians(360.0 * k / KOL_N); u = (math.cos(a), math.sin(a))
        parts.append(LineString([(0, 0), (CATAL_R * u[0], CATAL_R * u[1])]).buffer(KOL_W / 2, cap_style=2))
        for s in (-1, 1):
            b = a + s * math.radians(BACAK_A)
            parts.append(LineString([(CATAL_R * u[0], CATAL_R * u[1]), ((R_IC + 2) * math.cos(b), (R_IC + 2) * math.sin(b))]).buffer(BACAK_W / 2, cap_style=1))
    p = unary_union(parts + [Point(0, 0).buffer(GOBEK_R, 64)])
    p = p.buffer(2.0, 32).buffer(-2.0, 32)                         # iç köşelere R2 yuvarlama
    return p.intersection(Point(0, 0).buffer(R_IC + 0.5, 128))

def jant():
    # çember + kenarlar (dış kenar tablada: altında 45° yok, düz basılır; iç kenarın altı 45°)
    j = ring(R_IC, R_OTURMA, Z_JANT, Z_DIS)
    j = j.fuse(ring(R_IC + 0.5, R_FLANS, Z_DIS - FL_T, Z_DIS))
    ust = cq.Solid.makeCone(R_FLANS, R_OTURMA, R_FLANS - R_OTURMA, V(0, 0, Z_JANT + FL_T)).cut(cyl(R_IC + 0.5, 0, 40))
    j = j.fuse(ust).fuse(ring(R_IC + 0.5, R_FLANS, Z_JANT, Z_JANT + FL_T))
    # kollar tam derin; motor tarafı yüzeyi r 14'ten sonra çembere doğru 1 -> 2,5 mm geri çekilir (salgıda duvara değmesin)
    k = shp_to_solid(kollar_2d(), Z_GOBEK, Z_DIS)
    env = (cq.Workplane("XZ").polyline([(0, Z_GOBEK), (14.0, Z_GOBEK), (R_IC + 1, Z_JANT), (R_IC + 1, Z_DIS), (0, Z_DIS)]).close()
           .revolve(360, (0, 0, 0), (0, 1, 0)).val())
    k = k.intersect(env)
    j = j.fuse(k)
    # vida başı cebi (motor tarafı)
    j = j.cut(ring(CEP_R0, CEP_R1, Z_GOBEK - 1, CEP_Z))
    # D mil deliği (motor tarafından, mil ucunun 1 mm ötesine kadar) + dış yüzde göbek kapağı yuvası
    d = cyl(MIL_R, Z_GOBEK - 1, MIL_UC + 1.5).cut(cq.Workplane("XY").box(5, 10, 30, centered=(False, True, False)).val().translate(V(MIL_DUZ, 0, -5)))
    j = j.cut(d.rotate(V(0, 0, 0), V(0, 0, 1), VIDA_A))
    j = j.cut(cyl(KAPAK_R, Z_DIS - KAPAK_D, Z_DIS + 1))
    # yuvanın tavanı 45° koni (baskıda köprü yok)
    j = j.cut(cq.Solid.makeCone(1.0, KAPAK_R, KAPAK_R - 1.0, V(0, 0, Z_DIS - KAPAK_D - (KAPAK_R - 1.0))))
    # somun çıkıntısı (iki kolun ortasında, motor tarafında): r 9..17,05, ±4,5; alt yüzü (baskıda) 45°
    prof = [(9.0, CEP_Z), (CEP_R1, CEP_Z), (CEP_R1, Z_GOBEK), (SEDIR_R, Z_GOBEK), (SEDIR_R, 12.0), (9.0, 12.0 + SEDIR_R - 9.0)]
    boss = cq.Workplane("XZ").polyline(prof).close().extrude(4.5, both=True).val()
    for k in range(KOL_N):   # 5 kol arasının hepsine aynı çıkıntı: görünüş simetrik, teker dengeli; yalnız birinde vida/somun
        j = j.fuse(boss.rotate(V(0, 0, 0), V(0, 0, 1), VIDA_A + 360.0 * k / KOL_N))
    # sıkma vidası: Ø3,3 boşluk deliği, r 17,05'te baş oturma yüzü, r 12..14,65'te M3 somun.
    # Somun motor tarafından (cepten) eksen yönünde yarığa sokulur; yarıkta dönemez, vida takılınca düşmez.
    v = cq.Solid.makeCylinder(1.65, SEDIR_R + 1, V(0, 0, VIDA_Z), V(1, 0, 0))
    v = v.fuse(cq.Solid.makeCylinder(3.3, 8.0, V(SEDIR_R, 0, VIDA_Z), V(1, 0, 0)))
    v = v.fuse(cq.Solid.makeBox(SOMUN_T, SOMUN_AF, VIDA_Z + 3.3, V(SOMUN_R0, -SOMUN_AF / 2, -0.01)))
    v = v.fuse(cq.Solid.makeCylinder(ERISIM_R, R_OTURMA - (R_IC - 1), V(R_IC - 1, 0, VIDA_Z), V(1, 0, 0)))
    j = j.cut(v.rotate(V(0, 0, 0), V(0, 0, 1), VIDA_A))
    return j.clean()

def kapak():
    """göbek kapağı: Ø13,8 tapa + 6 ezilme kaburgası (Ø14,3), yüzü hafif kubbeli; dış yüz tablada basılır"""
    c = cyl(KAPAK_R - 0.1, 0, KAPAK_D - 0.3).fuse(cq.Solid.makeSphere(30, V(0, 0, -29.2)).intersect(cyl(KAPAK_R - 0.1, -1, 0.001)))
    for k in range(6):
        c = c.fuse(cq.Workplane("XY").box(0.8, 0.5, KAPAK_D - 1.3, centered=(True, False, False)).val().translate(V(0, KAPAK_R - 0.2, 0.5)).rotate(V(0, 0, 0), V(0, 0, 1), 60 * k))
    return c.clean()

def baski(s, z_top):
    """dış yüz (z_top) tablaya: x ekseni etrafında 180°, sonra z=0'a otur"""
    return s.rotate(V(0, 0, 0), V(1, 0, 0), 180).translate(V(0, 0, z_top))

if __name__ == "__main__":
    j = jant(); kp = kapak()
    for ad, s in (("jant_rev3g_e", baski(j, Z_DIS)), ("gobek_kapagi_rev3g_e", kp.translate(V(0, 0, 0.8)))):
        bb = s.BoundingBox()
        print(f"{ad:22s} {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f}  hacim {s.Volume()/1000:.1f} cm3  valid={s.isValid()} solids={len(s.Solids())}")
        cq.exporters.export(cq.Workplane().add(s), os.path.join(OUT, ad + ".stl"), tolerance=0.02, angularTolerance=0.1)
    cq.exporters.export(cq.Workplane().add(j), os.path.join(OUT, "jant_rev3g_e_yerinde.stl"), tolerance=0.02, angularTolerance=0.1)
