"""Validate stern symmetry, native controls and preserved unrelated surfaces."""
import json
import numpy as np
import bw_freighter_bactrian_cmp_06 as b
import bw_freighter_bactrian_cmp_04_check as previous


def main():
    read=lambda p:json.loads(p.read_text('utf8'))
    m=read(b.OUT/'manifest.json');data=read(b.OUT/'geometry.json');source=read(b.SOURCE/'geometry.json')
    assert b.u.digest(b.USER)==b.USER_SHA==m['source_user_cmp_sha256']
    assert b.u.digest(b.native.MAT)==m['shared_mat_sha256']
    changed=set(data['cmp06']['changed_objects']);lookup={e['name']:e for e in data['objects']};preserved=[]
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
    changed_hp={h['name'] for h in read(b.OUT/'hardpoint_changes.json')}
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
    rim='Main engine | native dark rim and recessed nozzle'
    original=next(e for e in source['objects'] if e['name']==rim)
    assert lookup[rim]==original,'Terminal nozzle must be byte-exact'
    p=b.u.triangles(original)[:,:,:3].reshape(-1,3)
    nozzle_dimensions=np.ptp(p,axis=0)
    taper=b.SternTaper(source['objects']);current=b.SternTaper(data['objects'])
    sections=[]
    for z in np.linspace(b.START,b.SEAM,61):
        actual=current.section(z);target=taper.target(z)
        delta=np.r_[actual.min(0),actual.max(0)]-np.r_[target.min(0),target.max(0)]
        sections.append(dict(z=z,error=float(abs(delta).max())))
    error=max(r['error'] for r in sections)
    assert error<3e-5,error
    b.dump('straight_edge_check.json',dict(sections=sections,maximum_error=error,
        raised_aft_platform_excluded=True,terminal_nozzle_byte_exact=True,
        nozzle_dimensions=nozzle_dimensions,nozzle_width_height_ratio=float(nozzle_dimensions[0]/nozzle_dimensions[1])))
    for row in read(b.OUT/'engine_uv_check.json'):
        residual=np.array(row['uv'])[:,0]-np.array(row['position'])@np.array(row['along'])*.74
        assert np.ptp(residual)<1e-12
    b.dump('native_check.json',dict(exports=checks,geometry_sha256=m['geometry_sha256'],unchanged_objects=preserved,
        unchanged_hardpoints=57-len(changed_hp),changed_engine_hp=sorted(changed_hp),origin_preserved=True,
        animation_and_cons_byte_exact=True,shared_mat_unchanged=True,whole_stern_outline_error=error,
        terminal_nozzle_byte_exact=True,all_uv_finite_noncollapsed=True,engine_stripes_affine=True))
    print('CHECK PASSED',len(preserved),'unchanged objects, outline',error,'fixed nozzle',nozzle_dimensions.tolist())


if __name__=='__main__':main()
