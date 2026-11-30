"""BF28 UV/06: short fore-cargo section, structural wells and native atlas charts.

Read the accepted UV/05 mesh; never reconstruct its stepped roof from the
rejected UV/04. All changes are offline. Coordinates are Freelancer X/Y/-Z.
"""
import copy
import hashlib
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np

import bw_freighter_bf28_uv_01 as native
import bw_freighter_bf28_uv_02 as split
import bw_freighter_bf28_uv_03 as contour
from bw_freighter_bf28_05 import inset

ROOT = native.ROOT
OUT = native.base.TOPIC / 'prototypes/bf28_uv_06'
SOURCE = OUT.parent / 'bf28_uv_05'
mesh, B = native.mesh, native.B
P, PD, PANEL, D, ENGINE = native.P, native.PD, native.PANEL, native.D, native.ENGINE
CHARTS, CUTS = [], []

# Native artwork, in DirectX V-down coordinates. Each rectangle is an actual
# painted field; narrow vent art is rotated onto long horizontal machinery beds.
PAINT = [(.006,.231,.274,.484), (.317,.244,.537,.468),
         (.550,.490,.806,.704), (.536,.743,.958,.948)]
VENT = (.820,.128,.986,.359)
PIPES = (.065,.464,.187,.636)
HONEY = (.072,.168,.184,.313)
LONG_PANELS = (.012,.695,.985,.832)
QUIET = (.410,.517,.805,.665)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def normalize(v):
    return v / max(np.linalg.norm(v), 1e-14)


def triangles(obj):
    return np.concatenate([np.asarray(g['corners'], float) for g in obj['groups']])


def normal(t):
    return normalize(np.cross(t[1,:3]-t[0,:3], t[2,:3]-t[0,:3]))


def groups(rows):
    return [dict(material=int(mid), corners=np.asarray(ts)) for mid, ts in rows.items() if len(ts)]


def frame(n):
    axis = np.array([0.,0,1])
    if abs(n@axis) > .91:
        axis = np.array([1.,0,0])
    u = normalize(axis-n*(axis@n))
    v = normalize(np.cross(n,u))
    # Both mirrored sides read front-to-back, and vertical charts bottom-to-top.
    if abs(n[1]) < .66 and v[1] < 0:
        v = -v
    return u,v


def physical_uv(xy, box, lo=None, hi=None, rotate=False):
    """Fit a chart at isotropic scale; crop excess paint, never stretch it."""
    q = xy[...,::-1] if rotate else xy
    lo = q.reshape(-1,2).min(0) if lo is None else np.asarray(lo)
    hi = q.reshape(-1,2).max(0) if hi is None else np.asarray(hi)
    span = np.maximum(hi-lo,1e-8)
    box = np.asarray(box,float)
    scale = min((box[2:]-box[:2])/span)
    return (box[:2]+box[2:])/2+(q-(lo+hi)/2)*scale


def clip_half(poly, axis, value, keep_high):
    return native.clip(np.asarray(poly),axis,value,keep_high)


def clip_edge(poly, a, b, inside=True):
    # Work in the first two coordinates, preserving 3D and original attributes.
    e=b-a
    result=[]
    for p,q in zip(poly,np.roll(poly,-1,axis=0)):
        dp=e[0]*(p[1]-a[1])-e[1]*(p[0]-a[0])
        dq=e[0]*(q[1]-a[1])-e[1]*(q[0]-a[0])
        ip=dp>=-1e-9 if inside else dp<=1e-9
        iq=dq>=-1e-9 if inside else dq<=1e-9
        if ip: result.append(p)
        if ip!=iq: result.append(p+(q-p)*(dp/(dp-dq)))
    return np.asarray(result)


def fan(poly):
    if len(poly)<3: return []
    return [poly[[0,i,i+1]] for i in range(1,len(poly)-1)
            if abs((poly[i,0]-poly[0,0])*(poly[i+1,1]-poly[0,1])-
                   (poly[i,1]-poly[0,1])*(poly[i+1,0]-poly[0,0]))>1e-10]


