"""UV13 follow-up: local nose/slot corrections and physically aligned charts.

No wing redesign, native cockpit edits, rig changes or deployment.
"""
import copy
import json
import shutil
from collections import defaultdict, Counter
from pathlib import Path

import numpy as np
import bw_elite_b04_uv_13 as prev
import uv_mesh_seams

b,f=prev.b,prev.f
P,A,D,W,E,K=prev.P,prev.A,prev.D,prev.W,prev.E,prev.K
WP=prev.WP;intersections=prev.intersections
OUT=prev.OUT.parent/'b04_uv_14'
CHANGES={};PROOF={}
rows_to_groups=prev.rows_to_groups
recalc=prev.recalc


def groups(o):
    return [dict(g,corners=np.array(g['corners'])) for g in o['groups']]


def boundary_loops(ts):
    edges=defaultdict(list)
    for t in ts:
        pts=[tuple(p) for p in t[:,:3]]
        for a,c in zip(pts,pts[1:]+pts[:1]):edges[tuple(sorted((a,c)))].append((a,c))
    todo=[v[0] for v in edges.values() if len(v)==1];loops=[]
    while todo:
        a,c=todo.pop();loop=[a,c]
        while loop[-1]!=loop[0]:
            found=next((i for i,e in enumerate(todo) if loop[-1] in e),None)
            assert found is not None,'Open boundary'
            edge=todo.pop(found);loop.append(edge[1] if edge[0]==loop[-1] else edge[0])
        loops.append(np.array(loop[:-1]))
    return loops


def normalize(o,source,closed=True):
    prev.finish_splits(o)
    try:o['groups'],report=uv_mesh_seams.clean(o['groups'],source,closed,conform_tolerance=1e-10)
    except AssertionError:
        b.dump(OUT/'topology_debug.json',dict(object=o,source=source));raise
    PROOF.setdefault(o['name'],{})['seams']=report


def split_warp(o,start,end,old_low,old_high,new_low,new_high):
    """Move a short YZ section with two affine maps, keeping its boundary exact."""
    # End is aft and unchanged. Start is forward and meets the corrected nose.
    rect=np.array([[start,old_low,1],[start,old_high,1],[end,old_high,1],[end,old_low,1]])
    target=np.array([new_low,new_high,old_high,old_low])
    ca=np.linalg.solve(rect[[0,1,2]],target[[0,1,2]])
    cb=np.linalg.solve(rect[[0,2,3]],target[[0,2,3]])
    rows=defaultdict(list)
    diagonal=lambda p:p[1]-(old_low+(p[2]-start)/(end-start)*(old_high-old_low))
    for g in o['groups']:
        for t in g['corners']:
            rows[g['material']]+=prev.triangles(prev.cut(list(t),lambda p:p[2]-end))
            poly=prev.cut(list(t),lambda p:end-p[2])
            for above,coef in ((True,ca),(False,cb)):
                for tri in prev.triangles(prev.cut(poly,diagonal,above)):
                    tri[:,1]=coef[0]*tri[:,2]+coef[1]*tri[:,1]+coef[2]
                    recalc(tri);rows[g['material']].append(tri)
    o['groups']=rows_to_groups(rows)


def nose(o):
    source=groups(o)
    start=-7.51;end=float(np.float32(-5.461));span=end-start
    low=float(np.float32(-.74));high=float(np.float32(.535))
    coef=np.linalg.solve(np.array([[start,low,1],[end,low,1],[end,high,1]]),[low,-.82,.226])
    for g in o['groups']:
        for t in g['corners']:
            for p in t:
                if p[2]<start-1e-8:continue
                diagonal=low+(p[2]-start)/span*(.226-low)
                if p[1]>=diagonal-1e-7:p[1]+=(high-.226)*(p[2]-start)/span
                else:p[1]=(p[1]-coef[0]*p[2]-coef[2])/coef[1]
            recalc(t)
    normalize(o,source)
    CHANGES[o['name']]=dict(type='local geometry',correction='undo the UV13 rear sag; retain UV13 material assignments',join_y=[low,high])


def seat(o):
    source=groups(o)
    xyz=prev.points(o)
    split_warp(o,float(np.float32(-5.461)),-4.85,xyz[:,1].min(),xyz[:,1].max(),float(np.float32(-.74)),float(np.float32(.535)))
    rows=defaultdict(list)
    for g in o['groups']:
        for t in g['corners']:
            mid=g['material']
            if mid in (A,P) and abs(t[0,3])>.9:
                t[:,6:8]=np.c_[.025+(t[:,2]+5.461)*.23,.831-(t[:,1]+.82)*.23];mid=P
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    # A landscape panel, rotated 90 degrees; keep the weapon pad area clear.
    prev.uv_window(o,lambda t,m:m==P and abs(t[0,3])>.9,
                   lambda p:np.array([p[1],-p[2]]),(-.70,4.08,-.09,5.03),prev.VENT,P,(False,True))
    normalize(o,source,False)
    CHANGES[o['name']]=dict(type='front join geometry and side UV',blend_z=[-5.461,-4.85],
        side='continuous physical-scale panel256; landscape louver',weapon_pad_area_unchanged=True)


