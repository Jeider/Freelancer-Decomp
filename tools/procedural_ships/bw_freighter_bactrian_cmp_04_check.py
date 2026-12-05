"""Verify CMP04 origin conjugation, exact unchanged surfaces and user controls."""
import copy
import json
import numpy as np
import bw_freighter_bactrian_cmp_04 as b

f=b.f
audit=b.native.reference.a.full


def load_rig(path):
    _,nodes=f.mesh.read_tree(path.read_bytes())
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
    joints=audit.constructs(flat)
    return joints,audit.channels(flat,joints),nodes


def at(joints,channels,script,phase):
    values={}
    for c in channels:
        if c['script']==script:
            values[c['child'].lower()]=[np.interp(phase*c['duration'],c['times'],np.array(c['values'])[:,0])]
    return audit.matrices(joints,values)


def main():
    manifest=json.loads((b.OUT/'manifest.json').read_text('utf8'))
    data=json.loads((b.OUT/'geometry.json').read_text('utf8'))
    source=json.loads((b.SOURCE/'geometry.json').read_text('utf8'))
    assert b.u.digest(b.USER)==manifest['source_user_cmp_sha256']==b.USER_SHA
    assert b.u.digest(b.native.MAT)==manifest['shared_mat_sha256']
    assert b.u.digest(b.OUT/'geometry.json')==manifest['geometry_sha256']
    user={h['name']:h for h in b.old.controls.extract(b.USER)['hardpoints']}
    expected={h['name']:h for h in json.loads((b.OUT/'hardpoint_proposal.json').read_text('utf8'))}
    adjusted={h['name'] for h in json.loads((b.OUT/'engine_hardpoint_changes.json').read_text('utf8'))}
    lookup={e['name']:e for e in data['objects']};preserved=[]
    for e in source['objects']:
        if e['owner']=='main_engine' or e['name'] in data['cmp04']['changed_objects']:continue
        other=lookup[e['name']]
        assert len(e['groups'])==len(other['groups']),e['name']
        for g,h in zip(e['groups'],other['groups']):
            a=np.array(g['corners']);a[:,:,:3]-=b.ORIGIN
            # Recentring changes float32 rounding on pre-existing microscopic
            # UV slivers. Match the exporter's degenerate-face threshold.
            p=a[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            a=a[keep]
            assert g['material']==h['material'] and np.array_equal(a,h['corners']),e['name']
        preserved.append(e['name'])
    for e in data['objects']:
        t=b.u.triangles(e);assert np.isfinite(t).all(),e['name']
        p=t[:,:,:3];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        q=t[:,1:,6:]-t[:,:1,6:]
        ua=abs(q[:,0,0]*q[:,1,1]-q[:,0,1]*q[:,1,0])
        assert not ((area>1e-6)&(ua<1e-14)).any(),e['name']
    srcj,srcc,srcnodes=load_rig(b.SOURCE/'bw_pir_freighter_animated.cmp')
    matrix_error=0.;samples=0;hp_error=0.;checks=[]
    for export in manifest['exports']:
        path=b.OUT/export['path'].split('/')[-1]
        assert b.u.digest(path)==export['sha256']
        j,c,nodes=load_rig(path)
        names=f.component_map(nodes)
        assert all(n.endswith(export['salt']+'.3db') for n in names)
        assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
        hp={h['name']:h for h in b.old.controls.extract(path)['hardpoints']}
        assert set(hp)==set(user)==set(expected) and len(hp)==57
        for name,h in hp.items():
            assert h['tree']==expected[name]['tree'] and h['owner']==user[name]['owner'],name
            for key,value in user[name]['values'].items():
                if key!='Position':assert value==h['values'][key],(name,key)
            if name not in adjusted:
                error=float(abs(np.array(h['values']['Position'])+b.ORIGIN-user[name]['values']['Position']).max())
                hp_error=max(hp_error,error)
                assert error<2e-6,(name,error)
        if export['animated']:
            assert all(x['bound_joint'] and x['native_size_valid'] and x['finite'] and not x.get('parent_mismatch') for x in c)
            # Animation scalar keys are byte-identical; only joint frames changed.
            old_anim=b.old.controls.encode(f.mesh.child(srcnodes[0],'Animation'))
            new_anim=b.old.controls.encode(f.mesh.child(nodes[0],'Animation'))
            assert old_anim==new_anim
            for script in ('sc_extend wing','sc_launch extend','sc_open baydoor'):
                for phase in np.linspace(0,1,81):
                    before=at(srcj,srcc,script,phase);after=at(j,c,script,phase)
                    for name,(r,t) in before.items():
                        rr,tt=after[name];want=t+r@b.ORIGIN-b.ORIGIN
                        error=max(float(abs(rr-r).max()),float(abs(tt-want).max()))
                        matrix_error=max(matrix_error,error);samples+=1
                        assert error<2e-6,(script,phase,name,error)
            rest=audit.matrices(j);dock=at(j,c,'sc_extend wing',1)
            assert all(np.max(abs(rest[n][1]-dock[n][1]))<1e-6 for n in rest)
        checks.append(dict(file=str(path),sha256=b.u.digest(path),hardpoints=57,
            relative_hp_preserved=57-len(adjusted),changed_engine_hp=sorted(adjusted),
            readback_max_error=export['readback_max_float_error']))
    assert len({e['salt'] for e in manifest['exports']})==3
    join=json.loads((b.OUT/'engine_join.json').read_text('utf8'))
    assert join['seam_error']<1e-7
    for e in json.loads((b.OUT/'engine_uv_check.json').read_text('utf8')):
        p=np.array(e['position']);q=np.array(e['uv']);along=np.array(e['along'])
        residual=q[:,0]-(p@along)*.43
        assert np.ptp(residual)<1e-12,(e['facet'],e['section'])
    b.dump('origin_check.json',dict(origin_offset=b.ORIGIN,method='Longitudinal midpoint of forward hump plateau; X/Y unchanged',
        source_plateau_z=[-4.865,-2.55],new_plateau_z=(np.array([-4.865,-2.55])-b.ORIGIN[2]),
        convention='new_position = CMP03_position - origin_offset; engine redesigned before rebasing',
        tested_matrices=samples,max_conjugation_error=matrix_error,max_relative_hp_error=hp_error,
        all_hp_orientations_limits_axes_preserved=True,animation_scalar_keys_byte_exact=True,
        surfaces_preserved_relative_to_ship=preserved))
    b.dump('native_check.json',dict(exports=checks,geometry_sha256=manifest['geometry_sha256'],
        preserved_source_objects=preserved,shared_mat_unchanged=True,uv_finite_noncollapsed=True,
        engine_root_exact_hull_contour=True,engine_stripe_u_affine=True,origin_conjugation_error=matrix_error))
    print('CHECK PASSED',len(preserved),'unchanged objects;',samples,'matrix samples;',len(adjusted),'engine HP refitted')


if __name__=='__main__':main()
