"""BF28: frame-following UVs and independent hull-mounted engine brackets."""
import json
import shutil
from collections import defaultdict

import numpy as np
from scipy.spatial import ConvexHull
import bw_freighter_bactrian_04 as previous
import bw_freighter_bactrian_03_uv as uv

u = previous.u
ROOT, SOURCE = previous.ROOT, previous.OUT
OUT = SOURCE.parent/'bf28_bactrian_05'
WP = previous.WP
INWARD = .40
CHANGED_UV, PYLONS, MOUNTS = [], [], []


def axis_pad(objects, side, sign):
    name = side+' | aft flank equipment pad'
    objects[:] = [o for o in objects if o['name'] != name]
    hosts = [o for o in objects if o['name'] in (
        side+' | Continuous shell and stepped recess entry',
        'Continuous forebody | deeper cabin belly and lower chine')]
    foot = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])*.25+[.90,7.30]
    heights = np.array([previous.previous.elite.intersections(hosts,0,p)[1 if sign>0 else 0]
                        for p in foot])
    # Conforming foundation, but a truly lateral square mounting face.
    base = np.c_[heights-sign*.015,foot]
    cap_x = sign*(max(sign*heights)+.12)
    top = np.c_[np.full(4,cap_x),(foot-[.90,7.30])*.76+[.90,7.30]]
    b = u.B()
    for i in range(4):
        j=(i+1)%4
        q=np.array([base[i],base[j],top[j],top[i]])
        n=q.mean(0)-np.r_[base[:,0].mean(),.90,7.30]
        n[0]=0
        along=u.normalize(q[1]-q[0]);face_normal=u.normalize(np.cross(q[1]-q[0],q[2]-q[0]))
        across=np.cross(face_normal,along)
        tex=np.c_[q@along,q@across]*.20
        tex+=np.array([.70,.85])-tex.mean(0)
        b.face(q,u.P,(0,0,1,1),normal=n,uv=tex)
    b.face(base,u.P,(.43,.74,.98,.97),normal=[-sign,0,0])
    b.face(top,WP,(0,0,1,1),normal=[sign,0,0],uv=[[0,0],[1,0],[1,1],[0,1]])
    objects.append(dict(name=name,category='Lateral square equipment pad',groups=b.groups()))
    PYLONS.append(dict(name=name,hosts=[o['name'] for o in hosts],normal=[sign,0,0],
        base_corners=base,cap_corners=top,square_cap=.38,height=float(max(abs(top[:,0]-base[:,0]))),
        method='Conforming foot, cap exactly in YZ plane'))


def engine_mount(objects, side, sign):
    old_name=side+' | Wing root and sloping pod saddle'
    objects[:]=[o for o in objects if o['name']!=old_name]
    engine=next(o for o in objects if o['name']==side+' | Faceted lower engine and turned lips')
    for g in engine['groups']:
        t=np.array(g['corners']);t[:,:,0]-=sign*INWARD;g['corners']=t
    # The exposed load path runs from the lower hull to the inboard shoulder
    # of the pod. It stays below the wing, behind the intake's backing plane.
    # Two planar ends provide an explicit future engine destruction interface.
    sections=[]
    for x,cy,half,za,zb in [(3.10,-.34,.40,2.72,5.58),
                           (3.72,-.47,.34,2.86,5.45),
                           (4.38,-.72,.29,3.04,5.22)]:
        chamfer=.12
        yz=np.array([[cy-half+chamfer,za],[cy+half-chamfer,za],
                     [cy+half,za+chamfer],[cy+half,zb-chamfer],
                     [cy+half-chamfer,zb],[cy-half+chamfer,zb],
                     [cy-half,zb-chamfer],[cy-half,za+chamfer]])
        sections.append(np.c_[np.full(8,sign*x),yz])
    b=u.B();u.mesh.loft(b,sections)
    name=side+' | Independent hull to engine bracket'
    obj=dict(name=name,category='Engine support | separate from wing',owner=side+' engine',groups=b.groups())
    # Face-aligned native panels, with a quiet structural trim along the beam.
    uv.skin(obj,2)
    objects.append(obj)
    MOUNTS.append(dict(name=name,replaces=old_name,engine=engine['name'],
        translation=[-sign*INWARD,0,0],wing=side+' | Solid tapered wing with broad root bevels',
        root_x=sign*3.10,engine_seam_x=sign*4.38,intake_back_z=2.25,
        independent_ownership=True,reference='Native bw_freighter: pod connected directly to hull below wing'))