def carve_side_slot(o,side):
    # Exact skin clipping across the old prow / shoulder seam. A shallow inset,
    # not an additional overlaid rectangle, and no detached decorative panels.
    rows=defaultdict(list);bed=[]
    bounds=(-3.89,-5.24,-2.03,-5.065)
    z0,y0,z1,y1=bounds
    for g in o['groups']:
        for tri in g['corners']:
            if g['material'] not in (P,A) or side*tri[0,3]<.60 or tri[:,2].min()>z1 or tri[:,2].max()<z0:
                rows[g['material']].append(tri);continue
            poly=list(tri)
            for val in (lambda p:p[2]-z0,lambda p:z1-p[2],lambda p:p[1]-y0,lambda p:y1-p[1]):
                rows[g['material']]+=prev.triangles(prev.cut(poly,val,False));poly=prev.cut(poly,val)
                if not poly:break
            bed+=prev.triangles(poly)
    assert bed
    bed_groups=uv_mesh_seams.canonical([dict(material=D,corners=np.array(bed))],tolerance=1e-8)
    bed_groups,_=uv_mesh_seams.conform(bed_groups,tolerance=1e-8)
    bed=bed_groups[0]['corners'];loops=boundary_loops(bed)
    assert len(loops)==1,[(q.min(0),q.max(0)) for q in loops]
    old=loops[0];shift=np.array([-side*.075,0,0]);m=b.B()
    # Boundary orientation is derived from the outward-facing bed triangles.
    for p,q in zip(old,np.roll(old,-1,axis=0)):
        normal=np.cross(q-p,shift)
        m.face([p,q,q+shift,p+shift],W,normal=normal)
    for tri in bed:
        tri[:,:3]+=shift;recalc(tri);rows[D].append(tri)
    for g in m.groups():rows[g['material']].extend(g['corners'])
    o['groups']=rows_to_groups(rows)
    PROOF.setdefault(o['name'],{}).setdefault('side_slots',[]).append(dict(side=side,bounds=bounds,depth=.075))


def lower_block(o):
    source=groups(o)
    # Remove just the former short cheek pockets by rebuilding the same outer
    # prow from its unchanged front/back boundary profiles.
    kept=[]
    for g in o['groups']:
        a=g['corners'];a=a[a[:,:,2].max(1)>-2.89]
        if len(a):kept.append(dict(g,corners=a))
    loops=boundary_loops(np.concatenate([g['corners'] for g in kept]));assert len(loops)==1
    back=loops[0];assert np.ptp(back[:,2])<2e-6
    center=(back[:,:2].min(0)+back[:,:2].max(0))*.5
    back=back[np.argsort(np.arctan2(back[:,1]-center[1],back[:,0]))]
    original=prev.points(o);front_points=original[np.isclose(original[:,2],original[:,2].min(),atol=1e-7)]
    low,high=front_points[:,1].min(),front_points[:,1].max()
    front=back.copy();front[:,0]*=.20
    front[:,1]=low+(back[:,1]-back[:,1].min())/np.ptp(back[:,1])*(high-low)
    front[:,2]=original[:,2].min()
    m=b.B();b.ribbon(m,front,back,P);m.face(front,P,normal=[0,0,-1])
    o['groups']=kept+m.groups();prev.finish_splits(o)
    for side in (-1,1):carve_side_slot(o,side)
    rows=defaultdict(list)
    for g in o['groups']:
        for t in g['corners']:
            mid=g['material'];n=t[0,3:6]
            if mid in (A,P):
                # The prow and main block share coordinates, texture and scale.
                if abs(n[0])>.6:q=np.c_[t[:,2]+4.14,-t[:,1]-4.097]
                elif abs(n[1])>.6:q=np.c_[t[:,2]+4.14,t[:,0]+1.44]
                else:q=np.c_[t[:,0]+1.44,-t[:,1]-4.097]
                t[:,6:8]=np.array([.024,.384])+q*.205;mid=P
            elif mid==K:mid=W
            rows[mid].append(t)
    o['groups']=rows_to_groups(rows)
    prev.plain_walls(o,W)
    # Slot bed uses one coherent narrow honeycomb field. Lower belly gets a
    # complete louver panel instead of the former neutral-looking grey field.
    for g in o['groups']:
        if g['material']!=D:continue
        ts=g['corners']
        for ids in prev.charts.components(ts,planar=True):
            piece=ts[ids].copy();n=piece[0,0,3:6]
            if n[1]<-.8:prev.fit(piece,prev.VENT,axes=[0,2])
            else:
                piece[:,:,6:8]=np.stack([.694+(-piece[:,:,1]-5.065)/.175*.043,
                                        .141+(piece[:,:,2]+3.89)/1.86*.205],-1)
            ts[ids]=piece
    # Wide, rotated native grille towards the rear side, as marked by the user.
    prev.uv_window(o,lambda t,m:m==P and abs(t[0,3])>.65,
                   lambda p:np.array([p[1],-p[2]]),(-4.95,-.22,-4.33,.75),prev.VENT,P,(False,True))
    # Remove sub-pixel UV intersection slivers before float32 export. These are
    # much smaller than a skin thickness; do not weld separate shell surfaces.
    o['groups']=uv_mesh_seams.canonical(o['groups'],tolerance=1.5e-5)
    o['groups'],_=uv_mesh_seams.conform(o['groups'],tolerance=2e-7)
    normalize(o,source)
    CHANGES[o['name']]=dict(type='longer cheek recesses and UV',side_slots_z=[-3.89,-2.03],
        exterior='continuous panel256 over body and prow',side_vent='rotated landscape motif on aft cheeks',
        belly='native louver bed, plain exterior wall texture')


