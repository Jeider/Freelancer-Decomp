"""Final UV 03 flight export. The edited open model owns every hardpoint."""
from pathlib import Path
import numpy as np
import li_elite as mesh
import li_pir_elite_cmp as cmp
import li_pir_elite_verify as verify
import li_pir_elite_native as native
import li_pir_elite_sur as sur
from li_pir_elite_release import DAMAGE, ORIGINS, DONOR, SWITCH, NAME, cap_path, sha, read, extract, crc
from li_pir_elite_uv import OUT as UV, REVIEW, ASSETS, SHIP, PALETTE, HULL, write
from li_pir_elite_uv_export import groups, check_skin

OUT = UV.parent/'release_04'
STAGE = OUT/NAME
MODEL = STAGE/SHIP.name
EDIT = '514f55fb6e7bd5d18d8f74e8b2a4c3750e2f022afadf28e257197ef490a0f48c'
LIVE_MAT = Path('D:/Games/FL_MOD/DATA/SHIPS/LIBERTY/li_pir_playerships.mat')


def check_collision(data):
    # Rebuild the hull transforms in memory. Trail emitters have no hulls.
    sets, sections = sur.regions(data['ship'][0])
    ids, equipment = sur.equipment(sets,MODEL,REVIEW)
    hulls = sum(sets.values(),[])
    hulls.append(sur.shield(hulls))
    ids['Root'].add(crc('HpMount'))
    raw = sur.HEADER + sur.bc.chunk(crc('Root'),hulls,set.union(*ids.values()),True)
    for part in DAMAGE:
        local = [sur.bc.sur.make_hull(h.points-ORIGINS[part],h.hull_id) for h in sets[part]]
        raw += sur.bc.chunk(crc(part),local,ids[part])
    assert raw == SHIP.with_suffix('.sur').read_bytes()
    sur.check(raw)
    report = read(UV/'collision.json')
    assert report['sections']==sections and report['equipment']==equipment
    report['cmp'] = sha(MODEL)
    write(OUT/'collision.json',report)


def build():
    assert not MODEL.exists() and not (OUT/'installation.json').exists()
    STAGE.mkdir(parents=True,exist_ok=True)
    source = read(UV/'manifest.json')
    assert sha(REVIEW)==EDIT
    assert sha(SHIP)==source['animated']['sha256']
    assert sha(UV/'levels.json')==source['levels']
    assert sha(UV/'li_pir_elite_uv03.blend')==read(UV/'blender.json')['scene']
    assert sha(PALETTE)==source['source'][str(PALETTE)]
    for path in (DONOR,DONOR.with_suffix('.sur')):
        assert sha(path) in source['source'].values()
    manual = extract(REVIEW)
    hp = manual['hardpoints']
    previous = {h['name']:h for h in extract(SHIP)['hardpoints']}
    assert len(previous)==len(hp)==56
    changes = {}
    for h in hp:
        name = h['name']
        old = previous[name]
        assert h['kind']==old['kind']
        if old['tree']==h['tree'] and h['owner']==old['owner']:
            continue
        assert h['values']['Orientation']==old['values']['Orientation']
        changes[name] = dict(before=old,after=h)
    assert set(changes)=={'HpContrail01','HpContrail02','HpContrail03','HpContrail04'}
    write(OUT/'manual_controls.json',manual)
    write(OUT/'changed.json',changes)
    data = read(UV/'levels.json')
    review = dict(source['review'],sha256=EDIT)
    flat = verify.read_model(REVIEW,review,data['ship'],data['lines'],points=hp)
    data = read(UV/'levels.json')
    check_collision_source = read(UV/'collision.json')
    assert check_collision_source['cmp']==sha(SHIP)
    header,_ = mesh.read_tree(SHIP.read_bytes())
    animated = cmp.export(header,MODEL,groups(data['ship']),hp,data['lines'],True,HULL)
    assert animated['salt'] not in {source['animated']['salt'],review['salt']}
    controls = extract(MODEL)
    assert len(controls['hardpoints'])==56
    write(OUT/'controls.json',controls)
    check_collision(data)
    flight = verify.read_model(MODEL,animated,data['ship'],data['lines'],points=hp)
    scripts = verify.motion(flight,flat)
    old = extract(SHIP)
    for tree in ('Animation','Cmpnd'):
        def section(obj):
            node = next(n for n in obj['control_trees'] if n['name']==tree)
            if tree=='Cmpnd':
                return next(n for n in node['children'] if n['name']=='Cons')
            return node
        assert section(controls)==section(old)
    assets = {MODEL.name:sha(MODEL)}
    hull = SHIP.with_suffix('.sur')
    assert sha(hull)==source['sur']['sha256']
    assets[hull.name]=sha(hull)
    for part in DAMAGE:
        path = ASSETS/cap_path(part).name
        info = source['caps'][part]
        verify.read_model(path,info,data['caps'][part],part=part)
        collision = path.with_suffix('.sur')
        assert sha(collision)==info['sur_sha256']
        sur.check(collision.read_bytes())
        assets[path.name] = sha(path)
        assets[collision.name] = sha(collision)
    assert len(assets)==12
    damage = []
    for i,objects in enumerate(data['ship']):
        caps = {p:levels[i] for p,levels in data['caps'].items()}
        verify.check_damage(objects,caps,i)
        damage.append({p:check_skin(objects,caps[p],p) for p in DAMAGE})
    report = dict(name=NAME,review=review,animated=animated,manual=sha(OUT/'manual_controls.json'),
                  source={str(f):sha(f) for f in (DONOR,DONOR.with_suffix('.sur'),REVIEW,SHIP,
                          PALETTE,LIVE_MAT,UV/'levels.json',UV/'li_pir_elite_uv03.blend')},
                  levels=source['levels'],ranges=SWITCH,triangles=source['triangles'],wire=source['wire'],
                  caps=source['caps'],sur=source['sur'],assets=assets,external_mat=str(LIVE_MAT))
    write(OUT/'manifest.json',report)
    write(OUT/'verified.json',dict(ships=[sha(MODEL),EDIT],controls=len(hp),changed=list(changes),
          wire=report['wire'],levels=source['levels'],clips=scripts,states=96,damage=damage))
    write(OUT/'native.json',dict(review=native.check(REVIEW,False,OUT),
          animated=native.check(MODEL,True,OUT),dll=sha(native.DLL),probe=sha(native.PROBE)))
    print('Flight CMP',sha(MODEL),len(hp),list(changes),flush=True)


if __name__=='__main__':
    build()
