"""Offline exact mesh and mount checks, independent of rendered previews."""
import json
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_09 as u


def check():
    data=json.loads((u.OUT/'geometry.json').read_text(encoding='utf8'))
    checks=[]
    for o in data['objects']:
        if o['category'] in ('Immutable original cabin','Native rig helpers'):continue
        edges=defaultdict(list);uv_bad=0
        for g in o['groups']:
            for t in np.array(g['corners']):
                p=[tuple(v[:3]) for v in t];uv=t[:,6:8];x=uv[1]-uv[0];y=uv[2]-uv[0]
                uv_bad+=int(abs(x[0]*y[1]-x[1]*y[0])<1e-12)
                for a,b in zip(p,p[1:]+p[:1]):edges[tuple(sorted((a,b)))].append((a,b))
        row=dict(name=o['name'],open_edges=sum(len(v)==1 for v in edges.values()),
                 nonmanifold=sum(len(v)>2 for v in edges.values()),
                 wrong_winding=sum(len(v)==2 and v[0]==v[1] for v in edges.values()),zero_uv=uv_bad)
        assert row['nonmanifold']==row['wrong_winding']==row['zero_uv']==0,row
        if o['name']!='Canopy_seat_and_forward_belly':assert row['open_edges']==0,row
        checks.append(row)
    fit=json.loads((u.OUT/'pylon_fit.json').read_text())
    for row in fit:
        pad=next(o for o in data['objects'] if o['name']=='Square_pylon_'+row['name'])
        axis=row['axis'];side=row['side'];axes=[i for i in range(3) if i!=axis]
        vertices=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in pad['groups']])
        lo=vertices.min(0);hi=vertices.max(0)
        assert abs((hi-lo)[axes[0]]-(hi-lo)[axes[1]])<1e-7,row
        sources=[o for o in data['objects'] if o['owner']==row['owner'] and 'Square_pylon' not in o['name']]
        if 'Weapon01' in row['name'] or 'Weapon02' in row['name']:sources=[o for o in sources if o['name']==('Port' if side<0 else 'Starboard')+'_Lower_cockpit_to_arch_transition']
        if 'Keel' in row['name']:sources=[o for o in sources if 'Detailed_native_profile_keel' in o['name']]
        distances=[];engagement=[]
        for x in np.linspace(lo[axes[0]]+.001,hi[axes[0]]-.001,9):
            for y in np.linspace(lo[axes[1]]+.001,hi[axes[1]]-.001,9):
                a=u.intersections(sources,axis,[x,y]);p=u.intersections([pad],axis,[x,y]);inside=p[0] if side>0 else p[1]
                distances.append(side*(inside-(a[0] if side>0 else a[1])))
                engagement.append(side*((a[1] if side>0 else a[0])-inside))
        row.update(sampled_opposite_clearance_min=min(distances),sampled_engagement_min=min(engagement),samples=81)
        assert min(distances)>.01,row
        assert min(engagement)>-.001,row
        cap=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in pad['groups'] if g['material']==u.WP])
        center=cap.mean(0);near=[]
        for other in data['objects']:
            if other['category']=='Native rig helpers':continue
            xyz=np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in other['groups']])
            if xyz[:,axis].min()<center[axis]+.35 and xyz[:,axis].max()>center[axis]-.35:near.append(other)
        whole=u.intersections(near,axis,center[axes])
        outer=whole[1] if side>0 else whole[0]
        assert abs(outer-center[axis])<1e-6,(row['name'],'weapon plate is hidden',outer,center[axis])
        row['weapon_plate_uncovered_locally']=True
    u.b.dump(u.OUT/'mesh_and_pad_checks.json',dict(meshes=checks,pads=fit,status='passed'))
    print('Mesh and pads passed:',len(checks),len(fit))

if __name__=='__main__':check()
