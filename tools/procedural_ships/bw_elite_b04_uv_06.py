"""B04 sculpted shoulders, symbolic mounts and metric native-atlas charts."""
import json,copy,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_05 as prev
import rh_freighter_uv_refine as uv
import uv_mesh_seams
b=prev.b;f=b.f;old=prev.old;shape=prev.shape
OUT=prev.OUT.parent/'b04_uv_06'
P,W,D,K=prev.P,prev.W,prev.D,prev.K
A=f.mesh.crc('pir_bw_panel_128');METAL=prev.prev.METAL
CHARTS=[]

def shoulders():
    m=b.B()
    outline=[[-2.9,.58],[-1.8,1.42],[-1.25,1.56],[1.65,1.56],[2.35,1.27],[3.7,.63],[3.7,.54],[-2.9,.54]]
    hole=[[-1.72,.76],[-1.16,1.24],[1.47,1.24],[2.28,.91],[2.58,.76]]
    mapping=lambda q:np.c_[np.full(len(q),2.91),q[:,1],q[:,0]]
    loops=b.panel(m,outline,mapping,[1,0,0],[hole],P)
    b.recess(m,loops[1],mapping,[1,0,0],.38,D,W)
    outer=mapping(loops[0]);inside=outer.copy();inside[:,0]=1.02
    m.face(inside,P,normal=[-1,0,0])
    # Broad crown is divided by modeled angular wells, not a rectangular cage.
    # Replace the ribbon's crown face with its inset version.
    temp=b.B();b.ribbon(temp,outer,inside,P)
    for g in temp.groups():
        a=g['corners'];keep=~np.all(np.isclose(a[:,:,1],1.56),axis=1)
        for t in a[keep]:m.face(t[:,:3],P,normal=t[0,3:6])
    crown=shape.orient([outer[2],outer[3],inside[3],inside[2]],[0,1,0])
    shape.face_with_pockets(m,crown,[[[.10,.22],[.88,.22],[.88,.78],[.10,.78]]],.09,P,D,W)
    # Forward cheek: a tapered structural land around the cockpit with a deep well.
    n=b.B();outline2=[[1.40,-5.45],[1.73,-5.45],[2.91,-2.9],[1.02,-2.9],[1.35,-3.9]]
    top=lambda q:np.c_[q[:,0],.16+(q[:,1]+5.45)*(.42/2.55),q[:,1]]
    normal=np.array([0,1,-.42/2.55]);normal/=np.linalg.norm(normal)
    hole2=[[1.68,-4.75],[1.88,-4.43],[2.52,-3.13],[1.50,-3.13],[1.61,-3.75]]
    loops2=b.panel(n,outline2,top,normal,[hole2],P)
    b.recess(n,loops2[1],top,normal,.13,D,W)
    a=top(loops2[0]);c=a.copy();c[:,1]-=.27
    b.ribbon(n,a,c,W);n.face(c,P,normal=-normal)
    for s,label in [(-1,'Port'),(1,'Starboard')]:
        b.add(label+'_B04_stepped_canopy_shoulder',b.mirror(m.groups(),s))
        b.add(label+'_Cockpit_recessed_cheek',b.mirror(n.groups(),s))

def belly(obj):
    # Replace the entire earlier well surface. The new inside edge skirts the keel.
    original=json.loads((old.OUT/'geometry.json').read_text(encoding='utf8'))
    source=next(o for o in original['objects'] if o['name']=='Canopy_seat_and_forward_belly')
    retained=[]
    for g in source['groups']:
        a=np.array(g['corners']);retained.append(dict(g,corners=a[~np.all(np.isclose(a[:,:,1],-.82),axis=1)]))
    m=b.B();outline=[[-1.7,-5.461],[1.7,-5.461],[1.91,-2.263],[1.7,-1.45],[-1.7,-1.45],[-1.915,-2.263]]
    h=np.array([[.25,-5.02],[1.30,-5.02],[1.50,-2.4],[1.35,-1.86],[1.16,-1.86],[1.16,-2.74],[.25,-3.18]])
    holes=[h,h*np.array([-1,1])]
    mapping=lambda q:np.c_[q[:,0],np.full(len(q),-.82),q[:,1]]
    loops=b.panel(m,outline,mapping,[0,-1,0],holes,P)
    for hole in loops[1:]:b.recess(m,hole,mapping,[0,-1,0],.20,D,W)
    obj['groups']=b.fix_tjunctions(retained+m.groups())[0]

