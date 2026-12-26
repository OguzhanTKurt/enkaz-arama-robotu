# Ön mandal (ölü noktadan geçen, kancalı) + ölçüler ve 2B süpürme kontrolü.
# Mekanizma fikri: "Jewelry Box with Snap Latch", rvmanager, Thingiverse 5251983, CC BY 4.0.
# Bizim kasaya göre yeniden çizildi; M3 delik, baş ve kılıf ölçüleri gerçek boyutta (ölçeklenmedi).
#
# Yerel eksenler: u = dışarı (ön duvar yüzü u=0, x = L/2 + u), z = yukarı, y = mandal ortasından yana.
# Parçalar: kapak kulağı + M3 mil + Ø5 kılıf (kanca buna oturur), kol (kanca + sırt + yanaklar),
#           bağlantı (gövde kulağı <-> kol), gövdede cep + kulak.
import math
import numpy as np

M3_CLR, M3_TAP = 3.4, 2.6        # dönen parçada boşluklu delik / vidanın diş açtığı delik
M3_HEAD_D, M3_HEAD_H = 5.6, 3.0  # baş çapı (5,5) + pay, silindir baş yüksekliği

HT, H = 36.0, 38.0
C = -3.0                       # kanca-kol pimi hattının u konumu
B = np.array([C, 32.6])       # kanca milinin merkezi (kapak kulağı)
SLV_R, SLV_RI = 2.5, 1.7       # kılıf Ø5 / iç Ø3,4
HOOK_RI, HOOK_T = 2.75, 2.2    # kanca iç yarıçapı (kılıf + 0,25), üstteki et kalınlığı
HOOK_A0, HOOK_A1, HOOK_TAPER, LIP_RO = -10.0, 130.0, 95.0, 3.35   # kanca açı aralığı ve incelen dudak
L2 = 8.6                       # bağlantı (gövde pimi PT -> kol pimi PK)
D_CL = 8.6                     # kapalıyken B - PT
DELTA = 0.35                   # ölü noktadan geçerken sıkışma (kilit hissi)
L1 = D_CL + L2 - DELTA         # B -> PK (kol üzerinde)
BOSS = 3.2                     # M3 delik çevresi göbek yarıçapı
GUS_G = 3.5                    # gövde kulağı altındaki 45° destek payı
WEB_W = 1.0                    # bağlantı bloğunun PK'dan PT'ye uzanımı

a_ = (D_CL**2 - L2**2 + L1**2) / (2 * L1)
h_ = math.sqrt(D_CL**2 - a_**2)
PK = B + np.array([0.0, -L1])          # kapalıyken kol dikey
PT = B + np.array([h_, -a_])           # gövde pimi, hattın h kadar dışında (ölü nokta ötesi)
BACK_IN = PT[0] + BOSS + 0.3
BACK_T = 2.2
BACK_OUT = BACK_IN + BACK_T
BACK_TOP = 1.5                          # sırtın B üstündeki yüksekliği
POCKET_U = C - BOSS - 0.4               # cep tabanı
NOTCH_U = -7.0                          # kapak plakasında kanca yuvası (|y| 3,1..8,3), kanca çıkarken buradan yükselir
LEVER_BOT = PK[1] - BOSS - 1.5
POCKET_ZB = LEVER_BOT - 3.0             # tırnak payı
CHEEK_TOP = PT[1] - 3.9                 # yanak üstü (PT vida başının altında)

Y_EAR_LID = 3.0          # kapak kulağı |y|<=3 (M3 dişli 6 mm)
Y_EAR_TUB = 3.2          # gövde kulağı |y|<=3,2 (M3 dişli 6,4 mm)
Y_LINK = (3.4, 5.8)      # bağlantı plakaları; PK ucunda blok |y|<=5,8 (M3 dişli 11,6 mm)
Y_HOOK = (3.4, 8.0)      # iki kanca, ortadan kapak kulağı geçer
Y_CHEEK = (6.0, 8.0)     # kol yanakları
Y_LEVER = 8.0
Y_SLV = (3.2, 8.2)       # iki kılıf, 5 mm boy
Y_POCKET = 11.0          # cep yarı genişliği (vida başları |y| 10,4'e kadar)

SCREWS = {"kanca mili (kapak kulağında dişli, iki kılıftan geçer)": "M3x16",
          "kol pimi (bağlantı bloğunda dişli, yanaklardan geçer)": "M3x16",
          "gövde pimi (gövde kulağında dişli, bağlantı plakalarından geçer)": "M3x12"}


