"""Read back CMP geometry, native zero pose, HPs and animation bindings."""
import json
import math
import struct
from collections import Counter

import numpy as np

import bw_freighter_bactrian_cmp_01 as b

f=b.f
audit=b.native.reference.a.full


def main():
    data=json.loads((b.OUT/'geometry.json').read_text('utf8'))
    source=json.loads((b.SOURCE/'geometry.json').read_text('utf8'))
    proposal=json.loads((b.OUT/'hardpoint_proposal.json').read_text('utf8'))
    manifest=json.loads((b.OUT/'manifest.json').read_text('utf8'))
    assert manifest['shared_mat_sha256']==f.digest(b.native.MAT)
    assert manifest['original_cmp_sha256']==f.digest(b.ORIGINAL)
    assert manifest['source_geometry_sha256']==f.digest(b.SOURCE/'geometry.json')
    assert manifest['geometry_sha256']==f.digest(b.OUT/'geometry.json')
    lookup={o['name']:o for o in data['objects']}
    altered={r['object'] for r in data['prototype_mechanics']['receiver_changes']}
    exact=[];discarded=[]
    for obj in source['objects']:
        name=obj['name']
        if name in altered or name=='Lid | Clipped roof leaves':
            continue
        other=lookup[name]
        assert len(obj['groups'])==len(other['groups']),name
        for a,c in zip(obj['groups'],other['groups']):
            t=np.array(a['corners']);p=t[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            if not keep.all():
                discarded.append(dict(name=name,triangles=int((~keep).sum()),reason='zero-area after native float32 quantization'))
            assert a['material']==c['material'] and np.array_equal(t[keep],c['corners']),name
        exact.append(name)
    zero_uv=[]
    for obj in data['objects']:
        t=b.u.triangles(obj)
        assert np.isfinite(t).all(),obj['name']
        p=t[:,:,:3];area=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)
        assert area.min()>1e-10,obj['name']
        q=t[:,1:,6:]-t[:,:1,6:]
        uv=np.abs(q[:,0,0]*q[:,1,1]-q[:,0,1]*q[:,1,0])
        assert not ((uv<1e-14)&(area>1e-6)).any(),obj['name']
    checks=[]
    for export in manifest['exports']:
        path=b.OUT/export['path'].split('/')[-1]
        assert f.digest(path)==export['sha256']
        _,nodes=f.mesh.read_tree(path.read_bytes())
        names=f.component_map(nodes)
        flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
        joints=audit.constructs(flat);channels=audit.channels(flat,joints)
        assert len(names)==len(set(names.values()))
        indexes=[struct.unpack('<I',f.mesh.child(c,'Index').blob)[0]
                 for c in f.mesh.child(nodes[0],'Cmpnd').children if c.name!='Cons']
        assert len(indexes)==len(set(indexes)),indexes
        assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and not c.get('parent_mismatch') for c in channels)
        assert all(n.lower().endswith(export['salt']+'.3db') for n in names)
        assert not any(n.name.lower() in ('material library','texture library') for n in nodes[0].children)
        current=b.controls.extract(path)
        hp={h['name']:h for h in current['hardpoints']}
        assert len(hp)==len(proposal)==56
        errors=[]
        for expected in proposal:
            h=hp[expected['name']]
            assert h['owner']==expected['owner']
            for key,values in expected['values'].items():
                assert np.allclose(h['values'][key],values,atol=2e-6,rtol=0),(h['name'],key)
            r=np.array(h['values']['Orientation']).reshape(3,3)
            assert np.max(abs(r.T@r-np.eye(3)))<1e-5
            assert abs(np.linalg.det(r)-1)<1e-5
            if expected.get('pad'):
                cap=next(g for g in lookup[expected['pad']]['groups'] if g['material']==f.mesh.crc('weaponplate2'))
                ts=np.array(cap['corners']);v=np.unique(ts[:,:,:3].reshape(-1,3).round(7),axis=0)
                pos=np.array(h['values']['Position']);err=float(np.linalg.norm(pos-v.mean(0)))
                assert err<2e-6 and np.dot(r[:,1],b.u.normal(ts[0]))>.99999
                errors.append(dict(name=h['name'],pad=expected['pad'],center_error=err,axis_dot=float(np.dot(r[:,1],b.u.normal(ts[0])))))
        rest=audit.matrices(joints)
        if export['animated']:
            endvalues={c['child'].lower():c['last'] for c in channels if c['script']=='sc_extend wing'}
            launchvalues={c['child'].lower():c['first'] for c in channels if c['script']=='sc_launch extend'}
            folded=audit.matrices(joints,endvalues);launch=audit.matrices(joints,launchvalues)
            for owner in rest:
                assert all(np.allclose(a,c,atol=1e-7) for a,c in zip(rest[owner],folded[owner]))
                assert all(np.allclose(a,c,atol=1e-7) for a,c in zip(rest[owner],launch[owner]))
            for side,label in ((-1,'port'),(1,'star')):
                r,t=rest[f'bw_{label}_wing2_lod1']
                assert np.allclose(r,np.eye(3)) and np.allclose(t,[-side*b.TRAVEL,0,0])
            # Compare native matrices at every review sample with the authored motion.
            for phase in np.linspace(0,1,41):
                vals={}
                for c in channels:
                    if c['script']=='sc_open baydoor':
                        vals[c['child'].lower()]=[np.interp(phase*c['duration'],c['times'],np.array(c['values'])[:,0])]
                poses=audit.matrices(joints,vals)
                lift=min(phase/.18,1);turn=max((phase-.18)/.82,0)
                for side,name in ((1,'baydoor01_lod1'),(-1,'baydoor02_lod1')):
                    pivot=np.array([side*1.28,5.8,0]);theta=-side*b.OPEN_ANGLE*turn
                    r=np.array([[np.cos(theta),-np.sin(theta),0],[np.sin(theta),np.cos(theta),0],[0,0,1]])
                    t=pivot-r@pivot+np.array([side*.42*lift,.42*lift,0])
                    rr,tt=poses[name]
                    assert np.max(abs(r-rr))<2e-6 and np.max(abs(t-tt))<2e-6
        checks.append(dict(file=str(path),sha256=f.digest(path),hardpoints=len(hp),constructs=len(joints),channels=len(channels),
            native_zero_matches_dock=export['animated'],pylon_fits=errors,
            native_readback_max_error=export['readback_max_float_error']))
    assert manifest['exports'][0]['salt']!=manifest['exports'][1]['salt']
    b.dump('native_check.json',dict(geometry_sha256=f.digest(b.OUT/'geometry.json'),exports=checks,
        unchanged_source_objects=len(exact),unchanged_names=exact,uvs_finite_noncollapsed=True,
        float32_degenerate_source_triangles=discarded,
        native_materials_unchanged=True,source_cmp_unchanged=True,hardware_mount_added=True,
        note='55 source HP names retained, plus required HpHardware01. Automatic proposal, no manual edits yet.'))
    print('NATIVE CHECK PASSED',len(exact),'objects exact; 56 HP; 41 native cargo poses; true dock rest',flush=True)


if __name__=='__main__':
    main()
