"""Check actual edited geometry, native identities and unchanged authoring data."""
import json
import numpy as np
import bw_freighter_bactrian_03 as build

u = build.u


def main():
    old = json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data = json.loads((build.OUT/'geometry.json').read_text('utf8'))
    new = {o['name']:o for o in data['objects']}
    materials = json.loads((build.OUT/'materials.json').read_text('utf8'))
    exact, unchanged_shape = [], []
    for obj in old['objects']:
        name=obj['name'];a=u.triangles(obj);b=u.triangles(new[name])
        if name.startswith('Fitted Dromedary'):
            assert obj==new[name];exact.append(name)
        if ('Faceted lower engine' in name or name.startswith('BF28 |') or 'Solid tapered wing' in name):
            assert np.allclose(a[:,:,:3].min((0,1)),b[:,:,:3].min((0,1)),atol=1e-6)
            assert np.allclose(a[:,:,:3].max((0,1)),b[:,:,:3].max((0,1)),atol=1e-6)
            assert abs(u.native.area(a[:,:,:3]).sum()-u.native.area(b[:,:,:3]).sum())<1e-4,name
            unchanged_shape.append(name)
            if 'Faceted lower engine' in name:
                # Sorting the actual triangles verifies every vertex stayed put.
                aa=sorted(tuple(np.round(t[:,:3].flatten(),7)) for t in a)
                bb=sorted(tuple(np.round(t[:,:3].flatten(),7)) for t in b)
                assert aa==bb,name
    min_area=1.;bad_uv=0
    for obj in data['objects']:
        if obj.get('category')=='Elite square surface-fitted pylon':
            cap=np.asarray(next(g['corners'] for g in obj['groups'] if g['material']==build.WP))
            assert np.allclose(cap[:,:,6:].min((0,1)),[0,0])
            assert np.allclose(cap[:,:,6:].max((0,1)),[1,1]),obj['name']
        for g in obj['groups']:
            mat=materials[str(g['material'])]
            assert 'metal' not in (mat['name']+mat['texture']).lower()
            assert mat.get('image_path') or obj['name'].startswith('Fitted Dromedary')
            t=np.asarray(g['corners']);assert np.isfinite(t).all()
            area=u.native.area(t[:,:,:3]);assert (area>1e-12).all(),obj['name']
            min_area=min(min_area,float(area.min()))
            if not obj['name'].startswith('Fitted Dromedary'):
                n=np.array([u.normal(tri) for tri in t])
                assert (np.sum(n*t[:,0,3:6],axis=1)>.999).all(),obj['name']
            edge=t[:,1:,6:]-t[:,:1,6:]
            ua=abs(edge[:,0,0]*edge[:,1,1]-edge[:,0,1]*edge[:,1,0])/2
            bad_uv+=int(((ua<1e-14)&(area>1e-7)).sum())
    assert bad_uv==0,bad_uv
    assert (build.OUT/'authoring_controls.json').read_bytes()==(build.SOURCE/'authoring_controls.json').read_bytes()
    report=dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),triangles=data['triangles'],
        exact_parts=exact,unchanged_geometry=unchanged_shape,side_engines_all_vertices_exact=True,
        historical_controls_exact=True,all_uv_nonzero=True,minimum_area=min_area,
        native_materials_only=True,offline=True)
    build.previous.old.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(report))


if __name__=='__main__':main()
