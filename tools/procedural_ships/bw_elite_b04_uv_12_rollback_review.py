"""Verify local UV rollback independently of the rejected atlas experiment."""
import json,hashlib,html
from pathlib import Path
import numpy as np
from PIL import Image
import bw_elite_b04_uv_12_rollback as u
import bw_elite_b04_03_review as r
OUT=u.OUT;f=u.f
VIEWS=[('form_front_34.png','Общий вид спереди'),('form_rear_34.png','Общий вид сзади'),
       ('lower_wedge_profile.png','Сохранённый клиновидный профиль'),('lower_wing_top.png','Прежняя форма нижнего крыла, новые вырезы'),
       ('arch_front_profile.png','Усиленные скосы арок'),('exhaust_match.png','Сопло по контуру корпуса, прежние материалы'),
       ('nose_side.png','Восстановленная UV носа'),('motion_flight.png','Полёт'),
       ('motion_middle.png','Промежуточное положение'),('motion_folded.png','Сложенные крылья')]

def main():
    r.OUT=OUT;r.VIEWS=VIEWS
    report=r.validate(position_decimals=None)
    data=r.read('geometry.json');back=r.read('rollback_report.json');current=json.loads((u.u.OUT/'geometry.json').read_text(encoding='utf8'))
    before={o['name']:o for o in current['objects']};retained=[]
    def positions(o):
        p=np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3) for g in o['groups']])
        return np.unique(p,axis=0)
    for name in back['retained_geometry_changes']:
        a=positions(before[name]);c=positions(next(o for o in data['objects'] if o['name']==name))
        assert a.shape==c.shape and np.max(abs(a-c))<1e-6,(name,a.shape,c.shape)
        retained.append(dict(name=name,vertices=len(a),maximum_delta=float(np.max(abs(a-c)))))
    motion=r.read('motion_validation.json');assembly=r.read('assembly_validation.json')
    assert motion['reopened'] and f.digest(OUT/'bw_pir_elite_b04_animated.blend')==motion['sha256']
    assert assembly['status']=='passed' and assembly['blend_sha256']==motion['sha256']
    assert assembly['geometry_sha256']==f.digest(OUT/'geometry.json')
    certified={(c['phase'],c['wing'],c['other'],c['pairs']) for c in assembly['root_entry_contacts']}
    assert all((c['phase'],c['wing'],c['other'],c['pairs']) in certified for c in motion['contacts'])
    _,nodes=f.mesh.read_tree((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes());names=f.component_map(nodes)
    flight,_=f.audit.transforms(nodes,('Sc_extend wing',0));folded,_=f.audit.transforms(nodes,('Sc_extend wing',1))
    rig=[]
    for file,name in names.items():
        if 'wingX' not in name:continue
        r0,t0=flight[file.lower()];r1,t1=folded[file.lower()];side=-1 if 'port' in name else 1
        assert np.allclose(r0,np.eye(3),atol=1e-6) and np.allclose(t0,0,atol=1e-6)
        if 'X01' in name:assert np.allclose(t1,[-side*.85,0,0],atol=1e-6)
        else:assert (r1@np.array([side,0,0]))[1]>.999
        rig.append(dict(part=name,folded_rotation=r1.tolist(),folded_translation=t1.tolist()))
    report.update(status='passed_geometry_retained_uv_rollback',retained_geometry=retained,
        exact_restored_objects=back['exact_restored_objects'],wing_animation=rig,sampled_motion_poses=31,
        animation_deferred=False,user_rejected_uv12=True,
        limitations=['Offline prototype; no installation','Newly shaped surfaces use transferred previous UVs',
                    'Final equipment HP, damage, LODs, SUR and baydoor animation remain separate work'])
    r.dump('review_validation.json',report)
    links=''.join(f'<li><a href="{(OUT/n).as_posix()}">{(OUT/n).as_posix()}</a></li>' for n in
                  ['bw_pir_elite_b04_animated.blend','bw_pir_elite_b04_review_open.cmp','bw_pir_elite_b04_animated.cmp','README.md','review_validation.json'])
    figures=''.join(f'<figure><a href="{(OUT/n).as_posix()}"><img src="{n}" loading="lazy"></a><figcaption>{caption}</figcaption></figure>' for n,caption in VIEWS)
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>B04 — откат UV</title>
<style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto;padding:0 20px}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:12px 0}}li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}@media(max-width:800px){{.grid{{display:block}}}}</style>
<h1>BW ELITE — прежняя UV, сохранённая геометрия</h1>
<p>Новый UV-проход отклонён пользователем. Вернулась раскладка UV/11; на нижних крыльях новой формы перенесена раскладка UV/10, на подогнанных соплах — прежние нативные материалы двигателя.</p>
<p>Клин нижнего корпуса, новые вырезы нижних крыльев, усиленные скосы арок и подогнанные контуры сопел сохранены. Верхние крылья втягиваются в корпус, нижние поднимаются на 90°. Файл Blender открыт в полётном положении: кадр 1 — полёт, 61 — сложено.</p>
<ul>{links}</ul><div class="grid">{figures}</div></html>''',encoding='utf8')
    print('Rollback review passed',len(retained),'geometric parts;',report['triangles'],'triangles')

if __name__=='__main__':main()
