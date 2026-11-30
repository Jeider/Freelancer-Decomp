"""B04 UV/03: integrated forward outlets, textured ducts, coloured native fields."""
import copy,json,shutil
from collections import defaultdict
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03 as shape
import bw_elite_b04_uv_02 as prev

OUT=prev.OUT.parent/'b04_uv_03'
P,D,E,A,G=prev.P,prev.D,prev.E,prev.A,prev.G
AD=b.f.mesh.crc('pir_bw_panel_128D')
PALETTE={'graphite':(.28,.38,.45),'bronze':(.55,.38,.23),'ochre':(.95,.52,.18)}
IDS={k:b.f.mesh.crc('b04_review_'+k) for k in PALETTE}

def palette(materials):
    header,nodes=b.f.mesh.read_tree(b.MAT.read_bytes())
    lib=b.f.mesh.child(nodes[0],'material library')
    template=next(x for x in lib.children if x.name.lower()=='pir_bw_panel_256d')
    out=[]
    for name,colour in PALETTE.items():
        m=copy.deepcopy(template);m.name='b04_review_'+name
        b.f.mesh.child(m,'Dc').blob=np.array(colour,'<f4').tobytes();out.append(m)
        materials[str(IDS[name])]=dict(materials[str(P)],name=m.name,colour=list(colour))
    lib.children=out;nodes[0].children=[lib]
    path=OUT/'b04_review_palette.mat';path.write_bytes(b.f.mesh.write_tree(header,nodes))
    return dict(path=str(path),sha256=b.f.digest(path),embedded_textures=False,materials=list(IDS))

def components(ts,planar=False):
    parent=list(range(len(ts)));edges=defaultdict(list)
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    normals=np.cross(ts[:,1,:3]-ts[:,0,:3],ts[:,2,:3]-ts[:,0,:3]);normals/=np.linalg.norm(normals,axis=1)[:,None]
    for i,t in enumerate(ts):
        pts=[tuple(v) for v in t[:,:3].round(5)]
        for a,c in zip(pts,pts[1:]+pts[:1]):
            key=tuple(sorted((a,c)))
            for other in edges[key]:
                if not planar or np.dot(normals[i],normals[other])>.90:parent[find(i)]=find(other)
            edges[key].append(i)
    groups=defaultdict(list)
    for i in range(len(ts)):groups[find(i)].append(i)
    return list(groups.values())

def fit(ts,patch):
    n=np.cross(ts[:,1,:3]-ts[:,0,:3],ts[:,2,:3]-ts[:,0,:3]).sum(0)
    axis=int(np.argmax(abs(n)));axes=[i for i in range(3) if i!=axis]
    if axis==0:axes=[2,1]
    q=ts[:,:,axes];lo=q.reshape(-1,2).min(0);size=np.ptp(q.reshape(-1,2),axis=0)
    uv=(q-lo)/np.maximum(size,1e-8)
    if (patch[2]-patch[0])/(patch[3]-patch[1])>1.5 and size[1]>size[0]*1.5:
        uv=uv[:,:,[1,0]]
    return np.array(patch[:2])+uv*(np.array(patch[2:])-patch[:2]),size,axis

