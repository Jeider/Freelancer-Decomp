"""Validate the UV13 follow-up and publish its offline review gallery."""
import html
import json
import numpy as np
import bw_elite_b04_uv_14 as u
import bw_elite_b04_uv_13_review as previous_review
import bw_elite_b04_03_review as r
import bw_elite_b04_uv_10_check as mesh_check

OUT = u.OUT
VIEWS = [
    ('form_front_34.png', 'Общий вид спереди'),
    ('form_rear_34.png', 'Общий вид сзади'),
    ('lower_side_close.png', '1–3, 11 — широкая решётка, длинный вырез и общая panel256 нижнего блока'),
    ('lower_structure.png', 'Нижний блок целиком; прежние крылья сохранены'),
    ('lower_engine_close.png', '4 — прямые полосы нижнего двигателя'),
    ('lower_belly_close.png', '4–5 — двигатель снизу и жалюзи в нижнем углублении'),
    ('nose_seat_port.png', '6–8 — выровненный стык носа и горизонтальная решётка, левый борт'),
    ('nose_seat_star.png', '6–8 — правый борт'),
    ('nose_join.png', 'Стык носа сверху'),
    ('upper_side_grille.png', '9 — простые стенки вокруг кормовой решётки'),
    ('exhaust_match.png', '10 — прямые полосы верхнего двигателя'),
    ('upper_engine_below.png', '10 — верхний двигатель снизу'),
    ('baydoor_top.png', '12 — общий рисунок panel128 на крыше и обеих створках'),
    ('arch_side.png', '13 — panel256 внутри арки'),
    ('belly_strip.png', '14 — выровненная продольная полоса на днище'),
    ('underside.png', 'Общий вид днища крупно'),
    ('wing_top.png', 'Верхние крылья — форма и UV сохранены из UV/13'),
    ('upper_wing_under.png', 'Верхнее крыло снизу'),
    ('lower_wing_top.png', 'Нижнее крыло сверху'),
    ('lower_wing_under.png', 'Нижнее крыло снизу'),
    ('motion_flight.png', 'Полётное положение'),
    ('motion_middle.png', 'Промежуточное положение'),
    ('motion_folded.png', 'Верхние крылья внутрь, нижние вверх на 90°'),
    ('form_hold.png', 'Трюм с временно скрытыми створками'),
    ('form_top.png', 'Сверху'), ('form_side.png', 'Сбоку'),
    ('form_belly.png', 'Общий вид снизу'),
]


def provenance():
    source = json.loads((u.prev.OUT / 'geometry.json').read_text(encoding='utf8'))
    data = json.loads((OUT / 'geometry.json').read_text(encoding='utf8'))
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf8'))
    originals = {o['name']: o for o in source['objects']}
    current = {o['name']: o for o in data['objects']}
    checks, exact = [], []
    assert originals.keys() == current.keys()
    assert source['materials'] == data['materials']
    assert u.f.digest(OUT / 'b04_review_palette.mat') == u.f.digest(u.prev.OUT / 'b04_review_palette.mat')
    for name, obj in current.items():
        old = originals[name]
        change = manifest['authored_changes'].get(name)
        if change is None:
            assert obj == old, name
            exact.append(name)
        elif change['type'] == 'UV only':
            a, b = previous_review.triangles(old), previous_review.triangles(obj)
            delta = max(previous_review.distance(previous_review.sample(a), b),
                        previous_review.distance(previous_review.sample(b), a))
            assert delta < 2e-6, (name, delta)
            checks.append(dict(object=name, scope='UV only', maximum_sampled_surface_delta=delta))
            if 'Native_BW_exhaust' in name:
                assert np.array_equal(a, b), name
                for g, h in zip(old['groups'], obj['groups']):
                    assert g['material'] == h['material']
                    x, y = np.array(g['corners']), np.array(h['corners'])
                    keep = x[:, 0, 5] > .8 if g['material'] == u.E else np.ones(len(x), dtype=bool)
                    assert np.array_equal(x[keep], y[keep])
                checks.append(dict(object=name, geometry_exact=True, mouth_frame_and_inner_uv_exact=True))

    # Inspect the two independently authored surfaces at the actual nose joint.
    join = []
    for name in ('Spear_nose_paired_intakes', 'Canopy_seat_and_forward_belly'):
        p = previous_review.triangles(current[name]).reshape(-1, 3)
        p = p[np.abs(p[:, 2] + 5.461) < 2e-6]
        assert len(p)
        join.append([float(p[:, 1].min()), float(p[:, 1].max())])
    assert np.max(np.abs(np.array(join[0]) - join[1])) < 2e-6, join

    report = dict(baseline=str(u.prev.OUT / 'geometry.json'),
                  baseline_sha256=u.f.digest(u.prev.OUT / 'geometry.json'),
                  materials_and_palette_exact=True, exact_objects=exact,
                  local_scope_checks=checks, nose_join_y_ranges=join)
    u.b.dump(OUT / 'scope_validation.json', report)
    return report


