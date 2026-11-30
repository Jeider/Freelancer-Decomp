"""BW fighter production assembly; offline, using the accepted elite damage assets."""
import copy
import json
import secrets
import shutil
import struct
from pathlib import Path

import numpy as np
import bw_elite_final as elite
import bw_elite_final_build as eb
import bw_fighter_b04_01 as prototype
from rh_pir_elite_build import salt_tree

f = elite.f
ROOT = elite.ROOT
OUT = ROOT/'out/ship_design/bw_family/fighter/bw_pir_fighter'
ASSETS = OUT/'assets'
PY = elite.GAME/'Assets/Pythonlancer'
ELITE_ASSETS = PY/'assets/ships/border_world/bw_pir_elite'
ELITE_CMP = ELITE_ASSETS/'bw_pir_elite.cmp'
SOURCE = prototype.OUT/prototype.NAME
NATIVE = elite.GAME/'DATA/ships/border_world/bw_pir_fighter/bw_pir_fighter.cmp'
MAT, ENV, ATLAS = elite.MAT, elite.ENV, elite.ATLAS
PARTS = {k: elite.PARTS[k] for k in ('port_wing01', 'star_wing01', 'engine01')}
ANCHORS = {k: elite.ANCHORS[k] for k in PARTS}
SWITCHES = elite.SWITCHES
dump, tree, packed, points, world, hardpoints, runtime = (
    getattr(elite, k) for k in ('dump','tree','packed','points','world','hardpoints','runtime'))


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))


def count(parts):
    return sum(len(g['corners']) for gs in parts.values() for g in gs)


def protect():
    paths = [SOURCE, prototype.OUT/'geometry.json', ELITE_CMP, MAT, ENV, NATIVE,
             elite.GAME/'DATA/SHIPS/shiparch.ini', NATIVE.with_suffix('.sur'),
             elite.OUT/'build.json', elite.OUT/'projectors.json',
             elite.SOURCE/'original.cmp', elite.SOURCE/'original.sur']
    for z in PARTS:
        for ext in ('.3db','.sur'):
            paths.append(ELITE_ASSETS/('bw_pir_elite_dmg_'+z+ext))
    return {str(p): f.digest(p) if p.is_file() else None for p in paths}


def verify_release_sources():
    """Native DATA is user-owned; it is no longer a build input after validation.

    Only the retired original fighter CMP/SUR may have disappeared or changed.
    All accepted authoring files, shared materials and reused damage stay pinned.
    This does not change the historical source manifest or restore game files.
    """
    current=protect();expected=read('source_manifest.json')['protected']
    retired={str(NATIVE),str(NATIVE.with_suffix('.sur'))}
    for path,value in expected.items():
        if path not in retired:assert current[path]==value,('Protected source changed',path)
    return current,{path:dict(at_build=expected[path],current=current[path]) for path in retired if expected[path]!=current[path]}


def prune(nodes):
    names=f.component_map(nodes)
    removed={file for file,name in names.items() if name in prototype.LOWER_OWNERS}
    nodes[0].children=[n for n in nodes[0].children if n.name not in removed]
    compound=f.mesh.child(nodes[0],'Cmpnd')
    for c in compound.children:
        if c.name=='Cons':
            records=elite.records(c)
            c.children=[f.mesh.Node(kind,b''.join(raw for name,(k,raw) in records.items()
                if k==kind and name not in prototype.LOWER_OWNERS)) for kind in ('Fix','Pris','Rev')]
    compound.children=[c for c in compound.children if c.name=='Cons' or
        f.mesh.string(f.mesh.child(c,'Object name').blob) not in prototype.LOWER_OWNERS]
    scripts=f.mesh.child(f.mesh.child(nodes[0],'Animation'),'Script')
    for script in scripts.children:
        script.children=[channel for channel in script.children if
            f.mesh.string(f.mesh.child(channel,'Child name').blob) not in prototype.LOWER_OWNERS]


