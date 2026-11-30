"""BF28 UV/05: restore the lid; trim only the outward cheek below its shelf.

Lid, inner bevel and intermediate shelf are exact UV/03 geometry and UVs.
Engines are exact UV/04. The outer bevel and adjoining flank move in X only.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import bw_freighter_bf28_uv_03 as base

ROOT = base.ROOT
TOPIC = base.OUT.parent
OUT = TOPIC/'bf28_uv_05'
HULL_SOURCE = TOPIC/'bf28_uv_03/geometry.json'
ENGINE_SOURCE = TOPIC/'bf28_uv_04/geometry.json'


def cheek_offset(points, profiles, sections):
    """Distance from the old outer skin to a cut below the preserved shelf.

    At each longitudinal section the cut joins the shelf's outer corner to
    the unchanged low flank at Y=1.95. Apply the same offset at every recess
    depth, retaining the existing multi-level structure. It fades at each end.
    """
    points = np.asarray(points, float)
    y, z = points[:, 1], points[:, 2]
    rings = np.stack([np.stack([np.interp(z, profiles[:, 0, 2], profiles[:, i, axis])
                                for axis in range(3)], axis=1) for i in range(4)], axis=1)
    current = base.upper_points(base.previous.narrow(rings.reshape(-1, 3))).reshape(-1, 4, 3)
    shelf = current[:, 2]
    shoulder = current[:, 3]
    anchor_y = np.full(len(points), 1.95)
    old_width = np.interp(z, sections[:, 0], sections[:, 3])
    old_belt_y = np.interp(z, sections[:, 0], sections[:, 5])
    anchor = np.c_[old_width-.23*(anchor_y-old_belt_y), anchor_y, z]
    anchor_x = base.upper_points(base.previous.narrow(anchor))[:, 0]
    height = np.maximum(shelf[:, 1]-anchor_y, .01)
    target_x = anchor_x+(shelf[:, 0]-anchor_x)*(y-anchor_y)/height

    # Nominal intact skin, before recesses: original flank below the shoulder,
    # original outer bevel above it. The old width warps are applied afterward.
    flank_x = old_width-.23*(y-old_belt_y)
    t = np.clip((y-rings[:, 3, 1])/np.maximum(rings[:, 2, 1]-rings[:, 3, 1], .01), 0, 1)
    bevel_x = rings[:, 3, 0]+t*(rings[:, 2, 0]-rings[:, 3, 0])
    nominal_x = np.where(y > shoulder[:, 1], bevel_x, flank_x)
    nominal = base.upper_points(base.previous.narrow(np.c_[nominal_x, y, z]))[:, 0]
    delta = np.maximum(0, nominal-target_x)
    fade = np.minimum(np.clip((z+7.65)/4.15, 0, 1), np.clip((8.5-z)/2.7, 0, 1))
    valid = (y > anchor_y+1e-8) & (y < shelf[:, 1]-1e-8)
    return np.where(valid, delta*fade, 0)


def trim(entry, profiles, sections):
    result = copy.deepcopy(entry)
    maximum = 0.
    for group in result['groups']:
        triangles = np.array(group['corners'])
        output = []
        for tri in triangles:
            # Keep the bottom of the cut and longitudinal station seams shared
            # by all neighboring surfaces. UVs interpolate on the old triangles.
            pieces = [tri]
            planes = [[0, 1, 0, -1.95]]
            planes += [[0, 0, 1, -z] for z in profiles[:, 0, 2]]
            for plane in planes:
                pieces = [part for piece in pieces for part in base.previous.split_triangle(piece, np.array(plane))]
            for piece in pieces:
                delta = cheek_offset(piece[:, :3], profiles, sections)
                maximum = max(maximum, float(delta.max()))
                changed = piece.copy()
                changed[:, 0] -= np.sign(changed[:, 0])*delta
                assert np.array_equal(changed[:, 1:3], piece[:, 1:3])
                assert np.array_equal(changed[:, 6:], piece[:, 6:])
                output.append(base.previous.normal(changed) if delta.max()>1e-12 else changed)
        group['corners'] = np.array(output)
    return result, dict(object=entry['name'], maximum_inward_cut=maximum, y_z_unchanged=True,
                        uv_retained_or_interpolated=True)


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    assert hashlib.sha256(HULL_SOURCE.read_bytes()).hexdigest() == 'f8fb6b02acfefbe7fdeb2161b2c3200e8a992501b75bfde7782fc3131235e54a'
    assert hashlib.sha256(ENGINE_SOURCE.read_bytes()).hexdigest() == '8bac75b9bbc199def91c4001ef265f989da85ff0808b867cb3f4a49881466391'
    hull = json.loads(HULL_SOURCE.read_text('utf8'))
    engine = json.loads(ENGINE_SOURCE.read_text('utf8'))
    engine_lookup = {o['name']:o for o in engine['objects']}
    profiles = np.array(hull['historical_construction_metadata']['shoulder_profiles'])
    sections = np.array(hull['historical_construction_metadata']['sections'])
    objects, checks, preserved_hull, preserved_engines = [], [], [], []
    for entry in hull['objects']:
        if entry['category'] == 'Engine | no internal grille':
            result = copy.deepcopy(engine_lookup[entry['name']])
            assert result == engine_lookup[entry['name']]
            preserved_engines.append(entry['name'])
        elif entry['category']=='Cargo flank' or entry['name'].endswith('Upper shoulder | Outer bevel into flank'):
            result, check = trim(entry, profiles, sections)
            checks.append(check)
        else:
            result = copy.deepcopy(entry)
            assert result == entry
            preserved_hull.append(entry['name'])
        objects.append(result)
    roof_parts = [o['name'] for o in hull['objects'] if o['name'].startswith('Lid |') or
                  o['name'].endswith('Upper shoulder | Inner bevel') or
                  o['name'].endswith('Upper shoulder | Flat intermediate land')]
    assert len(roof_parts)==11 and all(n in preserved_hull for n in roof_parts)
    points = np.concatenate([np.array(g['corners'])[:, :, :3] for o in objects for g in o['groups']])
    assert np.isfinite(points).all() and base.uv.area(points).min()>1e-10
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ('materials.json','native_material_audit.json','authoring_controls.json','user_rear_contour.png',
                 'user_engine_taper.png','user_lid_shoulders.png'):
        shutil.copyfile(ENGINE_SOURCE.parent/name, OUT/name)
    shutil.copyfile(Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-bpAtrM.png'),OUT/'rejected_flattened_roof.png')
    data = copy.deepcopy(hull)
    data.update(objects=objects,triangles=len(points),analysis=str(OUT/'README.md'),
        scope='Restore all lid/inner bevel/shelf geometry from UV/03; cut outward cheeks below the shelf; retain UV/04 engines.',
        source_geometry_sha256=hashlib.sha256(HULL_SOURCE.read_bytes()).hexdigest(),
        engine_source_geometry_sha256=hashlib.sha256(ENGINE_SOURCE.read_bytes()).hexdigest())
    data['shape_review'].update(shoulder='UV/03 stepped roof and shelf restored exactly; X-only cut BELOW shelf',
                               exterior_nozzle_taper='Exact UV/04 engine objects')
    base.mesh.dump(OUT/'geometry.json',data)
    base.mesh.dump(OUT/'geometry_check.json',dict(hull_source=str(HULL_SOURCE),engine_source=str(ENGINE_SOURCE),
        hull_sha256=data['source_geometry_sha256'],engine_sha256=data['engine_source_geometry_sha256'],
        triangles=len(points),unchanged_hull_objects=preserved_hull,unchanged_engine_objects=preserved_engines,
        exact_roof_objects=roof_parts,checks=checks,minimum_area=float(base.uv.area(points).min())))
    base.mesh.dump(OUT/'uv_recipes.json',dict(policy='Exact UV/03 on the restored roof; UV/04 engines exact; carried UVs on cut cheeks.'))
    base.uv.OUT=OUT
    base.mesh.dump(OUT/'uv_distortion.json',base.uv.uv_distortion(objects))
    print(json.dumps(dict(output=str(OUT),triangles=len(points),restored_roof_objects=len(roof_parts),
                         exact_hull_objects=len(preserved_hull),exact_engines=len(preserved_engines),
                         max_inward_cut=max(c['maximum_inward_cut'] for c in checks))))


if __name__=='__main__':
    main()
