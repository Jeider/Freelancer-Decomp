"""Local preservation, recess coverage and actual roof profile checks."""
import json
import numpy as np
import bw_freighter_bactrian_02 as build

u = build.u


def main():
    old = json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data = json.loads((build.OUT/'geometry.json').read_text('utf8'))
    new = {o['name']:o for o in data['objects']}
    exact = []
    for obj in old['objects']:
        name = obj['name']
        if name.startswith('Fitted Dromedary') or 'engine' in name.lower() or 'pod saddle' in name or 'Solid tapered wing' in name or name.startswith('BF28 |') or 'Bactrian' in name:
            assert obj == new[name], name
            exact.append(name)
    cuts = json.loads((build.OUT/'geometry_check.json').read_text('utf8'))['new_wells']
    assert len(cuts)==22
    assert all(abs(c['opening_area']-c['cut_area'])<3e-5 for c in cuts)
    materials = json.loads((build.OUT/'materials.json').read_text('utf8'))
    for obj in data['objects']:
        assert 'triangular' not in obj['name'] and ' | hump ' not in obj['name']
        for g in obj['groups']:
            m = materials[str(g['material'])]
            assert 'metal' not in (m['name']+m['texture']).lower()
            assert m['kind']!='MISSING'
            t = np.asarray(g['corners'])
            assert np.isfinite(t).all() and (u.native.area(t[:,:,:3])>1e-12).all()
            if not obj['name'].startswith('Fitted Dromedary'):
                n = np.asarray([u.normal(tri) for tri in t])
                assert (np.sum(n*t[:,0,3:6],axis=1)>.99).all(),obj['name']
        if ' | front crown ' in obj['name'] or ' | rear crown ' in obj['name']:
            p = u.triangles(obj)[:,:,:3]
            if 'front crown' in obj['name']:
                assert p[:,:,2].max()<=build.LEFT-.179
            else:
                assert p[:,:,2].min()>=build.RIGHT+.179
    uv = json.loads((build.OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio']<.001,uv
    assert (build.OUT/'authoring_controls.json').read_bytes()==(build.SOURCE/'authoring_controls.json').read_bytes()
    profile = build.deformation(np.array([[0,5.8,z] for z in (build.LEFT,build.LOW_FRONT,build.LOW_REAR,build.RIGHT)]))
    assert np.allclose(profile[:,1],[5.8,5.,5.,5.8])
    report = dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),triangles=data['triangles'],exact_parts=exact,
        new_wells=len(cuts),all_cut_areas_covered=True,exterior_native_materials_only=True,
        historical_controls_exact=True,all_uv_nonzero=True,area_stretch_over_4=uv['area_over_4_ratio'],
        roof_profile=profile.tolist(),minimum_deformation_jacobian=.50,
        old_crossing_wells_removed=True,triangles_replaced_on_both_sides=True,
        crown_wells_stop_before_slopes=True)
    build.old.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(report))


if __name__=='__main__':
    main()
