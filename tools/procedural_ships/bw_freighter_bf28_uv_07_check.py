"""Check preserved form/native parts and the newly cut recesses."""
import json
import numpy as np
import bw_freighter_bf28_uv_07 as build
u=build.u

def main():
    old=json.loads((build.SOURCE/'geometry.json').read_text('utf8'))
    data=json.loads((build.OUT/'geometry.json').read_text('utf8'))
    source={o['name']:o for o in old['objects']};new={o['name']:o for o in data['objects']}
    exact=[]
    for name,o in source.items():
        if name.startswith('Fitted Dromedary') or 'Faceted lower engine' in name or name.startswith('Central engine'):
            assert o==new[name],name
            exact.append(name)
        before=u.triangles(o)[:,:,:3].reshape(-1,3);after=u.triangles(new[name])[:,:,:3].reshape(-1,3)
        assert np.max(abs(before.min(0)-after.min(0)))<1e-5,name
        assert np.max(abs(before.max(0)-after.max(0)))<1e-5,name
    cuts=json.loads((build.OUT/'geometry_check.json').read_text('utf8'))['new_wells']
    assert len(cuts)==18
    for c in cuts:assert abs(c['opening_area']-c['cut_area'])<3e-5
    materials=json.loads((build.OUT/'materials.json').read_text('utf8'))
    for o in data['objects']:
        for g in o['groups']:
            m=materials[str(g['material'])]
            assert 'metal' not in m['name'].lower() and 'metal' not in m['texture'].lower()
            assert m['kind']!='MISSING'
            t=np.array(g['corners']);assert np.isfinite(t).all()
            assert np.all(u.native.area(t[:,:,:3])>1e-12)
    uv=json.loads((build.OUT/'uv_distortion.json').read_text('utf8'))
    assert uv['all_nonzero_uv'] and uv['area_over_4_ratio']==0
    assert (build.OUT/'authoring_controls.json').read_bytes()==(build.SOURCE/'authoring_controls.json').read_bytes()
    report=dict(geometry_sha256=u.digest(build.OUT/'geometry.json'),original_part_bounds_preserved=True,
        exact_parts=exact,new_wells=18,all_cut_areas_covered=True,all_uv_nonzero=True,
        area_stretch_over_4=0,exterior_native_materials_only=True,historical_controls_exact=True)
    build.mesh.dump(build.OUT/'preservation_check.json',report)
    print(json.dumps(report))

if __name__=='__main__':main()
