"""Validate stern symmetry, native controls and preserved unrelated surfaces."""
import json
import numpy as np
import bw_freighter_bactrian_cmp_05 as b
import bw_freighter_bactrian_cmp_04_check as previous


def main():
    read=lambda p:json.loads(p.read_text('utf8'))
    m=read(b.OUT/'manifest.json');data=read(b.OUT/'geometry.json');source=read(b.SOURCE/'geometry.json')
    assert b.u.digest(b.USER)==b.USER_SHA==m['source_user_cmp_sha256']
    assert b.u.digest(b.native.MAT)==m['shared_mat_sha256']
    changed=set(data['cmp05']['changed_objects']);lookup={e['name']:e for e in data['objects']};preserved=[]
    for e in source['objects']:
        if e['owner']=='main_engine' or e['name'] in changed:continue
        other=lookup[e['name']]
        for g,h in zip(e['groups'],other['groups']):
            assert g['material']==h['material'] and np.array_equal(g['corners'],h['corners']),e['name']
        preserved.append(e['name'])
    for e in data['objects']:
        t=b.u.triangles(e);assert np.isfinite(t).all(),e['name']
        p=t[:,:,:3];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        q=t[:,1:,6:]-t[:,:1,6:];ua=abs(q[:,0,0]*q[:,1,1]-q[:,0,1]*q[:,1,0])
        assert not ((area>1e-6)&(ua<1e-14)).any(),e['name']
    user={h['name']:h for h in b.old.controls.extract(b.USER)['hardpoints']}
    expected={h['name']:h for h in read(b.OUT/'hardpoint_proposal.json')}
    changed_hp={h['name'] for h in read(b.OUT/'engine_hardpoint_changes.json')}
    srcj,srcc,srcnodes=previous.load_rig(b.SOURCE/'bw_pir_freighter_animated.cmp')
    checks=[]
    for e in m['exports']:
        path=b.OUT/e['path'].split('/')[-1];assert b.u.digest(path)==e['sha256']
        j,c,nodes=previous.load_rig(path)
        hp={h['name']:h for h in b.old.controls.extract(path)['hardpoints']}
        assert len(hp)==57 and set(hp)==set(user)
        for name,h in hp.items():
            assert h['tree']==expected[name]['tree'] and h['owner']==user[name]['owner']
            for key,val in user[name]['values'].items():
                if key!='Position' or name not in changed_hp:assert val==h['values'][key],(name,key)
        if e['animated']:
            for node in ('Animation',):assert b.old.controls.encode(b.f.mesh.child(srcnodes[0],node))==b.old.controls.encode(b.f.mesh.child(nodes[0],node))
            a=b.f.mesh.child(b.f.mesh.child(srcnodes[0],'Cmpnd'),'Cons')
            z=b.f.mesh.child(b.f.mesh.child(nodes[0],'Cmpnd'),'Cons')
            assert b.old.controls.encode(a)==b.old.controls.encode(z)
        assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
        assert all(n.endswith(e['salt']+'.3db') for n in b.f.component_map(nodes))
        assert all(n*3<65535 for n in e['triangles'].values())
        checks.append(dict(file=str(path),sha256=e['sha256'],hardpoints=57,unchanged_hp=57-len(changed_hp),readback_error=e['readback_max_float_error']))
    assert len({e['salt'] for e in m['exports']})==3
    join=read(b.OUT/'engine_join.json');rings=np.array(join['outer_rings']);symmetry=0
    for ring in rings:
        mirror=ring.copy();mirror[:,1]=2*b.AXIS-mirror[:,1]
        symmetry=max(symmetry,float(np.linalg.norm(mirror[:,None]-ring[None,:],axis=-1).min(1).max()))
    assert symmetry<2e-6,symmetry
    root=np.array(join['body_section']);stern=read(b.OUT/'stern_join.json')
    assert np.array_equal(root,stern['root'])
    bottom=np.array(stern['lower_rings'])[-1,:,:2]
    errors=[]
    for p in bottom:
        a=root;c=np.roll(root,-1,axis=0);v=c-a
        t=np.clip(np.sum((p-a)*v,axis=1)/np.sum(v*v,axis=1),0,1)
        errors.append(float(np.linalg.norm(p-a-t[:,None]*v,axis=1).min()))
    assert max(errors)<2e-6,max(errors)
    for row in read(b.OUT/'engine_uv_check.json'):
        residual=np.array(row['uv'])[:,0]-np.array(row['position'])@np.array(row['along'])*.74
        assert np.ptp(residual)<1e-12
    b.dump('native_check.json',dict(exports=checks,geometry_sha256=m['geometry_sha256'],unchanged_objects=preserved,
        unchanged_hardpoints=57-len(changed_hp),changed_engine_hp=sorted(changed_hp),origin_preserved=True,
        animation_and_cons_byte_exact=True,shared_mat_unchanged=True,engine_symmetry_error=symmetry,
        lower_stern_join_error=max(errors),all_uv_finite_noncollapsed=True,engine_stripes_affine=True))
    print('CHECK PASSED',len(preserved),'unchanged objects, symmetry',symmetry,'join',max(errors))


if __name__=='__main__':main()