def band_profile(triangles):
    """Recover the two boundary curves of a longitudinal ruled strip."""
    zs=np.unique(np.round(triangles[:,:,2],7))
    pairs=[]
    for z in zs:
        pts=previous.section_points(triangles,z)
        if not len(pts):continue
        a=pts[np.argmin(abs(pts[:,0]))]
        b=pts[np.argmax(abs(pts[:,0]))]
        if np.linalg.norm(a-b)<1e-6:continue
        pairs.append([a,b])
    reduced=[]
    for pair in np.array(pairs):
        reduced.append(pair)
        while len(reduced)>2:
            a,b,c=reduced[-3:]
            f=(b[0,2]-a[0,2])/(c[0,2]-a[0,2])
            if np.max(abs(a+(c-a)*f-b))>1e-5:break
            reduced.pop(-2)
    pairs=np.asarray(reduced)
    # Intermediate texture cuts must not change the physical centerline.
    center=pairs.mean(1)
    distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(center,axis=0),axis=1))]
    return center[:,2],pairs,distance


def strip_coordinates(ts, profile):
    zs,pairs,length=profile
    p=ts[:,:,:3];z=p[:,:,2]
    a=np.stack([np.interp(z,zs,pairs[:,0,i]) for i in range(3)],-1)
    b=np.stack([np.interp(z,zs,pairs[:,1,i]) for i in range(3)],-1)
    across=b-a
    across/=np.linalg.norm(across,axis=-1)[...,None]
    transverse=np.sum((p-a)*across,axis=-1)
    along=np.interp(z,zs,length)
    return np.stack([along,transverse],-1)


def shoulders(objects, side):
    entries=[o for o in objects if o['name'].startswith(side+' | Upper shoulder |')]
    for obj in entries:
        rows=defaultdict(list);ts=u.triangles(obj)
        profile=band_profile(ts)
        xy=strip_coordinates(ts,profile)
        delta=xy[:,1:]-xy[:,:1]
        area=abs(delta[:,0,0]*delta[:,1,1]-delta[:,0,1]*delta[:,1,0])/2
        for i in np.flatnonzero(area<1e-10):
            # A tiny triangular foot closes the point where the ledge emerges
            # from the hull. Its three boundary points cannot be flattened
            # onto one rail coordinate: give that end-cap its real plane.
            n=u.normal(ts[i]);along=u.normalize(np.array([0.,0,1])-n*n[2])
            across=np.cross(n,along)
            q=np.c_[ts[i,:,:3]@along,ts[i,:,:3]@across]
            xy[i]=q-q.mean(0)+xy[i].mean(0)
        if 'Flat intermediate' in obj['name']:
            # The panel256 rib row follows the entire ledge, including the
            # two hump transitions. The physical U phase never resets at a bend.
            crops=[(.015,.698,.985,.832)]
            material=u.PANEL;density=.16
            xy[:,:,1]-=xy[:,:,1].min()
        else:
            crops=[(.01,.02,.99,.20),(.43,.50,.96,.72),(.43,.74,.98,.97)]
            material=u.P;density=.20
        uv.patch_grid(ts,xy,material,crops,0,density,rows,obj['name'])
        obj['groups']=u.groups(rows);CHANGED_UV.append(obj['name'])


