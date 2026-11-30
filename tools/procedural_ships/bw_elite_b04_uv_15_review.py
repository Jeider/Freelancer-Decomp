"""UV15 scope, atlas distortion, CMP/HP and saved Blender review."""
import html
import json
import copy
import struct
from collections import Counter
import numpy as np
import bw_elite_b04_uv_15 as u
import bw_elite_b04_uv_13_review as surface
import bw_elite_b04_03_review as base
from rh_concept_b_hp_prototype import hardpoint_records

OUT = u.OUT
VIEWS = [
    ('front_root_close.png', 'Переходы вокруг кабины: цельные карты, тёмные механические полосы'),
    ('front_review.png', 'Передний ракурс: panel256 по верхнему краю обеих арок'),
    ('arch_top_port.png', 'Левая арка — ряд панелей вдоль изгибов, отдельная цельная решётка'),
    ('arch_top_star.png', 'Правая арка — та же плотность и направление рисунка'),
    ('cockpit_fillet_port.png', 'Левый переход у кокпита крупно'),
    ('cockpit_fillet_star.png', 'Правый переход у кокпита крупно'),
    ('arch_front_profile.png', 'Арки спереди, геометрия UV/14 сохранена'),
    ('arch_side_port.png', 'Левый борт'), ('arch_side_star.png', 'Правый борт'),
    ('form_front_34.png', 'Весь корабль спереди'), ('form_rear_34.png', 'Весь корабль сзади'),
    ('form_top.png', 'Сверху'), ('form_belly.png', 'Снизу'),
    ('motion_flight.png', 'Полёт'), ('motion_middle.png', 'Промежуточное положение'),
    ('motion_folded.png', 'Крылья сложены'),
]


def triangle_keys(obj):
    return Counter(tuple(sorted(tuple(p) for p in t)) for t in surface.triangles(obj))


def selection(name, t, mat):
    if 'Short_B04_arch' in name:
        return u.arch_top(t, mat) or (mat == u.A and np.all(abs(abs(t[:, 0])-1.67)<1e-6))
    if 'Lower_arch_to_core' in name: return t[0, 4] > .65
    return mat in (u.A, u.P, u.D) and t[:, 2].max() < .20001 and t[0, 4] > -.05


def distortion(obj):
    ratios = []; density = []; area = []
    for g in obj['groups']:
        for t in np.array(g['corners']):
            if not selection(obj['name'], t, g['material']): continue
            e = np.c_[t[1, :3]-t[0, :3], t[2, :3]-t[0, :3]]
            size = np.linalg.norm(np.cross(e[:, 0], e[:, 1]))*.5
            if size < 1e-8: continue
            uv = np.c_[t[1, 6:8]-t[0, 6:8], t[2, 6:8]-t[0, 6:8]]
            singular = np.linalg.svd(uv @ np.linalg.pinv(e), compute_uv=False)
            assert singular[-1] > 1e-10
            ratios.append(singular[0]/singular[-1])
            density.append(np.sqrt(np.prod(singular))*1024); area.append(size)
    ratios, density, area = map(np.array, (ratios, density, area))
    return dict(triangles=len(ratios), anisotropy_max=float(ratios.max()),
        anisotropy_area_mean=float(np.average(ratios, weights=area)),
        texels_per_unit_area_mean=float(np.average(density, weights=area)))