def main():
    scope = provenance()
    mesh_check.u = u
    mesh_check.check()
    r.OUT, r.VIEWS = OUT, VIEWS
    report = r.validate(position_decimals=None)
    motion, assembly = r.read('motion_validation.json'), r.read('assembly_validation.json')
    assert motion['reopened'] and motion['sha256'] == u.f.digest(OUT / 'bw_pir_elite_b04_animated.blend')
    assert assembly['status'] == 'passed' and assembly['blend_sha256'] == motion['sha256']
    assert assembly['geometry_sha256'] == u.f.digest(OUT / 'geometry.json')
    _, nodes = u.f.mesh.read_tree((OUT / 'bw_pir_elite_b04_animated.cmp').read_bytes())
    flight, _ = u.f.audit.transforms(nodes, ('Sc_extend wing', 0))
    folded, _ = u.f.audit.transforms(nodes, ('Sc_extend wing', 1))
    for file, name in u.f.component_map(nodes).items():
        if 'wingX' not in name:
            continue
        r0, t0 = flight[file.lower()]
        r1, t1 = folded[file.lower()]
        side = -1 if 'port' in name else 1
        assert np.allclose(r0, np.eye(3), atol=1e-6) and np.allclose(t0, 0, atol=1e-6)
        if 'X01' in name:
            assert np.allclose(r1, np.eye(3), atol=1e-6) and np.allclose(t1, [-side * .85, 0, 0], atol=1e-6)
        else:
            assert (r1 @ np.array([side, 0, 0]))[1] > .999
    report.update(status='passed_offline_review', scope=scope,
                  sampled_motion_poses=31, animation_deferred=False,
                  limitations=['Artistic review pending',
                               'Final HP, LOD, damage, SUR and baydoor animation are outside this local review',
                               'Source cabin transition retains its existing boundary edges'])
    r.dump('review_validation.json', report)
    figures = ''.join(f'<figure><a href="{n}"><img loading="lazy" src="{n}" alt="{html.escape(c)}"></a>'
                      f'<figcaption>{html.escape(c)}</figcaption></figure>' for n, c in VIEWS)
    downloads = ['bw_pir_elite_b04_animated.blend', 'bw_pir_elite_b04.blend',
                 'bw_pir_elite_b04_review_open.cmp', 'bw_pir_elite_b04_animated.cmp',
                 'README.md', 'scope_validation.json', 'review_validation.json']
    links = ''.join(f'<li><a href="{n}">{(OUT / n).as_posix()}</a></li>' for n in downloads)
    (OUT / 'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>B04 — UV/14</title>
<style>body{{background:#20262b;color:#eee;font:17px/1.5 system-ui;max-width:1450px;margin:30px auto;padding:0 20px}}
a{{color:#b8d9ec}}img{{width:100%;display:block}}figure{{margin:0;background:#2a3138}}figcaption{{padding:10px}}
li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
@media(max-width:850px){{.grid{{display:block}}figure{{margin:15px 0}}}}</style>
<h1>B04 · UV/14</h1>
<p>Четырнадцать локальных исправлений на основе UV/13. Выровнен нос у кабины,
удлинены боковые вырезы нижнего блока. Решётки на бортах развёрнуты горизонтально.
Нижний блок получил общую panel256; обе створки продолжают рисунок крыши panel128.
Выправлены полосы обоих двигателей, стенки кормовых вырезов и полоса днища.</p>
<p>Крылья, кабина, девять оружейных площадок и движение сохранены. Blender: кадр 1 —
полёт, 61 — сложено. Рендеры реальной модели с отсечением обратных сторон, OptiX RTX 5080.</p>
<p>Офлайн-прототип: {report['triangles']} треугольников. Проверены экспорт CMP,
сохранённые Blender, топология, площадки оружия и 31 положение крыльев.
Художественное принятие ожидается. Исходная UV/13 сохранена.</p>
<ul>{links}</ul><div class="grid">{figures}</div></html>''', encoding='utf8')
    print('UV14 review passed', report['triangles'], 'triangles;', len(scope['exact_objects']), 'exact source objects')


if __name__ == '__main__':
    main()