def hook_outline():
    pts_o, pts_i = [], []
    for t in np.linspace(HOOK_A0, HOOK_A1, 80):
        ro = HOOK_RI + HOOK_T
        if t > HOOK_TAPER:
            ro = ro + (LIP_RO - ro) * (t - HOOK_TAPER) / (HOOK_A1 - HOOK_TAPER)
        r = math.radians(t)
        pts_o.append((B[0] + ro * math.cos(r), B[1] + ro * math.sin(r)))
        pts_i.append((B[0] + HOOK_RI * math.cos(r), B[1] + HOOK_RI * math.sin(r)))
    return pts_o + pts_i[::-1]


def profiles():
    """2B kesitler (kapalı konum, mutlak u,z), shapely."""
    from shapely.geometry import Point, Polygon, box, LineString
    from shapely.ops import unary_union
    disk = lambda p, r: Point(p[0], p[1]).buffer(r, 64)
    stad = lambda p, q, r: LineString([tuple(p), tuple(q)]).buffer(r, 64)
    P = {}
    hook = Polygon(hook_outline()).buffer(0)
    back = box(BACK_IN, LEVER_BOT, BACK_OUT, B[1] + BACK_TOP)
    bridge = box(B[0] + 1.0, B[1] - 1.5, BACK_IN + 0.01, B[1] + BACK_TOP).difference(disk(B, HOOK_RI))
    P["kol_sirt"] = back                                                   # |y| < 3,4
    P["kol_kanca"] = unary_union([hook, back, bridge])                     # 3,4..6,0
    cheek = unary_union([disk(PK, BOSS), box(PK[0] - BOSS, LEVER_BOT + 1.5, BACK_IN + 0.01, CHEEK_TOP),
                         box(PK[0], LEVER_BOT, BACK_IN + 0.01, PK[1])])
    P["kol_yanak"] = unary_union([cheek, P["kol_kanca"]])                  # 6,0..8,0
    P["bag_plaka"] = stad(PT, PK, BOSS)                                    # 3,4..5,8
    P["bag_blok"] = disk(PK, BOSS).union(stad(PK, PK + (PT - PK) / np.linalg.norm(PT - PK) * WEB_W, BOSS))  # |y|<3,4
    gus = Polygon([(POCKET_U - 0.5, PT[1] - BOSS - GUS_G - 0.5), (POCKET_U - 0.5, PT[1] - BOSS + 0.01), (POCKET_U + GUS_G, PT[1] - BOSS + 0.01)])
    P["govde_kulak"] = unary_union([disk(PT, BOSS), box(POCKET_U - 0.5, PT[1] - BOSS, PT[0], PT[1] + BOSS), gus])  # |y|<3,2
    P["govde_cep"] = unary_union([box(POCKET_U - 3, 0, POCKET_U, HT), box(POCKET_U - 3, 0, 1.0, POCKET_ZB)])
    P["kapak_kulak"] = unary_union([disk(B, BOSS), box(POCKET_U + 0.3, B[1], 0.0, HT + 0.01)])  # |y|<3
    P["kapak_plaka"] = box(-40, HT, 0.0, H)                                # |y|<3,4
    P["kapak_plaka_k"] = box(-40, HT, NOTCH_U, H)                          # kanca katmanı: kapakta kanca yuvası
    P["kilif"] = disk(B, SLV_R)                                            # 3,2..8,2
    return P


