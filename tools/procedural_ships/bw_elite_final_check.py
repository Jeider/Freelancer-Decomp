"""Read back delivery bytes, HP/rig/UV preservation, damage and native limits."""
import struct
from collections import Counter
import numpy as np
import bw_elite_final as d
import full_ship_audit as aa
from ship_collision_audit import sur_parts,surface
f=d.f


def simple_level(nodes,level):
    libs={f.mesh.crc(p.split('/')[-2]):f.audit.decode(n.blob) for p,n in f.mesh.walk(nodes) if p.lower().endswith('/vmeshdata')}
    ref=next(n for p,n in f.mesh.walk(nodes) if p.lower().endswith('/level'+str(level)+'/vmeshpart/vmeshref'))
    return f.audit.extract(ref.blob,libs)


def closed(gs):
    p=np.concatenate([g['corners'][...,:3] for g in gs]);_,ix=np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    edges=Counter(tuple(sorted((int(a),int(b)))) for face in ix.reshape(-1,3) for a,b in zip(face,np.roll(face,-1)))
    directed=Counter((int(a),int(b)) for face in ix.reshape(-1,3) for a,b in zip(face,np.roll(face,-1)))
    assert all(n==directed[(b,a)] for (a,b),n in directed.items()),'Inconsistent face winding'
    area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
    volume=float(np.einsum('ij,ij->i',p[:,0],np.cross(p[:,1],p[:,2])).sum()/6)
    result=dict(boundary_edges=sum(n==1 for n in edges.values()),nonmanifold_edges=sum(n!=2 for n in edges.values()),minimum_double_area=float(area.min()),consistent_winding=True,signed_volume=volume)
    assert result['nonmanifold_edges']==0 and area.min()>0,result
    assert volume>0
    return result


def same(a,b):
    a,b=f.merge(a),f.merge(b);assert len(a)==len(b)
    for g,h in zip(a,b):assert g['material']==h['material'] and g['corners'].shape==h['corners'].shape and np.allclose(g['corners'],h['corners'],atol=3e-5)


