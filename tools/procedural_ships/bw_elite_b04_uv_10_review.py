"""Review the reopened B04 UV/10 and its native four-wing animation."""
import json
import numpy as np
import bw_elite_b04_uv_10 as u
import bw_elite_b04_uv_10_check as check
import bw_elite_b04_03_review as r
OUT=u.OUT;f=u.f


def main():
    check.check()
    r.OUT=OUT;report=r.validate(position_decimals=None)
    data=r.read('geometry.json');motion=r.read('motion_validation.json')
    assert motion['reopened'] and f.digest(OUT/'bw_pir_elite_b04_animated.blend')==motion['sha256']
    assembly=r.read('assembly_validation.json')
    assert assembly['status']=='passed' and assembly['blend_sha256']==motion['sha256']
    assert assembly['geometry_sha256']==f.digest(OUT/'geometry.json')
    certified={(c['phase'],c['wing'],c['other'],c['pairs']) for c in assembly['root_entry_contacts']}
    unexpected=[c for c in motion['contacts'] if (c['phase'],c['wing'],c['other'],c['pairs']) not in certified]
    assert not unexpected,unexpected[:10]
    attached={w:len({c['phase'] for c in motion['contacts'] if c['wing']==w}) for w in {c['wing'] for c in motion['contacts']}}
    assert len(attached)==4 and all(n==31 for n in attached.values()),attached
    old=json.loads((u.prev.OUT/'geometry.json').read_text(encoding='utf8'))
    immutable={o['name']:o for o in old['objects'] if o['category'] in ('Immutable original cabin','Native rig helpers') or 'wingX01' in o['owner']}
    for o in data['objects']:
        if o['name'] in immutable:assert o==immutable[o['name']]
    _,nodes=f.mesh.read_tree((OUT/'bw_pir_elite_b04_animated.cmp').read_bytes())
    names=f.component_map(nodes);flight,_=f.audit.transforms(nodes,('Sc_extend wing',0));folded,_=f.audit.transforms(nodes,('Sc_extend wing',1));zero,_=f.audit.transforms(nodes)
    proof=[]
    for file,name in names.items():
        if 'wingX' not in name:continue
        r0,t0=flight[file.lower()];r1,t1=folded[file.lower()];rz,tz=zero[file.lower()]
        assert np.allclose(r0,np.eye(3),atol=1e-6) and np.allclose(t0,0,atol=1e-6)
        assert np.allclose(r1,rz,atol=1e-6) and np.allclose(t1,tz,atol=1e-6)
        side=-1 if 'port' in name else 1
        if 'X01' in name:assert np.allclose(t1,[-side*.85,0,0],atol=1e-6)
        else:assert (r1@np.array([side,0,0]))[1]>.999
        proof.append(dict(part=name,folded_rotation=r1.tolist(),folded_translation=t1.tolist()))
    pads=r.read('mesh_and_pad_checks.json')['pads']
    report.update(status='passed_for_uv_10_animated_prototype',animation_deferred=False,zero_uv_area=0,native_cabin_exact=True,
        upper_wing_blades_and_uv_exact=True,wing_motion=proof,folded_native_zero_pose=True,sampled_motion_poses=31,
        intentional_root_engagement=attached,unexpected_contacts=0,square_pads=len(pads),samples_per_pad=81,
        lower_arch_bridge_probes=len(assembly['lower_bridge_upward_surface_probes']),root_entry_audit='assembly_validation.json',
        minimum_pad_opposite_shell_clearance=min(p['sampled_opposite_clearance_min'] for p in pads),
        limitations=['Offline visual prototype; user review pending','Hardpoints remain provisional; weapon clearance not certified','Baydoor animation, damage, LODs and SUR remain later stages'])
    r.dump('review_validation.json',report)
    views=[('form_front_34.png','Общий вид спереди'),('form_rear_34.png','Общий вид сзади'),
        ('arch_side.png','Нижний переход у кабины и бок арки'),('lower_structure.png','Нос нижнего основания'),
        ('rear_roof.png','Утопленные кормовые поля и свободные решётки'),('keel_side.png','Стойка и боковая площадка'),
        ('upper_wing_under.png','Верхнее крыло снизу'),('lower_wing_under.png','Нижнее крыло снизу'),
        ('underside.png','Днище'),('front_root_close.png','Стык с кабиной сверху'),
        ('form_top.png','Вид сверху'),('form_side.png','Профиль'),('form_rear.png','Вид сзади'),
        ('form_hold.png','Трюм, створки скрыты'),('motion_flight.png','Полёт'),
        ('motion_middle.png','Промежуточное положение'),('motion_folded.png','Сложенные крылья')]
    figs=''.join(f'<figure><a href="{n}"><img loading="lazy" src="{n}"></a><figcaption>{c}</figcaption></figure>' for n,c in views)
    links=''.join(f'<li><a href="{(OUT/n).as_posix()}">{(OUT/n).as_posix()}</a></li>' for n in ['bw_pir_elite_b04_animated.blend','bw_pir_elite_b04_animated.cmp','bw_pir_elite_b04_review_open.cmp','b04_review_palette.mat','README.md','review_validation.json'])
    (OUT/'index.html').write_text(f'''<!doctype html><html lang="ru"><meta charset="utf-8"><title>BW ELITE UV/10</title>
<style>body{{background:#20262b;color:#eee;font:17px system-ui;max-width:1400px;margin:30px auto;padding:0 20px}}a{{color:#adcfff}}img{{width:100%}}figure{{margin:24px 0}}li{{overflow-wrap:anywhere}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}@media(max-width:800px){{.grid{{display:block}}}}</style>
<h1>BW ELITE — UV/10</h1><p>Боковые «стрелки» удалены, пилоны возвращены на корпус. Снизу арки соединены с центральным корпусом скосами. Нижняя гондола немного приплюснута и получила вытянутый клиновидный нос с боковыми выемками. Нижние крылья используют острый ступенчатый контур верхних.</p>
<p>Кормовые верхние площадки заменены настоящими углублениями. Исправлены UV боковых посадочных участков. Нижние крылья поворачиваются вверх на 90°, верхние втягиваются на 0.85 строго поперёк корпуса, без подъёма и продольного сдвига. Исходная кабина и верхние крылья сохранены.</p>
<p>В animated.blend: 1 — полёт, 61 — сложено, 141 — полёт. CMP использует внешние MAT, см. README. Офлайн-прототип для проверки внешнего вида.</p>
<ul>{links}</ul><div class="grid">{figs}</div></html>''',encoding='utf8')
    print(json.dumps({'status':report['status'],'triangles':report['triangles'],'pad_clearance':report['minimum_pad_opposite_shell_clearance']}))

if __name__=='__main__':main()