if __name__ == "__main__":
    from shapely.affinity import rotate, translate
    from shapely.geometry import Point
    P = profiles()
    print(f"L1={L1:.2f} L2={L2} d={D_CL} h={h_:.2f}  PT=({PT[0]:.2f},{PT[1]:.2f}) PK=({PK[0]:.2f},{PK[1]:.2f}) B=({B[0]:.2f},{B[1]:.2f})")
    print(f"sırt iç/dış u={BACK_IN:.2f}/{BACK_OUT:.2f}  cep tabanı u={POCKET_U:.2f}  gövde kulağı dış u={PT[0]+BOSS:.2f}  "
          f"kol alt z={LEVER_BOT:.2f}  cep alt z={POCKET_ZB:.2f}  yanak üstü z={CHEEK_TOP:.2f}  kanca üstü z={B[1]+HOOK_RI+HOOK_T:.2f}")

    def ang(v): return math.degrees(math.atan2(v[1], v[0]))

    def place(phi_link, lever_rot, Bc_dz):
        """bağlantıyı PT etrafında phi kadar, kolu lever_rot kadar döndür; kapak dz kadar yukarıda."""
        link = {k: rotate(P[k], phi_link, origin=tuple(PT)) for k in ("bag_plaka", "bag_blok")}
        pk = np.array(rotate(Point(*PK), phi_link, origin=tuple(PT)).coords[0])
        lev = {k: translate(rotate(P[k], lever_rot, origin=tuple(PK)), *(pk - PK)) for k in ("kol_sirt", "kol_kanca", "kol_yanak")}
        lid = {k: translate(P[k], 0, Bc_dz) for k in ("kapak_kulak", "kapak_plaka", "kapak_plaka_k", "kilif")}
        return link, lev, lid

    PAIRS = [  # aynı y katmanındaki hareketli / sabit çiftler
        ("kol_sirt", "govde_kulak"), ("kol_sirt", "kapak_kulak"), ("kol_sirt", "govde_cep"), ("kol_sirt", "kapak_plaka"),
        ("kol_kanca", "govde_cep"), ("kol_kanca", "kapak_plaka_k"), ("kol_kanca", "kilif"), ("kol_kanca", "bag_plaka"),
        ("kol_yanak", "govde_cep"), ("kol_yanak", "kapak_plaka_k"), ("kol_yanak", "kilif"),
        ("bag_blok", "govde_kulak"), ("bag_blok", "govde_cep"), ("bag_blok", "kapak_kulak"), ("kol_sirt", "bag_blok"),
        ("bag_plaka", "govde_cep"), ("bag_plaka", "kilif"),
    ]
    headPT = Point(*PT).buffer(M3_HEAD_D / 2 + 0.2)   # PT vida başı (|y| 5,8..8,8) -> yanak katmanı

    def check(link, lev, lid, tag, show=False):
        allp = dict(P); allp.update(link); allp.update(lev); allp.update(lid)
        bad = {}
        for a, b in PAIRS:
            v = allp[a].intersection(allp[b]).area
            if v > 0.02: bad[f"{a}-{b}"] = round(v, 2)
        v = allp["kol_yanak"].intersection(headPT).area
        if v > 0.02: bad["kol_yanak-PT başı"] = round(v, 2)
        if show or bad: print(tag, bad if bad else "temiz")
        return bad

    # 1) kapalı konum
    link, lev, lid = place(0, 0, 0)
    check(link, lev, lid, "kapalı:", True)

    # 2) A yolu: kanca milde kalır, kol B etrafında dışa döner, kapak gerektiği kadar kalkar
    print("A yolu (kanca milde, kapak kalkar):")
    prev, worstA = 0.0, {}
    A_poses = []
    for th in [-3, -2, -1] + list(range(0, 181)):
        best = None
        for dz in np.linspace(prev - 1.0, prev + 4.0, 2501):
            Bn = B + [0, dz]
            v = PK - B; t = math.radians(th)
            pk = Bn + [v[0] * math.cos(t) - v[1] * math.sin(t), v[0] * math.sin(t) + v[1] * math.cos(t)]
            e = abs(np.linalg.norm(pk - PT) - L2)
            if best is None or e < best[0]: best = (e, dz, pk)
        e, dz, pk = best
        if e > 0.03:
            print(f"  th={th}: bağlantı uzanamıyor (hata {e:.2f}) -> yol burada biter"); break
        th_end, dz_end, pk_end = th, dz, pk
        if th >= 0: A_poses.append((th, dz))
        prev = dz if th >= 0 else 0.0
        phi = ang(pk - PT) - ang(PK - PT)
        link, lev, lid = place(phi, th - phi, dz)   # kol PK etrafında (th - phi): toplam dönüş th
        # kol konumunu B etrafında th dönüşe eşitle
        lev = {k: translate(rotate(P[k], th, origin=tuple(B)), 0, dz) for k in ("kol_sirt", "kol_kanca", "kol_yanak")}
        bad = check(link, lev, lid, f"  th={th:3d}° kapak +{dz:5.2f}", th in (-3, 0, 10, 20, 30, 45, 60, 75, 90))
        for k, v in bad.items(): worstA[k] = max(worstA.get(k, 0), v)
    print("A en kötü:", worstA if worstA else "temiz")

    # 3) C: A yolunun her konumunda kanca milden çıkarılabiliyor mu? Kol, kancanın ağız yönünde
    #    (kola göre 60°) 6 mm kaydırılır; kanca yalnız kılıf/kapak kulağı/kapak plakası/cep ile denenir.
    print("C (kancayı milden çıkarma):")
    ok_from = None
    for th, dz in A_poses:
        dirn = math.radians(60 + th)
        clean = True
        for s_ in np.linspace(0.3, 6.0, 20):
            lev = {k: translate(rotate(P[k], th, origin=tuple(B)), s_ * math.cos(dirn), dz + s_ * math.sin(dirn)) for k in ("kol_kanca",)}
            lid = {k: translate(P[k], 0, dz) for k in ("kapak_kulak", "kapak_plaka_k", "kilif")}
            hk = lev["kol_kanca"]
            if hk.intersection(lid["kilif"]).area > 0.02 or hk.intersection(lid["kapak_plaka_k"]).area > 0.02 or hk.intersection(P["govde_cep"]).area > 0.02:
                clean = False; break
        if clean and ok_from is None: ok_from = (th, dz)
    print("  kanca ilk serbest kaldığı konum (th, kapak kalkışı):", ok_from, " A sonu:", A_poses[-1])
