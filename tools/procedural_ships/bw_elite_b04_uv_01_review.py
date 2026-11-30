"""Reopened static textured review, original form and export checks."""
import json
import html
from pathlib import Path
import numpy as np
import bw_elite_b04_03_review as r

OUT=r.OUT.parent/'b04_uv_01'

def main():
    r.OUT=OUT
    report=r.validate()
    old=json.loads((OUT.parent/'b04_07/geometry.json').read_text(encoding='utf8'))
    data=r.read('geometry.json');audit=[]
    for a,c in zip(old['objects'],data['objects']):
        assert a['name']==c['name']
        pa=np.concatenate([np.array(g['corners'])[...,:3].reshape(-1,3) for g in a['groups']])
        pc=np.concatenate([np.array(g['corners'])[...,:3].reshape(-1,3) for g in c['groups']])
        error=max(abs(pa.min(axis=0)-pc.min(axis=0)).max(),abs(pa.max(axis=0)-pc.max(axis=0)).max())
        assert error<1e-5,(a['name'],error)
        if a['category'] in ('Immutable original cabin','Native rig helpers'):assert a==c
        audit.append(dict(name=a['name'],bounds_error=float(error)))
    report.update(status='passed_for_static_native_uv_review',form_bounds_checks=audit,
        original_cabin_and_helpers_exact=True,render_device=r.read('render_device.json'),
        limitations=['First native UV composition awaits artistic review','No production animation, damage, LODs or SUR',
                      'Native HPs retained provisionally, not fitted to this prototype'])
    r.dump('review_validation.json',report)
    title='BW pirate ELITE — B04 UV/01'
    figures=''.join(f'<figure><a href="{file}"><img src="{file}"></a><figcaption>{caption}</figcaption></figure>' for file,caption in r.VIEWS)
    links=''.join(f'<li><a href="{name}">{html.escape((OUT/name).as_posix())}</a></li>' for name in ['bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp','README.md','review_validation.json'])
    (OUT/'index.html').write_text(f'<!doctype html><html lang="ru"><meta charset="utf-8"><title>{title}</title><style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:20px 0}}li{{overflow-wrap:anywhere}}</style><h1>{title}</h1><p>Первый текстурный проход на статичной форме B04/07. Родные материалы BW, светлая обшивка, тёмные вырезы и локальные оранжевые акценты. Предложенная анимация исключена из этой версии.</p><ul>{links}</ul>{figures}',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles']}))

if __name__=='__main__':main()