def engine(o):
    verts=np.unique(prev.points(o),axis=0);clusters=[]
    for p in verts[np.argsort(verts[:,2])]:
        if not clusters or p[2]-np.mean(np.array(clusters[-1])[:,2])>.01:clusters.append([])
        clusters[-1].append(p)
    assert list(map(len,clusters))==[8,8,8,8,8]
    rings=list(map(np.array,clusters));center=(rings[0][:,:2].min(0)+rings[0][:,:2].max(0))/2
    rings=[r[np.argsort(np.arctan2(r[:,1]-center[1],r[:,0]-center[0]))] for r in rings]
    front,rim=rings[1],rings[3]
    edge=np.roll(rim,-1,axis=0)-rim;edge[:,2]=0
    length=np.linalg.norm(edge,axis=1);tangent=edge/length[:,None]
    arc=np.r_[0,np.cumsum(length)]
    proof=[]
    for g in o['groups']:
        if g['material']!=E:continue
        for t in g['corners']:
            if t[0,5]>.8:continue # Keep native pale rim motif intact.
            ids=[]
            for p in t:
                dist=np.minimum(np.linalg.norm(front-p[:3],axis=1),np.linalg.norm(rim-p[:3],axis=1))
                ids.append(int(np.argmin(dist)))
            ids=set(ids);i=next(k for k in range(8) if ids <= {k,(k+1)%8})
            # One physical tangent chart per continuous octagonal side; U is
            # affine in world position and cannot bend at a triangulation edge.
            t[:,6]=.025+(arc[i]+(t[:,:3]-rim[i])@tangent[i])*.63
            t[:,7]=.003+(t[:,2]-front[:,2].mean())/(rim[:,2].mean()-front[:,2].mean())*.971
            proof.append(dict(segment=i,tangent=tangent[i],density=.63))
    PROOF[o['name']]=dict(aligned_band_triangles=len(proof),mapping='metric tangent / common axial Z',segments=sorted({p['segment'] for p in proof}))
    CHANGES[o['name']]=dict(type='UV only',outer_band='straight, consistently spaced stripes above/below and on both sides',rim_and_inner_uv='preserved')