def hp_completion(hps, near):
    """Preserve edited equipment; replace the shield mount removed with the keel."""
    _,original=tree(NATIVE)
    nh=hardpoints(original,('Sc_extend wing',0))
    tris=np.concatenate([g['corners'][...,:3] for g in near['Root']])
    additions=[]
    # The center strip is solid between paired cockpit recesses and behind them.
    for key,z in [('hpshield01',-2.4),('hpcloak01',2.60),('hprunninglight08',3.9)]:
        if key in hps:continue
        source=nh.get(key)
        if source is None:
            _,en=tree(ELITE_CMP);source=hardpoints(en,('Sc_extend wing',0))[key]
        hp=copy.deepcopy(source);hp['owner']='Root'
        hits=[]
        for t in tris:
            a,b,c=t[:,[0,2]]
            mat=np.column_stack((b-a,c-a))
            if abs(np.linalg.det(mat))<1e-10:continue
            uv=np.linalg.solve(mat,np.array([0.,z])-a)
            if min(*uv,1-uv.sum())>=-1e-5:
                y=t[0,1]+uv@(t[1:,1]-t[0,1]);hits.append(float(y))
        assert hits,(key,z)
        if key=='hprunninglight08':
            hp['position']=np.array([0.,max(hits)+.006,z])
        else:
            hp['position']=np.array([0.,min(hits)-.006,z])
            hp['orientation']=np.diag([1.,-1.,-1.])
        hps[key]=hp
        additions.append(dict(name=hp['name'],position=hp['position'],reason='required fighter mount/light formerly on removed lower tier'))
    return additions


def prepare():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    ASSETS.mkdir(parents=True,exist_ok=True)
    protected=protect()
    existing=OUT/'source_manifest.json'
    if existing.exists():
        assert read('source_manifest.json')['protected']==protected,'Input changed; review its changes before regenerating'
    header,nodes=tree(ELITE_CMP);_,user=tree(SOURCE)
    prune(nodes)
    near=world(user);hps=hardpoints(user)
    assert set(near)==set(f.component_map(nodes).values())
    additions=hp_completion(hps,near)
    elite.set_hardpoints(nodes,hps)
    transforms=runtime(nodes)
    local={}
    for file,name in f.component_map(nodes).items():
        r,t=transforms[name.lower()];inv=np.linalg.inv(r)
        local[file]=f.base.world(near[name],inv,-inv@t)
    f.write_geometry(nodes,[local])
    (OUT/'authoring_animated.cmp').write_bytes(f.mesh.write_tree(header,nodes))
    data=prototype.read(prototype.OUT/'geometry.json')
    materials=f.audit.material_table([MAT,ENV]);images={};td=OUT/'textures';td.mkdir(exist_ok=True)
    used={g['material'] for gs in near.values() for g in gs}|{f.mesh.crc(ATLAS),elite.DM}
    for mid in used:
        m=materials[mid];entry={k:v for k,v in m.items() if k!='image'}
        if m['image'] is not None:
            dest=td/(m['texture'].rsplit('.',1)[0]+'.png');m['image'].save(dest);entry['image_path']=str(dest)
        images[str(mid)]=entry
    dump(OUT/'input.json',dict(objects=data['objects'],parts=near,materials=images,hardpoints=hps))
    dump(OUT/'source_manifest.json',dict(protected=protected,geometry=str(prototype.OUT/'geometry.json'),
        hp_authority=str(SOURCE),rig_source=str(ELITE_CMP),added_hardpoints=additions,
        materials=[str(MAT),str(ENV)],game_DATA_written=False))
    print('PREPARED',count(near),'triangles;',len(hps),'HP; 3 reusable elite damage groups',flush=True)


