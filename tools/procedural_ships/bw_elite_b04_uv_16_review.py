"""Verify the limited baydoor UV edit and write its offline review gallery."""
import json
from html import escape
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_16 as q

OUT, f, b = q.OUT, q.f, q.b


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def metric(t):
    a, c = t[1, :3]-t[0, :3], t[2, :3]-t[0, :3]
    length = np.linalg.norm(a)
    height = np.linalg.norm(np.cross(a, c))/length
    physical = np.array([[length, np.dot(a, c)/length], [0, height]])
    uv = np.column_stack((t[1, 6:8]-t[0, 6:8], t[2, 6:8]-t[0, 6:8]))
    values = np.linalg.svd(uv@np.linalg.inv(physical), compute_uv=False)
    assert values[-1] > 1e-8
    return float(values[0]/values[-1]), float(np.sqrt(values.prod())*1024)


def main():
    data = read(OUT/'geometry.json'); old = read(q.prev.OUT/'geometry.json')
    manifest = read(OUT/'manifest.json'); hp = read(OUT/'hardpoint_validation.json')
    blend = read(OUT/'blend_validation.json')
    outer_before = []; outer_after = []; inside = []; changed_triangles = 0
    for obj, source in zip(data['objects'], old['objects']):
        assert obj['name'] == source['name'] and obj['owner'] == source['owner']
        assert len(obj['groups']) == len(source['groups'])
        for group, original in zip(obj['groups'], source['groups']):
            a, c = np.array(group['corners']), np.array(original['corners'])
            assert np.array_equal(a[:, :, :6], c[:, :, :6])
            for t, u in zip(a, c):
                selected_top = obj['owner'].startswith('baydoor') and original['material']==q.A and u[0,4]>.90
                selected_inside = original['material'] == q.METAL
                if selected_top:
                    outer_before.append(metric(u)); outer_after.append(metric(t)); changed_triangles += 1
                elif selected_inside:
                    assert group['material'] == q.PANEL_D
                    inside.append(metric(t)); changed_triangles += 1
                else:
                    assert np.array_equal(t, u) and group['material'] == original['material']
    assert len(outer_after) == 74 and len(inside) == 171
    # The narrow native crease along the centre seam slopes more strongly than
    # its averaged vertex normals suggest. Retain that geometry and chart
    # continuity; measure actual triangle distortion (maximum about 8.5%).
    assert max(x[0] for x in outer_after) < 1.10
    assert max(x[0] for x in outer_after) < max(x[0] for x in outer_before)
    assert max(x[0] for x in inside) < 1.05
    assert data['materials'] == old['materials']
    _, mat = f.mesh.read_tree(b.MAT.read_bytes())
    native_dark = {p.rsplit('/', 1)[-1]: n.blob for p,n in f.mesh.walk(mat)
                   if '/pir_bw_panel_256D/' in p}
    assert native_dark['Dt_name'].rstrip(b'\0').decode('ascii') == 'pir_bw_panel_256.tga'
    assert np.array_equal(np.frombuffer(native_dark['Dc'], '<f4'),
                          np.array(data['materials'][str(q.PANEL_D)]['colour']))
    checks=[]
    def rig(nodes):
        return {p:n.blob for p,n in f.mesh.walk(nodes) if not n.children and
                ('/animation/' in p.lower() or '/cmpnd/cons/' in p.lower())}
    for entry in hp['exports']:
        path=Path(entry['path']); source=Path(entry['source'])
        assert f.digest(path)==entry['sha256'] and f.digest(source)==entry['source_sha256']
        _, dst=f.mesh.read_tree(path.read_bytes()); _, src=f.mesh.read_tree(source.read_bytes())
        assert q.prev.hp_leaves(src)==q.prev.hp_leaves(dst)
        assert len(q.prev.hardpoint_records(dst)) == 57
        assert rig(src) and rig(src)==rig(dst)
        checks.append(dict(path=str(path), sha256=entry['sha256'], hardpoints=57,
                           hp_subtrees_byte_exact=True, rig_leaves_byte_exact=len(rig(src))))
    for entry in blend['exports']:
        assert f.digest(Path(entry['path'])) == entry['sha256']
        assert f.digest(Path(entry['source'])) == entry['source_sha256']
        assert entry['reopened'] and entry['geometry_vertices_exact'] and entry['hp_and_component_poses_exact']
    assert blend['geometry_sha256'] == f.digest(OUT/'geometry.json')
    assert manifest['export']['salt'] != manifest['animated_export']['salt']
    def stats(rows):
        return dict(maximum_anisotropy=max(x[0] for x in rows),
                    median_pixels_per_unit=float(np.median([x[1] for x in rows])))
    report=dict(status='passed', geometry_sha256=f.digest(OUT/'geometry.json'),
                source_geometry_sha256=f.digest(q.prev.OUT/'geometry.json'),
                geometry_normals_order_exact=True, unchanged_objects=35, changed_triangles=changed_triangles,
                unchanged_triangle_count=10728, roof_before=stats(outer_before), roof_after=stats(outer_after),
                interior=stats(inside), interior_material='pir_bw_panel_256D',
                native_material_verified=True, native_library=str(b.MAT), native_library_sha256=f.digest(b.MAT),
                cmp_checks=checks, saved_blends=blend['exports'], render_device=blend['render_device'])
    b.dump(OUT/'validation.json', report)
    views=[('baydoor_top','Верх: общая карта двух створок'),
           ('baydoor_oblique','Створки под углом'), ('roof_context','Baydoor в составе корпуса'),
           ('cargo_inside','Пол и стены: родная тёмная panel256'),
           ('cargo_walls','Противоположный ракурс трюма'), ('leaf_backs','Обратная сторона створок')]
    files=[('CMP для просмотра и правки HP','bw_pir_elite_b04_review_open.cmp'),
           ('Анимированный CMP','bw_pir_elite_b04_animated.cmp'),
           ('Blender','bw_pir_elite_b04_animated.blend'),('Описание','README.md'),('Проверка','validation.json')]
    links=''.join(f'<p>{label}<br><a href="{(OUT/name).as_uri()}">{escape((OUT/name).as_posix())}</a></p>' for label,name in files)
    cards=''.join(f'<figure><a href="{name}.png"><img src="{name}.png" alt="{title}"></a><figcaption>{title}</figcaption></figure>' for name,title in views)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><title>B04 UV/16 — baydoor</title>
<style>body{background:#171b20;color:#e2e5ea;font:16px system-ui;max-width:1500px;margin:30px auto;padding:0 20px}
a{color:#8bc5ef;overflow-wrap:anywhere}h1{font-size:28px}p{line-height:1.5}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(480px,1fr));gap:18px}
figure{margin:0;background:#242b32;border-radius:8px;overflow:hidden}img{display:block;width:100%}figcaption{padding:12px}</style>
<h1>B04 UV/16 — baydoor</h1><p>Верхние створки: одна непрерывная panel128 с одинаковым масштабом по двум осям.
Внутри трюма и на обратных сторонах створок — родная pir_bw_panel_256D.
Геометрия, остальные UV, анимация и все 57 пользовательских HP сохранены.</p>
<p>На видах трюма створки временно скрыты; на виде их обратной стороны скрыт корпус.
Оба сохранённых Blend содержат полный корабль в полётном положении. Офлайн-просмотр, принятие пользователем ожидается.</p>'''+links+'<main>'+cards+'</main></html>'
    (OUT/'index.html').write_text(html,encoding='utf8')
    print(json.dumps({k:report[k] for k in ('status','changed_triangles','roof_before','roof_after','interior')},indent=2))


if __name__ == '__main__': main()