def root_collars():
    mesh=b.B()
    outline=np.array([[1.42,-5.45],[1.70,-5.45],[1.86,-3.10],[2.72,-2.30],
                      [2.72,3.35],[1.75,3.65],[1.45,-1.50]])
    upper=np.c_[outline[:,0],np.full(len(outline),.18),outline[:,1]]
    lower=upper.copy();lower[:,1]=-.43
    mesh.face(upper,P,normal=[0,1,0]);mesh.face(lower,D,normal=[0,-1,0])
    center=(upper.mean(0)+lower.mean(0))/2
    for i in range(len(outline)):
        j=(i+1)%len(outline)
        q=shape.orient([upper[i],upper[j],lower[j],lower[i]],(upper[i]+upper[j]+lower[i]+lower[j])/4-center)
        if i==2:
            shape.face_with_pockets(mesh,q,[[[.12,.13],[.88,.13],[.88,.85],[.12,.85]]],.16,P,G,D)
        else:mesh.face(q,D if i in (3,4,5,6) else P)
    b.OBJECTS.clear()
    shape.pair('Integrated_forward_outlet_and_wing_root',mesh,category='Rebuilt forward root / native BW outlet principle')
    return copy.deepcopy(b.OBJECTS)

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads((prev.OLD/'geometry.json').read_text(encoding='utf8'))
    materials=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))['materials'];data['materials']=materials
    manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    colour_library=palette(materials)
    removed_objects=[o['name'] for o in data['objects'] if any(k in o['name'] for k in ['angular_cabin_lower_cheek','root_landing_lower_transition'])]
    data['objects']=[o for o in data['objects'] if o['name'] not in removed_objects]+root_collars()
    removed=[];charts=[]
    for obj in data['objects']:
        if obj['category'] in ('Immutable original cabin','Native rig helpers'):continue
        result=defaultdict(list);name=obj['name'].lower()
        for g in obj['groups']:
            source=np.array(g['corners']);mid=g['material']
            if mid==E:
                keep=np.ones(len(source),bool)
                for ids in components(source):
                    size=np.sort(np.ptp(source[ids,:,:3].reshape(-1,3),axis=0))
                    if size[0]<.16 and size[1]<.65 and size[2]>.15:
                        keep[ids]=False
                        removed.append(dict(object=obj['name'],triangles=len(ids),bounds=size))
                source=source[keep]
                if not len(source):continue
            for ids in components(source,planar=True):
                ts=source[ids].copy();uv,size,axis=fit(ts,(0,0,1,1));target=mid;recipe=''
                center=ts[:,:,:3].mean((0,1))
                if mid==D:
                    # Whole planar pocket fields get one native grille, their
                    # narrow walls retain dark structural paint. No slat mesh.
                    if min(size)>.28 and max(size)>.55:
                        if 'pyramidal' in name:
                            target=IDS['graphite'];patch=(.24,.17,.675,.665);recipe='dark blue-grey keel service panel'
                        elif 'integrated_forward' in name:
                            target=IDS['bronze'];patch=(.45,.855,.98,.975);recipe='brown structural root wall'
                        else:
                            target=E;patch=(.015,.325,.985,.920);recipe='single native ribbed duct texture'
                    else:
                        target=prev.BLACK;patch=(.035,.12,.06,.82);recipe='dark recess wall'
                    ts[:,:,6:8]=fit(ts,patch)[0]
                elif mid==G:
                    target=E if 'integrated_forward' in name else G
                    if target==E:ts[:,:,6:8]=fit(ts,(.01,.33,.99,.92))[0]
                    recipe='recessed forward outlet' if target==E else 'native exhaust backing'
                elif mid==A:
                    target=P;ts[:,:,6:8]=fit(ts,(.345,.385,.408,.790))[0];recipe='orange accent face'
                elif mid==P and axis==1 and ('wing' in name and 'integrated' not in name):
                    if min(size)>.65 and max(size)<3.8:
                        target=IDS['graphite'];ts[:,:,6:8]=fit(ts,(.24,.17,.675,.665))[0];recipe='graphite wing armour field'
                    else:
                        for i,t in enumerate(ts):
                            _,u,_=prev.map_triangle(obj,mid,t);ts[i,:,6:8]=u
                        recipe='native wing colour band and outer frame'
                elif mid==P and ('crowned_shoulders' in name or 'integrated_forward' in name):
                    # Calm cream crown, brown vertical cheek; do not accidentally
                    # project a grille across the edge of an unrelated surface.
                    target=P if axis==1 else IDS['bronze']
                    for t in ts:
                        x,y,z=t[:,:3].T
                        t[:,6:8]=np.c_[.46+(z+2.6)*.10,.87+(abs(x)-1.45)*.075] if axis==1 else np.c_[.46+(z+2.6)*.10,.87+y*.075]
                        if axis==2:t[:,6:8]=np.c_[.46+x*.12,.90+y*.10]
                    recipe='cream crown / brown structural cheek'
                elif mid==P and ('baydoor' in name or ('octagonal' in name and axis==1 and center[1]>1.3)):
                    target=IDS['graphite'];ts[:,:,6:8]=fit(ts,(.24,.17,.675,.665))[0];recipe='separate blue-grey roof armour'
                elif mid==P and 'exhaust' in name:
                    target=IDS['bronze'] if axis==2 else IDS['ochre']
                    ts[:,:,6:8]=fit(ts,(.45,.855,.98,.975) if axis==2 else (.45,.53,.75,.80))[0]
                    recipe='dark nozzle rim / pale grey engine armour'
                else:
                    for i,t in enumerate(ts):
                        target,u,_=prev.map_triangle(obj,mid,t);ts[i,:,6:8]=u
                    recipe='native directional hull chart'
                # A curved patch may contain a perpendicular closing triangle;
                # project that end locally rather than collapsing its UV area.
                for t in ts:
                    q=t[:,6:8];u=q[1]-q[0];v=q[2]-q[0]
                    if abs(u[0]*v[1]-u[1]*v[0])<1e-12:
                        t[:,6:8]=fit(t[None],(.45,.855,.75,.975))[0][0]
                result[target].extend(ts)
                charts.append(dict(object=obj['name'],material=materials[str(target)]['name'],recipe=recipe,triangles=len(ts)))
        obj['groups']=[dict(material=m,corners=np.array(ts)) for m,ts in result.items()]
    data['motion']={}
    data['sources'][(prev.OLD/'geometry.json').as_posix()]=b.f.digest(prev.OLD/'geometry.json')
    world={}
    for obj in data['objects']:
        for g in obj['groups']:world.setdefault(obj['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={n:b.f.merge(gs) for n,gs in world.items()}
    header,nodes=b.f.mesh.read_tree(shape.PINNED.read_bytes())
    export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp')
    manifest.update(revision='B04 UV/03',stage='Geometry and material composition prototype',sources=data['sources'],export=export,
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        animation_status='None; static review only',removed_overlapping_transition_objects=removed_objects,
        removed_vane_components=removed,uv_recipes=charts,
        external_prototype_palette=colour_library,
        authored_changes=['Integrated forward root with real recessed outlet','Removed separate modeled ventilation strips','Cream armour, orange accents, brown structural sides, dark grey service panels'])
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps({'triangles':manifest['total_triangles'],'removed_vane_components':len(removed),'out':str(OUT)}))

if __name__=='__main__':main()