def main():
    path=d.ASSETS/'bw_pir_elite.cmp';_,ns=d.tree(path);_,source=d.tree(d.OUT/'authoring_animated.cmp');_,user=d.tree(d.SOURCE/'user_review.cmp')
    mats=f.audit.material_table([d.MAT,d.ENV])
    names=f.component_map(ns);hp=d.hardpoints(ns,('Sc_extend wing',0));resources=set();libs={};maximum=dict(vertices=0,indices=0)
    def mesh_check(nodes):
        for p,n in f.mesh.walk(nodes):
            assert '/material library/' not in p.lower() and '/texture library/' not in p.lower()
            if not p.lower().endswith('/vmeshdata'):continue
            v,draws,idx=f.audit.decode(n.blob);crc=f.mesh.crc(p.split('/')[-2]);assert crc not in resources;resources.add(crc);libs[crc]=v
            assert len(v)<65536 and len(idx)<65536 and np.isfinite(v).all()
            maximum['vertices']=max(maximum['vertices'],len(v));maximum['indices']=max(maximum['indices'],len(idx));at=0
            for mid,lo,hi,count,_ in draws:
                ii=idx[at:at+count]+lo;at+=count
                assert count%3==0 and mid in mats and ii.min()>=lo and ii.max()<=hi<len(v),(p,mid)
                assert 'metal' not in mats[mid].get('texture','').lower(),(p,mid)
            assert at==len(idx)
    mesh_check(ns);w=d.world(ns,('Sc_extend wing',0));uw=d.world(user)
    assert w.keys()==uw.keys()
    for name in w:same(uw[name],w[name])
    assert d.proto.prev.hp_leaves(ns)==d.proto.prev.hp_leaves(source)
    uh=d.hardpoints(user);assert len(hp)==len(uh)==57
    for key,h in hp.items():
        assert h['owner']==uh[key]['owner'] and np.allclose(h['position'],uh[key]['position'],atol=3e-6) and np.allclose(h['orientation'],uh[key]['orientation'],atol=3e-6),key
    flat={p.lower():n.blob for p,n in f.mesh.walk(ns)};joints=aa.constructs(flat);channels=aa.channels(flat,joints)
    assert all(c['native_size_valid'] and c['bound_joint'] and c['finite'] and not c.get('parent_mismatch') for c in channels),channels
    parents={j['name'].lower():j['parent'].lower() for j in joints}
    for zone,parent in d.PARTS.items():
        if 'wing' in zone:assert parents[d.visual(zone).lower()]==parent.lower()
    wire={};zero=d.runtime(ns,0,'Sc_end anim');flight=d.runtime(ns)
    for file,name in names.items():
        blob=f.mesh.child(f.mesh.child(f.mesh.child(ns[0],file),'VMeshWire'),'VWireData').blob
        size,crc,start,nv,ni,total=struct.unpack_from('<II4H',blob);ids=np.frombuffer(blob,'<u2',offset=16)
        assert size==16 and ni==len(ids) and ni%2==0 and nv==len(set(ids)) and total==nv
        if ni:assert max(ids)+start<len(libs[crc])
        wire[name]=ni//2
        if ni:assert all(np.allclose(a,b,atol=2e-6) for a,b in zip(zero[name.lower()],flight[name.lower()])),name
    assert all(wire[x]>0 for x in d.PARTS.values())
    damage=[];dcheck={};used=set();shared_materials=set(f.audit.material_table([d.MAT]))
    for z in d.read('build.json')['damage']:
        _,dn=d.tree(d.ASSETS/z['file']);mesh_check(dn);h=hp[z['hardpoint'].lower()]
        assert f.digest(d.ASSETS/z['file'])==z['sha256'];levels=[];checks=[]
        for lv in range(3):
            local=simple_level(dn,lv);assert sum(len(g['corners']) for g in local)==z['lod_triangles'][lv]
            assert all(g['material'] in shared_materials for g in local),'Damage depends on a non-shared material'
            checks.append(closed(local));levels.append(f.base.world(local,np.array(h['orientation']),np.array(h['position'])));used|={g['material'] for g in local}
        same(d.packed(d.read('damage_world.json')[z['zone']]),levels[0])
        damage.append(dict(name=z['zone'],part=z['part'],visual=d.visual(z['zone']),groups=levels[0],levels=levels));dcheck[z['zone']]=dict(levels=checks,lod_triangles=z['lod_triangles'])
    for pathsur in d.ASSETS.glob('*.sur'):
        for pid,chunks in sur_parts(pathsur.read_bytes()):
            for tag,blob in chunks:
                if tag==b'surf':surface(blob)
    _,opened=d.tree(d.OUT/'bw_pir_elite_review_open.cmp');oh=d.hardpoints(opened)
    for k in hp:assert np.allclose(hp[k]['position'],oh[k]['position'],atol=3e-6)
    sources=d.read('source_manifest.json')
    assert f.digest(d.MAT)==sources['mat']['sha256']
    for name,entry in sources['files'].items():assert f.digest(d.SOURCE/name)==entry['sha256']
    used|={g['material'] for lv in range(3) for gs in f.local_geometry(ns,lv).values() for g in gs};images={}
    for mid in used:
        m=mats[mid];e={k:v for k,v in m.items() if k!='image'}
        if m['image'] is not None:
            dest=d.OUT/'textures'/(m['texture'].rsplit('.',1)[0]+'.png');m['image'].save(dest);e['image_path']=str(dest)
        images[mid]=e
    objects=[dict(name=names[file],groups=gs,parent=parents.get(names[file].lower())) for file,gs in f.local_geometry(ns).items()]
    actualnames={n.lower():n for n in names.values()}
    for ob in objects:ob['parent']=actualnames.get(ob['parent'])
    frames={}
    for frame in range(1,222):
        t=1.5*(61-frame)/60 if frame<=61 else 1.5*(frame-61)/60 if frame<=121 else 1.5*(181-frame)/60 if frame<=181 else 0
        pose=d.runtime(ns,t)
        if frame>181:
            u=(frame-181)/20 if frame<=201 else (221-frame)/20;bay=d.runtime(ns,u*3.33333349,'Sc_open baydoor')
            for name in pose:
                if name.startswith('baydoor'):pose[name]=bay[name]
        frames[str(frame)]=pose
    d.dump(d.OUT/'review.json',dict(cmp_sha256=f.digest(path),objects=objects,world=w,materials=images,frames=frames,levels=[d.world(ns,('Sc_extend wing',0),lv) for lv in (1,2)],damage=damage,hardpoints=hp))
    d.dump(d.OUT/'damage_export_check.json',dict(cmp_sha256=f.digest(path),zones=dcheck,shared_mat=True,debris_caps=False))
    d.dump(d.OUT/'validation.json',dict(cmp_sha256=f.digest(path),maximum=maximum,hardpoints=57,hp_subtrees_byte_exact=True,near_geometry_normals_uv_preserved=True,wire=wire,wire_static_flight=True,animation_channels=len(channels),damage_zones=6,damage_closed_all_levels=True,damage_hp_placement_roundtrip=True,lod_triangles=d.read('build.json')['lod_triangles'],external_materials=True,metal_texture_references=0,source_and_shared_mat_unchanged=True,installed=False,game_launched=False))
    print('READBACK PASS',maximum,'57 exact HP; 6 damage groups; 3 LODs',flush=True)


if __name__=='__main__':main()
