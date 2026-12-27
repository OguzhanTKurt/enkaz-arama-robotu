# -*- coding: utf-8 -*-
"""
Asıl kasa rev 3 (TASLAK): tek kat, 210 x 206 x 38, vidasız klipsli kapak.

Eksenler: X = boy (ön +X), Y = en (sol +Y), Z = yukarı. Tabanın altı z = 0.
Yerleşim kutuları taslak.py'deki B sözlüğünden gelir (çakışma kontrolü de orada).
ÖLÇÜLECEK diye işaretli sayılar varsayımdır; ölçü gelince yalnız onlar değişir.
"""
import math, os, sys
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(1, os.path.dirname(HERE))
_argv = sys.argv; sys.argv = [sys.argv[0], "/tmp/rc_out"]
from robot_cad import bx, cyl, cone, comp, rrect, csk_hole, hex_grid  # noqa
sys.argv = _argv
import taslak as TS  # noqa  (yerleşim + çakışma kontrolü)

OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
B = TS.B

# ---------------------------------------------------------------- parametreler
L, W, T, FLOOR = TS.L, TS.W, TS.T, TS.FL        # 210, 206, 3, 2.5
HT, LID = TS.HT, TS.LID                         # gövde 35, kapak 3
H = HT + LID
R_OUT = 6.0
AX, AXZ = TS.AX, TS.AXZ                         # aks ±67, z 19
IX, IY = L / 2 - T, W / 2 - T                   # 102, 100

GB_D, GB_LEN, MOT_D, MOT_LEN = 25.0, 21.0, 24.0, 32.0   # toplam 56 ölçüldü (+3 uç dahil); Ø ve redüktör boyu varsayım
BUSH_D = 8.0                                             # pirinç burç Ø7 x 3 ölçüldü; delik Ø8,8 (pay)
# Motor vida aralığı ölçülene kadar delikler 15-19 mm merkez aralığını
# karşılayan kısa yuva. Ölçü gelince MOT_HOLE_SP = sayı yapılır, yuva tek delik olur.
MOT_HOLE_SP = 17.0            # ölçüldü: ölçü diskinde 17 mm tam oturdu
MOT_SP_RANGE = (15.0, 19.0)

PI_X0, PI_X1, PI_Y0, PI_Y1 = B["Raspberry Pi 4"][:4]     # portlar -X, Type-C +Y
PI_HOLES = [(PI_X1 - u, PI_Y0 + v) for u in (3.5, 61.5) for v in (3.5, 52.5)]
PAD_H = 3.0                                              # kart altı ayak yüksekliği
PCB = 1.6
PX0, PX1, PY0, PY1 = B["Pertinaks kartı"][:4]
BAT = B["Batarya 3S+BMS"]
XL = B["XL4015"]; AOD = B["AOD4184 (HW-532)"]; FUSE = B["Sigorta yuvası"]
AMP = B["Amfi PAM8403"]; SND = B["USB ses kartı (dik)"]; ADXL = B["ADXL345 (dik)"]
CAT6_Y = (B["Cat6 kablosu"][2] + B["Cat6 kablosu"][3]) / 2
CAT6_Z = FLOOR + PAD_H + PCB + 7.0
SW_Y, SW_D, SW_CUP = TS.SW_YC, 20.3, TS.SW_CUP   # ön duvar, gömme kap içinde (Ø20 ölçüldü)
LED_Y, LED_D, LED_HOLE_SP, LED_WIN = 32.0, 31.0, 24.0, 29.0   # LED Ø31, delikler 24 (ölçüldü); 6 LED r 7,5-14 (fotoğraf)
FAN1 = (32.0, 18.0); FAN2 = (69.0, 5.0); FAN_SP = 24.0
SPK = (-6.0, 13.0); SPK_D = 40.0
CAM_BX0 = 95.8                 # kamera kartı arka yüzü (ön yüz 96,8; objektif önü ~101,8, duvar iç yüzü 102: yukarıdan kayarak takılır)
CAM_TOP = 19.0 + 8.25          # üst delik + 2 mm
CAM_BOT = CAM_TOP - 23.86

