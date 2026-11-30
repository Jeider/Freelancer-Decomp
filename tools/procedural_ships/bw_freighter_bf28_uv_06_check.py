"""Independent preservation and straight-rib checks on the saved review mesh."""
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/bw_family/freighter/prototypes/bf28_uv_06'
OLD=OUT.parent/'bf28_uv_05'


def points(o):return np.concatenate([np.asarray(g['corners'])[:,:,:3].reshape(-1,3) for g in o['groups']])


def main():
    old=json.loads((OLD/'geometry.json').read_text('utf8'))
    new=json.loads((OUT/'geometry.json').read_text('utf8'))
    lookup={o['name']:o for o in new['objects']}
    checks=[]
    for o in old['objects']:
        n=o['name'];p=points(o);q=lookup[n]
        if o.get('native'):
            assert o==q;checks.append(dict(object=n,exact_native=True));continue
        roof=n.startswith('Lid |') or 'Upper shoulder' in n
        engine=n.startswith('Central engine') or 'Faceted lower engine' in n
        if not(roof or engine):continue
        p[:,2]-=.2*np.clip(p[:,2]+10.4,0,9.65)
        if n=='Lid | Clipped roof leaves':p[:,1]=5.8-(5.8-p[:,1])*(.19/(5.8-5.7451))
        distance=cKDTree(points(q)).query(p)[0]
        assert distance.max()<2e-5,(n,distance.max())
        checks.append(dict(object=n,maximum_source_vertex_displacement=float(distance.max()),
                           expected_change='common aft translation' if engine else 'longitudinal shortening; roof bed deepening only'))
    stripes=[]
    for o in new['objects']:
        small='Faceted lower engine' in o['name']
        if not(small or o['name'].startswith('Central engine')):continue
        cx=(-5.539 if 'Port' in o['name'] else 5.539) if small else 0
        cy=-1.65 if small else 1.05;start=(7.461 if small else 11.55)-1.93
        sectors=defaultdict(list)
        for g in o['groups']:
            if g['material']!=96856615:continue
            for t in np.asarray(g['corners']):
                nn=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);nn/=np.linalg.norm(nn)
                c=t[:,:3].mean(0)
                if t[:,2].min()<start-1e-4 or nn@np.array([c[0]-cx,c[1]-cy,0])<=.03 or abs(nn[2])>=.92:continue
                sectors[int(round(math.atan2(nn[1],nn[0])/(math.pi/4)))%8].append(t)
        assert len(sectors)==8,(o['name'],sectors.keys())
        residual=[]
        for sector,ts in sectors.items():
            a=np.concatenate(ts);design=np.c_[a[:,:3],np.ones(len(a))]
            coeff=np.linalg.lstsq(design,a[:,6],rcond=None)[0]
            residual.append(float(np.max(abs(design@coeff-a[:,6]))))
        assert max(residual)<1e-7,(o['name'],residual)
        stripes.append(dict(engine=o['name'],eight_sectors=True,maximum_U_affine_residual=max(residual)))
    uv=json.loads((OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio']==0
    materials=json.loads((OUT/'materials.json').read_text('utf8'))
    used={g['material'] for o in new['objects'] for g in o['groups']}
    assert not any('metal' in (materials[str(m)]['name']+' '+str(materials[str(m)].get('texture',''))).lower() for m in used)
    assert (OUT/'authoring_controls.json').read_bytes()==(OLD/'authoring_controls.json').read_bytes()
    r=dict(geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
           preserved_source_vertices=checks,straight_engine_stripes=stripes,
           all_uv_nonzero=True,area_over_4_ratio=0,no_exterior_metal=True,
           historical_controls_exact=True,rig_not_finalized=True)
    (OUT/'preservation_check.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(preserved_components=len(checks),engines=len(stripes),checks='passed')))


if __name__=='__main__':main()
