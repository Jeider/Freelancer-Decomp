import json,html
import numpy as np
import bw_elite_b04_uv_04 as build
import bw_elite_b04_03_review as r
b=build.b;OUT=build.OUT

def main():
    r.OUT=OUT;report=r.validate();data=r.read('geometry.json')
    before=json.loads((build.old.OUT/'geometry.json').read_text(encoding='utf8'))
    fixed={o['name']:o for o in before['objects'] if o['category'] in ('Immutable original cabin','Native rig helpers')}
    for obj in data['objects']:
        if obj['name'] in fixed:assert obj==fixed[obj['name']]
        for g in obj['groups']:
            a=np.array(g['corners']);uv=a[:,:,6:8];u=uv[:,1]-uv[:,0];v=uv[:,2]-uv[:,0]
            assert np.all(abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])>1e-12),(obj['name'],g['material'])
            if g['material']==build.METAL:
                assert 'Octagonal' in obj['name'] or 'baydoor' in obj['name']
    arches=[o for o in r.read('topology_audit.json') if 'Angular_integrated' in o['name']]
    assert len(arches)==2 and all(o['open_edges']==0 for o in arches),arches
    report.update(status='passed_for_static_uv_04_review',new_arches_closed=True,
        native_cabin_exact=True,zero_uv_area=0,metal_confined_to_hold_and_inner_leaves=True,
        limitations=['Artistic review pending','Static offline prototype; animation, fitted HPs, LODs, SUR and damage deferred',
                    'Native cockpit and existing assembly seams retained; new arch shells are closed'])
    r.dump('review_validation.json',report)
    views=[('front_outlet_close.png','Передний переход'),('arch_close.png','Угловатая боковая арка'),('belly_close.png','Выемки днища')]+r.VIEWS
    figures=''.join(f'<figure><a href="{f}"><img loading="lazy" src="{f}"></a><figcaption>{c}</figcaption></figure>' for f,c in views)
    names=['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','b04_review_palette.mat','README.md','review_validation.json']
    links=''.join(f'<li><a href="{(OUT/n).as_posix()}">{(OUT/n).as_posix()}</a></li>' for n in names)
    (OUT/'index.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>BW ELITE UV/04</title>
<style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:24px 0}}li{{overflow-wrap:anywhere}}</style>
<h1>BW ELITE — UV/04</h1><p>Цельный угловатый передний кожух и глубокая боковая выемка. Наклонные бронзовые кромки, тёмные стенки, отдельные внутренние панели. Две выемки под кабиной; углублены панели верхних и нижних крыльев и нижней гондолы. В трюме обычный metal.</p>
<p>Статичный прототип, 4648 треугольников. Blender содержит подключённые текстуры. CMP использует внешние библиотеки: bw_pir_ships.mat, локальный b04_review_palette.mat и metal03D из rh_pir_playerships.mat. Установка не выполнялась.</p><ul>{links}</ul>{figures}''',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles']}))

if __name__=='__main__':main()
