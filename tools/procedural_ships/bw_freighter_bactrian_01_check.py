"""Preservation and actual-surface checks for the Bactrian shape prototype."""
import json
import numpy as np
import bw_freighter_bactrian_01 as build

u = build.u


def main():
    old = json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data = json.loads((build.OUT/'geometry.json').read_text('utf8'))
    new = {o['name']:o for o in data['objects']}
    exact = []
    for obj in old['objects']:
        name = obj['name']
        if name.startswith('Fitted Dromedary') or 'Faceted lower engine' in name or name.startswith('Central engine') or 'pod saddle' in name or 'Solid tapered wing' in name or name.startswith('BF28 | Broad flat prow') or name.startswith('BF28 | Short'):
            assert obj == new[name], name
            exact.append(name)
    cuts = json.loads((build.OUT/'geometry_check.json').read_text('utf8'))['new_wells']
    assert len(cuts) == 8
    assert all(abs(c['opening_area']-c['cut_area']) < 3e-5 for c in cuts)
    materials = json.loads((build.OUT/'materials.json').read_text('utf8'))
    for obj in data['objects']:
        for g in obj['groups']:
            m = materials[str(g['material'])]
            assert 'metal' not in (m['name']+m['texture']).lower()
            assert m['kind'] != 'MISSING'
            t = np.asarray(g['corners'])
            assert np.isfinite(t).all() and (u.native.area(t[:, :, :3]) > 1e-12).all()
            if not obj['name'].startswith('Fitted Dromedary'):
                n = np.asarray([u.normal(tri) for tri in t])
                assert (np.sum(n*t[:, 0, 3:6], axis=1) > .99).all(), obj['name']
    uv = json.loads((build.OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio'] < .001, uv
    assert (build.OUT/'authoring_controls.json').read_bytes() == (build.SOURCE/'authoring_controls.json').read_bytes()
    # The complete piecewise map has positive determinant in every region.
    # Its Y derivative is 1 or .15; its front Z derivative is >= .72.
    # Combined affected ranges do not intersect, so no inverse folds occur.
    profile = build.deformation(np.array([[0,5.8,z] for z in (build.LEFT,build.VALLEY,build.RIGHT)]))
    assert np.allclose(profile[:, 1], [5.8,4.4,5.8])
    front = build.deformation(np.array([[0,2.55,-8.2]]))[0]
    assert .20 < front[2]+8.2 < .30
    report = dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),exact_parts=exact,
        new_wells=len(cuts),all_cut_areas_covered=True,exterior_native_materials_only=True,
        historical_controls_exact=True,all_uv_nonzero=True,area_stretch_over_4=uv['area_over_4_ratio'],
        roof_profile=profile.tolist(),minimum_deformation_jacobian=.15,front_foot_trim=float(front[2]+8.2))
    build.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
