"""Local BF28 review: relocated square pads, cold side belt and flank repair."""
import copy
import json
import shutil
from collections import defaultdict

import numpy as np
import bw_freighter_bactrian_03 as previous
import bw_freighter_bactrian_03_uv as uv

u = previous.u
ROOT, SOURCE = previous.ROOT, previous.OUT
OUT = SOURCE.parent/'bf28_bactrian_04'
WP = previous.WP
GRAPHITE = 3981549477
PYLONS = []
REPAIRS = []


def section_points(ts, z):
    points=[]
    for t in ts:
        if t[:,2].min()>z+1e-8 or t[:,2].max()<z-1e-8:continue
        for a,b in zip(t,np.roll(t,-1,axis=0)):
            if abs(a[2]-z)<1e-8:points.append(a[:3])
            if (a[2]-z)*(b[2]-z)<0:
                points.append((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:3])
    return np.array(points)


def repair_flank(objects):
    """Rebuild the thin front return between its two actual adjoining edges.

    The historical skin and inset were triangulated independently. Their
    diagonal boundary interpolations differ, leaving fine open/raised seams.
    A common set of longitudinal stations joins them without a loose cover.
    """
    for sign,side in [(-1,'Port'),(1,'Starboard')]:
        obj=next(o for o in objects if o['name']==side+' | Continuous shell and stepped recess entry')
        neighbours=[o for o in objects if o['name'] in [side+' | Upper bevel frame and recessed quadrilateral',
                                                       side+' | Lower inset wall beneath the upper return']]
        inner=np.concatenate([u.triangles(o) for o in neighbours])
        rows=defaultdict(list);removed=[]
        z0,z1=-7.32,-4.544
        for g in obj['groups']:
            for t in np.array(g['corners']):
                n=u.normal(t)
                if not (n[1]<-.1 and n[2]>.2 and abs(n[0])<.85 and t[:,2].min()<z1 and t[:,2].max()>z0):
                    rows[g['material']].append(t);continue
                parts=[t]
                for z in (z0,z1):parts=[a for b in parts for a in u.split.split_triangle(b,[0,0,1,-z])]
                for part in parts:
                    if z0+1e-8<part[:,2].mean()<z1-1e-8:removed.append(part)
                    else:rows[g['material']].append(part)
        assert removed,side
        old=np.array(removed)
        remaining=np.concatenate([np.array(v) for v in rows.values()])
        local=remaining[(remaining[:,:,2].max(1)>=z0)&(remaining[:,:,2].min(1)<=z1)]
        stations=np.unique(np.round(np.r_[old[:,:,2].ravel(),inner[:,:,2].ravel(),local[:,:,2].ravel(),z0,z1],8))
        stations=stations[(stations>=z0)&(stations<=z1)]
        pairs=[];offsets=[]
        for z in stations:
            prev=section_points(old,z)
            if not len(prev):continue
            outer_hint=prev[np.argmax(prev[:,1])]
            skin=section_points(local,z)
            # Skin boundary has the same Y/Z and its own precise X. Prefer
            # that boundary, not the independently interpolated old return.
            dist=abs(skin[:,1]-outer_hint[1])
            skin=skin[dist<dist.min()+1e-7]
            outer=skin[np.argmin(abs(skin[:,0]-outer_hint[0]))]
            border=section_points(inner,z)
            edge=border[border[:,1]>border[:,1].max()-1e-7]
            inside=edge[np.argmax(edge[:,0]*sign)]
            old_inner=prev[np.argmin(prev[:,1])]
            offsets.append(float(np.linalg.norm(inside-old_inner)))
            pairs.append(np.array([outer,inside]))
        # UV-only vertices on straight portions do not require new geometry.
        # Keep every real bend in either edge, including the inset's stations.
        reduced=[]
        for pair in pairs:
            reduced.append(pair)
            while len(reduced)>2:
                a,b,c=reduced[-3:]
                f=(b[0,2]-a[0,2])/(c[0,2]-a[0,2])
                if np.max(abs(a+(c-a)*f-b))>1e-7:break
                reduced.pop(-2)
        pairs=reduced
        builder=u.B();length=0
        for a,b in zip(pairs,pairs[1:]):
            q=np.array([a[0],b[0],b[1],a[1]])
            step=np.linalg.norm(b[0]-a[0]);wa=np.linalg.norm(a[1]-a[0]);wb=np.linalg.norm(b[1]-b[0])
            # A calm border follows the full diagonal by physical arc length.
            tex=np.array([[length,0],[length+step,0],[length+step,wb],[length,wa]])*.18+[.02,.88]
            builder.face(q,u.P,(0,0,1,1),normal=[sign,0,0],uv=tex)
            length+=step
        for g in builder.groups():rows[g['material']].extend(g['corners'])
        obj['groups']=u.groups(rows)
        REPAIRS.append(dict(name=obj['name'],removed_triangles=len(old),stations=len(pairs),
            maximum_old_inner_mismatch=max(offsets),z_interval=[z0,z1],
            method='Replace front return; shared stations on actual host and inset edges',
            outer_edge=[p[0] for p in pairs],inner_edge=[p[1] for p in pairs]))


