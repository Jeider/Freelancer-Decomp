"""Review the local UV11-based edit against explicit scope, saved assets and rig."""
import json
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_13 as u
import bw_elite_b04_03_review as r
import bw_elite_b04_uv_10_check as mesh_check

OUT=u.OUT
VIEWS=[
 ('form_front_34.png','Общий вид спереди'),('form_rear_34.png','Общий вид сзади'),
 ('lower_wedge_profile.png','3 — длинный восходящий клин нижнего блока'),
 ('lower_structure.png','1–4 — нижний блок и прежний контур крыльев'),
 ('lower_wing_top.png','1 — новые внутренние вырезы нижнего крыла'),
 ('lower_wing_under.png','1 — нижняя сторона нижнего крыла'),
 ('nose_join.png','5–7 — переход носа, боковая панель и тёмные стенки'),
 ('nose_top.png','7–8 — сохранённые решётки в углублениях'),
 ('wing_top.png','9 — panel128 снаружи, механические поля panel256 внутри'),
 ('upper_wing_under.png','9 — нижняя сторона верхнего крыла'),
 ('arch_front_profile.png','10 — усиленный симметричный скос арок'),
 ('cockpit_fillet.png','11 — вентиляция на арке только в UV'),
 ('rear_roof.png','12 — светлая кормовая обшивка и механические вырезы'),
 ('exhaust_match.png','13 — вписанный двигатель, исходная UV двигателя'),
 ('underside.png','14–15 — продольная полоса маленьких панелей снизу'),
 ('cockpit_under.png','16 — нижние вырезы под кокпитом'),
 ('keel_side.png','17 — светлая стойка с тёмными механическими полями'),
 ('motion_flight.png','Полётное положение'),('motion_middle.png','Промежуточное положение'),
 ('motion_folded.png','Верхние крылья внутрь, нижние вверх на 90°'),
 ('form_hold.png','Трюм с временно скрытыми створками'),
 ('form_top.png','Сверху'),('form_side.png','Сбоку'),('form_belly.png','Общий вид снизу')]


def triangles(o):
    return np.concatenate([np.array(g['corners'])[:,:,:3] for g in o['groups']])