# klips (ön, kapaktan sarkan dış dil) ve dil (arka, kapak dudağından çıkan)
CLIP_Y = (-62.0, 62.0); CLIP_W, CLIP_T, CLIP_LEN = 14.0, 1.6, 20.0   # 20: katman yönünde eğilme gerinimi ~%0,5
WEDGE = 1.0                   # duvardaki kama çıkıntısı (dilin esneme miktarı)
TONGUE_Y = (-55.0, 55.0); TONGUE_W = 16.0   # rev3g: kullanılmıyor (menteşe)
LATCH_Y = (-86.0, 86.0)       # rev3g: ön mandallar (köşelere yakın)
XY0C = (B["XT60 batarya fişi (içte)"][2] + B["XT60 batarya fişi (içte)"][3]) / 2
import mandal3d as MD  # noqa

TIE_W, TIE_L = 3.0, 6.0       # cırt kelepçe yuvası (taban)


SLOTS = []                    # (x, y, w, h): kelepçe geçiş testi için


def tie_slot(x, y, along_x=True):
    w, h = (TIE_L, TIE_W) if along_x else (TIE_W, TIE_L)
    SLOTS.append((x, y, w, h))
    return rrect(x, y, w, h, 1.2, -1, FLOOR + 1)


def strap_slot(x, y):          # 16 mm cırt bant / ya da 2 kelepçe
    SLOTS.append((x, y, 17, 3.2))
    return rrect(x, y, 17, 3.2, 1.4, -1, FLOOR + 1)


# ---------------------------------------------------------------- gövde
TIE_CH_W, TIE_CH_D = 2.4, 5.2   # kelepçe kanalı kesiti (kalınlık x en)
TIE_R = 3.3                     # dönüş yarıçapı (kanal ortası): iç 2,1 / dış 4,5


def tie_channel(ax, yc):
    """Motor yatağındaki U kelepçe kanalı: yuvarlatılmış dönüşler + üst ağızlarda pah."""
    zc = 1.2 + TIE_CH_W / 2            # yatay kolun ortası (altta 1,2 mm et)
    h = TIE_CH_W / 2; y0 = yc - TIE_CH_D / 2
    xl, xr = ax - 14.5, ax + 14.5
    ch = bx(xl + TIE_R, xr - TIE_R, y0, y0 + TIE_CH_D, zc - h, zc + h)
    for xs, sgn in ((xl, 1), (xr, -1)):
        ch = ch.fuse(bx(xs - h, xs + h, y0, y0 + TIE_CH_D, zc + TIE_R, AXZ + 1))
        cx, cz = xs + sgn * TIE_R, zc + TIE_R
        ring = cyl(TIE_R + h, (cx, y0, cz), (0, 1, 0), TIE_CH_D).cut(cyl(TIE_R - h, (cx, y0 - 1, cz), (0, 1, 0), TIE_CH_D + 2))
        quad = bx(min(cx, cx - sgn * (TIE_R + 2)), max(cx, cx - sgn * (TIE_R + 2)), y0 - 1, y0 + TIE_CH_D + 1, cz - TIE_R - 2, cz)
        ch = ch.fuse(ring.intersect(quad))
        pah = (cq.Workplane("XZ").polyline([(xs - h, AXZ - 1.5), (xs + h, AXZ - 1.5), (xs + h + 0.8, AXZ + 0.01),
                                            (xs - h - 0.8, AXZ + 0.01)]).close()
               .extrude(-TIE_CH_D).translate((0, y0, 0)).val())
        ch = ch.fuse(pah)
    return ch