def fitted_pylon(objects, name, host_names, axis, sign, center, half):
    hosts = [o for o in objects if o['name'] in host_names]
    axes = [i for i in range(3) if i != axis]
    # First fit the host's local slope. The square is then constructed in that
    # tangent plane, so both the base and cap follow a pitched shelf correctly.
    q = np.array([np.array(center)+[a,b] for a in (-half,0,half) for b in (-half,0,half)])
    heights = np.array([previous.elite.intersections(hosts,axis,v)[1 if sign>0 else 0] for v in q])
    slope = np.linalg.lstsq(np.c_[q-np.array(center),np.ones(len(q))],heights,rcond=None)[0]
    normal = np.zeros(3);normal[axis]=sign;normal[axes]=-sign*slope[:2];normal=u.normalize(normal)
    origin = np.zeros(3);origin[axes]=center;origin[axis]=slope[2]
    along = np.eye(3)[axes[0]]
    along=u.normalize(along-normal*(along@normal))
    across=np.cross(normal,along)
    basis=np.c_[along,across,normal]
    local=[]
    for obj in hosts:
        t=u.triangles(obj).copy();t[:,:,:3]=(t[:,:,:3]-origin)@basis
        local.append(dict(groups=[dict(material=u.P,corners=t)]))
    samples=[previous.elite.intersections(local,2,[a,b])[1]
             for a in np.linspace(-half,half,13) for b in np.linspace(-half,half,13)]
    root=min(samples)-.012
    cap=max(samples)+.125
    assert cap-root<.26,(name,'Host is too uneven for a compact pad',cap-root)
    foot=np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*half
    base=np.c_[foot,np.full(4,root)]@basis.T+origin
    top=np.c_[foot*.76,np.full(4,cap)]@basis.T+origin
    builder=u.B()
    for i in range(4):
        j=(i+1)%4;q=np.array([base[i],base[j],top[j],top[i]])
        n=u.normalize((base[i]+base[j])/2-base.mean(0))
        a=u.normalize(q[1]-q[0]);b=u.normalize(np.cross(u.normal(np.c_[q[:3],np.zeros((3,5))]),a))
        tex=np.c_[q@a,q@b]*.22+[.57,.79]
        builder.face(q,u.P,(0,0,1,1),normal=n,uv=tex)
    builder.face(base,u.P,(0,0,1,1),normal=-normal,uv=foot*.2+[.7,.8])
    builder.face(top,WP,(0,0,1,1),normal=normal,uv=[[0,0],[1,0],[1,1],[0,1]])
    objects.append(dict(name=name,category='Elite square surface-fitted pylon',groups=builder.groups()))
    PYLONS.append(dict(name=name,hosts=host_names,axis=axis,sign=sign,center=center,half=half,
        origin=origin,normal=normal,base_corners=base,cap_corners=top,footprint_samples=len(samples),
        host_height_range=[min(samples),max(samples)],embed=.012,height=cap-root,
        square_cap=2*half*.76,reference='Elite tapered square pad; tangent-plane mounting'))


def pylons(objects):
    replace=('wing weapon pad','aft shelf equipment pad')
    objects[:]=[o for o in objects if not any(o['name'].endswith(n) for n in replace)]
    for sign,side in [(-1,'Port'),(1,'Starboard')]:
        fitted_pylon(objects,side+' | wing weapon pad',
            [side+' | Solid tapered wing with broad root bevels'],1,1,[sign*8.05,4.10],.27)
        fitted_pylon(objects,side+' | aft shelf equipment pad',
            ['Lower aft deck above engine collar'],1,1,[sign*1.43,7.18],.24)
        fitted_pylon(objects,side+' | aft flank equipment pad',
            [side+' | Continuous shell and stepped recess entry',
             'Continuous forebody | deeper cabin belly and lower chine'],0,sign,[.90,7.30],.25)


