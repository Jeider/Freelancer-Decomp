"""Certify UV11 provenance, geometric surfaces, exports and reopened scenes."""
import json
import numpy as np
import bw_elite_b04_uv11_geometry12 as u
import bw_elite_b04_03_review as r
from bw_elite_b04_uv_12_rollback_review import VIEWS

OUT = u.OUT


def triangles(o):
    return np.concatenate([np.array(g['corners'])[:, :, :3] for g in o['groups']])


def distance(points, ts):
    a, e, h = ts[:, 0], ts[:, 1]-ts[:, 0], ts[:, 2]-ts[:, 0]
    ee, hh, eh = (e*e).sum(1), (h*h).sum(1), (e*h).sum(1)
    determinant = ee*hh-eh*eh
    normal = np.cross(e, h); normal /= np.linalg.norm(normal, axis=1)[:, None]
    result = []
    for chunk in np.array_split(points, max(1, (len(points)+31)//32)):
        q = chunk[:, None, :]-a[None]
        qe, qh = (q*e).sum(2), (q*h).sum(2)
        v = (hh*qe-eh*qh)/determinant
        w = (ee*qh-eh*qe)/determinant
        plane = (q*normal).sum(2)**2
        ds = np.where((v >= -1e-8) & (w >= -1e-8) & (v+w <= 1+1e-8), plane, np.inf)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            start, edge = ts[:, i], ts[:, j]-ts[:, i]
            delta = chunk[:, None, :]-start[None]
            t = np.clip((delta*edge).sum(2)/(edge*edge).sum(1), 0, 1)
            ds = np.minimum(ds, ((delta-t[:, :, None]*edge)**2).sum(2))
        result.extend(np.sqrt(ds.min(1)))
    return max(result)


def sample(ts):
    points = np.unique(np.concatenate([ts.reshape(-1, 3), ts.mean(1)]), axis=0)
    if len(points) > 700:
        rng = np.random.default_rng(112)
        points = points[rng.choice(len(points), 700, replace=False)]
    return points


def main():
    r.OUT = OUT; r.VIEWS = VIEWS
    report = r.validate(position_decimals=None)
    data = r.read('geometry.json'); preservation = r.read('uv11_preservation.json')
    source = u.read(u.base.OUT/'geometry.json'); previous = u.read(u.geo.OUT/'geometry.json')
    original = {o['name']: o for o in source['objects']}
    current = {o['name']: o for o in data['objects']}
    target = {o['name']: o for o in previous['objects']}
    for name in preservation['exact_objects']:
        assert current[name] == original[name], name
    for name in preservation['position_edits_with_identical_materials_and_corner_uv']:
        u.same_uv(original[name], current[name])
    assert preservation['material_palette_identical']
    shapes = []
    for name, o in current.items():
        if name in preservation['exact_objects'] or 'Square_pylon' in name:
            continue
        expected_name = name.replace('Native_BW_exhaust', 'Fitted_BW_exhaust')
        a, c = triangles(o), triangles(target[expected_name])
        d = max(distance(sample(a), c), distance(sample(c), a))
        assert d < 2e-5, (name, d)
        shapes.append(dict(name=name, maximum_sampled_surface_delta=d, target=expected_name))
    motion = r.read('motion_validation.json'); assembly = r.read('assembly_validation.json')
    assert motion['reopened'] and u.f.digest(OUT/'bw_pir_elite_b04_animated.blend') == motion['sha256']
    assert assembly['status'] == 'passed' and assembly['blend_sha256'] == motion['sha256']
    assert assembly['geometry_sha256'] == u.f.digest(OUT/'geometry.json')
    certified = {(c['phase'], c['wing'], c['other'], c['pairs']) for c in assembly['root_entry_contacts']}
    assert all((c['phase'], c['wing'], c['other'], c['pairs']) in certified for c in motion['contacts'])
    _, nodes = u.f.mesh.read_tree((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes())
    names = u.f.component_map(nodes)
    flight, _ = u.f.audit.transforms(nodes, ('Sc_extend wing', 0))
    folded, _ = u.f.audit.transforms(nodes, ('Sc_extend wing', 1))
    for file, name in names.items():
        if 'wingX' not in name:
            continue
        r0, t0 = flight[file.lower()]; r1, t1 = folded[file.lower()]
        side = -1 if 'port' in name else 1
        assert np.allclose(r0, np.eye(3), atol=1e-6) and np.allclose(t0, 0, atol=1e-6)
        if 'X01' in name:
            assert np.allclose(r1, np.eye(3), atol=1e-6) and np.allclose(t1, [-side*.85, 0, 0], atol=1e-6)
        else:
            assert (r1 @ np.array([side, 0, 0]))[1] > .999
    report.update(status='passed_uv11_base_geometry12_only', exact_uv11_objects=preservation['exact_objects'],
                  original_uv11_corner_attributes=preservation['position_edits_with_identical_materials_and_corner_uv'],
                  geometry_surface_checks=shapes, sampled_motion_poses=31, animation_deferred=False,
                  limitations=['UV11 mapping deliberately retained on deformed geometry; UV refinement deferred by user',
                               'Offline review; final equipment HP, damage, LODs, SUR and baydoor animation remain separate'])
    r.dump('review_validation.json', report)
    downloads = ['bw_pir_elite_b04_animated.blend', 'bw_pir_elite_b04_review_open.cmp',
                 'bw_pir_elite_b04_animated.cmp', 'README.md', 'uv11_preservation.json', 'review_validation.json']
    links = ''.join(f'<li><a href="{n}">{(OUT/n).as_posix()}</a></li>' for n in downloads)
    figures = ''.join(f'<figure><a href="{n}"><img src="{n}" loading="lazy"></a><figcaption>{caption}</figcaption></figure>' for n, caption in VIEWS)
    baseline = (u.base.OUT/'form_front_34.png').as_posix()
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>B04 — UV11 + геометрия UV12</title>
<style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto;padding:0 20px}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:12px 0}}li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}@media(max-width:800px){{.grid{{display:block}}}}</style>
<h1>Основа UV/11 · только геометрические изменения UV/12</h1>
<p>UV/11 — единственный источник раскладки и материалов. Сильнее скошены арки, изменён нижний клин, возвращена форма нижних крыльев с новыми вырезами, подогнаны контуры сопел. UV правим следующим этапом.</p>
<p>На существующих деталях перемещены вершины с исходными UV. В новых вырезах нижних крыльев продолжены прежние UV/11. Никакой раскладки UV/10 или UV/12.</p>
<p>Blender сохранён в полёте: кадр 1 — раскрыто, 61 — сложено. Верхние крылья входят в корпус, нижние поднимаются на 90°.</p>
<ul>{links}</ul><h2>Прямая сверка с основой</h2><div class="grid"><figure><img src="{baseline}"><figcaption>Исходная UV/11</figcaption></figure><figure><img src="form_front_34.png"><figcaption>UV/11 с изменённой геометрией</figcaption></figure></div>
<div class="grid">{figures}</div></html>''', encoding='utf8')
    print('Verified UV11 attributes and UV12 geometry:', len(shapes), 'edited surfaces;', report['triangles'], 'triangles')


if __name__ == '__main__':
    main()
