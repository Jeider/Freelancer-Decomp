"""Sample the motion from the written LF47/09 CMP and verify the whole release."""
from pathlib import Path
import numpy as np
from li_freighter_lf47_09_export import (MODEL,REVIEW,RELEASE,prior,damage_path,extract,test,sha,
    mesh,read,write,TRAVEL,DOORS)
from li_freighter_lf47_07_verify import world,pose,closed,culled,verify_hulls,audit,intersections
from li_freighter_lf47_08_verify import check_aperture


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
    previous=read(prior.RELEASE/'controls.json')['hardpoints']
    for a,b in zip(points,previous,strict=True):
        assert a==dict(b,source_submodel=a['source_submodel'])
    for path,key in ((MODEL,'animated'),(REVIEW,'review')):
        report=manifest[key]
        assert report['sha256']==sha(path)
        nodes=mesh.read_tree(path.read_bytes())[1]
        info=test(nodes,report['resources'],data['ship'],points,animated=path==MODEL)
        assert info['counts']==report['counts']
    model=manifest['animated']
    result=dict(cmp=sha(MODEL),sur=manifest['sur']['sha256'],levels=[],caps={},motion={})
    mats=audit.material_table([prior.SHIP])
    cap_mats=audit.material_table([prior.CAP])
    missing=set()
    nodes=mesh.read_tree(MODEL.read_bytes())[1]
    shut=pose(nodes,True,False)
    opened=pose(nodes,True,True)
    for k in shut:
        assert np.array_equal(opened[k][0],shut[k][0])
        delta=opened[k][1]-shut[k][1]
        if k.startswith('baydoor'):
            sign=-1 if k==DOORS[0].lower() else 1
            assert np.allclose(delta,[sign*TRAVEL,0,0],atol=1e-6)
            result['motion'][k]=delta.tolist()
        else:
            assert np.array_equal(delta,np.zeros(3))
    assert len(result['motion'])==2 and all(j['kind']!='rev' for j in model['joints'])
    for i in range(3):
        at_rest=world(nodes,model,i,shut)
        raised=world(nodes,model,i,opened)
        leaf=np.concatenate([g['corners'] for g in raised if g['owner'] in DOORS])
        assert np.abs(leaf[:,:,0]).min()>1.19
        assert np.abs(leaf[:,:,0]).max()<3.08
        # Probe both sides of the fine seam independently of the broad floor grid.
        t=np.concatenate([g['corners'] for g in at_rest if g['owner'] in DOORS])
        for z in np.linspace(-5.30,1.30,31):
            for x in (-.013,-.006,0.,.006,.013):
                low,high=intersections([dict(groups=[dict(corners=t)])],1,[x,z])
                assert high>3.25
        result['levels'].append(dict(lod=i,closed=check_aperture(at_rest,False),
                                     open=check_aperture(raised,True),seam_samples=155))
        print('Native',result['levels'][-1],flush=True)
        missing.update(cap_mats[g['material']]['name'] for g in at_rest if g['material'] not in mats)
        if i==0:
            culled(raised,{**cap_mats,**mats},'native_open',[.45,1.35,.32],[0,3.8,-2.],5.05,820,RELEASE)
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
    print('QA slides',result['motion'],'material dependencies',result['missing'])
    write(RELEASE/'checks.json',result,2)


if __name__=='__main__':
    verify()
