import json,math,html
import numpy as np
import bw_elite_b04_uv_07 as u
import bw_elite_b04_03_review as r
OUT=u.OUT;f=u.f

def main():
    r.OUT=OUT;report=r.validate(position_decimals=None);data=r.read('geometry.json');manifest=r.read('manifest.json');motion=r.read('motion_validation.json')
    assert motion['reopened'] and f.digest(OUT/'bw_pir_elite_b04_animated.blend')==motion['sha256']
    unexpected=[c for c in motion['contacts'] if c['other'] not in motion['intentional_receivers']]
    assert not unexpected,unexpected[:10]
    attached={w:len({c['phase'] for c in motion['contacts'] if c['wing']==w}) for w in {c['wing'] for c in motion['contacts']}}
    assert len(attached)==4 and all(n==31 for n in attached.values()),attached
    native=json.loads((u.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    immutable={o['name']:o for o in native['objects'] if o['category'] in ('Immutable original cabin','Native rig helpers')}
    for o in data['objects']:
        if o['name'] in immutable:assert o==immutable[o['name']]
        for g in o['groups']:
            a=np.array(g['corners']);uv=a[:,:,6:8];x=uv[:,1]-uv[:,0];y=uv[:,2]-uv[:,0]
            assert np.all(abs(x[:,0]*y[:,1]-x[:,1]*y[:,0])>1e-12),(o['name'],g['material'])
    for row in r.read('topology_audit.json'):
        if row['name']!='Canopy_seat_and_forward_belly':assert row['open_edges']==0,row
    _,nodes=f.mesh.read_tree((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes())
    names=f.component_map(nodes);flight,_=f.audit.transforms(nodes,('Sc_extend wing',0));folded,_=f.audit.transforms(nodes,('Sc_extend wing',1));zero,_=f.audit.transforms(nodes)
    proof=[]
    for file,name in names.items():
        if 'wingX' not in name:continue
        r0,t0=flight[file.lower()];r1,t1=folded[file.lower()];rz,tz=zero[file.lower()]
        assert np.allclose(r0,np.eye(3),atol=1e-6) and np.allclose(t0,0,atol=1e-6)
        assert np.allclose(r1,rz,atol=1e-6) and np.allclose(t1,tz,atol=1e-6)
        side=-1 if 'port' in name else 1
        if 'X01' in name:assert np.allclose(t1,[-side*.45,.2,.5],atol=1e-6)
        else:assert (r1@np.array([side,0,0]))[1]>.9
        proof.append(dict(part=name,folded_rotation=r1.tolist(),folded_translation=t1.tolist()))
    report.update(status='passed_for_uv_07_animated_prototype',animation_deferred=False,zero_uv_area=0,native_cabin_exact=True,
        wing_motion=proof,folded_native_zero_pose=True,sampled_motion_poses=31,surface_contacts=len(motion['contacts']),intentional_root_engagement=attached,unexpected_contacts=0,
        limitations=['Offline prototype, not installed','Equipment and hardpoints remain provisional; weapon clearance not certified','Baydoor motion deferred; this revision implements the four requested wings'])
    r.dump('review_validation.json',report)
    views=[('motion_flight.png','Полёт'),('motion_middle.png','Промежуточное положение'),('motion_folded.png','Сложено'),('front_root_close.png','Закрытые стыки у кабины'),('lower_structure.png','Стойка и нижние крепления'),('underside.png','Днище')]+r.VIEWS
    figs=''.join(f'<figure><a href="{n}"><img loading="lazy" src="{n}"></a><figcaption>{c}</figcaption></figure>' for n,c in views)
    links=''.join(f'<li><a href="{(OUT/n).as_posix()}">{(OUT/n).as_posix()}</a></li>' for n in ['bw_pir_elite_b04_animated.blend','bw_pir_elite_b04_animated.cmp','bw_pir_elite_b04_review_open.cmp','b04_review_palette.mat','README.md','review_validation.json'])
    (OUT/'index.html').write_text(f'''<!doctype html><meta charset="utf-8"><title>BW ELITE UV/07</title><style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:24px 0}}li{{overflow-wrap:anywhere}}</style><h1>BW ELITE — UV/07</h1><p>Крылья заглублены в цельные борта. Нижнее основание расширено и сделано гранёным, отдельные опоры удалены. Арки получили ступенчатый выступ B04. Края сопел продолжают внешнюю обшивку двигателей. UV крыльев следуют оригинальному BW, крыша переразложена без растяжения. Девять пилонов с weapon plate, включая четыре на движущихся крыльях. Пересечение корней с корпусом намеренное: это имитация крепления по запросу.</p><p>В animated.blend: кадр 1 — полёт, 61 — сложено, 141 — полёт. В animated.cmp нулевая поза сложенная. Материалы внешние; список в README. Это офлайн-прототип.</p><ul>{links}</ul>{figs}''',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles']}))
if __name__=='__main__':main()