def distance(points,ts):
    a,e,h=ts[:,0],ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]
    ee,hh,eh=(e*e).sum(1),(h*h).sum(1),(e*h).sum(1)
    det=ee*hh-eh*eh
    n=np.cross(e,h);n/=np.linalg.norm(n,axis=1)[:,None]
    result=[]
    for chunk in np.array_split(points,max(1,(len(points)+31)//32)):
        q=chunk[:,None,:]-a[None];qe,qh=(q*e).sum(2),(q*h).sum(2)
        v,w=(hh*qe-eh*qh)/det,(ee*qh-eh*qe)/det
        ds=np.where((v>=-1e-8)&(w>=-1e-8)&(v+w<=1+1e-8),(q*n).sum(2)**2,np.inf)
        for i,j in ((0,1),(1,2),(2,0)):
            edge=ts[:,j]-ts[:,i];delta=chunk[:,None,:]-ts[:,i][None]
            t=np.clip((delta*edge).sum(2)/(edge*edge).sum(1),0,1)
            ds=np.minimum(ds,((delta-t[:,:,None]*edge)**2).sum(2))
        result.extend(np.sqrt(ds.min(1)))
    return float(max(result))


def sample(ts):
    p=np.unique(np.concatenate([ts.reshape(-1,3),ts.mean(1)]),axis=0)
    if len(p)>800:p=p[np.random.default_rng(1317).choice(len(p),800,replace=False)]
    return p


def provenance():
    source=json.loads((u.base.OUT/'geometry.json').read_text(encoding='utf8'))
    data=json.loads((OUT/'geometry.json').read_text(encoding='utf8'))
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
    originals={o['name']:o for o in source['objects']};checks=[];exact=[]
    assert source['materials']==data['materials']
    for o in data['objects']:
        name=o['name'];old=originals[name];change=manifest['authored_changes'].get(name)
        if change is None:
            assert o==old,name;exact.append(name);continue
        if change['type']=='UV only':
            a,c=triangles(old),triangles(o)
            d=max(distance(sample(a),c),distance(sample(c),a))
            assert d<2e-6,(name,d)
            checks.append(dict(object=name,scope='UV only',maximum_sampled_surface_delta=d))
        if 'Native_BW_exhaust' in name:
            assert len(o['groups'])==len(old['groups'])
            for a,c in zip(o['groups'],old['groups']):
                assert a['material']==c['material'] and np.array_equal(np.array(a['corners'])[:,:,6:8],np.array(c['corners'])[:,:,6:8])
            checks.append(dict(object=name,scope='geometry only',corner_uv_and_materials_exact=True))
        if 'Short_B04_arch' in name:
            expected=triangles(old);x,y=expected[:,:,0].copy(),expected[:,:,1]
            t=np.clip((y-.27)/1.09,0,1)
            expected[:,:,0]=np.sign(x)*(1.67+(abs(x)-1.67)/(1-.30*t)*(1-.70*t))
            now=triangles(o);d=max(distance(sample(expected),now),distance(sample(now),expected))
            assert d<2e-6,(name,d)
            checks.append(dict(object=name,scope='bevel only; front grille UV only',maximum_extra_shape_delta=d))
        if 'Lower_compact_stepped_blade' in name:
            side=-1 if name.startswith('Port') else 1
            expected=[]
            for x,z in u.OUTLINE:
                expected.extend([[side*x,-4.99-.04*(x-1.47),z],[side*x,-5.29-.025*(x-1.47),z]])
            p=np.array(expected);oldp=triangles(old).reshape(-1,3);newp=triangles(o).reshape(-1,3)
            error_old=max(np.linalg.norm(oldp-v,axis=1).min() for v in p)
            error_new=max(np.linalg.norm(newp-v,axis=1).min() for v in p)
            assert error_old<2e-6 and error_new<2e-6,(name,error_old,error_new)
            checks.append(dict(object=name,scope='internal recesses only',exact_uv11_outline_max_delta=float(error_new)))
    report=dict(baseline=str(u.base.OUT/'geometry.json'),baseline_sha256=u.f.digest(u.base.OUT/'geometry.json'),
                palette_exact=True,exact_objects=exact,local_scope_checks=checks)
    u.b.dump(OUT/'scope_validation.json',report)
    return report


def main():
    scope=provenance();mesh_check.u=u;mesh_check.check()
    r.OUT=OUT;r.VIEWS=VIEWS;report=r.validate(position_decimals=None)
    motion=r.read('motion_validation.json');assembly=r.read('assembly_validation.json')
    assert motion['reopened'] and motion['sha256']==u.f.digest(OUT/'bw_pir_elite_b04_animated.blend')
    assert assembly['status']=='passed' and assembly['blend_sha256']==motion['sha256']
    assert assembly['geometry_sha256']==u.f.digest(OUT/'geometry.json')
    _,nodes=u.f.mesh.read_tree((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes())
    flight,_=u.f.audit.transforms(nodes,('Sc_extend wing',0));folded,_=u.f.audit.transforms(nodes,('Sc_extend wing',1))
    for file,name in u.f.component_map(nodes).items():
        if 'wingX' not in name:continue
        r0,t0=flight[file.lower()];r1,t1=folded[file.lower()];side=-1 if 'port' in name else 1
        assert np.allclose(r0,np.eye(3),atol=1e-6) and np.allclose(t0,0,atol=1e-6)
        if 'X01' in name:assert np.allclose(r1,np.eye(3),atol=1e-6) and np.allclose(t1,[-side*.85,0,0],atol=1e-6)
        else:assert (r1@np.array([side,0,0]))[1]>.999
    report.update(status='passed_offline_review',scope=scope,sampled_motion_poses=31,animation_deferred=False,
        limitations=['Artistic review pending','Final equipment HP, LOD, damage, SUR and baydoor animation remain outside this local review',
                     'Native cockpit shell untouched; the source cabin transition mesh is not a single welded hull'])
    r.dump('review_validation.json',report)
    figures=''.join(f'<figure><a href="{n}"><img loading="lazy" src="{n}"></a><figcaption>{caption}</figcaption></figure>' for n,caption in VIEWS)
    downloads=['bw_pir_elite_b04_animated.blend','bw_pir_elite_b04.blend','bw_pir_elite_b04_review_open.cmp',
               'bw_pir_elite_b04_animated.cmp','README.md','scope_validation.json','review_validation.json']
    links=''.join(f'<li><a href="{n}">{(OUT/n).as_posix()}</a></li>' for n in downloads)
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>B04 — UV/11, точечное ревью 17 пунктов</title><style>
body{{background:#20262b;color:#eee;font:17px/1.5 system-ui;max-width:1450px;margin:30px auto;padding:0 20px}}a{{color:#b8d9ec}}img{{width:100%;display:block}}figure{{margin:0;background:#2a3138}}figcaption{{padding:10px}}li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}@media(max-width:850px){{.grid{{display:block}}figure{{margin:15px 0}}}}</style>
<h1>B04 · локальные правки на исходной UV/11</h1>
<p>Нижним крыльям сохранён точный внешний контур UV/11, внутренние поля пересобраны. Нижний блок получил длинный клиновидный профиль. Стыки двигателей вписаны в корпус с сохранением исходной UV. Нос состыкован с площадкой кабины, арки сильнее скошены.</p>
<p>Для отмеченных поверхностей: panel128 снаружи, panel256 с механическими мотивами внутри. Решётки на передних скатах арок — только UV. Форма кабины, площадки оружия и анимация сохранены. Кадр 1 — полёт, 61 — сложено.</p>
<p>Офлайн-прототип для просмотра. Исходные файлы UV/11 сохранены. Выполнено {report['triangles']} треугольников; проверки сетки, площадок и 31 положения крыльев пройдены.</p>
<ul>{links}</ul><div class="grid">{figures}</div></html>''',encoding='utf8')
    print('UV13 review passed',report['triangles'],'triangles;',len(scope['exact_objects']),'exact source objects')


if __name__=='__main__':main()
