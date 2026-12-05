"""Read-only measurements for the second CMP review."""
import json
from collections import defaultdict
import numpy as np
import bw_freighter_bactrian_cmp_01 as b

data=json.loads((b.OUT/'geometry.json').read_text('utf8'))
counts=defaultdict(int)
for e in data['objects']:
    a=b.u.triangles(e)
    counts[e['owner']]+=len(a)
    if e['name'] not in ('Port | Upper bevel frame and recessed quadrilateral',
                         'Central engine | shoulder collar and tapered nozzle',
                         'Continuous forebody | deeper cabin belly and lower chine'):
        continue
    planes=defaultdict(list)
    for t in a:
        n=b.u.normal(t)
        planes[tuple(np.round(np.r_[n,n@t[0,:3]],4))].append(t)
    print(e['name'])
    for p,ts in sorted(planes.items(),key=lambda item:len(item[1]),reverse=True)[:12]:
        q=np.array(ts)
        print(len(q),p,'area',round(b.u.native.area(q[:,:,:3]).sum(),3),
              'bounds',np.round(q[:,:,:3].min((0,1)),2),np.round(q[:,:,:3].max((0,1)),2))
print('OWNERS',dict(counts))
hp=json.loads((b.OUT.parent/'bf28_cmp_02/source/user_controls.json').read_text('utf8'))
for h in hp['hardpoints']:
    print(h['name'],h['owner'],h['values']['Position'])