def pivot_seats():
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        m=b.B()
        # Compact faceted end pads on the axis, clear of the rotating blade.
        for z in [-2.53,1.54]:
            outline=np.array([[.85,-5.28],[1.43,-5.28],[1.58,-5.08],[1.42,-4.86],[.85,-4.86]])
            a=np.c_[outline,np.full(len(outline),z)];c=a.copy();c[:,2]+=.16 if z>0 else -.16
            b.loft(m,[a,c],W)
        b.add(label+'_Compact_lower_pivot_lands',b.mirror(m.groups(),side))

def metric_map(obj):
    if obj['category'] in ('Immutable original cabin','Native rig helpers') or 'Native_pylon' in obj['name']:return
    name=obj['name'];output=defaultdict(list)
    source=[dict(g,corners=np.array(g['corners'])) for g in obj['groups']]
    for g in obj['groups']:
        mid=g['material'];a=np.array(g['corners'])
        # Preserve actual exhausts and cargo metal, and previously accepted upper-wing main UVs.
        if mid==METAL or 'exhaust' in name.lower() or ('wide_wing' in name and mid not in (W,D)):
            output[mid].extend(a);continue
        groups=old.components(a,True)
        for ids in groups:
            part=a[ids];n=np.cross(part[0,1,:3]-part[0,0,:3],part[0,2,:3]-part[0,0,:3]);n/=np.linalg.norm(n)
            # One orthonormal coordinate basis per connected planar field.
            coords=[uv.plane_coords(t[:,:3],n) for t in part]
            target=mid;box=(.45,.855,.98,.985);cell=(1.9,.48)
            if 'baydoor' in name.lower():
                target=A;box=(.025,.255,.29,.47);cell=(1.7,1.7)
            elif mid==D:
                box=(.46,.17,.675,.49);cell=(1.6,2.3)
            elif mid==W:
                box=(.45,.855,.98,.985);cell=(2.1,.5)
            elif mid==K:
                output[mid].extend(part);continue
            elif mid==b.E:
                # Grille imagery remains only where already authored as a grille.
                output[mid].extend(part);continue
            else:
                target=A;box=(.55,.49,.81,.945);cell=(1.65,2.8)
                if 'baydoor' in name:
                    # Light service leaves, no busy whole-ship atlas projection.
                    box=(.025,.255,.29,.47);cell=(1.7,1.7)
                if 'Lower_blade' in name or 'Canopy_seat' in name or 'keel' in name.lower():
                    target=P;box=(.45,.855,.98,.985);cell=(2.2,.52)
            # Inside each recess retain one chart; crop isotropically instead of stretching.
            span=np.ptp(np.concatenate(coords),axis=0)
            if mid==D or 'baydoor' in name:cell=tuple(span+1e-5)
            uv.PATCHES['bw06']=[(target,box)]
            result,proof=uv.atlas_chart(list(zip(part,coords)),'bw06',cell,exact=False,min_area=1e-16)
            for k,v in result.items():output[k].extend(v)
            CHARTS.append(dict(object=name,material=target,physical_span=span,charts=proof['patches']))
    obj['groups'],proof=uv_mesh_seams.clean([dict(material=k,corners=np.array(v)) for k,v in output.items()],source,False)
    # Edge flips may turn a microscopic UV sliver collinear. Reproject only
    # those new micro-faces, keeping their original atlas centre and scale.
    proof['micro_uv_reprojections']=0
    for g in obj['groups']:
        for t in g['corners']:
            x=t[1,6:8]-t[0,6:8];y=t[2,6:8]-t[0,6:8]
            if abs(x[0]*y[1]-x[1]*y[0])<=1e-12:
                n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n)
                q=uv.plane_coords(t[:,:3],n);q-=q.mean(axis=0)
                t[:,6:8]=t[:,6:8].mean(axis=0)+q*.15
                proof['micro_uv_reprojections']+=1
    CHARTS.append(dict(object=name,seam_cleanup=proof))

