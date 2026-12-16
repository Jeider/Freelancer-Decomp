"""Offline export of the LF47/09 cargo slides. Preserve the /08 controls and damage."""
from pathlib import Path
import numpy as np
from li_freighter_lf47_09 import (NAME,DONOR,OUT,BLEND,RELEASE,ASSETS,ORIGINS,DOORS,TRAVEL,
    FRONT,AFT,SUFFIX,read,write,sha,prior)
import li_freighter_lf47_07_export as native
from li_freighter_lf47_07_export import mesh,extract,emit,build_ship,build_cap
import li_freighter_lf47_07_collision as collision

MODEL=ASSETS/(NAME+'.cmp')
REVIEW=RELEASE/(NAME+'_review_open.cmp')


def damage_path(owner):
    return ASSETS/(NAME+'_dmg_'+SUFFIX[owner]+'.3db')


def outline(owner):
    if owner not in DOORS:
        return native.outline(owner)
    sign=-1 if owner==DOORS[0] else 1
    x=.015*sign
    outer=1.77*sign
    points=[(x,3.671,FRONT),(outer,3.665,FRONT),(outer,5.13,AFT),(x,5.437,AFT)]
    lines=list(zip(points,points[1:]+points[:1]))
    for edge,y in ((.304,5.367),(1.231,5.058)):
        lines.append(((edge*sign,3.60,FRONT),(edge*sign,y,AFT)))
    return np.array(lines)-ORIGINS[owner]


def test(nodes,resources,levels,points,owner=None,animated=False):
    return native.check(nodes,resources,levels,points,owner,animated,OUT,ORIGINS,6)


def export():
    levels=read(RELEASE/'levels.json')
    data=read(OUT/'geometry.json')
    assert levels['sha256']==sha(BLEND)==read(OUT/'review.json')['sha256']
    assert read(OUT/'review.json')['geometry']==sha(OUT/'geometry.json')
    for path,digest in data['sources'].items():
        assert sha(Path(path))==digest
    controls=read(prior.RELEASE/'controls.json')
    points=controls['hardpoints']
    assert extract(prior.ASSETS/MODEL.name)['hardpoints']==points
    header,_=mesh.read_tree(DONOR.read_bytes())
    files={}
    for path in (MODEL,REVIEW):
        files[path]=build_ship(levels['ship'],points,path==MODEL,ORIGINS,
                               contour=outline,roof_travel=TRAVEL)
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
    manifest=dict(revision='LF47/09',sources=data['sources'],blend=sha(BLEND),
                  levels=sha(RELEASE/'levels.json'),caps={},ranges=native.RANGES)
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
        files_by_owner={v['owner']:k for k,v in resources.items() if k.endswith('.3db')}
        assert ctrl['components']=={k:v['owner'] for k,v in resources.items() if k.endswith('.3db')}
        expected=[dict(p,source_submodel=files_by_owner[p['owner']]) for p in points]
        assert ctrl['hardpoints']==expected and len(expected)==63
        report.update(hardpoints=len(expected),changed_positions=[])
        manifest['animated' if path==MODEL else 'review']=report
        if path==MODEL:
            ctrl['flight_placements']=controls['flight_placements']
            write(RELEASE/'controls.json',ctrl,2)
    write(RELEASE/'manifest.json',manifest,2)
    print('Verified offline',manifest['animated']['sha256'])


if __name__=='__main__':
    export()
    collision.build(RELEASE)
