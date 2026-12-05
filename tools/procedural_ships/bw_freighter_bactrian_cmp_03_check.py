"""Read-back verification of edited HP bytes, component ownership and motion."""
import json
import struct
import numpy as np
import bw_freighter_bactrian_cmp_03 as b

f=b.f
audit=b.native.reference.a.full


def main():
    manifest=json.loads((b.OUT/'manifest.json').read_text('utf8'))
    data=json.loads((b.OUT/'geometry.json').read_text('utf8'))
    source=json.loads((b.SOURCE/'geometry.json').read_text('utf8'))
    user=b.old.controls.extract(b.USER)
    expected=json.loads((b.OUT/'hardpoint_proposal.json').read_text('utf8'))
    assert f.digest(b.USER)==manifest['source_user_cmp_sha256']==b.USER_SHA
    assert f.digest(b.native.MAT)==manifest['shared_mat_sha256']
    assert f.digest(b.OUT/'geometry.json')==manifest['geometry_sha256']
    assert f.digest(b.SOURCE/'geometry.json')==manifest['source_geometry_sha256']
    assert not any(e['owner']=='bw_boards_lod1' for e in data['objects'])
    engine=[e for e in data['objects'] if e['owner']=='main_engine']
    assert len(engine)==2
    assert all(b.u.triangles(e)[:,:,2].min()>=b.ENGINE_SEAM-.03-1e-6 for e in engine)
    lookup={e['name']:e for e in data['objects']}
    preserved=[]
    for e in source['objects']:
        if e['name'] not in lookup or e['name'] in data['cmp03']['changed_objects']:
            continue
        other=lookup[e['name']]
        assert len(e['groups'])==len(other['groups']),e['name']
        for g,h in zip(e['groups'],other['groups']):
            assert g['material']==h['material'] and np.array_equal(g['corners'],h['corners']),e['name']
        preserved.append(e['name'])
    for e in data['objects']:
        t=b.u.triangles(e);assert np.isfinite(t).all(),e['name']
        p=t[:,:,:3];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        uv=t[:,1:,6:]-t[:,:1,6:]
        uvarea=abs(uv[:,0,0]*uv[:,1,1]-uv[:,0,1]*uv[:,1,0])
        assert area.min()>1e-10,e['name']
        assert not ((area>1e-6)&(uvarea<1e-14)).any(),e['name']
    checks=[]
    for export in manifest['exports']:
        path=b.OUT/export['path'].split('/')[-1]
        assert f.digest(path)==export['sha256']
        _,nodes=f.mesh.read_tree(path.read_bytes())
        names=f.component_map(nodes)
        assert 'main_engine' in names.values() and 'bw_boards_lod1' not in names.values()
        indexes=[struct.unpack('<I',f.mesh.child(c,'Index').blob)[0]
                 for c in f.mesh.child(nodes[0],'Cmpnd').children if c.name!='Cons']
        assert len(indexes)==len(set(indexes))
        assert all(n.lower().endswith(export['salt']+'.3db') for n in names)
        assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
        hp={h['name']:h for h in b.old.controls.extract(path)['hardpoints']}
        assert len(hp)==57
        changed={h['name'] for h in manifest['engine_hp_transformed']}
        expected_hp={h['name']:h for h in expected}
        for h in user['hardpoints']:
            if h['name'] in changed:
                want=expected_hp[h['name']]
                assert want['tree']==hp[h['name']]['tree'],h['name']
                for key,value in h['values'].items():
                    if key!='Position':assert value==hp[h['name']]['values'][key],(h['name'],key)
            else:
                assert h['tree']==hp[h['name']]['tree'],h['name']
            assert h['kind']==hp[h['name']]['kind'],h['name']
        for h in expected:
            assert h['owner']==hp[h['name']]['owner'],h['name']
        flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
        joints=audit.constructs(flat);channels=audit.channels(flat,joints)
        assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and not c.get('parent_mismatch') for c in channels)
        if export['animated']:
            rest=audit.matrices(joints)
            dock=audit.matrices(joints,{c['child'].lower():c['last'] for c in channels if c['script']=='sc_extend wing'})
            launch=audit.matrices(joints,{c['child'].lower():c['first'] for c in channels if c['script']=='sc_launch extend'})
            for name in rest:
                assert all(np.allclose(x,y,atol=1e-6) for x,y in zip(rest[name],dock[name]))
                assert all(np.allclose(x,y,atol=1e-6) for x,y in zip(rest[name],launch[name]))
            for phase in np.linspace(0,1,81):
                vals={}
                for c in channels:
                    if c['script']=='sc_open baydoor':
                        vals[c['child'].lower()]=[np.interp(phase*c['duration'],c['times'],np.array(c['values'])[:,0])]
                pose=audit.matrices(joints,vals)
                lift=min(phase/.18,1);slide=max((phase-.18)/.82,0)
                for side,name in ((1,'baydoor01_lod1'),(-1,'baydoor02_lod1')):
                    r,t=pose[name]
                    assert np.max(abs(r-np.eye(3)))<1e-7
                    assert np.max(abs(t-[side*(b.LIFT*lift+b.SLIDE*slide),b.LIFT*lift,0]))<2e-6
        checks.append(dict(file=str(path),sha256=f.digest(path),unchanged_hp_byte_exact=57-len(changed),engine_hp_positions_transformed=len(changed),
            total_hardpoints=57,native_zero_matches_dock=export['animated'],main_engine_independent=True,
            readback_max_error=export['readback_max_float_error']))
    assert len({e['salt'] for e in manifest['exports']})==len(manifest['exports'])
    b.dump('native_check.json',dict(geometry_sha256=manifest['geometry_sha256'],exports=checks,
        preserved_source_objects=preserved,unrelated_hp_byte_exact=True,shared_mat_unchanged=True,
        uv_finite_noncollapsed=True,cargo_native_poses=81,boards_removed=True))
    print('NATIVE CHECK PASSED: Unrelated HP byte-exact; engine HP affine-transformed, 81 cargo poses, main_engine separate',flush=True)


if __name__=='__main__':
    main()
