# Baskı yönünde aşağı bakan (desteksiz) yüzleri bulur ve kümeler. Kullanım: python3 sarkma.py dosya.stl [ters]
import sys, trimesh, numpy as np
m = trimesh.load(sys.argv[1])
if len(sys.argv) > 2: m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0]))
m.apply_translation([0, 0, -m.bounds[0][2]])
n = m.face_normals; c = m.triangles_center
down = (n[:, 2] < -0.72) & (c[:, 2] > 0.3)          # tabla dışında, 45°'den dik aşağı bakan
idx = np.where(down)[0]
sub = m.submesh([idx], append=True) if len(idx) else None
if sub is None: print("aşağı bakan yüz yok"); sys.exit()
for part in sorted(sub.split(only_watertight=False), key=lambda p: -p.area):
    b = part.bounds; w = b[1] - b[0]
    if part.area < 2: continue
    print(f"alan {part.area:7.1f} mm2  x {b[0][0]:7.1f}..{b[1][0]:7.1f}  y {b[0][1]:7.1f}..{b[1][1]:7.1f}  z {b[0][2]:5.1f}  boyut {w[0]:.1f} x {w[1]:.1f}")
