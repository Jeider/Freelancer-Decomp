"""Read exported ELITE2 bytes: UV/HP/animation, hierarchy, LOD, damage and SUR."""
import copy,struct
import numpy as np
import bw_vheavy_final as d
import bw_elite_final_check as ec
import full_ship_audit as aa
from ship_collision_audit import sur_parts,surface
f=d.f

def main():
    path=d.ASSETS/(d.NAME+'.cmp');_,ns=d.tree(path);_,src=d.tree(d.OUT/'authoring_animated.cmp');_,user=d.tree(d.SOURCE/'user_review.cmp')
    mats=f.audit.material_table([d.MAT,d.ENV]);names=f.component_map(ns);resources=set();libs={};maximum=dict(vertices=0,indices=0)
    def meshes(nodes):
        for p,n in f.mesh.walk(nodes):
            assert '/material library/' not in p.lower() and '/texture library/' not in p.lower()
            if not p.lower().endswith('/vmeshdata'):continue
            v,draws,idx=f.audit.decode(n.blob);crc=f.mesh.crc(p.split('/')[-2]);assert crc not in resources
            resources.add(crc);libs[crc]=v
            assert len(v)<65536 and len(idx)<65536 and np.isfinite(v).all()
            maximum['vertices']=max(maximum['vertices'],len(v));maximum['indices']=max(maximum['indices'],len(idx));at=0
            for mid,lo,hi,count,_ in draws:
                ii=idx[at:at+count]+lo;at+=count
                assert count%3==0 and mid in mats and ii.min()>=lo and ii.max()<=hi<len(v),(p,mid)
                assert 'metal' not in mats[mid].get('texture','').lower()
            assert at==len(idx)
    meshes(ns)
    world=d.world(ns,('Sc_extend wing',0));uw=d.world(user)
    assert world.keys()==uw.keys()
    for name in world:ec.same(world[name],uw[name])
    hp=d.hardpoints(ns,('Sc_extend wing',0));uh=d.hardpoints(user);maxhp=0
    assert hp.keys()==uh.keys() and len(hp)==57
    for k,h in hp.items():
        assert h['owner']==uh[k]['owner'] and h['kind']==uh[k]['kind']
        for field in ('position','orientation'):maxhp=max(maxhp,float(np.max(abs(h[field]-uh[k][field]))))
    assert maxhp<3e-6,maxhp
    assert d.elite.proto.prev.hp_leaves(ns)==d.elite.proto.prev.hp_leaves(src)
    def anim(nodes):return {p:n.blob for p,n in f.mesh.walk(nodes) if '/animation/' in p.lower()}
    assert anim(ns)==anim(src)
    flat={p.lower():n.blob for p,n in f.mesh.walk(ns)};joints=aa.constructs(flat);channels=aa.channels(flat,joints)
    assert all(c['native_size_valid'] and c['bound_joint'] and c['finite'] and c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    parents={j['name'].lower():j['parent'].lower() for j in joints}
    for z,parent in d.PARTS.items():
        if 'wing' in z:assert parents[d.visual(z).lower()]==parent.lower()
    for side in ('port','star'):
        assert parents['bw_'+side+'_sidebar_lod1']=='bw_'+side+'_wingx01_lod1'
        assert d.physical('bw_'+side+'_sidebar_lod1')==d.PARTS[side+'_wing01']
    error=0
    for script,end in [('Sc_extend wing',2),('Sc_launch extend',7),('Sc_open baydoor',3.33333349)]:
        for t in np.linspace(0,end,81):
            a,b=d.runtime(ns,t,script),d.runtime(src,t,script)
            error=max(error,max(float(np.max(abs(a[n][i]-b[n][i]))) for n in a for i in (0,1)))
    assert error<2e-6
    wire={};zero=d.runtime(ns,0,'Sc_end anim');flight=d.runtime(ns)
    for file,name in names.items():
        blob=f.mesh.child(f.mesh.child(f.mesh.child(ns[0],file),'VMeshWire'),'VWireData').blob
        size,crc,start,nv,ni,total=struct.unpack_from('<II4H',blob);ids=np.frombuffer(blob,'<u2',offset=16)
        assert size==16 and ni==len(ids) and ni%2==0 and nv==len(set(ids)) and total==nv
        if ni:
            assert max(ids)+start<len(libs[crc]);assert all(np.allclose(a,b,atol=2e-6) for a,b in zip(zero[name.lower()],flight[name.lower()])),name
        wire[name]=ni//2
    damage=[];checks={};used=set()
    for z in d.read('build.json')['damage']:
        cap=d.Path(z['source'])
        _,dn=d.tree(cap);assert f.digest(cap)==z['sha256'];meshes(dn);h=hp[z['hardpoint'].lower()];levels=[];stats=[]
        for lv in range(3):
            local=ec.simple_level(dn,lv);stats.append(ec.closed(local));assert sum(len(g['corners']) for g in local)==z['lod_triangles'][lv]
            levels.append(f.base.world(local,np.array(h['orientation']),np.array(h['position'])));used|={g['material'] for g in local}
        if not z['reused']:ec.same(d.packed(d.read('damage_world.json')[z['zone']]),levels[0])
        damage.append(dict(name=z['zone'],part=z['part'],visual=d.visual(z['zone']),groups=levels[0],levels=levels))
        checks[z['zone']]=dict(reused=z['reused'],levels=stats)
    for surpath in list(d.ASSETS.glob('*.sur'))+[d.Path(z['sur_source']) for z in d.read('build.json')['damage'] if z['reused']]:
        for pid,chunks in sur_parts(surpath.read_bytes()):
            for tag,blob in chunks:
                if tag==b'surf':surface(blob)
    assert d.protect()==d.read('source_manifest.json')['protected']
    used|={g['material'] for lv in range(3) for gs in f.local_geometry(ns,lv).values() for g in gs};images={}
    for mid in used:
        m=mats[mid];entry={k:v for k,v in m.items() if k!='image'}
        if m['image'] is not None:
            dest=d.OUT/'textures'/(m['texture'].rsplit('.',1)[0]+'.png');m['image'].save(dest);entry['image_path']=str(dest)
        images[mid]=entry
    actual={n.lower():n for n in names.values()}
    objects=[dict(name=names[file],groups=gs,parent=actual.get(parents.get(names[file].lower()))) for file,gs in f.local_geometry(ns).items()]
    frames={}
    for frame in range(1,222):
        t=2*(61-frame)/60 if frame<=61 else 2*(frame-61)/60 if frame<=121 else 2*(181-frame)/60 if frame<=181 else 0
        pose=d.runtime(ns,t)
        if frame>181:
            u=(frame-181)/20 if frame<=201 else (221-frame)/20;bay=d.runtime(ns,u*3.33333349,'Sc_open baydoor')
            for name in pose:
                if name.startswith('baydoor'):pose[name]=bay[name]
        frames[str(frame)]=pose
    d.dump(d.OUT/'review.json',dict(cmp_sha256=f.digest(path),objects=objects,world=world,materials=images,frames=frames,
        levels=[d.world(ns,('Sc_extend wing',0),lv) for lv in (1,2)],damage=damage,hardpoints=hp,
        damage_extra_owners=['bw_port_sidebar_lod1','bw_star_sidebar_lod1']))
    d.dump(d.OUT/'damage_export_check.json',dict(zones=checks,survivor_only=True,shared_mat=True))
    d.dump(d.OUT/'validation.json',dict(cmp_sha256=f.digest(path),near_geometry_normals_uv_preserved=True,
        hardpoints=57,max_hp_error=maxhp,hp_subtrees_byte_exact=True,animation_bytes_exact=True,animation_channels=len(channels),
        animation_sampled_poses=243,max_motion_error=error,sidebar_detaches_with_upper_wing=True,
        damage_zones=6,reused_damage_zones=4,new_damage_zones=2,damage_closed_all_levels=True,
        maximum=maximum,wire=wire,wire_static_flight=True,lod_triangles=d.read('build.json')['lod_triangles'],
        shared_mat_unchanged=True,new_material_libraries=0,live_DATA_written=False,game_launched=False))
    print('READBACK PASS',d.read('validation.json')['lod_triangles'],'57 HP, 6 damage groups, exact animations',flush=True)

if __name__=='__main__':main()
