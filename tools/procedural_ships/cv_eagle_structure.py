"""Read native Eagle geometry and render focused construction references only."""
import hashlib
import json
import shutil

import numpy as np

import cv_family_audit as cv


OUT = cv.OUT / 'references/eagle_structure'


def projected_area(scene, axes):
    total = 0.0
    for group in scene:
        tri = group['corners'][..., axes]
        a = tri[:, 1] - tri[:, 0]
        b = tri[:, 2] - tri[:, 0]
        total += float(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum()) / 2
    # This is summed triangle projection, not the union of the visible silhouette.
    return total


def section(scene, z):
    points = []
    for group in scene:
        for tri in group['corners'][..., :3]:
            for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                da, db = a[2] - z, b[2] - z
                if da * db < 0:
                    points.append(a + (b - a) * (-da / (db - da)))
    if not points:
        return dict(z=z, intersections=0)
    points = np.unique(np.round(points, 6), axis=0)
    low, high = points.min(0), points.max(0)
    return dict(z=z, intersections=len(points), width=float(high[0] - low[0]),
                height=float(high[1] - low[1]), min=low.tolist(), max=high.tolist())


def fit_view(scene, camera):
    center, _ = cv.layout.frame(scene)
    forward = np.array(camera, float)
    forward /= np.linalg.norm(forward)
    right = np.cross([0, 1, 0], forward)
    right /= np.linalg.norm(right)
    up = np.cross(forward, right)
    projected = (cv.b.points(scene) - center) @ np.stack((right, up)).T
    return center, float(np.abs(projected).max()) * 1.08


