import json,html
import numpy as np
import bw_elite_b04 as b
import bw_elite_b04_03_review as r
import bw_elite_b04_uv_03 as build

OUT=build.OUT

def main():
    r.OUT=OUT;report=r.validate();data=r.read('geometry.json');manifest=r.read('manifest.json')
    old=json.loads((build.prev.OLD/'geometry.json').read_text(encoding='utf8'))
    fixed={o['name']:o for o in old['objects'] if o['category'] in ('Immutable original cabin','Native rig helpers')}
    for obj in data['objects']:
        if obj['name'] in fixed:assert obj==fixed[obj['name']]
        for group in obj['groups']:
            a=np.array(group['corners'])[:,:,6:8];u=a[:,1]-a[:,0];v=a[:,2]-a[:,0]
            assert np.all(abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>1e-12),(obj['name'],group['material'])
    _,nodes=b.f.mesh.read_tree((OUT/'b04_review_palette.mat').read_bytes())
    root_audit=[row for row in r.read('topology_audit.json') if 'Integrated_forward' in row['name']]
    assert len(root_audit)==2 and all(row['open_edges']==0 for row in root_audit)
    assert [n.name.lower() for n in nodes[0].children]==['material library']
    mats=b.f.mesh.child(nodes[0],'material library').children
    assert len(mats)==3
    for m in mats:
        name=m.name.removeprefix('b04_review_')
        assert np.allclose(np.frombuffer(b.f.mesh.child(m,'Dc').blob,'<f4'),build.PALETTE[name])
        assert b.f.mesh.string(b.f.mesh.child(m,'Dt_name').blob)=='pir_bw_panel_256.tga'
    report.update(status='passed_for_uv_03_geometry_material_review',native_cabin_exact=True,zero_uv_area=0,
        removed_vane_components=len(manifest['removed_vane_components']),
        new_root_collars_closed=True,external_palette_textures=0,
        limitations=['Artistic review pending','Prototype palette MAT must be loaded alongside original BW MAT for CMP review','Animation, HP fitting, SUR, LODs and damage deferred'])
    r.dump('review_validation.json',report)
    views=[('front_outlet_close.png','Новый передний канал'),('front_outlet_under.png','Передний узел снизу')]+r.VIEWS
    figures=''.join(f'<figure><a href="{f}"><img src="{f}"></a><figcaption>{c}</figcaption></figure>' for f,c in views)
    links=''.join(f'<li><a href="{n}">{html.escape((OUT/n).as_posix())}</a></li>' for n in ['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','b04_review_palette.mat','README.md','review_validation.json'])
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW ELITE UV/03</title><style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:24px 0}}li{{overflow-wrap:anywhere}}</style><h1>BW ELITE — UV/03</h1><p>Переработанный передний узел, вентиляция без отдельных реек, графитовые панели и охристые кожухи. Статичный прототип.</p><p>В Blender всё подключено. Для CMP загрузить родной bw_pir_ships.mat и дополнительный b04_review_palette.mat — он содержит только три определения цвета, без текстур.</p><ul>{links}</ul>{figures}''',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles']}))

if __name__=='__main__':main()
