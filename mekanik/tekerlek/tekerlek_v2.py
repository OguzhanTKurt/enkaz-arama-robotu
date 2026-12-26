import trimesh,numpy as np
from shapely.geometry import Polygon
T=trimesh.transformations; D='/mnt/project-files/kasa-rev3/test-plakasi/'
def cyl(r,z0,z1,n=192):
  c=trimesh.creation.cylinder(radius=r,height=z1-z0,sections=n);c.apply_translation([0,0,(z0+z1)/2]);return c
def xc(r,x0,x1,z):
  c=trimesh.creation.cylinder(radius=r,height=x1-x0,sections=64);c.apply_transform(T.rotation_matrix(np.pi/2,[0,1,0]));c.apply_translation([(x0+x1)/2,0,z]);return c
def bx(x0,x1,y0,y1,z0,z1):
  b=trimesh.creation.box([x1-x0,y1-y0,z1-z0]);b.apply_translation([(x0+x1)/2,(y0+y1)/2,(z0+z1)/2]);return b
U=lambda l:trimesh.boolean.union(l,engine='manifold'); S=lambda a,b:trimesh.boolean.difference([a,b],engine='manifold')
R=lambda m,a:(m.apply_transform(T.rotation_matrix(np.radians(a),[0,0,1])),m)[1]
rim=S(cyl(45,0,18),cyl(42.6,-1,19))
w=U([rim,cyl(8,0,18)]+[R(bx(7,43.1,-1.5,1.5,12,18),60*k) for k in range(6)])
gr=[S(cyl(46,z-1.6,z+1.6),cyl(44,z-2,z+2)) for z in (5.4,12.6)]
shaft=S(cyl(2.1,-1,19),bx(1.6,5,-5,5,-2,20))
loc=[shaft,xc(1.6,0,12,5),bx(3.8,6.4,-3,3,2,19),xc(3.25,39,47,5)]
rec=S(cyl(13,-1,1.5),cyl(5,-2,3))
# oyuk yalniz gobekte (cembere degmez)
w=S(w,U([R(c,30) for c in loc]+gr+[rec]))
w.apply_transform(T.rotation_matrix(np.pi,[1,0,0]));w.apply_translation([0,0,18])
w.export('nw.stl');w=trimesh.load('nw.stl')
print(w.is_watertight,w.body_count,w.bounds.round(2).tolist(),w.volume/1000*1.24)
