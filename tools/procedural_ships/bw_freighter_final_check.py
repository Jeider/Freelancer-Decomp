"""Read exported bytes: LOD0, controls, damage closure, ownership and materials."""
import copy
import struct
import numpy as np
import bw_freighter_final as d
import bw_freighter_final_build as build
import bw_elite_final_check as checks
import full_ship_audit as aa
from ship_collision_audit import sur_parts, surface
f=d.f


def main():
    path=d.ASSETS/(d.NAME+'.cmp');_,nodes=d.tree(path);_,source=d.tree(d.OUT/'authoring_animated.cmp')
    mats=f.audit.material_table([d.MAT,d.ENV]);resources=set();maxima=dict(vertices=0,indices=0)
    def meshes(ns):
        for p,n in f.mesh.walk(ns):
            assert '/material library/' not in p.lower() and '/texture library/' not in p.lower()
            if not p.lower().endswith('/vmeshdata'):continue
            v,draws,idx=f.audit.decode(n.blob);crc=f.mesh.crc(p.split('/')[-2]);assert crc not in resources;resources.add(crc)
            assert len(v)<65536 and len(idx)<65536 and np.isfinite(v).all()
            maxima['vertices']=max(maxima['vertices'],len(v));maxima['indices']=max(maxima['indices'],len(idx));at=0
            for mid,lo,hi,count,_ in draws:
                ii=idx[at:at+count]+lo;at+=count
                assert count%3==0 and mid in mats and ii.min()>=lo and ii.max()<=hi<len(v)
            assert at==len(idx)
    meshes(nodes)
    current=build.world(nodes);previous=build.world(source)
    assert current.keys()==previous.keys()
    for owner in current:checks.same(current[owner],previous[owner])
    def controls(ns):
        return {p.split('/Cmpnd/')[-1]:n.blob for p,n in f.mesh.walk(ns)
                if '/animation/' in p.lower() or '/cmpnd/cons/' in p.lower()}
    assert controls(nodes)==controls(source)
    hp=d.hardpoints(nodes);expected=d.read('input.json')['hardpoints'];assert len(hp)==len(expected)==59
    error=0
    for key,h in hp.items():
        assert h['owner']==expected[key]['owner'] and h['kind']==expected[key]['kind']
        for field in ('position','orientation'):error=max(error,float(np.max(abs(np.array(h[field])-expected[key][field]))))
    assert error<3e-6,error
    actual_controls=d.prototype.old.controls.extract(path)
    original_controls=d.prototype.old.controls.extract(d.OUT/'authoring_animated.cmp')
    strip=lambda rows:[{k:v for k,v in row.items() if k!='source_submodel'} for row in rows]
    assert strip(actual_controls['hardpoints'])==strip(original_controls['hardpoints'])
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)};joints=aa.constructs(flat);channels=aa.channels(flat,joints)
    entries=f.mesh.child(nodes[0],'Cmpnd').children
    assert all(e.name in ('Root','Cons') or e.name.lower().startswith('part') for e in entries), 'EngBase loads only Root and Part*'
    assert all(c['native_size_valid'] and c['bound_joint'] and c['finite'] and not c.get('parent_mismatch') for c in channels)
    parents={j['name']:j['parent'] for j in joints}
    for side in ('port','star'):
        assert parents['bw_'+side+'_wing2_lod1']=='bw_'+side+'_wing_lod1'
    assert parents['main_engine']=='Root'
    damage=[];closure={}
    for row in d.read('build.json')['damage']:
        _,ns=d.tree(d.ASSETS/row['file']);meshes(ns);h=hp[row['hardpoint'].lower()];levels=[];stats=[]
        for level in range(3):
            gs=checks.simple_level(ns,level);stats.append(checks.closed(gs))
            assert sum(len(g['corners']) for g in gs)==row['lod_triangles'][level]
            assert all('metal' not in mats[g['material']].get('texture','').lower() for g in gs)
            levels.append(f.base.world(gs,np.array(h['orientation']),np.array(h['position'])))
        checks.same(d.packed(d.read('damage_world.json')[row['zone']]),levels[0])
        closure[row['zone']]=stats;damage.append(dict(row,levels=levels))
    for surpath in d.ASSETS.glob('*.sur'):
        for pid,chunks in sur_parts(surpath.read_bytes()):
            for tag,blob in chunks:
                if tag==b'surf':surface(blob)
    # Exact channels preserve all intermediate motion and the native rest pose.
    maxmotion=0
    for script,end in [('Sc_extend wing',1.5),('Sc_launch extend',6.5),('Sc_open baydoor',3.333333)]:
        for t in np.linspace(0,end,81):
            a=d.common.runtime(nodes,t,script);b=d.common.runtime(source,t,script)
            maxmotion=max(maxmotion,max(float(np.max(abs(a[n][i]-b[n][i]))) for n in a for i in (0,1)))
    assert maxmotion<1e-6
    for p,h in d.read('source_manifest.json')['protected'].items():assert f.digest(d.Path(p))==h,p
    d.dump('review.json',dict(cmp_sha256=f.digest(path),world=current,levels=[build.world(nodes,i) for i in (1,2)],
         damage=damage,materials=d.read('input.json')['materials'],hardpoints=hp))
    d.dump('damage_export_check.json',closure)
    d.dump('authoring_controls.json',actual_controls)
    d.dump('validation.json',dict(cmp_sha256=f.digest(path),hardpoints=59,max_hp_error=error,hp_subtrees_exact=True,
        lod0_geometry_uv_normals_exact=True,animation_and_cons_exact=True,sampled_poses=243,max_motion_error=maxmotion,
        damage_zones=5,damage_closed_all_lods=True,lod_triangles=d.read('build.json')['lod_triangles'],
        maximum=maxima,shared_mat_unchanged=True,game_launched=False,live_DATA_written=False))
    print('READBACK PASS: 59 HP, 5 damage zones, 3 LODs, exact native motion',flush=True)


if __name__=='__main__':main()
