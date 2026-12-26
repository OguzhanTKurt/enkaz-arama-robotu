import math, numpy as np, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from shapely.affinity import rotate, translate
from shapely.geometry import Point
import mandal as M
P = M.profiles()

def draw(ax, g, fc, ec="k", a=1.0, lw=0.8):
    gs = getattr(g, "geoms", [g])
    for p in gs:
        x, y = p.exterior.xy; ax.fill(x, y, fc=fc, ec=ec, alpha=a, lw=lw)
        for i in p.interiors:
            x, y = i.xy; ax.fill(x, y, fc="white", ec=ec, lw=lw)

def pose(th):
    prev = 0.0; best = None
    for dz in np.linspace(-0.6, 5, 5601):
        Bn = M.B + [0, dz]; v = M.PK - M.B; t = math.radians(th)
        pk = Bn + [v[0]*math.cos(t) - v[1]*math.sin(t), v[0]*math.sin(t) + v[1]*math.cos(t)]
        e = abs(np.linalg.norm(pk - M.PT) - M.L2)
        if best is None or e < best[0]: best = (e, dz, pk)
    return best

fig, axs = plt.subplots(1, 3, figsize=(13, 6.2))
titles = ["1) Kapalı: kol ölü noktayı geçmiş, kapağı aşağı çeker",
          "2) Kolun altını dışa çek (~25°): kilit açılır", "3) Kapak birkaç mm kalkar, kanca milden çıkar"]
for ax, th, ttl in zip(axs, (0, 25, 37), titles):
    e, dz, pk = pose(th)
    a0 = math.degrees(math.atan2(*(M.PK - M.PT)[::-1])); a1 = math.degrees(math.atan2(*(pk - M.PT)[::-1]))
    draw(ax, P["govde_cep"], "#f2b27a"); draw(ax, P["govde_kulak"], "#e08a3c")
    lift = (0, dz) if th else (0, 0)
    for k in ("kapak_plaka", "kapak_kulak"):
        draw(ax, translate(P[k], *lift), "#9ec5e8")
    draw(ax, translate(P["kilif"], *lift), "#666")
    lev = rotate(P["kol_yanak"], th, origin=tuple(M.B)); lev = translate(lev, *lift)
    draw(ax, lev, "#3a3a3a", a=0.85)
    lnk = rotate(P["bag_plaka"], a1 - a0, origin=tuple(M.PT)); draw(ax, lnk, "#2e8b57", a=0.9)
    for c, txt in ((M.PT, ""), (pk, ""), (M.B + lift, "")):
        ax.add_patch(plt.Circle(c, M.M3_CLR/2, fc="white", ec="k", lw=0.6))
    ax.set_xlim(-12, 10); ax.set_ylim(4, 40); ax.set_aspect("equal"); ax.set_title(ttl, fontsize=9)
    ax.axvline(0, color="#999", lw=0.6, ls="--"); ax.set_xticks(range(-10, 11, 5))
    ax.set_xlabel("dışarı (mm) ->  (0 = kasa ön yüzü)")
axs[0].set_ylabel("yükseklik (mm)")
axs[0].text(-11.5, 36.6, "kapak", fontsize=8, color="#1f5f99"); axs[0].text(-11.5, 20, "kasa\nduvarı", fontsize=8, color="#8a4a12")
axs[0].text(5.0, 25, "kol", fontsize=8); axs[0].text(-1, 18, "bağlantı", fontsize=7, color="#2e8b57", rotation=80)
axs[0].text(-9.8, 30.5, "M3 + Ø5 kılıf", fontsize=7)
fig.suptitle("Ön mandal (yandan kesit). Mekanizma fikri: rvmanager, Thingiverse 5251983 (CC BY 4.0)", fontsize=10)
fig.tight_layout(); fig.savefig("mandal_yandan.png", dpi=110)