def native_belly(gs):
    """Flat distant underside: native panel fields, without a new projection MAT."""
    data=copy.deepcopy(prototype.read(prototype.OUT/'geometry.json'))
    info=prototype.finish_belly(data)['existing_recesses']
    xcuts=[-1.04,1.04]
    zcuts=sorted({float(b['bounds'][side][2]) for b in info for side in (0,1)})
    def clip(poly,axis,value,positive):
        result=[]
        for a,b in zip(poly,poly[1:]+poly[:1]):
            da,db=(a[axis]-value)*(1 if positive else -1),(b[axis]-value)*(1 if positive else -1)
            if da>=-1e-8:result.append(a)
            if (da>1e-8 and db<-1e-8) or (da<-1e-8 and db>1e-8):result.append(a+(b-a)*(da/(da-db)))
        return result
    out=[];bins={}
    for g in gs:
        for t in np.array(g['corners'],float):
            n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n)
            if n[1]>-.65:
                bins.setdefault(g['material'],[]).append(t);continue
            polys=[list(t)]
            for axis,cut in [(0,x) for x in xcuts]+[(2,z) for z in zcuts]:
                nextpolys=[]
                for p in polys:
                    if min(v[axis] for v in p)<cut-1e-8 and max(v[axis] for v in p)>cut+1e-8:
                        nextpolys.extend(q for q in (clip(p,axis,cut,False),clip(p,axis,cut,True)) if len(q)>=3)
                    else:nextpolys.append(p)
                polys=nextpolys
            for p in polys:
                p=np.array(p);center=p[:,:3].mean(0);mid=f.mesh.crc('pir_bw_panel_128')
                p[:,6:8]=p[:,[0,2]]*.35+[.3,.2]
                for i,b in enumerate(info):
                    lo,hi=np.array(b['bounds']);z=center[2]
                    if abs(center[0])<1.04 and lo[2]-1e-6<=z<=hi[2]+1e-6:
                        q=p[:,[0,2]]-lo[[0,2]]
                        if i in (1,3):q[:,0]=hi[0]-lo[0]-q[:,0]
                        p[:,6:8]=b['uv_origin']+q*.30;mid=f.mesh.crc('pir_bw_panel_256D');break
                for i in range(1,len(p)-1):
                    tri=p[[0,i,i+1]]
                    if np.linalg.norm(np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]))>1e-9:bins.setdefault(mid,[]).append(tri)
    return [dict(material=mid,corners=np.array(ts),unused=204) for mid,ts in bins.items()]


def far():
    data=read('input.json');obs={o['name']:o['groups'] for o in data['objects']};out={};root=[]
    for name,limit in [('Native_cockpit_shell_and_frame',12),('Canopy_seat_and_forward_belly',10),
                       ('Spear_nose_paired_intakes',12),('Octagonal_upper_fuselage_oblique_cheek_grilles',18)]:
        gs=eb.project(eb.convex(obs[name],limit),'Nose' if name.startswith('Spear_') else 'Root')
        root+=native_belly(gs) if name.startswith('Octagonal_') else gs
    for label in ('Port','Starboard'):
        for suffix,limit in [('_Short_B04_arch',9),('_Wing_receiver_local_land',8)]:
            root+=eb.project(eb.convex(obs[label+suffix],limit),'Root')
    out['Root']=root
    # Reuse the accepted elite distant meshes for the identical upper appendages.
    old=elite.read('minimum_world.json')
    for name in data['parts']:
        if name!='Root':out[name]=packed(old[name])
    assert count(out)<500,count(out)
    dump(OUT/'minimum_world.json',out)
    return out