def body(o):
    rows=defaultdict(list);belt=[]
    for g in o['groups']:
        for t in g['corners']:
            mid=g['material'];n=t[0,3:6]
            # Keep the broad grille bed. Surrounding walls receive plain skin.
            if mid in (E,K) and t[:,2].mean()>2.7 and abs(t[:,0].mean())>.95:
                if mid==K or abs(n[0])<.9:mid=W
            expected=np.c_[.022+(t[:,2]+1.45)/6.60*.963,.839-(t[:,1]+.901)/.78*.147]
            if mid==P and np.max(abs(t[:,6:8]-expected))<2e-5:belt.append(t)
            else:rows[mid].append(t)
    assert belt
    for side in (-1,1):
        ts=np.array([t for t in belt if side*t[:,0].mean()>0])
        zz=np.unique(ts[:,:,2]);low=[];high=[]
        across=lambda p:p[1]+.65*side*p[0]
        for z in zz:
            yy=[]
            for t in ts:
                for p,q in zip(t,np.roll(t,-1,axis=0)):
                    if abs(p[2]-z)<1e-8:yy.append(across(p))
                    if (p[2]-z)*(q[2]-z)<0:yy.append(across(p+(q-p)*(z-p[2])/(q[2]-p[2])))
            low.append(min(yy));high.append(max(yy))
        low,high=np.array(low),np.array(high)
        # Use the hull's structural stations, not every UV tessellation vertex.
        # Normalising against every saw-toothed triangle boundary can collapse
        # an entire triangle onto a single V coordinate.
        stations=np.array([-1.45,.20,2.60,5.15])
        baseline=np.array([-.0975,-.071843,.13168,.170099])
        for t in ts:
            lo=np.interp(t[:,2],stations,baseline)
            across_coord=t[:,1]+.65*side*t[:,0]-lo
            t[:,6:8]=np.c_[.022+(t[:,2]+1.45)*.30,.839-across_coord*.147/.95]
            rows[P].append(t)
        PROOF.setdefault(o['name'],{}).setdefault('belly_strip',[]).append(dict(side=side,z=zz,lower=low,upper=high))
    o['groups']=rows_to_groups(rows)
    # Apply calm mapping only to the newly reassigned grille walls, not unrelated
    # existing bronze collars/roof borders.
    selected=[];kept=defaultdict(list)
    for g in o['groups']:
        for t in g['corners']:
            if g['material']==W and t[:,2].mean()>2.7 and abs(t[:,0].mean())>.95:selected.append(t)
            else:kept[g['material']].append(t)
    tmp=dict(groups=[dict(material=W,corners=np.array(selected))]);prev.plain_walls(tmp,W)
    for g in tmp['groups']:kept[g['material']]+=list(g['corners'])
    o['groups']=rows_to_groups(kept)
    CHANGES[o['name']]=dict(type='UV only',cheek_walls='plain hull texture around unchanged grille beds',
        belly='continuous panel256 row aligned to hull structural stations and transverse surface coordinate')


def arch(o):
    prev.map_well_groups(o,axes=[2,1])
    prev.plain_walls(o,W)
    CHANGES[o['name']]=dict(type='UV only',interior='panel256 mechanical field fitted to the existing recess')


def door(o):
    for g in o['groups']:
        if g['material']!=A:continue
        for t in g['corners']:
            if t[0,4]>.15:
                t[:,6:8]=np.c_[.015+(t[:,0]+2.085)*.232,.015+(t[:,2]+1.45)*.146]
    CHANGES[o['name']]=dict(type='UV only',roof='same unmirrored panel128 chart as adjacent hull; one motif spans both leaves')


def archive_refs():
    folder=OUT/'references';folder.mkdir(exist_ok=True)
    ids=['pWYl2s','zGVVxv','2hRKj1','WTa0Ty','cR7ZIM','PLyrNu','loqrH0','8SS1nr','dEQ5lo','rMpDFa','oc8N3I','jNXjeA','B9SgIy','z0gCpt']
    refs=[]
    for i,key in enumerate(ids,1):
        src=Path('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+key+'.png');dest=folder/f'review_{i:02d}.png'
        if not dest.exists():shutil.copyfile(src,dest)
        refs.append(dict(number=i,path=str(dest),sha256=f.digest(dest)))
    b.dump(folder/'manifest.json',refs)


def main():
    assert shutil.disk_usage(b.ROOT).free>4*1024**3
    OUT.mkdir(exist_ok=True);archive_refs();prev.RECIPES.clear()
    data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    for o in data['objects']:
        name=o['name']
        fn=next((fn for key,fn in [('Compact_lower_gondola',lower_block),('Spear_nose',nose),
            ('Canopy_seat',seat),('Native_BW_exhaust_transition',engine),('Octagonal_upper',body),
            ('Short_B04_arch',arch),('baydoor',door)] if key in name),None)
        if fn is None:continue
        o['groups']=groups(o);fn(o)
    data['sources'][str(prev.OUT/'geometry.json')]=f.digest(prev.OUT/'geometry.json')
    b.dump(OUT/'geometry.json',data)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()}
    header,nodes=f.mesh.read_tree(prev.base.prev.oldrig.old.shape.PINNED.read_bytes())
    rig=prev.base.prev;old_out=rig.OUT;rig.OUT=OUT
    try:animated=rig.rig(header,nodes,world)
    finally:rig.OUT=old_out
    manifest.update(revision='B04 UV/14 — UV13 follow-up, fourteen marked corrections',sources=data['sources'],
        reference_priority=['Latest fourteen marked screenshots, references/review_01.png through review_14.png','Current original UV13, retained except explicitly listed regions'],
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),
        animated_export=animated,authored_changes=CHANGES,uv_recipes=prev.RECIPES,baseline=str(prev.OUT/'geometry.json'))
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    shutil.copyfile(prev.OUT/'pylon_fit.json',OUT/'pylon_fit.json')
    manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest);b.dump(OUT/'authoring_checks.json',PROOF)
    print('UV14:',manifest['total_triangles'],'triangles; source',f.digest(prev.OUT/'geometry.json'))


if __name__=='__main__':main()
