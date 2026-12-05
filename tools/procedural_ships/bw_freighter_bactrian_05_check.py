"""Preservation and geometric checks for the local frame/mount review."""
import json
from collections import Counter
import numpy as np
import bw_freighter_bactrian_05 as build

u=build.u


def main():
    old=json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data=json.loads((build.OUT/'geometry.json').read_text('utf8'))
    lookup={o['name']:o for o in data['objects']}
    changes=json.loads((build.OUT/'geometry_check.json').read_text('utf8'))
    uv_names=set(changes['changed_uv'])
    removed={m['replaces'] for m in changes['mounts']}
    moved={m['engine']:m['translation'] for m in changes['mounts']}
    exact=[];surface_checks=[]
    for obj in old['objects']:
        name=obj['name']
        if name in removed or name.endswith('aft flank equipment pad'):continue
        if name in moved:
            for a,b in zip(obj['groups'],lookup[name]['groups']):
                ta,tb=np.array(a['corners']),np.array(b['corners'])
                assert a['material']==b['material']
                assert np.array_equal(ta[:,:,3:],tb[:,:,3:])
                assert np.allclose(ta[:,:,:3]+moved[name],tb[:,:,:3],atol=1e-10)
        elif name in uv_names:
            a,b=u.triangles(obj),u.triangles(lookup[name])
            assert np.allclose(a[:,:,:3].min((0,1)),b[:,:,:3].min((0,1)),atol=1e-7)
            assert np.allclose(a[:,:,:3].max((0,1)),b[:,:,:3].max((0,1)),atol=1e-7)
            delta=float(abs(u.native.area(a[:,:,:3]).sum()-u.native.area(b[:,:,:3]).sum()))
            assert delta<1e-6,(name,delta)
            surface_checks.append(dict(name=name,area_difference=delta))
        else:
            assert obj==lookup[name],name
            exact.append(name)
    mats=json.loads((build.OUT/'materials.json').read_text('utf8'))
    for obj in data['objects']:
        for g in obj['groups']:
            t=np.array(g['corners']);assert np.isfinite(t).all()
            area=u.native.area(t[:,:,:3]);assert min(area)>1e-12,obj['name']
            q=t[:,1:,6:]-t[:,:1,6:]
            uvarea=abs(q[:,0,0]*q[:,1,1]-q[:,0,1]*q[:,1,0])/2
            assert not ((uvarea<1e-14)&(area>1e-7)).any(),obj['name']
            m=mats[str(g['material'])]
            assert 'metal' not in (m['name']+m['texture']).lower()
            if not obj['name'].startswith('Fitted Dromedary'):
                normals=np.array([u.normal(a) for a in t])
                assert (np.sum(normals*t[:,0,3:6],axis=1)>.999).all(),obj['name']
    pads=[]
    for p in changes['pylons']:
        if not p['name'].endswith('aft flank equipment pad'):continue
        top=np.array(p['cap_corners']);edges=np.roll(top,-1,axis=0)-top
        assert np.allclose(np.linalg.norm(edges,axis=1),.38)
        assert np.ptp(top[:,0])==0
        assert np.allclose(np.sum(edges*np.roll(edges,1,axis=0),axis=1),0)
        assert np.array_equal(np.abs(p['normal']),[1,0,0])
        pads.append(dict(name=p['name'],normal=p['normal'],cap_x=float(top[0,0])))
    assert (build.OUT/'authoring_controls.json').read_bytes()==(build.SOURCE/'authoring_controls.json').read_bytes()
    for source in json.loads((build.OUT/'native_material_audit.json').read_text('utf8'))['sources']:
        assert u.digest(source['path'])==source['sha256']
    report=dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),exact_parts=exact,
        uv_only_surfaces=surface_checks,engine_translations=moved,lateral_pads=pads,
        triangles=data['triangles'],historical_controls_exact=True,all_uv_nonzero=True,
        native_libraries_unchanged=True,offline=True)
    u.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(dict(triangles=data['triangles'],exact_parts=len(exact),uv_surfaces=len(surface_checks))))


if __name__=='__main__':main()
