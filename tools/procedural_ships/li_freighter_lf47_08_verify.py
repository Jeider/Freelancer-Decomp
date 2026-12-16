"""Validate the finished LF47/08 in native coordinates, including its vertical cargo path."""
from pathlib import Path
import numpy as np
from li_freighter_lf47_08_export import (MODEL,REVIEW,RELEASE,prior,damage_path,extract,test,sha,
    mesh,read,write)
from li_freighter_lf47_07_verify import world,pose,closed,culled,verify_hulls,audit,intersections


def check_aperture(groups,opened):
    corners=np.concatenate([g['corners'] for g in groups])
    heights=[]
    for x in np.linspace(-.9,.9,9):
        for z in np.linspace(-3.78,.44,17):
            low,y=intersections([dict(groups=[dict(corners=corners)])],1,[x,z])
            heights.append(y)
    if opened:
        assert min(heights)>1.15 and max(heights)<1.50
    else:
        assert min(heights)>3.4
    return dict(count=len(heights),minimum=min(heights),maximum=max(heights))


def verify():
    manifest=read(RELEASE/'manifest.json')
    working=read(RELEASE/'working.json')
    assert sha(Path(working['path']))==working['sha256']
    assert sha(MODEL)==working['cmp']==manifest['animated']['sha256']
    assert sha(MODEL.with_suffix('.sur'))==manifest['sur']['sha256']
    verify_hulls(MODEL.with_suffix('.sur').read_bytes())
    for path,digest in manifest['sources'].items():
        assert sha(Path(path))==digest
    data=read(RELEASE/'levels.json')
    assert sha(RELEASE/'levels.json')==manifest['levels']
    points=read(RELEASE/'controls.json')['hardpoints']
    assert extract(MODEL)['hardpoints']==points
    for path,key in ((MODEL,'animated'),(REVIEW,'review')):
        report=manifest[key]
        assert report['sha256']==sha(path)
        nodes=mesh.read_tree(path.read_bytes())[1]
        info=test(nodes,report['resources'],data['ship'],points,animated=path==MODEL)
        assert info['counts']==report['counts']
    model=manifest['animated']
    result=dict(cmp=sha(MODEL),sur=manifest['sur']['sha256'],levels=[],caps={})
    mats=audit.material_table([prior.SHIP])
    cap_mats=audit.material_table([prior.CAP])
    missing=set()
    nodes=mesh.read_tree(MODEL.read_bytes())[1]
    shut=pose(nodes,True,False)
    opened=pose(nodes,True,True)
    for k in shut:
        same=all(np.array_equal(a,b) for a,b in zip(shut[k],opened[k]))
        assert same==(not k.startswith('baydoor'))
    for i in range(3):
        at_rest=world(nodes,model,i,shut)
        raised=world(nodes,model,i,opened)
        result['levels'].append(dict(lod=i,closed=check_aperture(at_rest,False),
                                     open=check_aperture(raised,True)))
        print('Native',result['levels'][-1],flush=True)
        missing.update(cap_mats[g['material']]['name'] for g in at_rest if g['material'] not in mats)
        if i==0:
            culled(raised,{**cap_mats,**mats},'native_open',[1,.74,.56],[0,5.75,-1.84],6.9,860,RELEASE)
    previous=read(prior.RELEASE/'levels.json')
    assert data['caps']==previous['caps']
    for owner,report in manifest['caps'].items():
        p=damage_path(owner)
        assert sha(p)==report['sha256'] and sha(p.with_suffix('.sur'))==report['sur_sha256']
        verify_hulls(p.with_suffix('.sur').read_bytes())
        ns=mesh.read_tree(p.read_bytes())[1]
        test(ns,report['resources'],data['caps'][owner],points,owner)
        result['caps'][owner]=[closed(world(ns,report,i,shut)) for i in (0,1)]
        assert all(mesh.crc(mat) in mats for mat in report['materials'])
    result['missing']=sorted(missing)
    assert result['missing']==read(prior.RELEASE/'checks.json')['missing']
    print('QA caps, MAT and HP OK',result['missing'])
    write(RELEASE/'checks.json',result,2)


if __name__=='__main__':
    verify()