def side_frames(objects, side):
    # Front and rear diagonals are actual structural directions, not world
    # horizontals. They share charts with the bevel returns at those edges.
    shell=next(o for o in objects if o['name']==side+' | Continuous shell and stepped recess entry')
    ts=u.triangles(shell)
    top=[]
    for z in np.unique(np.round(ts[:,:,2],7)):
        p=previous.section_points(ts,z)
        if len(p):top.append(p[np.argmax(p[:,1])])
    top=np.array(top)
    # Fit the principal straight rise to the actual edge after all narrowing.
    a=top[np.argmin(abs(top[:,2]+7.3))]
    b=top[np.argmin(abs(top[:,2]+5.0))]
    front=u.normalize(b-a)
    a=top[np.argmin(abs(top[:,2]-4.5))]
    b=top[np.argmin(abs(top[:,2]-6.3))]
    rear=u.normalize(b-a)
    names=[side+' | Continuous shell and stepped recess entry']
    for obj in [o for o in objects if o['name'] in names]:
        rows=defaultdict(list);fields=defaultdict(list)
        for g in obj['groups']:
            for t in np.array(g['corners']):
                # Preserve all mechanical beds. The requested correction is
                # the pale frame itself, including its thin folded returns.
                if g['material'] not in (u.P,u.PD,u.PANEL):
                    rows[g['material']].append(t);continue
                pieces=[t]
                for z in (-4.65,3.9):
                    pieces=[a for part in pieces for a in u.split.split_triangle(part,[0,0,1,-z])]
                for part in pieces:
                    p=part[:,:3].mean(0)
                    # Lower horizontal sill retains its horizontal chart.
                    if p[1]<1.13:
                        rows[g['material']].append(part);continue
                    direction='front' if p[2]<-4.65 else 'rear' if p[2]>3.9 else 'level'
                    n=u.normal(part)
                    # Distinguish thickness returns from broad frame faces.
                    fields[(direction,abs(n[0])<.7)].append(part)
        for (direction,edge),values in fields.items():
            t=np.array(values);areas=u.native.area(t[:,:,:3])
            n=u.normalize(sum(u.normal(a)*w for a,w in zip(t,areas)))
            along={'front':front,'rear':rear,'level':np.array([0.,0,1])}[direction]
            along=u.normalize(along-n*(along@n))
            across=u.normalize(np.cross(n,along))
            xy=np.stack([t[:,:,:3]@along,t[:,:,:3]@across],-1)
            if edge:
                # Quiet material on the return; no dark diagonal slash from
                # an unrelated atlas edge on the highlighted narrow bevel.
                crop=[(.015,.87,.985,.98)];mat=u.PANEL;density=.15
            else:
                crop=[(.01,.02,.99,.20),(.43,.74,.98,.97),(.43,.50,.96,.72)]
                mat=u.P;density=.20
            uv.patch_grid(t,xy,mat,crop,1,density,rows,obj['name']+' | '+direction)
        obj['groups']=u.groups(rows);CHANGED_UV.append(obj['name'])


def framed_fields(objects, side):
    """Mitered charts around the polygonal borders, including diagonal ribs.

    The nearest inward edge distance partitions a convex ring at its angle
    bisectors. Clip the UV faces at those miters instead of choosing a direction
    by triangle centroid, which would leave a sawtooth texture boundary.
    """
    names=[side+' | '+n for n in ('Upper bevel frame and recessed quadrilateral',
                                  'Lower inset wall beneath the upper return')]
    for obj in [o for o in objects if o['name'] in names]:
        ts=u.triangles(obj)
        points=np.unique(np.round(ts[:,:,[2,1]].reshape(-1,2),6),axis=0)
        loop=points[ConvexHull(points).vertices]
        # Remove collinear UV clipping vertices, retaining the structural turns.
        while len(loop)>3:
            found=False
            for i in range(len(loop)):
                a,b,c=loop[i-1],loop[i],loop[(i+1)%len(loop)]
                ab,bc=b-a,c-b
                if abs(ab[0]*bc[1]-ab[1]*bc[0])<1e-4:
                    loop=np.delete(loop,i,axis=0);found=True;break
            if not found:break
        directions=np.roll(loop,-1,axis=0)-loop
        directions/=np.linalg.norm(directions,axis=1)[:,None]
        inward=np.c_[-directions[:,1],directions[:,0]]
        offsets=-np.sum(loop*inward,axis=1)
        rows=defaultdict(list)
        for g in obj['groups']:
            if g['material'] not in (u.P,u.PD,u.PANEL):
                rows[g['material']].extend(g['corners']);continue
            for edge in range(len(loop)):
                pieces=defaultdict(list)
                for t in np.array(g['corners']):
                    poly=t.copy()
                    for other in range(len(loop)):
                        if edge==other:continue
                        delta=poly[:,[2,1]]@(inward[other]-inward[edge])+offsets[other]-offsets[edge]
                        poly=u.clip_half(np.c_[delta,poly],0,0,True)
                        if not len(poly):break
                        poly=poly[:,1:]
                    for i in range(1,len(poly)-1):
                        tri=poly[[0,i,i+1]]
                        if u.native.area(tri[None,:,:3])[0]<1e-12:continue
                        pieces[abs(u.normal(tri)[0])<.7].append(tri)
                for narrow,triangles in pieces.items():
                    t=np.array(triangles)
                    n=u.normalize(sum(u.normal(a)*w for a,w in zip(t,u.native.area(t[:,:,:3]))))
                    along=np.array([0,directions[edge,1],directions[edge,0]])
                    along=u.normalize(along-n*(along@n));across=u.normalize(np.cross(n,along))
                    xy=np.stack([t[:,:,:3]@along,t[:,:,:3]@across],-1)
                    crops=[(.015,.87,.985,.98)] if narrow else [(.01,.02,.99,.20),(.43,.74,.98,.97)]
                    uv.patch_grid(t,xy,u.PANEL if narrow else u.P,crops,edge,.16 if narrow else .20,
                                  rows,obj['name']+' | miter '+str(edge))
        obj['groups']=u.groups(rows);CHANGED_UV.append(obj['name'])