def scope():
    source = json.loads((u.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    data = json.loads((OUT/'geometry.json').read_text(encoding='utf8'))
    manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    originals = {o['name']: o for o in source['objects']}; current = {o['name']: o for o in data['objects']}
    assert originals.keys() == current.keys() and source['materials'] == data['materials']
    assert source['motion'] == data['motion']
    exact = []; edited = []
    for name, obj in current.items():
        old = originals[name]
        if name not in manifest['authored_changes']:
            assert obj == old, name; exact.append(name); continue
        assert manifest['authored_changes'][name]['type'] == 'UV only'
        a, b = surface.triangles(old), surface.triangles(obj)
        equal = triangle_keys(old) == triangle_keys(obj)
        delta = max(surface.distance(surface.sample(a), b), surface.distance(surface.sample(b), a))
        assert delta < 2e-6, (name, delta)
        before, after = distortion(old), distortion(obj)
        assert after['anisotropy_area_mean'] < before['anisotropy_area_mean'], (name, before, after)
        edited.append(dict(object=name, exact_geometric_triangles=equal,
            maximum_sampled_surface_delta=delta, before_uv=before, after_uv=after))
    assert len(exact) == 33 and len(edited) == 5
    assert u.f.digest(OUT/'b04_review_palette.mat') == manifest['external_prototype_palette']['sha256']
    result = dict(source=str(u.prev.OUT/'geometry.json'), source_sha256=u.f.digest(u.prev.OUT/'geometry.json'),
        geometry_changed=False, uv_only_subdivision=True, exact_objects=exact, edited=edited,
        materials_definitions_and_palette_exact=True, source_animation_metadata_exact=True)
    u.b.dump(OUT/'scope_validation.json', result)
    return result


def motion_targets():
    """Authoritative CMP world transforms at the saved Blender timeline phases."""
    source = u.f.mesh.read_tree(u.HP_SOURCE.read_bytes())[1]
    paths = [OUT/'bw_pir_elite_b04_review_open.cmp', OUT/'bw_pir_elite_b04_animated.cmp']
    u.validate_hardpoints(source, *paths)
    _, nodes = u.f.mesh.read_tree(paths[1].read_bytes())
    _, old = u.f.mesh.read_tree((u.prev.OUT/'bw_pir_elite_b04_animated.cmp').read_bytes())
    def rig_leaves(tree):
        return {p:n.blob for p,n in u.f.mesh.walk(tree) if not n.children and
            ('/animation/' in p.lower() or '/cmpnd/cons/' in p.lower())}
    assert rig_leaves(nodes) == rig_leaves(old), 'Native construct/animation changed'
    hp = hardpoint_records(nodes); samples = []
    for frame in (1, 16, 31, 46, 61, 81, 111, 141):
        phase = (frame-1)/60 if frame<=61 else (1 if frame<=81 else (141-frame)/60)
        phase = phase*phase*(3-2*phase)
        # The older style_audit API samples endpoints only. Evaluate each real
        # scalar animation channel first, then resolve the complete hierarchy.
        sampled = copy.deepcopy(nodes)
        script = u.f.mesh.child(u.f.mesh.child(u.f.mesh.child(sampled[0], 'Animation'), 'Script'), 'Sc_extend wing')
        for joint in script.children:
            channel = u.f.mesh.child(joint, 'Channel')
            count, interval, kind = struct.unpack('<IfI', u.f.mesh.child(channel, 'Header').blob)
            assert interval == -1 and kind == 1
            frame_node = u.f.mesh.child(channel, 'Frames')
            frames = np.frombuffer(frame_node.blob, '<f4').reshape(count, 2).copy()
            time = frames[0, 0]+phase*(frames[-1, 0]-frames[0, 0])
            frames[0, 1] = np.interp(time, frames[:, 0], frames[:, 1])
            frame_node.blob = frames.tobytes()
        transforms, _ = u.f.audit.transforms(sampled, ('Sc_extend wing', 0))
        rows = []
        for h in hp:
            r, p = transforms[h['file'].lower()]
            rows.append(dict(name=h['name'], owner=h['owner'], position=r@h['position']+p,
                             orientation=r@h['orientation']))
        samples.append(dict(frame=frame, phase=phase, hardpoints=rows))
    u.b.dump(OUT/'cmp_motion_targets.json', dict(cmp_sha256=u.f.digest(paths[1]),
        source_rig_exact=True, samples=samples))


def main():
    result = scope(); motion_targets()
    base.OUT, base.VIEWS = OUT, VIEWS
    report = base.validate(position_decimals=None)
    manifest = base.read('manifest.json'); motion = base.read('motion_validation.json')
    assert motion['reopened'] and motion['sha256'] == u.f.digest(OUT/'bw_pir_elite_b04_animated.blend')
    hp_scene = base.read('hardpoint_blender_validation.json')
    assert hp_scene['status'] == 'passed'
    assert hp_scene['blend_sha256'] == motion['sha256']
    assert hp_scene['cmp_sha256'] == manifest['animated_export']['sha256']
    previous_assembly = json.loads((u.prev.OUT/'assembly_validation.json').read_text(encoding='utf8'))
    assert previous_assembly['status'] == 'passed'
    assert previous_assembly['geometry_sha256'] == u.f.digest(u.prev.OUT/'geometry.json')
    report.update(status='passed_offline_review', animation_deferred=False, scope=result,
        hardpoints=base.read('hardpoint_validation.json'), hardpoint_blender=hp_scene,
        native_constructs_and_animation_byte_exact=True, sampled_motion_poses=31,
        inherited_assembly_check=dict(path=str(u.prev.OUT/'assembly_validation.json'),
            sha256=u.f.digest(u.prev.OUT/'assembly_validation.json'), reason='unchanged geometry, verified by surface comparison'),
        limitations=['Artistic acceptance pending', 'LOD, SUR, damage and deployment are outside this UV pass',
                     'Existing native cabin boundary edges are preserved'])
    base.dump('review_validation.json', report)
    figures = ''.join(f'<figure><a href="{n}"><img loading="lazy" src="{n}" alt="{html.escape(c)}"></a>'
        f'<figcaption>{html.escape(c)}</figcaption></figure>' for n,c in VIEWS)
    downloads = ['bw_pir_elite_b04_review_open.cmp', 'bw_pir_elite_b04_animated.cmp',
                 'bw_pir_elite_b04_animated.blend', 'bw_pir_elite_b04.blend',
                 'README.md', 'hardpoint_validation.json', 'scope_validation.json', 'review_validation.json']
    links = ''.join(f'<li><a href="{n}">{(OUT/n).as_posix()}</a></li>' for n in downloads)
    before = (u.prev.OUT/'front_root_close.png').as_uri()
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>B04 — UV/15</title>
<style>body{{background:#20262b;color:#eee;font:17px/1.5 system-ui;max-width:1500px;margin:30px auto;padding:0 20px}}
a{{color:#b8d9ec}}img{{width:100%;display:block}}figure{{margin:0;background:#2a3138}}figcaption{{padding:10px}}
li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
button{{padding:10px 18px;background:#394d5c;color:white;border:1px solid #8195a3;cursor:pointer;margin:6px 5px 12px 0}}
@media(max-width:850px){{.grid{{display:block}}figure{{margin:15px 0}}}}</style>
<h1>B04 · UV/15</h1><p>Ваши 57 хардпоинтов сохранены из изменённого UV/14 review_open.cmp.
Верхние края арок получили непрерывную panel256 по длине изгибов. Выправлены карты
вокруг кабины, включая узкие тёмные грани. Геометрия и движение сохранены.</p>
<button onclick="document.getElementById('compare').src='{before}'">До — UV/14</button>
<button onclick="document.getElementById('compare').src='front_root_close.png'">После — UV/15</button>
<img id="compare" src="front_root_close.png" alt="Сравнение одинакового ракурса">
<p>Оба CMP содержат ваши HP; в статичном файле все их записи совпадают побайтово.
В Blender есть скрытая коллекция HP-осей. Кадр 1 — полёт, 61 — сложено.
Проверены оба борта, экспорт и сохранённые сцены. Рендеры Cycles/OptiX, RTX 5080.</p>
<ul>{links}</ul><div class="grid">{figures}</div></html>''', encoding='utf8')
    print('UV15 review passed:', report['triangles'], 'triangles, 57 user HP, 33 exact objects')


if __name__ == '__main__':
    import sys
    if '--prepare-motion' in sys.argv: scope(); motion_targets()
    else: main()