def native_pylons(data):
    # Pin the actual current native equipment sites, not inferred art locations.
    _,nodes=f.mesh.read_tree(prev.NATIVE.read_bytes());hp=f.hp_world(nodes)
    specs=['hpturret01','hpweapon01','hpweapon02','hpcm01','hpmine01']
    report=[]
    tris=np.concatenate([np.array(g['corners'])[:,:,:3] for o in data['objects']+b.OBJECTS for g in o['groups']])
    def hit(origin,direction):
        e1=tris[:,1]-tris[:,0];e2=tris[:,2]-tris[:,0];h=np.cross(np.tile(direction,(len(tris),1)),e2)
        det=np.einsum('ij,ij->i',e1,h);inv=np.divide(1,det,out=np.zeros_like(det),where=abs(det)>1e-9)
        s=origin-tris[:,0];q=np.cross(s,e1);uu=inv*np.einsum('ij,ij->i',s,h);vv=inv*(q@direction);tt=inv*np.einsum('ij,ij->i',e2,q)
        good=(abs(det)>1e-9)&(uu>=0)&(vv>=0)&(uu+vv<=1)&(tt>0)&(tt<4)
        return None if not good.any() else origin+direction*tt[good].min()
    for key in specs:
        row=hp[key];p=np.array(row['position']);m=b.B()
        rotation=np.array(row['orientation']);normal=rotation[:,1]
        surface=hit(p+normal*1.5,-normal)
        placed=p if surface is None else surface+normal*.10
        # Original BW uses shallow trapezoidal equipment lands; keep that silhouette.
        w=.25;length=.36;height=.13
        base=np.array([[-w,-height,-length],[w,-height,-length],[w,-height,length],[-w,-height,length]])@rotation.T+placed
        cap=np.array([[-w*.74,0,-length*.78],[w*.74,0,-length*.78],[w*.74,0,length*.78],[-w*.74,0,length*.78]])@rotation.T+placed
        b.loft(m,[base,cap],P)
        b.add('Native_style_pylon_'+row['name'],m)
        report.append(dict(hardpoint=row['name'],native_position=p,placed_position=placed,normal=normal,shape='Low trapezoidal BW-style land; authored, not copied native triangles; projected to redesigned skin'))
    b.dump(OUT/'pylon_reference.json',dict(source=str(prev.NATIVE),sha256=f.digest(prev.NATIVE),pylons=report))

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    data['objects']=[o for o in data['objects'] if not any(k in o['name'] for k in ['Upper_slide_surround','Lower_pivot_cradle','Angular_integrated'])]
    belly(next(o for o in data['objects'] if o['name']=='Canopy_seat_and_forward_belly'))
    b.OBJECTS.clear();shoulders();pivot_seats();native_pylons(data);data['objects']+=b.OBJECTS
    for obj in data['objects']:metric_map(obj)
    # Material A was already present in the source references, but may be unused in UV/05.
    if str(A) not in data['materials']:
        mat=f.audit.material_table([b.MAT,b.ENV])[A];path=OUT/'pir_bw_panel_128.png';mat['image'].save(path)
        data['materials'][str(A)]={**{k:v for k,v in mat.items() if k!='image'},'image_path':str(path)}
    data['sources'][(prev.OUT/'geometry.json').as_posix()]=f.digest(prev.OUT/'geometry.json')
    manifest.update(revision='B04 UV/06',sources=data['sources'],metric_uv_charts=CHARTS,authored_changes=['B04 stepped shoulders and cockpit wells','No rectangular animation cages','Keel-aware underside well outline','Metric isotropic UV charts; light native baydoor material','Native-position BW-style equipment lands'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette']['path']=str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    export()

def export():
    data=json.loads((OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'));world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()};h,n=f.mesh.read_tree(old.shape.PINNED.read_bytes())
    prev.OUT=OUT
    manifest.update(total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),export=b.export(h,n,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=prev.rig(h,n,world))
    b.dump(OUT/'manifest.json',manifest)
    print('UV06',manifest['total_triangles'])
if __name__=='__main__':main()