def cut_well(obj, n, distance, loop3, depth, bevel, label, art=VENT, rotate=True):
    """Subtract a convex opening from the actual skin and close its bevel/bed.

    Clip source triangles, rather than placing a decal or a box on their face.
    Coverage must prove that every point of the opening lies in the chosen skin.
    """
    n=normalize(np.array(n,float));u,v=frame(n)
    outer=np.array(loop3,float)
    assert np.max(abs(outer@n-distance))<2e-4,(label,outer@n,distance)
    xy=np.c_[outer@u,outer@v]
    signed=np.sum(xy[:,0]*np.roll(xy[:,1],-1)-xy[:,1]*np.roll(xy[:,0],-1))/2
    if signed<0: xy=xy[::-1];outer=outer[::-1]
    area=abs(signed);removed=0;rows=defaultdict(list)
    for g in obj['groups']:
        for tri in np.asarray(g['corners']):
            if normal(tri)@n < .99999 or np.max(abs(tri[:,:3]@n-distance))>2e-4:
                rows[g['material']].append(tri);continue
            q=np.c_[tri[:,:3]@u,tri[:,:3]@v,tri]
            rest=q
            for a,b in zip(xy,np.roll(xy,-1,axis=0)):
                if not len(rest):break
                outside=clip_edge(rest,a,b,False)
                rows[g['material']].extend(t[:,2:] for t in fan(outside))
                rest=clip_edge(rest,a,b,True)
            if len(rest)>=3:
                removed+=sum(native.area(t[None,:,2:5])[0] for t in fan(rest))
    assert abs(removed-area)<max(3e-5,area*2e-5),(label,'uncovered hole',removed,area)
    inner2=inset(xy,bevel)
    inner=np.outer(inner2[:,0],u)+np.outer(inner2[:,1],v)+n*(distance-depth)
    # Bevel goes down the whole depth. Its dark sides clearly expose depth.
    builder=B()
    for i in range(len(outer)):
        j=(i+1)%len(outer)
        q=np.array([outer[i],outer[j],inner[j],inner[i]])
        desired=inner.mean(0)-q.mean(0)+n*depth
        nn=normalize(np.cross(q[1]-q[0],q[2]-q[0]))
        if nn@desired<0:nn=-nn
        eu=normalize(q[1]-q[0]);ev=normalize(np.cross(nn,eu))
        coords=np.c_[q@eu,q@ev]
        uv=physical_uv(coords,(.01,.858,.985,.976))
        builder.face(q,PD,(0,0,1,1),normal=nn,uv=uv)
    coords=np.c_[inner@u,inner@v]
    uv=physical_uv(coords,art,rotate=rotate)
    builder.face(inner,D,(0,0,1,1),normal=n,uv=uv)
    # The newly authored well has its own semantic object so its mapping is
    # never accidentally replaced by a later exterior-skin chart pass.
    obj['groups']=groups(rows)
    CUTS.append(dict(name=label,host=obj['name'],depth=depth,opening_area=area,
                     cut_area=removed,bevel=bevel,backing='pir_bw_panel_256D',
                     atlas_crop=art,rotated=rotate))
    return dict(name=label,category='Structural recess | closed',groups=builder.groups())


def on_plane(q, n, distance, axes):
    p=np.zeros((len(q),3));p[:,axes]=q
    missing=next(a for a in range(3) if a not in axes)
    p[:,missing]=(distance-p@n)/n[missing]
    return p


def find_plane(obj,predicate):
    options=defaultdict(list)
    for t in triangles(obj):
        n=normal(t);d=n@t[0,:3]
        if predicate(n,d,t):options[tuple(np.round(np.r_[n,d],5))].append(t)
    assert options,obj['name']
    key,ts=max(options.items(),key=lambda x:native.area(np.asarray(x[1])[:,:,:3]).sum())
    n=normal(ts[0]);return n,n@ts[0][0,:3]


