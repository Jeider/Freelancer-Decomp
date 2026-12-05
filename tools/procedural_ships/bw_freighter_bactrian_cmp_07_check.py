"""Check only the authorized UV and exhaust HP changes, including user contrails."""
import json
import numpy as np
import bw_freighter_bactrian_cmp_07 as b
from bw_freighter_bactrian_cmp_04_check import load_rig


def main():
    read=lambda p:json.loads(p.read_text('utf8'))
    data=read(b.OUT/'geometry.json');source=read(b.SOURCE/'geometry.json');m=read(b.OUT/'manifest.json')
    assert b.u.digest(b.USER)==b.USER_SHA==b.u.digest(b.SOURCE/'bw_pir_freighter_review_open.cmp')
    assert b.u.digest(b.native.MAT)==m['shared_mat_sha256']
    selected={(r['object'],r['material']):r for r in read(b.OUT/'rim_uv_check.json')}
    changed=0
    assert len(source['objects'])==len(data['objects'])
    for e,other in zip(source['objects'],data['objects']):
        assert e['name']==other['name'] and e['owner']==other['owner']
        assert len(e['groups'])==len(other['groups'])
        for g,h in zip(e['groups'],other['groups']):
            assert g['material']==h['material']
            a,c=np.array(g['corners']),np.array(h['corners'])
            assert np.array_equal(a[:,:,:6],c[:,:,:6]),e['name']
            row=selected.get((e['name'],g['material']))
            if row:
                mask=np.ones(len(a),bool);mask[row['indices']]=False
                assert np.array_equal(a[mask],c[mask]);changed+=len(row['indices'])
                assert max(b.anisotropy(c[row['indices']]))<1.02
                assert np.isfinite(c).all()
            else:assert np.array_equal(a,c),e['name']
    user={h['name']:h for h in b.old.controls.extract(b.USER)['hardpoints']}
    expected={h['name']:h for h in read(b.OUT/'hardpoint_proposal.json')}
    moved={'HpEngine01','HpEngine02','HpEngine03','HpEngineGlow'}
    _,_,source_nodes=load_rig(b.SOURCE/'bw_pir_freighter_animated.cmp')
    exports=[]
    for e in m['exports']:
        path=b.OUT/e['path'].split('/')[-1];assert b.u.digest(path)==e['sha256']
        _,_,nodes=load_rig(path)
        hp={h['name']:h for h in b.old.controls.extract(path)['hardpoints']}
        assert set(hp)==set(user)==set(expected) and len(hp)==59
        for name,h in hp.items():
            assert h['owner']==user[name]['owner'] and h['tree']==expected[name]['tree']
            if name not in moved:assert h['tree']==user[name]['tree'],name
            for key,val in user[name]['values'].items():
                if key!='Position':assert h['values'][key]==val,(name,key)
        for name in ('HpContrail03','HpContrail04','HpContrail05','HpContrail06'):
            assert hp[name]['tree']==user[name]['tree'] and hp[name]['owner']==user[name]['owner']
        if e['animated']:
            assert b.old.controls.encode(b.f.mesh.child(nodes[0],'Animation'))==b.old.controls.encode(b.f.mesh.child(source_nodes[0],'Animation'))
            cons=lambda ns:b.f.mesh.child(b.f.mesh.child(ns[0],'Cmpnd'),'Cons')
            assert b.old.controls.encode(cons(nodes))==b.old.controls.encode(cons(source_nodes))
        assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
        assert all(n.endswith(e['salt']+'.3db') for n in b.f.component_map(nodes))
        assert e['readback_max_float_error']<1e-5
        exports.append(dict(path=str(path),sha256=e['sha256'],hardpoints=59))
    assert len({e['salt'] for e in m['exports']})==3
    for r in read(b.OUT/'hardpoint_changes.json'):
        assert abs(r['after'][2]-r['grille_z']-.005)<1e-6
    b.dump('native_check.json',dict(exports=exports,geometry_sha256=m['geometry_sha256'],
        all_positions_normals_materials_exact=True,changed_uv_triangles=changed,
        hardpoints=59,unchanged_hp=55,user_contrail_03_04_05_06_exact=True,
        engine_hp_at_grille=True,animation_and_cons_byte_exact=True,shared_mat_unchanged=True,
        inherited_motion_check=str(b.SOURCE/'motion_check.json')))
    print('CHECK PASSED',changed,'UV triangles; identical geometry; 59 HP, 55 exact',flush=True)


if __name__=='__main__':main()
