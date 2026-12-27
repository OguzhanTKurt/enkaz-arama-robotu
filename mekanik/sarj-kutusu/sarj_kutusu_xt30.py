# Şarj kutusu (robot dışında): CA-330S-A şarj kartı (Type-C giriş) + panel 5x20 sigorta yuvası (artı hatta 3 A) + XT30 çıkış.
# 28 Ara: Oğuzhan panel sigorta istemedi (FUSE=False); XT30 10,8 x 5,3, boy 13 (lehim kabı dahil).
# 27 Ara (2): XT30 arka duvarda erkek soket (XT30 biçimli pencere), panel sigorta kutunun içinde ara duvarda (kapak açılınca değişir),
# havalandırma bal peteği (altıgen Ø5 anahtar ağzı, 1,6 mm et).
# 27 Ara: XT60 -> XT30, kart altı da hava alır (taban yarıkları + altta kanatlar), kart 4 köşe pedinde durur.
# TASLAK: ölçüler Oğuzhan'dan gelene kadar varsayım (P sözlüğü). Baskı dosyası verilmeyecek.
# Eksen: x boy (Type-C ucu x=0 dış yüz), y en, z yükseklik (taban altı z=0). Baskı: gövde tabanı tablada,
# kapak üst yüzü tablada. 0,28 mm, desteksiz.
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kasa-rev3g", "cad"))
import math
import cadquery as cq
from robot_cad import bx, cyl, rrect

P = dict(
    T=2.0, FL=1.6, LID=1.6,            # duvar, taban, kapak
    CW=18.0, CL=48.0, CT=1.8,          # kart eni, boyu, kalınlığı (Oğuzhan 27 Ara: 48 x 18, kalınlık "2'den biraz az")
    C_UNDER=2.0, C_TOP=3.5,            # kart altı hava payı; kart üstü en yüksek parça Type-C (kart altından 5 mm; bobin 4,3)
    USB_W=9.0, USB_H=3.5, USB_OUT=1.0,     # Type-C 9 x 3,5, kart kenarından 1 mm taşıyor (Oğuzhan)
    XT_W=10.8, XT_H=5.3, XT_L=8.0, XT_CUP=5.0,    # XT30 (Oğuzhan): 10,8 x 5,3, gövde 8, lehim kabı dahil 13
    XT_WIRE=2.5,                                   # XT30 iki ucunun merkezden uzaklığı (VARSAYIM)
    FUSE=False,                                    # panel sigorta yuvası yok (Oğuzhan 28 Ara)
    FU_HOLE=12.2, FU_NUT=18.0, FU_BODY=25.0, FU_BODY_D=13.0,   # panel sigorta yuvası: delik, iç somun köşe, gövde boyu/çapı (VARSAYIM, sorulacak)
    FU_CAP=16.0,                                   # sigorta kapağı tarafı: ara duvar ile arka duvar arası (kapak + parmak)
    HEX=3.4, HEX_W=1.3,                            # bal peteği: altıgen anahtar ağzı ve aradaki et
    FOOT=0.0,                                      # altta kanat yok: delikli taban kanatların üstünde köprü olarak basılamaz; taban tablada,
                                                   # kartın altına hava yan duvarların alt sıra peteklerinden ve taban peteklerinden gelir
    BEND=10.0,                         # kart ile XT30 arası kablo payı (Oğuzhan: 8-10 mm)
)

def dims(p=P):
    if p["FUSE"]:
        lin = p["CL"] + p["BEND"] + max(p["XT_L"] + p["XT_CUP"], p["FU_BODY"] + 2.0 + p["FU_CAP"]) + 1.0
        win = max(p["CW"] + 2.0, p["XT_W"] + 0.4 + 1.6 + 0.5 + p["FU_NUT"] + 0.5)
        hin = max(p["C_UNDER"] + p["CT"] + p["C_TOP"] + 1.0, p["FU_NUT"] + 0.5, p["XT_H"] + 1.0)
    else:
        lin = p["CL"] + p["BEND"] + p["XT_L"] + 1.0     # XT30'un lehim kapları kablo payının içinde
        win = max(p["CW"] + 2.0, p["XT_W"] + 0.4 + 3.2 + 1.0)
        hin = max(p["C_UNDER"] + p["CT"] + p["USB_H"] + 0.3 + 3.8, p["XT_H"] + 1.5)   # kapak dudağı/tık oluğu Type-C penceresinin üstünde kalsın
    return lin, win, hin