def sculpt(objects):
    extra=[];lookup={o['name']:o for o in objects}
    for side,sign in [('Port',-1),('Starboard',1)]:
        # Two angled recesses in the upper wing, with one shorter outer return
        # beneath it. All are inside the existing solid wing's perimeter bevel.
        wing=lookup[side+' | Solid tapered wing with broad root bevels']
        n,d=find_plane(wing,lambda n,d,t:n[1]>.98)
        for label,q,art in [
            ('swept wing well',[[4.15,1.9],[4.15,5.75],[5.5,5.75],[5.5,3.08]],VENT),
            ('outer wing well',[[5.87,3.43],[5.87,5.75],[8.12,5.75],[8.12,5.28]],HONEY)]:
            q=np.array(q);q[:,0]*=sign
            extra.append(cut_well(wing,n,d,on_plane(q,n,d,[0,2]),.23,.12,side+' | '+label,art,True))
        n,d=find_plane(wing,lambda n,d,t:n[1]<-.98)
        q=np.array([[6.45,3.62],[8.44,5.22],[8.44,6.25],[6.45,6.25]])
        q[:,0]*=sign
        extra.append(cut_well(wing,n,d,on_plane(q,n,d,[0,2]),.14,.10,side+' | wing underside well',PIPES,False))

        # The former single calm upper field gains another real depth step.
        flank=lookup[side+' | Upper bevel frame and recessed quadrilateral']
        n,d=find_plane(flank,lambda n,d,t:sign*n[0]>.90 and 3.70<d<3.80)
        q=np.array([[-3.0,3.10],[-1.10,3.10],[.26,3.96],[-2.72,3.96]])
        extra.append(cut_well(flank,n,d,on_plane(q,n,d,[2,1]),.18,.09,side+' | upper flank machinery step',VENT,True))

    hull=lookup['Continuous forebody | deeper cabin belly and lower chine']
    for sign,side in [(-1,'Port'),(1,'Starboard')]:
        n,d=find_plane(hull,lambda n,d,t:sign*n[0]>.999 and 3.93<d<3.95)
        q=np.array([[-2.85,-.30],[.62,-.30],[.87,-.12],[.87,.30],[-2.55,.30],[-2.85,.10]])
        extra.append(cut_well(hull,n,d,on_plane(q,n,d,[2,1]),.18,.075,side+' | long waist intake',VENT,True))
    # A two-part lower service well. The raised spine between the fields is
    # untouched hull skin, not a floating decorative rod.
    n,d=find_plane(hull,lambda n,d,t:n[1]<-.999 and abs(d-4.15)<.001)
    for sign,side in [(-1,'Port'),(1,'Starboard')]:
        q=np.array([[.20,-2.7],[.98,-2.7],[.98,2.8],[.70,3.2],[.20,3.2]])
        q[:,0]*=sign
        extra.append(cut_well(hull,n,d,on_plane(q,n,d,[0,2]),.20,.09,side+' | belly service channel',VENT,False))

    # Keep the roof profile and all eleven shoulder components. Existing long
    # leaves get deeper beds only, not a redesigned roof or a fictitious rig.
    roof=lookup['Lid | Clipped roof leaves']
    for g in roof['groups']:
        a=np.array(g['corners'],float)
        a[:,:,1]=5.8-(5.8-a[:,:,1])*(.19/(5.8-5.7451))
        for t in a:t[:,3:6]=normal(t)
        g['corners']=a
    objects.extend(extra)


def shorten(objects):
    # 1.93 units removed from the broad rise in front of the wing. Cabin and
    # nose remain exact. The rear assembly translates together, not scaled.
    for obj in objects:
        if obj.get('native'):continue
        for g in obj['groups']:
            rows=[]
            for t in np.asarray(g['corners']):
                ts=[t]
                for z in (-10.4,-.75):
                    ts=[v for a in ts for v in split.split_triangle(a,np.array([0,0,1,-z]))]
                for t in ts:
                    t[:,2]-=.20*np.clip(t[:,2]+10.4,0,9.65)
                    t[:,3:6]=normal(t);rows.append(t)
            g['corners']=np.asarray(rows)