def side_belt(objects):
    changed=[]
    crops=[(.015,.705,.985,.825),(.02,.865,.98,.98),(.015,.015,.98,.115)]
    for obj in objects:
        name=obj['name']
        if not (name in ('BF28 | Broad flat prow with side bevels',
                         'BF28 | Wide cabin terraces and outer chines',
                         'Continuous forebody | deeper cabin belly and lower chine')):continue
        rows=defaultdict(list);sides=defaultdict(list)
        for g in obj['groups']:
            for t in np.asarray(g['corners']):
                n=u.normal(t)
                if abs(n[0])<.75:
                    rows[g['material']].append(t);continue
                pieces=[t]
                for y in (-.60,.60):
                    pieces=[a for part in pieces for a in u.split.split_triangle(part,[0,1,0,-y])]
                for part in pieces:
                    # The aft taper raises the lower belt slightly; use its
                    # existing side plane as a whole instead of a clipped wedge.
                    p=part[:,:3].mean(0)
                    belt=(-.60001<=p[1]<=.60001) or (name.startswith('Continuous') and p[2]>4.22 and abs(n[1])<.03)
                    if belt:sides[1 if n[0]>0 else -1].append(part.copy())
                    else:rows[g['material']].append(part)
        for sign,values in sides.items():
            ts=np.array(values)
            # Same world-space phase on both sides and across all body pieces.
            xy=ts[:,:,[2,1]].copy()
            uv.patch_grid(ts,xy,GRAPHITE,crops,1,.135,rows,name+' | cold waist belt')
        obj['groups']=u.groups(rows)
        if sides:changed.append(name)
    return changed


def main():
    assert shutil.disk_usage(ROOT).free>8*1024**3
    validation=json.loads((SOURCE/'validation.json').read_text('utf8'))
    for filename,key in [('geometry.json','geometry_sha256'),('bw_pir_freighter_bf28.blend','blend_sha256')]:
        assert u.digest(SOURCE/filename)==validation[key], 'Source changed: inspect manual edits'
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));objects=data['objects']
    repair_flank(objects)
    changed=side_belt(objects)
    pylons(objects)
    data.update(triangles=sum(len(g['corners']) for o in objects for g in o['groups']),
        scope='Moved wing pads, tangent-mounted shelf pads, paired aft flank pads, cold longitudinal belt and local flank repair.')
    OUT.mkdir(exist_ok=True,parents=True)
    u.mesh.dump(OUT/'geometry.json',data)
    for filename in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json'):
        shutil.copyfile(SOURCE/filename,OUT/filename)
    for src in SOURCE.glob('user_*.png'):shutil.copyfile(src,OUT/src.name)
    for token,label in [('k9oUEw','wing_pad'),('xtsh7B','aft_pads'),('6iOZpC','shelf_pads'),
                        ('yYtVuF','side_belt'),('Rk6qF2','flank_intersection')]:
        src=ROOT.__class__('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+token+'.png')
        shutil.copyfile(src,OUT/('user_'+label+'.png'))
    report=json.loads((SOURCE/'geometry_check.json').read_text('utf8'))
    existing=[p for p in report['pylons'] if p['name'] in [o['name'] for o in objects]
              and p['name'] not in [p['name'] for p in PYLONS]]
    report.update(source_geometry_sha256=validation['geometry_sha256'],source_blend_sha256=validation['blend_sha256'],
                  pylons=existing+PYLONS,changed_geometry=[p['name'] for p in PYLONS]+[r['name'] for r in REPAIRS],
                  changed_belt=changed,flank_repairs=REPAIRS)
    u.mesh.dump(OUT/'geometry_check.json',report)
    u.mesh.dump(OUT/'uv_recipes.json',dict(charts=uv.CHARTS,material=GRAPHITE,
        policy='Existing shared graphite palette; calm panel256 belt; outside belt all previous UVs retained.'))
    u.native.OUT=OUT
    u.mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=data['triangles'],pads=len(report['pylons']))))


if __name__=='__main__':main()
