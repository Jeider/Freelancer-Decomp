"""Offline release for the LF47/08 upper cargo hatch."""
from pathlib import Path
import numpy as np
from li_freighter_lf47_08 import (NAME,DONOR,OUT,BLEND,RELEASE,ASSETS,ORIGINS,DOORS,ANGLE,
    FRONT,AFT,SUFFIX,read,write,sha,prior)
import li_freighter_lf47_07_export as prev
import li_freighter_lf47_07_collision as collision
from li_freighter_lf47_07_export import mesh,extract,emit,build_ship,build_cap,check

MODEL=ASSETS/(NAME+'.cmp')
REVIEW=RELEASE/(NAME+'_review_open.cmp')


def damage_path(owner):
    return ASSETS/(NAME+'_dmg_'+SUFFIX[owner]+'.3db')


def controls():
    previous=extract(prev.MODEL)['hardpoints']
    assert previous==read(prior.RELEASE/'controls.json')['hardpoints']
    positions={'HpBayDoor01':[0,2.38,-1.92],'HpBayDoor02':[0,6.52,-1.92]}
    for hp in previous:
        if hp['name'] in positions:
            assert hp['owner']=='Root'
            xyz=np.array(positions[hp['name']],'<f4')
            hp['values']['Position']=xyz.tolist()
            for field in hp['tree']['children']:
                if field['name']=='Position':
                    field['hex']=xyz.tobytes().hex()
    return previous,positions


def outline(owner):
    if owner not in DOORS:
        return prev.outline(owner)
    if owner==DOORS[0]:
        corners=[(-1.54,3.504,FRONT),(1.54,3.504,FRONT),(1.54,4.735,AFT),(-1.54,4.735,AFT)]
        lines=list(zip(corners,corners[1:]+corners[:1]))
    else:
        lines=[]
        for x in (-1.535,0,1.535):
            a=(x,3.67,FRONT)
            b=(x,5.43 if x==0 else 5.13,AFT)
            lines.extend([((x,3.504,FRONT),a),(a,b),(b,(x,4.735,AFT))])
    return np.array(lines)-ORIGINS[owner]


def test(nodes,resources,levels,points,owner=None,animated=False):
    return check(nodes,resources,levels,points,owner,animated,OUT,ORIGINS,5)


def export():
    levels=read(RELEASE/'levels.json')
    data=read(OUT/'geometry.json')
    assert levels['sha256']==sha(BLEND)==read(OUT/'review.json')['sha256']
    assert read(OUT/'review.json')['geometry']==sha(OUT/'geometry.json')
    for path,digest in data['sources'].items():
        assert sha(Path(path))==digest
    points,positions=controls()
    header,_=mesh.read_tree(DONOR.read_bytes())
    files={MODEL:build_ship(levels['ship'],points,True,ORIGINS,ANGLE,outline),
           REVIEW:build_ship(levels['ship'],points,False,ORIGINS,ANGLE,outline)}
    owners={}
    for owner,lods in levels['caps'].items():
        path=damage_path(owner)
        owners[path]=owner
        files[path]=build_cap(owner,lods,points)
    if any(p.exists() for p in files) or (RELEASE/'manifest.json').exists():
        raise FileExistsError('Keep issued exports and check for manual changes')
    for path,(root,salt,resources) in files.items():
        assert all(salt in k for k in resources)
        owner=owners.get(path)
        lods=levels['caps'][owner] if owner else levels['ship']
        nodes=mesh.read_tree(mesh.write_tree(header,[root]))[1]
        print('Checked',path.name,test(nodes,resources,lods,points,owner,path==MODEL)['counts'])
    ASSETS.mkdir(exist_ok=True)
    manifest=dict(revision='LF47/08',sources=data['sources'],blend=sha(BLEND),
                  levels=sha(RELEASE/'levels.json'),caps={},ranges=prev.RANGES)
    baseline={p['name']:p for p in extract(prev.MODEL)['hardpoints']}
    for path,(root,salt,resources) in files.items():
        owner=owners.get(path)
        lods=levels['caps'][owner] if owner else levels['ship']
        report=emit(path,header,root,salt,resources)
        nodes=mesh.read_tree(path.read_bytes())[1]
        report.update(test(nodes,resources,lods,points,owner,path==MODEL))
        if owner:
            manifest['caps'][owner]=report
            continue
        ctrl=extract(path)
        assert ctrl['components']=={k:v['owner'] for k,v in resources.items() if k.endswith('.3db')}
        loaded={h['name']:h for h in ctrl['hardpoints']}
        assert len(loaded)==len(ctrl['hardpoints'])==len(points)==63
        changed=[]
        for point in points:
            name=point['name']
            actual=loaded[name]
            assert actual['tree']==point['tree']
            old=baseline[name]
            if old['tree']!=actual['tree']:
                changed.append(name)
            assert all(old[field]==actual[field] for field in ('owner','kind'))
            for field,val in old['values'].items():
                if field!='Position':
                    assert actual['values'][field]==val
        assert sorted(changed)==sorted(positions)
        report.update(hardpoints=len(loaded),changed_positions=changed)
        manifest['animated' if path==MODEL else 'review']=report
        if path==MODEL:
            ctrl['flight_placements']=dict(read(prior.RELEASE/'controls.json')['flight_placements'],**positions)
            write(RELEASE/'controls.json',ctrl,2)
    write(RELEASE/'manifest.json',manifest,2)
    print('Verified offline',manifest['animated']['sha256'])


if __name__=='__main__':
    import sys
    if '--sur' not in sys.argv:
        export()
    collision.build(RELEASE)
