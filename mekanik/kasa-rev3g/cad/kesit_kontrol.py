# kesit konturlari birbirini kesiyor mu?
import trimesh,sys,numpy as np
from shapely.geometry import LineString
from shapely.strtree import STRtree
def bad(f,step=.4):
  m=trimesh.load(f);out={}
  for ax in (2,0,1):
    n=np.eye(3)[ax];i=[k for k in range(3) if k!=ax]
    for z in np.arange(m.bounds[0][ax]+.137,m.bounds[1][ax],step if ax==2 else step*4):
      s=m.section(n,n*z)
      if s is None: continue
      L=[LineString(d[:,i]) for d in s.discrete if len(d)>2]
      t=STRtree(L);c=[]
      for a,l in enumerate(L):
        if not l.is_simple:c.append(np.round(l.centroid.coords[0],1).tolist())
        for b in t.query(l):
          if b>a and l.crosses(L[b]): c.append(np.round(l.intersection(L[b]).centroid.coords[0],1).tolist())
      if c: out['xyz'[ax]+str(round(z,1))]=c
  return out
for f in sys.argv[1:]:
  o=bad(f);print(f.split('/')[-1],len(o),'kotu kesit');[print('  ',k,len(v),v[:3]) for k,v in list(o.items())[:40]]
