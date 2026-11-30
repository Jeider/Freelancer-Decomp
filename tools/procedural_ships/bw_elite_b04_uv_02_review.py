"""Static native-inspired UV review, with exact unchanged triangle evidence."""
import json
import html
from collections import Counter
import numpy as np
import bw_elite_b04_03_review as r

OUT=r.OUT.parent/'b04_uv_02'

def geometry_key(obj):
    return Counter(tuple(np.array(t)[:,:6].flatten()) for g in obj['groups'] for t in g['corners'])

def main():
    r.OUT=OUT;report=r.validate()
    original=json.loads((OUT.parent/'b04_07/geometry.json').read_text(encoding='utf8'))
    data=r.read('geometry.json');uv=[]
    for old,obj in zip(original['objects'],data['objects']):
        assert old['name']==obj['name'] and geometry_key(old)==geometry_key(obj),obj['name']
        if old['category'] in ('Immutable original cabin','Native rig helpers'):assert old==obj
        for g in obj['groups']:
            a=np.array(g['corners']);assert np.isfinite(a).all()
            t=a[:,:,6:8];ab=t[:,1]-t[:,0];ac=t[:,2]-t[:,0]
            areas=abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])/2
            assert np.all(areas>1e-12),(obj['name'],g['material'],int(sum(areas<1e-12)))
            uv.append(dict(object=obj['name'],material=g['material'],triangles=len(a),zero_uv_area=int(sum(areas<1e-12))))
    report.update(status='passed_for_static_uv_02_review',exact_geometry_and_normals_preserved=True,
        original_cabin_exact=True,uv_audit=uv,render_device=r.read('render_device.json'),
        limitations=['Artistic review pending','No final animation, HP fitting, SUR, damage or distant LODs'])
    r.dump('review_validation.json',report)
    figures=''.join(f'<figure><a href="{f}"><img loading="lazy" src="{f}"></a><figcaption>{caption}</figcaption></figure>' for f,caption in r.VIEWS)
    links=''.join(f'<li><a href="{n}">{html.escape((OUT/n).as_posix())}</a></li>' for n in ['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','README.md','review_validation.json'])
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW elite — UV/02</title>
<style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:22px 0}}li{{overflow-wrap:anywhere}}.compare{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}</style>
<h1>BW pirate ELITE — UV/02</h1><p>Раскладка по идеям оригинального BW elite: непрерывные панели и швы, направленные оранжевые полосы, тёмные полости. Принятая форма B04/07 сохранена точно. Статичный прототип.</p><ul>{links}</ul>
<h2>Предыдущая раскладка → новая</h2><div class="compare"><figure><img src="../b04_uv_01/form_rear_34.png"><figcaption>UV/01 — отклонена</figcaption></figure><figure><img src="form_rear_34.png"><figcaption>UV/02 — для просмотра</figcaption></figure></div>
<details><summary>Оригинальный BW pirate elite — материал и композиция</summary><img src="../../native_flight.jpg"></details>{figures}''',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles'],'zero_uv_area':sum(i['zero_uv_area'] for i in uv)}))

if __name__=='__main__':main()