def make_tub():
    outer = rrect(0, 0, L, W, R_OUT, 0, HT)
    inner = rrect(0, 0, 2 * IX, 2 * IY, R_OUT - T, FLOOR, HT + 1)
    tub = outer.cut(inner)
    add, cut = [], []

    # --- motorlar: beşik + yan duvar (burç + 2 vida yuvası)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ax = sx * AX
            yc = sy * (IY - GB_LEN - MOT_LEN / 2)
            add.append(bx(ax - 17, ax + 17, yc - 6, yc + 6, 0.5, AXZ))
            cut.append(cyl(MOT_D / 2 + 0.1, (ax, yc - 10, AXZ), (0, 1, 0), 20))   # yatak Ø24,2 (motor Ø24 ölçüldü)
            cut.append(tie_channel(ax, yc))
            cut.append(cyl(BUSH_D / 2 + 0.4, (ax, sy * (W / 2 + 1), AXZ), (0, -sy, 0), T + 2))
            sps = [MOT_HOLE_SP] if MOT_HOLE_SP else \
                [MOT_SP_RANGE[0] + i * 0.5 for i in range(int((MOT_SP_RANGE[1] - MOT_SP_RANGE[0]) / 0.5) + 1)]
            for s2 in (-1, 1):
                hs = None
                for sp in sps:
                    h = cyl(1.7, (ax + s2 * sp / 2, sy * (W / 2 + 0.5), AXZ), (0, -sy, 0), T + 1.5)   # yuvarlak başlı M3x8
                    hs = h if hs is None else hs.fuse(h)
                cut.append(hs)

    # --- Raspberry Pi: 4 ayakta M2.5 geçiş deliği, somun tabanın düz alt yüzünde (M2.5x10). Somun yuvası YOK:
    #     Ø6 ayaktan geniş altıgen ayakları havada bırakıyordu (Oğuzhan gördü, 25 Ara).
    #     Vidasız da durur: iki uçta kenar dayamaları (kartın kaymasını önler) + iki uçta kelepçe.
    for (x, y) in PI_HOLES:
        add.append(cyl(3.0, (x, y, 0.5), (0, 0, 1), FLOOR + PAD_H - 0.5))
        cut.append(cyl(1.35, (x, y, -1), (0, 0, 1), FLOOR + PAD_H + 2))   # yalnız Ø2,7 delik; somun düz alt yüzde (M2.5x10)
    zb = FLOOR + PAD_H                                   # kart alt yüzü
    for ya, yb in ((PI_Y0 + 1, PI_Y0 + 8), (PI_Y1 - 8, PI_Y1 - 1)):
        add.append(bx(PI_X1 + 0.3, PI_X1 + 2.3, ya, yb, 0.5, zb + PCB + 1.0))     # SD ucu: kart üstünü 1 mm aşar
        add.append(bx(PI_X0 - 2.3, PI_X0 - 0.3, ya, yb, 0.5, zb + PCB - 0.4))     # port ucu: portların altında kalır
    cut += [tie_slot(-25.0, PI_Y0 - 1.6), tie_slot(-25.0, PI_Y1 + 1.6)]   # port ucu kelepçesi (Ethernet ile GPIO/jak arası)
    x_tie = PI_X1 - 2.0
    cut += [tie_slot(x_tie, PI_Y0 - 1.6), tie_slot(x_tie, PI_Y1 + 1.6)]   # kart kenarına bitişik (dar kasa)

    # --- pertinaks: yalnız 4 köşe deliğinden taşınır (alt yüzde lehim ve teller var).
    #     Ayak omzu deliğin DIŞ tarafına, kart köşesine doğru uzar (iç taraf lehim).
    #     Pim Ø2,7 (delikler Ø4, biri lehimli ~Ø3). Oynamayı Pi'den uzak iki köşedeki
    #     L tırnak + ön uçtaki kelepçe sınırlar.
    PU = TS.PERT_UNDER
    for cx, ox in ((PX0, -1), (PX1, 1)):
        for cy, oy in ((PY0, -1), (PY1, 1)):
            hx, hy = cx - ox * 3.5, cy - oy * 3.0
            xa, xb = sorted((hx - ox * 2.0, cx + ox * 0.0)); ya, yb = sorted((hy - oy * 2.0, cy))
            add.append(bx(xa, xb, ya, yb, 0.5, FLOOR + PU))                   # omuzlu ayak (köşeye doğru)
            add.append(cyl(1.35, (hx, hy, FLOOR + PU - 0.1), (0, 0, 1), 2.1))  # pim Ø2,7
            if oy < 0:   # Pi'den uzak (sağ) köşeler: L tırnak
                add.append(bx(min(cx + ox * 0.3, cx + ox * 2.3), max(cx + ox * 0.3, cx + ox * 2.3),
                              min(cy, cy - oy * 6), max(cy, cy - oy * 6), 0.5, FLOOR + PU + PCB + 1.5))
                pass   # y yönündeki tırnak kaldırıldı (dar kasa); x ucundaki tırnak kalır
    cut += [tie_slot(PX1 - 2.5, PY1 + 2.0), tie_slot(PX1 - 2.5, PY0 - 2.0)]   # kart kenarına bitişik

    # --- batarya yuvası: arka dayama + 2 cırt bant yuvası (sahada hızlı söküm)
    #     Dar kasada yanlarda yer yok: bant boyuna, iki uçtan geçer (y BAT[3]-14 çevresi, Type-C fişinin dışı)
    add.append(bx(BAT[0] - 4.1, BAT[0] - 1.6, BAT[2], BAT[3], 0.5, FLOOR + 8))
    for x in (BAT[0], BAT[1]):
        SLOTS.append((x, BAT[3] - 14, 3.2, 17))
        cut.append(rrect(x, BAT[3] - 14, 3.2, 17, 1.4, -1, FLOOR + 1))

    # --- XL4015 (2 ray + 2 kelepçe), LED sürücü, sigorta: kelepçe yuvaları
    for x in (XL[0] + 3, XL[1] - 3):
        add.append(bx(x - 1.5, x + 1.5, XL[2] + 2, XL[3] - 2, 0.5, FLOOR + 3))
    for y in (XL[2] + 8, XL[3] - 8):
        cut += [tie_slot(XL[0] - 2.5, y), tie_slot(XL[1] + 2.5, y)]
    for x in ((AOD[0] + AOD[1]) / 2,):
        cut += [tie_slot(x, AOD[2] - 2.5, False), tie_slot(x, AOD[3] + 2.5, False)]
    for y in (FUSE[2] + 9.0, FUSE[3] - 6.0):                # rev3g: sigorta y 66-100, alt yuva beşiğin (y 60,5-72,5) üstünde
        cut += [tie_slot(FUSE[0] + 1.5, y), tie_slot(FUSE[1] + 2.5, y)]
    for y in (AMP[2] + 5, AMP[3] - 5):
        cut += [tie_slot(AMP[0] - 1.5, y, False), tie_slot(AMP[1] + 1.5, y, False)]
    # dik ses kartı: kelepçe Y yönünde üst kenarından sarar (arka uç Cat6 yuvasını paylaşır)
    cut += [tie_slot((SND[0] + SND[1]) / 2, SND[2] - 3.5)]
    for x in (-95.0, -85.0):                                # Cat6 kablosu: 2 kelepçe
        cut += [tie_slot(x, CAT6_Y - 7.5, False), tie_slot(x, CAT6_Y + 7.5, False)]
    # LED kartı: ön duvar içinde 2 pim (delik merkezleri 24, yatay)
    # LED kartı: duvar iç yüzüne düz oturur (LED'ler Ø18 pencereden bakar, varsayım), M3x8 yuvarlak
    # baş dışta, duvar 3 + kart 1,6 + somun 2,4 = 7 mm, somun kartın arkasında
    for dy in (-LED_HOLE_SP / 2, LED_HOLE_SP / 2):
        cut.append(cyl(1.7, (L / 2 + 1, LED_Y + dy, AXZ), (-1, 0, 0), T + 2))
    # XT60 (robot tarafı dişi, yatık, ağzı arkaya): 2 yan duvar + uçta dayama + üstten kelepçe
    XC, XY0 = 28.0, (B["XT60 batarya fişi (içte)"][2] + B["XT60 batarya fişi (içte)"][3]) / 2
    for sgn in (-1, 1):
        add.append(bx(XC - 6, XC + 6, *sorted((XY0 + sgn * 8.1, XY0 + sgn * 9.7)), 0.5, FLOOR + 5))
    add.append(bx(XC + 8.2, XC + 9.8, XY0 - 5, XY0 + 5, 0.5, FLOOR + 3))      # kablo ucu dayama (teller üstünden geçer)
    cut += [tie_slot(XC, XY0 - 11.3), tie_slot(XC, XY0 + 11.3)]

    # --- kamera pimleri (Pi Camera v2, M2 delikler 21 x 12.5), ön duvar içi
    # Kart (25 x 23,9 x 1) yukarıdan iki yan rayın oluğuna kayar, alt uçta oluk dibine oturur,
    # üstte iki raydaki delikten geçen kelepçe kartın üst kenarını kilitler.
    for sgn in (-1, 1):
        add.append(bx(CAM_BX0 - 2.0, IX + 0.5, min(sgn * 11.7, sgn * 14.2), max(sgn * 11.7, sgn * 14.2), 0.5, CAM_TOP + 4.3))
        # oluk: üstte geniş (1,3 x kenar payı 0,4) -> rahat girer; altta 6 mm boyunca daralır (1,05 x pay 0,1) -> kart sıkışır
        # (rev3g baskısında kart çok boşta kaldı, önceki baskıda aynı 1,3 sıkıydı: yazıcı farkı ±0,2-0,3, Oğuzhan 27 Ara)
        def _rect(x0, x1, ya, yb, z):
            return cq.Wire.makePolygon([cq.Vector(x0, ya, z), cq.Vector(x1, ya, z), cq.Vector(x1, yb, z), cq.Vector(x0, yb, z)], close=True)
        yi = sgn * (11.7 - 1)
        def _yy(yo): return sorted((yi, sgn * yo))
        zn, zw = CAM_BOT + 3.0, CAM_BOT + 9.0
        g = bx(CAM_BX0 - 0.15, CAM_BX0 + 1.15, *_yy(12.9), zw - 0.01, CAM_TOP + 10)
        g = g.fuse(cq.Solid.makeLoft([_rect(CAM_BX0 - 0.025, CAM_BX0 + 1.025, *_yy(12.6), zn), _rect(CAM_BX0 - 0.15, CAM_BX0 + 1.15, *_yy(12.9), zw)], True))
        g = g.fuse(bx(CAM_BX0 - 0.025, CAM_BX0 + 1.025, *_yy(12.6), CAM_BOT - 0.1, zn + 0.01))
        cut.append(g.fuse(bx(CAM_BX0 - 0.8, CAM_BX0 + 1.8, min(sgn * 11, sgn * 16), max(sgn * 11, sgn * 16),
                      CAM_TOP + 0.8, CAM_TOP + 2.4)))                             # kelepçe deliği (y yönünde)

    # anahtar gömme kabı: ön duvardan içeri Ø33 silindir (kap dibi 3 mm)
    add.append(cyl(15.5, (IX + 0.5, SW_Y, AXZ), (-1, 0, 0), SW_CUP + 0.5))
    add.append(bx(IX - SW_CUP, IX + 0.5, SW_Y - 15.5, SW_Y + 15.5, 0.5, AXZ))   # kabın altı dolu: desteksiz basılsın
    for s in add:
        tub = tub.fuse(s)

    # --- duvar delikleri
    cut.append(cq.Workplane("YZ").workplane(offset=IX - 1).center(0, AXZ - 2.4)
               .slot2D(15, 11, 90).extrude(T + 2).val())                 # kamera objektifi
    # LED penceresi Ø29; ortasından iki vida deliğini birleştiren 4 mm çubuk + delik çevresinde Ø6 göbek (LED gövdelerine ~0,8 mm)
    # (çubuk LED'lere en az ~2,3 mm uzak, kart 180° dönük takılsa da aynı; desteksiz köprü olarak basılır)
    lw = cyl(LED_WIN / 2, (L / 2 + 1, LED_Y, AXZ), (-1, 0, 0), T + 2)
    keep_bar = bx(IX - 1, L / 2 + 2, LED_Y - LED_HOLE_SP / 2, LED_Y + LED_HOLE_SP / 2, AXZ - 2.0, AXZ + 2.0)
    for dy in (-LED_HOLE_SP / 2, LED_HOLE_SP / 2):
        keep_bar = keep_bar.fuse(cyl(3.0, (L / 2 + 2, LED_Y + dy, AXZ), (-1, 0, 0), T + 4))
    cut.append(lw.cut(keep_bar))
    # çubuk ve göbekler duvar iç yüzünden 1 mm çıkar: kart onlara dayanır, kenardaki dirençler (~0,6) duvara basmaz
    # vida yığını: duvar 3 + 1 + kart 1,6 + somun 2,4 = 8 (M3x8 somunla bitişik)
    bar_in = bx(IX - 1.0, IX + 0.5, LED_Y - LED_HOLE_SP / 2, LED_Y + LED_HOLE_SP / 2, AXZ - 2.0, AXZ + 2.0)
    for dy in (-LED_HOLE_SP / 2, LED_HOLE_SP / 2):
        bar_in = bar_in.fuse(cyl(3.0, (IX + 0.5, LED_Y + dy, AXZ), (-1, 0, 0), 1.5))
        bar_in = bar_in.cut(cyl(1.7, (IX + 1, LED_Y + dy, AXZ), (-1, 0, 0), 3))
    tub = tub.fuse(bar_in)
    a_ = 13.5 * 0.7071; zt_ = AXZ + a_ + 3.25                                     # damla tepe: Ø27 + 45° çatı, 12,6 düz köprü
    roof = (cq.Workplane("YZ").workplane(offset=L / 2 + 1)
            .polyline([(SW_Y - a_, AXZ), (SW_Y + a_, AXZ), (SW_Y + a_, AXZ + a_), (SW_Y + a_ - 3.25, zt_),
                       (SW_Y - a_ + 3.25, zt_), (SW_Y - a_, AXZ + a_)]).close().extrude(-(SW_CUP + 1)).val())
    cut.append(cyl(13.5, (L / 2 + 1, SW_Y, AXZ), (-1, 0, 0), SW_CUP + 1).fuse(roof)   # anahtar gömme kabı (Ø27, damla tepe)
               .fuse(cyl(SW_D / 2, (IX - SW_CUP + 4, SW_Y, AXZ), (-1, 0, 0), 5)))  # + anahtar deliği (kap dibi)
    cut.append(cq.Workplane("YZ").workplane(offset=-L / 2 - 1).center(CAT6_Y, CAT6_Z)
               .rect(13.5, 16.5).extrude(T + 2).edges("|X").fillet(2).val())  # Cat6 (RJ45 geçer)
    # yan duvar havalandırma (fan emişi): sağda pertinaksın yanı, solda batarya önü
    for sy, xs in ((-1, [i * 8.0 for i in range(-3, 4)]), (1, [20.0, 28.0, 36.0, 44.0])):
        for x in xs:
            yw = sy * (W / 2 + 1)
            cut.append(bx(x - 1.6, x + 1.6, min(yw, sy * (IY - 1)), max(yw, sy * (IY - 1)), AXZ - 7, AXZ + 7))
    tub = tub.cut(comp(cut))
    # --- ön mandallar (cep + gövde kulağı) ve arka menteşe topuzları
    for y in LATCH_Y:
        tub = MD.tub_latch(tub, L, y, IX, FLOOR, HT)
    tub = MD.tub_hinge(tub, L, H, HT)
    # LED çubuğu ve göbekleri pencerenin üstünde havada başlıyor: pencere alt kenarından kırılan ince destekler
    # pencere kesildikten sonra eklenir (yoksa kesim siler). Koordinatörün STL düzeltmesinin kaynağa taşınmış hâli.
    for dy, top, w, xc in ((-12.0, AXZ - 3.14, 3.6, IX + 1.1), (12.0, AXZ - 3.14, 3.6, IX + 1.1), (0.0, AXZ - 2.25, 3.0, IX + 1.4)):   # göbek altı yarım katman (0,14) boşluk: bağlanır ama kırılır
        r_ = math.sqrt((LED_WIN / 2) ** 2 - dy ** 2)
        bot = AXZ - r_ - 0.6
        tub = tub.fuse(bx(xc - w / 2, xc + w / 2, LED_Y + dy - 0.6, LED_Y + dy + 0.6, bot, top))
    return tub.clean()


