"""Validate the local revision against its actual preceding geometry."""
import json
import numpy as np
import bw_freighter_bactrian_04 as build

u=build.u


def main():
    old=json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data=json.loads((build.OUT/'geometry.json').read_text('utf8'))
    lookup={o['name']:o for o in data['objects']}
    changes=json.loads((build.OUT/'geometry_check.json').read_text('utf8'))
    changed=set(changes['changed_geometry']+changes['changed_belt'])
    exact=[]
    for obj in old['objects']:
        name=obj['name']
        if name not in changed:
            assert obj==lookup[name],name
            exact.append(name)
        elif name in changes['changed_belt']:
            a,b=u.triangles(obj),u.triangles(lookup[name])
            assert np.allclose(a[:,:,:3].min((0,1)),b[:,:,:3].min((0,1)),atol=1e-7)
            assert np.allclose(a[:,:,:3].max((0,1)),b[:,:,:3].max((0,1)),atol=1e-7)
            assert abs(u.native.area(a[:,:,:3]).sum()-u.native.area(b[:,:,:3]).sum())<1e-5,name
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
        if 'cap_corners' not in p:continue
        top=np.array(p['cap_corners']);base=np.array(p['base_corners'])
        edge=np.roll(top,-1,axis=0)-top
        sizes=np.linalg.norm(edge,axis=1)
        assert np.allclose(sizes,p['square_cap'],atol=1e-7)
        assert np.allclose(np.sum(edge*np.roll(edge,1,axis=0),axis=1),0,atol=1e-7)
        assert np.max(abs((top-top[0])@p['normal']))<1e-7
        cap=next(g for g in lookup[p['name']]['groups'] if g['material']==build.WP)
        uv=np.array(cap['corners'])[:,:,6:]
        assert np.allclose(uv.min((0,1)),[0,0]) and np.allclose(uv.max((0,1)),[1,1])
        pads.append(dict(name=p['name'],square_side=float(sizes[0]),height=p['height'],normal=p['normal']))
    assert (build.OUT/'authoring_controls.json').read_bytes()==(build.SOURCE/'authoring_controls.json').read_bytes()
    for source in json.loads((build.OUT/'native_material_audit.json').read_text('utf8'))['sources']:
        assert u.digest(source['path'])==source['sha256']
    report=dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),exact_parts=exact,
        triangles=data['triangles'],historical_controls_exact=True,all_uv_nonzero=True,
        square_surface_aligned_pads=pads,native_libraries_unchanged=True,offline=True)
    u.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(dict(triangles=data['triangles'],exact_parts=len(exact),pads=len(pads))))


if __name__=='__main__':main()