def wire(nodes):
    # Keep the approved authored contours, discarding complete lower-tier lines.
    data=elite.read('wire.json')['parts'];lines={}
    for name in f.component_map(nodes).values():
        segments=np.array(data[name]['world'],float).reshape(-1,2,3)
        if name=='Root':segments=segments[np.min(segments[:,:,1],axis=1)>-.96]
        lines[name]=dict(edges=len(segments),world=segments)
    names=f.component_map(nodes);lib=f.mesh.child(nodes[0],'VMeshLibrary');tr=runtime(nodes)
    for file,name in names.items():
        w=lines[name]['world'];r,t=tr[name.lower()];local=(w-t)@np.linalg.inv(r).T;verts={}
        for p in local.reshape(-1,3):verts.setdefault(tuple(p.round(5)),len(verts))
        tri=np.zeros((1,3,8));tri[0,:,:3]=[[0,0,0],[.001,0,0],[0,.001,0]];tri[:,:,5]=1
        blob,v=f.mesh.pack([dict(material=f.mesh.crc('pir_bw_panel_128'),corners=tri,unused=204)])
        base=len(v);extra=np.zeros((len(verts),8),'<f4');extra[:,:3]=list(verts) if verts else np.empty((0,3));extra[:,4]=1
        raw=bytearray(blob);struct.pack_into('<H',raw,14,base+len(extra));raw+=extra.tobytes();vname='bwpf_wire_'+name+'.vms'
        lib.children.append(f.folder(vname,f.mesh.Node('VMeshData',bytes(raw))))
        ids=[verts[tuple(p.round(5))] for p in local.reshape(-1,3)]
        payload=struct.pack('<II4H',16,f.mesh.crc(vname),base,len(verts),len(ids),len(verts))+np.array(ids,'<u2').tobytes()
        part=f.mesh.child(nodes[0],file);part.children=[n for n in part.children if n.name!='VMeshWire']
        part.children.append(f.folder('VMeshWire',f.mesh.Node('VWireData',payload)))
    dump(OUT/'wire.json',dict(parts=lines,pose='static extended flight',authored_contours=True))


def build():
    assert protect()==read('source_manifest.json')['protected'],'Protected source changed'
    review=OUT/'bw_pir_fighter_review_open.cmp'
    if review.exists() and (OUT/'build.json').exists():
        assert f.digest(review)==read('build.json')['review_sha256'],'User edited review CMP; preserve new HPs first'
    header,nodes=tree(OUT/'authoring_animated.cmp');tr=runtime(nodes)
    levels=[f.local_geometry(nodes)]
    for w in (read('medium_world.json'),far()):
        lv={}
        for file,name in f.component_map(nodes).items():
            r,t=tr[name.lower()];inv=np.linalg.inv(r)
            gs=[dict(g,material=g['material'] or f.mesh.crc(ATLAS),corners=np.array(g['corners'],float)) for g in w[name]]
            lv[file]=f.base.world(gs,inv,-inv@t)
        levels.append(lv)
    f.write_geometry(nodes,levels)
    for file in f.component_map(nodes):
        f.mesh.child(f.mesh.child(f.mesh.child(nodes[0],file),'MultiLevel'),'Switch2').blob=np.array(SWITCHES,'<f4').tobytes()
    wire(nodes);salt=secrets.token_hex(6);mapping=salt_tree(nodes,salt)
    path=ASSETS/'bw_pir_fighter.cmp';path.write_bytes(f.mesh.write_tree(header,nodes))
    opened=copy.deepcopy(nodes);fix=[]
    for name in f.component_map(opened).values():
        if name=='Root':continue
        r,t=tr[name.lower()];fix.append(elite.s64('Root')+elite.s64(name)+np.r_[t,r.ravel()].astype('<f4').tobytes())
    f.mesh.child(f.mesh.child(opened[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(fix))]
    opened[0].children=[n for n in opened[0].children if n.name!='Animation']
    rsalt=secrets.token_hex(6);rmap=salt_tree(opened,rsalt)
    review.write_bytes(f.mesh.write_tree(header,opened))
    reused=[]
    for z in elite.read('build.json')['damage']:
        if z['zone'] not in PARTS:continue
        src=ELITE_ASSETS/z['file'];assert f.digest(src)==z['sha256']
        reused.append(dict(z,source=str(src),sur_source=str(src.with_suffix('.sur')),
                           sur_sha256=f.digest(src.with_suffix('.sur')),reuse='existing elite Simple; no duplicate damage export'))
    dump(OUT/'build.json',dict(cmp_sha256=f.digest(path),review_sha256=f.digest(review),salt=salt,resources=mapping,
         review_salt=rsalt,review_resources=rmap,lod_triangles=[count(lv) for lv in levels],switches=SWITCHES,
         damage=reused,shared_mat_only=True,hardpoints=len(hardpoints(nodes,('Sc_extend wing',0))),installed=False))
    print('BUILT',read('build.json')['lod_triangles'],'3 shared elite damage models',flush=True)


if __name__=='__main__':
    import sys
    {'prepare':prepare,'build':build}[sys.argv[1]]()