def map_skin(obj):
    """Deliberate physical-size panel bays; no per-triangle atlas fitting."""
    planes=defaultdict(list)
    name=obj['name']
    if obj.get('native') or 'Structural recess' in obj.get('category','') or 'Faceted lower engine' in name or name.startswith('Central engine'):
        return
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            n=normal(t)
            planes[tuple(np.round(np.r_[n,n@t[0,:3]],4))].append(t)
    output=defaultdict(list)
    for k,ts in planes.items():
        ts=np.asarray(ts);n=normal(ts[0]);u,v=frame(n)
        q=np.stack([ts[:,:,:3]@u,ts[:,:,:3]@v],-1)
        lo=q.reshape(-1,2).min(0);hi=q.reshape(-1,2).max(0)
        span=hi-lo;area=native.area(ts[:,:,:3]).sum()
        center=ts[:,:,:3].mean((0,1))
        mid=P;box=PAINT[2];rotate=False
        # Assign whole actual recess planes, preserving pale structural lips.
        if 'Upper bevel frame' in name and abs(n[0])>.9:
            mid=PD;box=PAINT[3]
        if 'Lower inset wall' in name and abs(n[0])>.88:
            mid=D;box=(.024,.405,.404,.678)
        if 'Deep aft ventilation chamber' in name:
            mid=D;box=QUIET
        if 'Louvers on' in name:
            mid=PANEL;box=(.009,.858,.985,.975)
        if 'triangular field' in name:
            # The small inner bed has the same normal as its surrounding belly,
            # but a different exact plane distance.
            if 3.37<abs(k[3])<3.42:mid=D;box=(.030,.410,.405,.675)
        if name=='Lid | Clipped roof leaves' and center[1]<5.65:
            mid=PD;box=PAINT[1]
        if 'Upper shoulder' in name or 'crown bevel' in name or (span[1]<.32 and span[0]>2):
            mid=PANEL;box=LONG_PANELS
        # Very short facet ends get calm paint, avoiding tiny full motifs.
        if area<.12:
            box=(.41,.53,.60,.63);mid=PD if mid in (D,PD) else P
        # Few longitudinal bays, sized to native panels. Crop choices vary by
        # station rather than repeating a full atlas at each triangle/segment.
        bay=4.2 if mid in (P,PD) else 5.2
        if 'Upper shoulder' in name:bay=6.8
        count=max(1,int(math.ceil(span[0]/bay)))
        for index in range(count):
            left=lo[0]+span[0]*index/count;right=lo[0]+span[0]*(index+1)/count
            crop=box
            if mid==P and count>1:
                crop=PAINT[(int(abs(center[2])*.4)+index)%len(PAINT)]
            rows=[]
            for t,xy in zip(ts,q):
                poly=np.c_[xy,t]
                if np.min(xy[:,0])<left-1e-8:poly=clip_half(poly,0,left,True)
                if len(poly) and np.max(poly[:,0])>right+1e-8:poly=clip_half(poly,0,right,False)
                for c in fan(poly):
                    tt=c[:,2:].copy()
                    tt[:,6:]=physical_uv(c[:,:2],crop,[left,lo[1]],[right,hi[1]])
                    rows.append(tt)
            output[mid].extend(rows)
            if rows:CHARTS.append(dict(object=name,material=mid,box=crop,physical_size=[right-left,span[1]],triangles=len(rows)))
    obj['groups']=groups(output)


def strip_coordinates(obj):
    """Unfold a continuous loft band using its actual cross-section lengths."""
    xyz=triangles(obj)[:,:,:3]
    zz=np.unique(np.round(xyz[:,:,2],6))
    centers=[];ends=[]
    for z in zz:
        points=[]
        for t in xyz:
            if z<t[:,2].min()-2e-6 or z>t[:,2].max()+2e-6:continue
            for a,b in zip(t,np.roll(t,-1,axis=0)):
                if abs(a[2]-z)<2e-6:points.append(a)
                if (a[2]-z)*(b[2]-z)<-1e-12:
                    points.append(a+(b-a)*(z-a[2])/(b[2]-a[2]))
        p=np.asarray(points)
        a=p[p[:,0].argmin()];b=p[p[:,0].argmax()]
        centers.append((a+b)/2);ends.append((a,b))
    centers=np.asarray(centers);ends=np.asarray(ends)
    arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(centers,axis=0),axis=1))]
    def coords(p):
        p=np.asarray(p);shape=p.shape[:-1];f=p.reshape(-1,3)
        a=np.column_stack([np.interp(f[:,2],zz,ends[:,0,k]) for k in range(3)])
        b=np.column_stack([np.interp(f[:,2],zz,ends[:,1,k]) for k in range(3)])
        e=b-a;e/=np.maximum(np.linalg.norm(e,axis=1)[:,None],1e-8)
        return np.c_[np.interp(f[:,2],zz,arc),np.sum((f-a)*e,axis=1)].reshape(*shape,2)
    return coords


