# Katman katman ada taraması: bir katmanda, altındaki katmanla hiç örtüşmeyen (havada başlayan) bölge var mı?
import sys, trimesh, numpy as np
from shapely.ops import unary_union
m = trimesh.load(sys.argv[1])
if len(sys.argv) > 2: m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
m.apply_translation([0, 0, -m.bounds[0][2]])
H = 0.28; prev = None; bad = 0
for z in np.arange(H / 2, m.bounds[1][2], H):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if s is None: prev = None; continue
    p2, _ = s.to_2D(to_2D=np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -z], [0, 0, 0, 1]]))
    polys = [p for p in p2.polygons_full if p.area > 0.3]
    if prev is not None:
        for p in polys:
            if not p.intersects(prev):
                c = p.centroid; print(f"ADA z={z:.2f}  x={c.x:.1f} y={c.y:.1f}  alan {p.area:.1f} mm2"); bad += 1
    prev = unary_union(polys).buffer(0.05) if polys else None
print("ada sayısı:", bad)