def main():
    if shutil.disk_usage(cv.OUT).free < 1024**3:
        raise OSError('Less than 1 GiB free for reference renders')
    audit = json.loads((cv.OUT / 'normal/vheavy_fighter/source_audit.json').read_text(encoding='utf8'))
    source = cv.a.source.DATA / audit['render_spec']['model']
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    assert digest == audit['source_sha256']
    scene, materials, stats = cv.a.source.load(audit['render_spec'], pose=(cv.a.SCRIPT, 0))
    names = {p['file']: p['object'] for p in audit['parts']}
    scene = [dict(g, object=names[g['part'].lower()]) for g in scene
             if g['part'].lower() in names]
    flight_bounds = cv.layout.bounds(scene)
    assert np.max(np.abs(np.array(flight_bounds['dimensions']) - audit['phase_bounds'][0]['dimensions'])) < 1e-4
    OUT.mkdir(parents=True, exist_ok=True)

    hull = [g for g in scene if g['object'] in ('root', 'glass_lod1')]
    root = [g for g in scene if g['object'] == 'root']
    wing = [g for g in scene if g['object'] in ('cv_star_wing2_lod1', 'cv_star_wing3_lod1')]
    wings = [g for g in scene if g['object'] in ('cv_star_wing2_lod1', 'cv_star_wing3_lod1',
                                               'cv_port_wing2_lod1', 'cv_port_wing3_lod1')]
    lower = [g for g in scene if g['object'] in ('cv_port_btmwing_lod1', 'cv_star_btmwing_lod1')]
    fin = [g for g in scene if g['object'] == 'cv_topfin_lod1']
    rear = [g for g in scene if g['object'].startswith('cv_engine')]
    rear += lower + fin

    def render(parts, camera, mode='texture', size=720):
        center, radius = fit_view(parts, camera)
        return cv.a.source.render(parts, materials, center, radius, camera, size, mode)

    cv.layout.sheet(OUT / 'native_perspectives.jpg', [[
        ('FRONT 3/4 / native flight', render(scene, cv.b.CAMS[0][0], size=900)),
        ('REAR 3/4 / native flight', render(scene, cv.b.CAMS[1][0], size=900))]], 2,
        'EAGLE / native geometry / full deployed form',
        'Read-only source render. No equipment meshes, game lighting or geometry edits.', size=900)

    groups = [('HULL / glass, roof, flanks, chin', hull, (1, .6, -1.3)),
              ('RIGHT WING / inner root and broad outer panel', wing, (1, .9, -.8)),
              ('STERN / two engines, tall fin, broad lower planes', rear, (-1, .5, 1.3))]
    rows = [[(label + ' / TEXTURE', render(parts, camera, 'texture', 650)),
             (label + ' / CLAY', render(parts, camera, 'clay', 650))]
            for label, parts, camera in groups]
    cv.layout.sheet(OUT / 'construction.jpg', rows, 2,
        'EAGLE / separate native assemblies / matching texture and shape',
        'Parts isolated only for inspection. Different rows independently framed. Not a new design.', size=650)

    cv.layout.sheet(OUT / 'plan_and_belly.jpg', [[
        ('TOP / complete wing chord and tail span', render(scene, (0, 1, .000001))),
        ('LOW FRONT / belly, wing underside and existing mounts', render(scene, (1, -.65, -1.3)))]], 2,
        'EAGLE / native plan and lower structure',
        'Existing mesh and UV only. Dark texture fields are not proof of modeled recesses.', size=720)

    cv.layout.sheet(OUT / 'hull_detail.jpg', [[
        ('FRONT / native hull and glazing', render(hull, (.7, .4, -1.5), size=720)),
        ('REAR / native hull shoulder transitions', render(hull, (-1, .8, 1.3), size=720))], [
        ('SIDE / texture detail on actual surface', render(hull, (1, 0, 0), size=720)),
        ('SIDE / wire shows modeled and painted detail', render(hull, (1, 0, 0), 'wire', 720))]], 2,
        'EAGLE / native hull surface detail',
        'Texture and wire use source triangles. Recess labels are design interpretations, not mesh edits.', size=720)

    _, nodes = cv.a.source.mesh.read_tree(source.read_bytes())
    transforms, warnings = cv.a.source.transforms(nodes, (cv.a.SCRIPT, 0))
    weapons = []
    for hp in audit['hardpoints']:
        if not any(s in hp['name'] for s in ('weapon', 'torpedo', 'turret')):
            continue
        rotation, offset = transforms[hp['part']]
        point = np.array(hp['position']) @ rotation.T + offset
        weapons.append(dict(name=hp['name'], part=hp['part'], world_position=point.tolist()))

    boxes = {name: cv.layout.bounds(parts) for name, parts in
             [('hull', hull), ('main_wings', wings), ('lower_tail', lower), ('dorsal_fin', fin)]}
    report = dict(source=source.as_posix(), source_sha256=digest, script=cv.a.SCRIPT, time=0,
                  flight_bounds=flight_bounds, parts=boxes,
                  lower_span_over_total=boxes['lower_tail']['dimensions'][0] / flight_bounds['dimensions'][0],
                  fin_height_over_hull=boxes['dorsal_fin']['dimensions'][1] / boxes['hull']['dimensions'][1],
                  hull_sections=[section(root, z) for z in (-6.4, -5, -3, -1, 1, 3, 5, 6.3)],
                  wing_triangle_projection_xz=projected_area(wings, [0, 2]),
                  projection_caveat='Sum of absolute triangle projections, not silhouette union area.',
                  weapons=weapons, warnings=warnings, source_triangles=stats['triangles'],
                  geometry_modified=False, textures_modified=False, installed=False,
                  renderer='Existing deterministic software renderer, no Blender/Cycles',
                  images=['native_perspectives.jpg', 'construction.jpg', 'plan_and_belly.jpg', 'hull_detail.jpg'])
    cv.write(OUT / 'study.json', report)
    print(json.dumps({k: report[k] for k in ('flight_bounds', 'lower_span_over_total',
          'fin_height_over_hull', 'hull_sections', 'wing_triangle_projection_xz')}, ensure_ascii=True))


if __name__ == '__main__':
    main()