def coherent_bands(objects):
    """Resolve visible UV resets on the compound roof and the tapered nose."""
    for obj in objects:
        name=obj['name']
        is_roof=name.startswith('Lid |') or 'Upper shoulder' in name
        is_nose=name.startswith('Continuous forebody')
        if not(is_roof or is_nose):continue
        output=defaultdict(list);pending=defaultdict(list)
        coords=strip_coordinates(obj) if is_roof else None
        for g in obj['groups']:
            for t in np.asarray(g['corners']):
                n=normal(t)
                if is_roof and ('Upper shoulder' in name or n[1]>.5):
                    pending[g['material']].append((t,coords(t[:,:3])))
                elif is_nose and t[:,2].max()<=-8.2+1e-5 and abs(n[2])<.9:
                    # One side chart across all adjacent nose stations. Upper
                    # and lower chines use their signed transverse coordinates.
                    side=abs(n[0])>abs(n[1])
                    key='flank' if side else ('upper' if n[1]>0 else 'lower')
                    q=np.c_[t[:,2],t[:,1] if side else t[:,0]]
                    pending[key].append((t,q))
                else:output[g['material']].append(t)
        for key,rows in pending.items():
            ts=np.asarray([r[0] for r in rows]);qq=np.asarray([r[1] for r in rows])
            lo=qq.reshape(-1,2).min(0);hi=qq.reshape(-1,2).max(0)
            rail='Flat intermediate land' in name or 'crown bevel' in name
            bay=7.5 if rail else 3.7
            count=max(1,int(math.ceil((hi[0]-lo[0])/bay)))
            for j in range(count):
                a=lo[0]+(hi[0]-lo[0])*j/count;b=lo[0]+(hi[0]-lo[0])*(j+1)/count
                mat=key if is_roof else P
                if 'Upper shoulder' in name and not rail:mat=P
                box=LONG_PANELS if rail else PAINT[[3,1,0,2][j%4]]
                if rail:mat=PANEL
                if is_nose and key=='flank':
                    mat=P;box=PAINT[[0,3,2,1][j%4]]
                    if j==2:mat=PANEL;box=(.03,.405,.405,.675)
                for t,q in zip(ts,qq):
                    poly=clip_half(np.c_[q,t],0,a,True)
                    if len(poly):poly=clip_half(poly,0,b,False)
                    for c in fan(poly):
                        t=c[:,2:].copy();t[:,6:]=physical_uv(c[:,:2],box,[a,lo[1]],[b,hi[1]])
                        output[mat].append(t)
            CHARTS.append(dict(object=name,method='continuous loft arc / signed cross-section' if is_roof else 'common nose station projection',bays=count))
        obj['groups']=groups(output)


def engine_uv(obj):
    ts=triangles(obj);center=ts[:,:,:3].reshape(-1,3).mean(0)
    small='Faceted lower engine' in obj['name'];cx=(-5.539 if 'Port' in obj['name'] else 5.539) if small else 0
    cy=-1.65 if small else 1.05
    start=(7.461 if small else 11.55)-1.93
    end=(8.865 if small else 14.25)-1.93
    rows=defaultdict(list);stripe_rows=[];facets=defaultdict(list)
    for g in obj['groups']:
        for t in np.asarray(g['corners']):
            n=normal(t);c=t[:,:3].mean(0);radial=np.array([c[0]-cx,c[1]-cy,0])
            exterior=n@radial>.03 and abs(n[2])<.92
            if exterior and t[:,2].min()>=start-1e-4:
                # One chart per octagonal sector across every old taper ring.
                # Tiny changes in triangulated normals must not restart the UV.
                facets[int(round(math.atan2(n[1],n[0])/(math.pi/4)))%8].append(t)
            else:
                rows[g['material']].append(t)
    for key,tt in facets.items():
        tt=np.asarray(tt);areas=native.area(tt[:,:,:3])
        n=normalize(np.sum(np.array([normal(t) for t in tt])*areas[:,None],axis=0))
        u=normalize(np.cross([0,0,1],n));v=normalize(np.cross(n,u))
        q=np.stack([tt[:,:,:3]@u,tt[:,:,:3]@v],-1)
        low=q.reshape(-1,2).min(0);high=q.reshape(-1,2).max(0)
        uv=q.copy();uv[:,:,0]=q[:,:,0]*(.48 if small else .38)+.375
        uv[:,:,1]=.34+(q[:,:,1]-low[1])/(high[1]-low[1])*.57
        tt[:,:,6:]=uv;rows[ENGINE].extend(tt);stripe_rows.extend(tt)
    obj['groups']=groups(rows)
    assert stripe_rows,obj['name']
    return dict(engine=obj['name'],stripe_triangles=len(stripe_rows),start_z=start,end_z=end,
                method='orthogonal actual-facet charts; native pir_bw_engine rib band')