def hexgrid(plane, origin, u0, u1, v0, v1, depth, p=P, excl=()):
    """düzlemde (yerel u,v) dikdörtgene sığan düz tepeli altıgenler; tek kesici (altıgenler birbirine değmez)"""
    af, w = p["HEX"], p["HEX_W"]; R = af / math.sqrt(3); Rp = (af + w) / math.sqrt(3)
    pts = []; i = 0; u = u0 + R
    while u + R <= u1 + 1e-6:
        v = v0 + af / 2 + (0 if i % 2 == 0 else (af + w) / 2)
        while v + af / 2 <= v1 + 1e-6:
            if not any(u + R > a0 and u - R < a1 and v + af / 2 > b0 and v - af / 2 < b1 for a0, a1, b0, b1 in excl): pts.append((u, v))
            v += af + w
        u += 1.5 * Rp; i += 1
    if not pts: return None
    return cq.Workplane(plane, origin=origin).pushPoints(pts).polygon(6, 2 * R).extrude(depth / 2, both=True).val()

def make(p=P):
    T, FL = p["T"], p["FL"]
    lin, win, hin = dims(p)
    Lo, Wo, Ho = lin + 2 * T, win + 2 * T, FL + hin
    x0 = T                                   # iç başlangıç
    body = rrect(Lo / 2, 0, Lo, Wo, 3.0, 0, Ho).cut(rrect(Lo / 2, 0, lin, win, 1.5, FL, Ho + 1))
    add, cut = [], []
    # kart: Type-C ucu duvar iç yüzüne dayanır; uzun kenarlarda 1 mm raf, uzak uçta köşe dayamaları
    cy = -win / 2 + 1.0 + p["CW"] / 2        # kart, sigortanın karşı tarafında
    zc = FL + p["C_UNDER"]                   # kart alt yüzü
    for s in (-1, 1):                        # kart yalnız 4 köşede 4 mm'lik pedlere basar (altı hava alsın, plastik az değsin)
        for xa, xb_ in ((x0, x0 + 4.0), (x0 + p["CL"] - 4.0, x0 + p["CL"])):
            add.append(bx(xa, xb_, *sorted((cy + s * (p["CW"] / 2 - 1.0), cy + s * (p["CW"] / 2 + 1.0))), FL - 0.1, zc))
        for xa, xb_ in ((x0, x0 + 6.0), (x0 + p["CL"] - 6.0, x0 + p["CL"])):  # yan kılavuz (iki uçta)
            add.append(bx(xa, xb_, *sorted((cy + s * (p["CW"] / 2 + 0.2), cy + s * (p["CW"] / 2 + 1.0))), FL - 0.1, zc + p["CT"] + 1.0))
    for s in (-1, 1):                        # uzak uç köşe dayamaları (Type-C takılırken kart geri kaçmasın)
        add.append(bx(x0 + p["CL"] + 0.2, x0 + p["CL"] + 2.2, *sorted((cy + s * (p["CW"] / 2 - 3.0), cy + s * (p["CW"] / 2 + 1.0))), FL - 0.1, zc + p["CT"] + 1.0))
    uz = zc + p["CT"] + p["USB_H"] / 2
    cut.append(rrect(0, cy, 2 * T + 2, p["USB_W"] + 0.6, 1.2, uz - p["USB_H"] / 2 - 0.3, uz + p["USB_H"] / 2 + 0.3)
               .rotate(cq.Vector(0, cy, 0), cq.Vector(0, cy, 1), 0))           # Type-C penceresi (dikdörtgen + yuvarlak köşe)
    # XT30: uzak duvarda; gövde cebe oturur, arkada tel yarıklı dayama (takarken), yanlarda kılavuz,
    # ortadan kelepçe (çekerken) + kapak kaburgası üstten bastırır. Kuvvet lehime/karta gitmez.
    xy = -win / 2 + 0.2 + p["XT_W"] / 2 if p["FUSE"] else cy   # sigorta yoksa XT30 kartla aynı eksende
    xe = x0 + lin                             # uzak duvar iç yüzü
    xb = xe - p["XT_L"] + 3.0                 # gövdenin 3 mm'si duvar penceresinden dışarı bakar (takma yüzü)
    for s in (-1, 1):
        add.append(bx(xb - 0.5, xe, *sorted((xy + s * (p["XT_W"] / 2 + 0.2), xy + s * (p["XT_W"] / 2 + 1.6))), FL - 0.1, FL + p["XT_H"] * 0.7))
    stop = bx(xb - 2.0, xb - 0.2, xy - p["XT_W"] / 2 - 0.2, xy + p["XT_W"] / 2 + 1.6, FL - 0.1, FL + p["XT_H"] * 0.6)
    for dy in (-p["XT_WIRE"], p["XT_WIRE"]):   # iki tel için yarık
        stop = stop.cut(bx(xb - 3, xb + 1, xy + dy - 1.3, xy + dy + 1.3, FL + 1.5, FL + p["XT_H"] + 1))
    add.append(stop)
    yw0, yw1, zw0, zw1, ch = xy - p["XT_W"] / 2 - 0.2, xy + p["XT_W"] / 2 + 0.2, FL, FL + p["XT_H"] + 0.3, 0.0
    win_xt = bx(xe - 1, xe + T + 1, yw0, yw1, zw0, zw1)   # köşe pahı yok: pah ölçülmedi, soket kesin girsin
    cut.append(win_xt)                        # XT30 penceresi (dikdörtgen, 0,2 pay)
    # sigorta: kutunun içinde, XT30'un yanında bir ara duvarda; kapak arka duvara bakar (kapak açılınca çevrilir), somun ve gövde karta doğru
    fy = win / 2 - p["FU_NUT"] / 2 - 0.75
    fz = FL + hin / 2
    xk = xe - p["FU_CAP"] if p["FUSE"] else xe + 10   # ara duvarın arka yüzü (sigorta yoksa duvar da yok)
    if p["FUSE"]:
        add.append(bx(xk - 2.0, xk, fy - p["FU_NUT"] / 2 - 1.0, win / 2 + 0.5, FL - 0.1, Ho - 4.0))
        cut.append(cyl(p["FU_HOLE"] / 2, (xk - 3.0, fy, fz), (1, 0, 0), 4.0))
    # havalandırma: bal peteği. İki yan duvar, taban; iç parçaların duvara/tabana bağlandığı yerler boş bırakılır
    zt0, zt1 = FL + 1.0, Ho - 3.5
    gk = zc + p["CT"] + 1.5                   # kart kılavuzlarının üstü
    ex_kart_yan = [(x0 - 1, x0 + 7, -9, gk), (x0 + p["CL"] - 7, x0 + p["CL"] + 3.2, -9, gk), (xb - 3, xe + 1, -9, FL + p["XT_H"] + 1.5)]
    ex_sig_yan = [(xk - 3.0, xk + 1.0, -9, 99)]
    pad = [(x0 - 1, x0 + 5, cy - p["CW"] / 2 - 2, cy - p["CW"] / 2 + 2), (x0 - 1, x0 + 5, cy + p["CW"] / 2 - 2, cy + p["CW"] / 2 + 2),
           (x0 + p["CL"] - 7, x0 + p["CL"] + 3.2, cy - p["CW"] / 2 - 2, cy - p["CW"] / 2 + 2), (x0 + p["CL"] - 7, x0 + p["CL"] + 3.2, cy + p["CW"] / 2 - 4, cy + p["CW"] / 2 + 2),
           (xb - 3, xe + 1, xy - p["XT_W"] / 2 - 2.5, xy + p["XT_W"] / 2 + 2.5), (xk - 3.0, xk + 1.0, fy - p["FU_NUT"] / 2 - 2, 99)]
    for c in (hexgrid("XZ", (0, win / 2 + T / 2, 0), x0 + 2, xe - 2, zt0, zt1, T + 2, excl=ex_sig_yan),
              hexgrid("XZ", (0, -win / 2 - T / 2, 0), x0 + 2, xe - 2, zt0, zt1, T + 2, excl=ex_kart_yan),
              hexgrid("XY", (0, 0, FL / 2), x0 + 1.5, xe - 1.5, -win / 2 + 1.5, win / 2 - 1.5, FL + 0.6, excl=pad)):
        if c is not None: cut.append(c)
    # kapak oturma oluğu (iç yüzde 0,6 derin, kapak çıkıntısı buraya tıklar)
    cut.append(rrect(Lo / 2, 0, lin + 1.2, win + 1.2, 1.8, Ho - 3.0, Ho - 2.2).cut(rrect(Lo / 2, 0, lin - 4, win - 4, 1, Ho - 4, Ho)))
    for a in add: body = body.fuse(a)
    for c in cut: body = body.cut(c)          # tek tek: bileşik kesicide bozuk yüzey olmasın
    # altta hava kanalı: y yönünde kanatlar (baskıda tabla üstünde; taban aralarında 6 mm köprü), uçları açık
    feet = None
    for i in (range(int((Lo - 6) // 7.0) + 1) if p["FOOT"] > 0 else ()):
        x = 3.0 + i * 7.0
        f = bx(x - 0.8, x + 0.8, -Wo / 2 + 1.5, Wo / 2 - 1.5, -p["FOOT"], 0.01)
        feet = f if feet is None else feet.fuse(f)
    if feet is not None and p["FOOT"] > 0: body = body.fuse(feet)
    # kapak: levha + iç dudak + tık çıkıntısı + LED delikleri + havalandırma + XT30/kart bastırma kaburgaları
    lid = rrect(Lo / 2, 0, Lo, Wo, 3.0, Ho, Ho + p["LID"])
    lip = rrect(Lo / 2, 0, lin - 0.4, win - 0.4, 1.3, Ho - 3.4, Ho + 0.1).cut(rrect(Lo / 2, 0, lin - 3.2, win - 3.2, 0.5, Ho - 5, Ho + 1))
    bump = rrect(Lo / 2, 0, lin + 0.6, win + 0.6, 1.6, Ho - 2.9, Ho - 2.3).cut(rrect(Lo / 2, 0, lin - 2, win - 2, 1, Ho - 4, Ho))
    lid = lid.fuse(lip).fuse(bump)
    xe_, fy_ = x0 + lin, win / 2 - p["FU_NUT"] / 2 - 0.75
    xk_ = xe_ - p["FU_CAP"]
    if p["FUSE"]: lid = lid.cut(bx(xk_ - 2.0 - 3.6, xe_ + 0.5, fy_ - p["FU_NUT"] / 2 - 1.2, Wo / 2 + 1, Ho - 4, Ho - 0.01))   # ara duvar + somun için dudak boşluğu
    lid = lid.fuse(bx(xb, xe - 0.5, xy - 2.5, xy + 2.5, FL + p["XT_H"] + 0.2, Ho + 0.1))           # XT30 bastırma
    lid = lid.fuse(bx(xb - 1.8, xb - 0.2, xy - 1.1, xy + 1.1, FL + p["XT_H"] - 1.2, Ho + 0.1))  # diş: çekerken gövdenin arka yüzünü tutar
    for s in (-1, 1):                                                                          # kart kenarı bastırma
        for xa in (x0 + 1.0, x0 + p["CL"] - 5.0):   # kart köşelerine 4 kısa bastırma (bal peteği kapağı bölmesin)
            lid = lid.fuse(bx(xa, xa + 4.0, *sorted((cy + s * (p["CW"] / 2 - 1.0), cy + s * (p["CW"] / 2 - 0.1))), zc + p["CT"] + 0.1, Ho + 0.1))
    ex_kapak = [(xa - 0.5, xa + 4.5, cy + s_ * p["CW"] / 2 - 1.8, cy + s_ * p["CW"] / 2 + 1.8) for xa in (x0 + 1.0, x0 + p["CL"] - 5.0) for s_ in (-1, 1)] + [
                (xb - 3.5, xe + 1, xy - 4.0, xy + 4.0)]
    c = hexgrid("XY", (0, 0, Ho + p["LID"] / 2), x0 + 2.2, xe_ - 2.2, -win / 2 + 2.2, win / 2 - 2.2, p["LID"] + 2, excl=ex_kapak)
    if c is not None: lid = lid.cut(c)        # bal peteği (şarj LED'leri de buradan görünür)
    return body.clean(), lid.clean(), (Lo, Wo, Ho + p["LID"])

if __name__ == "__main__":
    b, l, d = make()
    print("dış ölçü (mm):", [round(v, 1) for v in d], "iç:", [round(v, 1) for v in dims()])
    for n, s in (("sarj_govde", b), ("sarj_kapak", l)):
        print(n, "geçerli", s.isValid(), "parça", len(s.Solids()), f"{s.Volume()/1000*1.24:.1f} g dolu")
        cq.exporters.export(s, f"{n}.stl", tolerance=0.05, angularTolerance=0.15)
    print("kesişim gövde-kapak:", round(b.intersect(l).Volume(), 2), "mm3")
    p = P; T, FL = p["T"], p["FL"]; lin, win, hin = dims(); x0 = T; xe = x0 + lin; Ho = FL + hin
    cy = -win / 2 + 1.0 + p["CW"] / 2; zc = FL + p["C_UNDER"]; xy = -win / 2 + 0.2 + p["XT_W"] / 2 if p["FUSE"] else cy
    fy = win / 2 - p["FU_NUT"] / 2 - 0.75; fz = FL + hin / 2; xb = xe - p["XT_L"] + 3.0
    parts = {
        "kart": bx(x0 + 0.05, x0 + p["CL"], cy - p["CW"] / 2 + 0.05, cy + p["CW"] / 2 - 0.05, zc + 0.02, zc + p["CT"]),
        "kart üstü parçalar": bx(x0 + 3, x0 + p["CL"] - 3, cy - p["CW"] / 2 + 1.2, cy + p["CW"] / 2 - 1.2, zc + p["CT"], zc + p["CT"] + p["C_TOP"]),
        "kart altı lehim": bx(x0 + 1, x0 + p["CL"] - 1, cy - p["CW"] / 2 + 1.2, cy + p["CW"] / 2 - 1.2, zc - p["C_UNDER"] + 0.1, zc),
        "Type-C fişi (dışarıdan)": bx(-15, x0 - 0.05, cy - 4.1, cy + 4.1, zc + p["CT"] + p["USB_H"] / 2 - 1.5, zc + p["CT"] + p["USB_H"] / 2 + 1.5),
        "XT30 gövdesi": bx(xb + 0.05, xe + 3.0, xy - p["XT_W"] / 2 + 0.05, xy + p["XT_W"] / 2 - 0.05, FL + 0.02, FL + p["XT_H"]),
        "XT30 lehim kapları+tel": bx(xb - p["XT_CUP"] - 8, xb, xy - p["XT_WIRE"] - 1.1, xy - p["XT_WIRE"] + 1.1, FL + 1.8, FL + 4.0).fuse(bx(xb - p["XT_CUP"] - 8, xb, xy + p["XT_WIRE"] - 1.1, xy + p["XT_WIRE"] + 1.1, FL + 1.8, FL + 4.0)),
    }
    if p["FUSE"]: parts.update({
        "sigorta iç somun": cyl(p["FU_NUT"] / 2, (xe - p["FU_CAP"] - 2.0 - 3.0, fy, fz), (1, 0, 0), 3.0),
        "sigorta gövdesi": cyl(p["FU_BODY_D"] / 2, (xe - p["FU_CAP"] - 2.0 - p["FU_BODY"], fy, fz), (1, 0, 0), p["FU_BODY"]),
        "sigorta kapağı": cyl(p["FU_HOLE"] / 2 + 1.5, (xe - p["FU_CAP"], fy, fz), (1, 0, 0), 12.0),
    })
    for n, sh in parts.items():
        for pn, pt in (("gövde", b), ("kapak", l)):
            v = pt.intersect(sh).Volume()
            if v > 0.05: print(f"  TEMAS: {n} <-> {pn}: {v:.1f} mm3")
    ks = list(parts)
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            v = parts[ks[i]].intersect(parts[ks[j]]).Volume()
            if v > 0.05 and not (ks[i].startswith("kart") and ks[j].startswith("kart")) and not ks[i].startswith("sigorta"): print(f"  PARÇA-PARÇA: {ks[i]} <-> {ks[j]}: {v:.1f}")