def main():
    assert shutil.disk_usage(ROOT).free>8*1024**3
    validation=json.loads((SOURCE/'validation.json').read_text('utf8'))
    for filename,key in [('geometry.json','geometry_sha256'),('bw_pir_freighter_bf28.blend','blend_sha256')]:
        assert u.digest(SOURCE/filename)==validation[key], 'Source changed: inspect manual edits'
    data=json.loads((SOURCE/'geometry.json').read_text('utf8'));objects=data['objects']
    for side,sign in [('Port',-1),('Starboard',1)]:
        shoulders(objects,side)
        side_frames(objects,side)
        framed_fields(objects,side)
        axis_pad(objects,side,sign)
        engine_mount(objects,side,sign)
    for obj in objects:
        if obj['name'] not in CHANGED_UV:continue
        for group in obj['groups']:
            t=np.array(group['corners'])
            t=t[u.native.area(t[:,:,:3])>1e-10]
            # Recalculate flat normals after UV-only clipping, avoiding
            # cancellation errors on extremely small clipping slivers.
            t[:,:,3:6]=np.array([u.normal(a) for a in t])[:,None,:]
            group['corners']=t
    data.update(triangles=sum(len(g['corners']) for o in objects for g in o['groups']),
        source_geometry_sha256=validation['geometry_sha256'],
        scope='Frame-aligned UV; exactly lateral aft pads; independent engine mounts and pods 0.40 inward per side.')
    OUT.mkdir(exist_ok=True,parents=True)
    u.mesh.dump(OUT/'geometry.json',data)
    for filename in ('materials.json','native_material_audit.json','authoring_controls.json','cockpit_fit.json'):
        shutil.copyfile(SOURCE/filename,OUT/filename)
    for src in SOURCE.glob('user_*.png'):shutil.copyfile(src,OUT/src.name)
    for token,label in [('96qGAt','persistent_frame'),('doHD6Y','lateral_pad'),('p0n7Mv','mount'),('eK4jLL','frame_uv')]:
        src=ROOT.__class__('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+token+'.png')
        shutil.copyfile(src,OUT/('user_'+label+'.png'))
    report=json.loads((SOURCE/'geometry_check.json').read_text('utf8'))
    report.update(source_geometry_sha256=validation['geometry_sha256'],source_blend_sha256=validation['blend_sha256'],
        pylons=[p for p in report['pylons'] if p['name'] not in [q['name'] for q in PYLONS]]+PYLONS,
        changed_uv=CHANGED_UV,mounts=MOUNTS,engine_inward=INWARD,
        changed_geometry=[p['name'] for p in PYLONS]+[m[k] for m in MOUNTS for k in ('name','engine')],
        removed_objects=[m['replaces'] for m in MOUNTS],changed_belt=[],prior_flank_repairs_preserved=True)
    u.mesh.dump(OUT/'geometry_check.json',report)
    u.mesh.dump(OUT/'uv_recipes.json',dict(charts=uv.CHARTS,
        policy='Physical centerline along shoulders; diagonal side frame axes; existing native materials.'))
    u.native.OUT=OUT
    u.mesh.dump(OUT/'uv_distortion.json',u.native.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=data['triangles'],changed_uv=CHANGED_UV)))


if __name__=='__main__':main()