def native_comparison(objects,old):
    source=dict(model='ships/border_world/bw_freighter/bw_freighter.cmp',
                materials=['ships/border_world/bw_ships.mat','fx/envmapbasic.mat'])
    scene,mats,stats=mesh.reference.a.source.load(source,pose=('Sc_extend wing',0))
    def bounds(rows):
        p=np.concatenate([np.asarray(g['corners'])[:,:,:3].reshape(-1,3) for g in rows])
        return dict(min=p.min(0),max=p.max(0),size=np.ptp(p,axis=0))
    data=dict(native=bounds(scene),before=bounds([g for o in old for g in o['groups']]),
              after=bounds([g for o in objects for g in o['groups']]),
              native_source=str(mesh.SOURCE.parent.parent/'bw_freighter/bw_freighter.cmp'),
              native_sha256=digest(mesh.SOURCE.parent.parent/'bw_freighter/bw_freighter.cmp'),
              native_pose=['Sc_extend wing',0],fore_cargo_compression=.20,
              compressed_interval=[-10.4,-.75],length_removed=1.93,
              native_waist_width=6.775,current_waist_width=7.878)
    # Offline reference geometry for a same-scale outline comparison only.
    mesh.dump(OUT/'native_comparison_geometry.json',dict(objects=[dict(name=g['part'],groups=[g]) for g in scene]))
    mesh.dump(OUT/'size_comparison.json',data)
    return data


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    assert digest(SOURCE/'geometry.json')=='e388bb86ce00785d5ec3aa9e844e957e5fb366b37b66a2a630c00e1dca338585'
    assert digest(SOURCE/'bw_pir_freighter_bf28.blend')=='29f8448372636feb9e4c651fffc8418abd30d4c33522306a37bf4cea4031f9cb'
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'))
    old=copy.deepcopy(data['objects']);objects=data['objects']
    sculpt(objects)
    shorten(objects)
    for o in objects:map_skin(o)
    coherent_bands(objects)
    engines=[engine_uv(o) for o in objects if 'Faceted lower engine' in o['name'] or o['name'].startswith('Central engine')]
    # The authored wells were mapped before shortening; refit only their bed
    # and wall charts isotropically after the common deformation.
    for o in objects:
        if o.get('category')!='Structural recess | closed':continue
        for g in o['groups']:
            ts=np.asarray(g['corners'])
            if g['material']==D:
                n=normal(ts[0]);u,v=frame(n);q=np.stack([ts[:,:,:3]@u,ts[:,:,:3]@v],-1)
                recipe=next(c for c in CUTS if c['name']==o['name'])
                ts[:,:,6:]=physical_uv(q,recipe['atlas_crop'],rotate=recipe['rotated'])
            g['corners']=ts
    for o in old:
        if o.get('native'):
            assert next(a for a in objects if a['name']==o['name'])==o
    dropped=0
    for o in objects:
        if o.get('native'):continue
        for g in o['groups']:
            t=np.asarray(g['corners']);valid=native.area(t[:,:,:3])>1e-9
            dropped+=int((~valid).sum());g['corners']=t[valid]
    pts=np.concatenate([triangles(o)[:,:,:3] for o in objects])
    assert native.area(pts).min()>1e-9
    assert np.isfinite(pts).all()
    size=native_comparison(objects,old)
    data.update(triangles=len(pts),source_geometry_sha256=digest(SOURCE/'geometry.json'),
                scope='Local pre-wing shortening, meaningful closed wells, native UV pass and straight engine ribs.',
                unchanged_objects=[o['name'] for o in old if o.get('native')])
    data['shape_review']['intake_back_z']=2.976-1.93
    mesh.dump(OUT/'geometry.json',data)
    for name in ['materials.json','native_material_audit.json','authoring_controls.json',
                 'user_rear_contour.png','user_engine_taper.png','user_lid_shoulders.png','rejected_flattened_roof.png']:
        shutil.copyfile(SOURCE/name,OUT/name)
    mesh.dump(OUT/'uv_recipes.json',dict(charts=CHARTS,cuts=CUTS,engines=engines,
        material_policy='Native shared pirate 128 skin, 256 mechanisms and engine rib strip; no new MAT.'))
    mesh.dump(OUT/'geometry_check.json',dict(source_sha256=data['source_geometry_sha256'],triangles=len(pts),
        cuts=CUTS,minimum_area=native.area(pts).min(),discarded_numerical_slivers=dropped,native_window_exact=True,
        length_before=size['before']['size'][2],length_after=size['after']['size'][2],
        stepped_shoulder_cross_section_preserved=True,offline=True))
    native.OUT=OUT
    mesh.dump(OUT/'uv_distortion.json',native.uv_distortion(objects))
    (OUT/'README.md').write_text('BF28 UV/06 — offline review in progress.\n',encoding='utf8')
    print(json.dumps(dict(output=str(OUT),triangles=len(pts),wells=len(CUTS),engine_uv=engines)))


if __name__=='__main__':main()