# ---------------------------------------------------------------- kapak
def make_lid():
    lid = rrect(0, 0, L, W, R_OUT, HT, H)
    lip_o = rrect(0, 0, 2 * IX - 0.8, 2 * IY - 0.8, R_OUT - T - 0.4, HT - 2.5, HT + 0.5)
    lip_i = rrect(0, 0, 2 * IX - 4.8, 2 * IY - 4.8, 0.6, HT - 3.5, HT + 1)
    lip = lip_o.cut(lip_i)
    lip = lip.cut(bx(IX - 6, IX + 1, LED_Y - LED_D / 2 - 1.5, LED_Y + LED_D / 2 + 1.5, HT - 4, HT + 0.2))  # LED için dudak boşluğu
    lip = lip.cut(bx(IX - SW_CUP - 2, IX + 1, SW_Y - 17.5, SW_Y + 17.5, HT - 4, HT + 0.2))           # anahtar kabı için dudak boşluğu
    for y in LATCH_Y:                                                                                   # mandal cebi
        ya, yb = MD.lid_lip_clear(y)
        lip = lip.cut(bx(IX - 13.5, IX + 1, ya, yb, HT - 4, HT + 0.2))
    lip = lip.cut(bx(-IX - 1, -IX + 6, -IY - 1, IY + 1, HT - 4, HT + 0.2))                            # arka dudak yok (menteşe hizalar)
    lid = lid.fuse(lip)
    # hoparlör halkası (kapak altında, Ø40 hoparlör içine oturur; yapıştırma/kelepçe)
    ring = cyl(SPK_D / 2 + 2.0, (SPK[0], SPK[1], HT - 4), (0, 0, 1), 4.2).cut(cyl(SPK_D / 2 + 0.3, (SPK[0], SPK[1], HT - 5), (0, 0, 1), 6))
    lid = lid.fuse(ring)
    # kapak kaburgaları (2 mm kapağı sertleştirir): 1,6 x 3 mm, fan/hoparlör/anahtar/LED dışında
    RIB_H = 3.0
    ribs = [bx(-IX + 1, 79, y - 0.8, y + 0.8, HT - RIB_H, HT + 0.1) for y in (-80.0, -45.0, 55.0, 85.0)]
    ribs += [bx(x - 0.8, x + 0.8, -IY + 1, IY - 1, HT - RIB_H, HT + 0.1) for x in (-85.0, -50.0, 50.0)]
    for r_ in ribs:
        lid = lid.fuse(r_)
    if TS.HUMP:   # 38 mm kasada dik ADXL için kabarık cep
        top = ADXL[5] + 1.5
        lid = lid.fuse(rrect((ADXL[0] + ADXL[1]) / 2, (ADXL[2] + ADXL[3]) / 2, ADXL[1] - ADXL[0] + 9.2, ADXL[3] - ADXL[2] + 9.2, 3, HT, top + 1.6))
        lid = lid.cut(rrect((ADXL[0] + ADXL[1]) / 2, (ADXL[2] + ADXL[3]) / 2, ADXL[1] - ADXL[0] + 6, ADXL[3] - ADXL[2] + 6, 2, HT - 1, top))
    # ön mandal kulakları + kanca yuvaları, arka menteşe
    for y in LATCH_Y:
        lid = MD.lid_latch(lid, L, y, HT, H)
    lid = MD.lid_hinge(lid, L, H, HT)
    # fanlar: ızgara + 4 vida deliği (fanın kendi vidaları)
    cut = []
    for (fx, fy) in (FAN1, FAN2):
        for sx in (-1, 1):
            for sy in (-1, 1):
                cut.append(cyl(1.7, (fx + sx * FAN_SP / 2, fy + sy * FAN_SP / 2, HT - 4), (0, 0, 1), LID + 6))
        for (x, y) in hex_grid(fx, fy, 12.5, 4.2):
            cut.append(cyl(1.6, (x, y, HT - 4), (0, 0, 1), LID + 6))
    for (x, y) in hex_grid(SPK[0], SPK[1], 16.0, 4.0):
        cut.append(cyl(1.4, (x, y, HT - 4), (0, 0, 1), LID + 6))
    lid = lid.cut(comp(cut))
    return lid.clean()


def make_wheel():
    """rev 2 jantı + iç yüzde vida başı boşluğu (r 5..13, 1,5 mm). Eksen +Z, iç yüz z=0."""
    from robot_cad import make_rim
    r = make_rim()
    rel = cyl(13.0, (0, 0, -1), (0, 0, 1), 2.5).cut(cyl(5.0, (0, 0, -2), (0, 0, 1), 5))
    return r.cut(rel).clean()


def export(shape, name):
    cq.exporters.export(shape, os.path.join(OUT, name + ".stl"), tolerance=0.05, angularTolerance=0.15)


if __name__ == "__main__":
    parts = {"kasa": make_tub(), "kapak": make_lid()}
    for k, s in parts.items():
        export(s, k)
        bb = s.BoundingBox()
        print(f"{k:8s} {bb.xlen:6.1f} x {bb.ylen:6.1f} x {bb.zlen:6.1f} solids={len(s.Solids())} "
              f"valid={s.isValid()} {s.Volume() / 1000 * 1.24:.0f} g dolu")
