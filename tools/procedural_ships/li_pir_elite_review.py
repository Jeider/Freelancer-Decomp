"""Local release gallery. Geometry, including the 178 HUD lines, is checked against CMP."""
from collections import defaultdict
import sys
import base64
import json
from pathlib import Path
import numpy as np
from li_pir_elite_release import WORK,SHIP,SWITCH,DAMAGE,physical,sha,read


def geometry(data,vertices):
    parts=[]
    for i,objects in enumerate(data['ship']):
        groups=defaultdict(list)
        for label,lods in [('',data['ship']),*data['caps'].items()]:
            for o in lods[i]:
                for mat,t in o['faces']:
                    groups[o['part'],mat,bool(label)].extend(t)
        for (part,mat,cap),tri in groups.items():
            parts.append([part,mat,len(vertices),len(tri),i,physical(part),cap])
            vertices.extend(np.array(tri)[:,[0,1,2,6,7,3,4,5]].tolist())
    for name,lines in data['lines'].items():
        parts.append([name,'',len(vertices),len(lines)*2,-1,physical(name),False])
        for a,b in lines:
            vertices.extend([[*a,0,0,0,1,0],[*b,0,0,0,1,0]])
    return parts


def compare_uv():
    from li_pir_elite_uv import OUT,BASE,PALETTE,SHIP,REVIEW
    manifest=read(OUT/'manifest.json')
    report=read(OUT/'blender.json')
    verify=read(OUT/'verified.json')
    assert report['reopened'] and report['hp_checked']==56 and len(report['renders'])==18
    assert report['levels']==manifest['levels']==verify['levels']==sha(OUT/'levels.json')
    assert verify['ships']==[sha(SHIP),sha(REVIEW)]
    assert manifest['source'][str(PALETTE)]==sha(PALETTE)
    assert report['scene']==sha(OUT/'li_pir_elite_uv03.blend')
    for name,value in report['renders'].items():
        assert sha(OUT/(name+'.png'))==value
    data=read(OUT/'levels.json')
    assert report['old']==sha(BASE/'levels.json')
    old=read(BASE/'levels.json')
    assert report['renders'].keys()==report['previous'].keys()
    for name,digest in report['previous'].items():
        assert sha(OUT/'before'/(name+'.png'))==digest
    assert old['materials']==data['materials']
    images={}
    for m in data['materials'].values():
        if m['image']:
            path=OUT/m['image']
            images[path.name]=base64.b64encode(path.read_bytes()).decode('ascii')
    vertices=[]
    current=geometry(data,vertices)
    previous=geometry(old,vertices)
    model=dict(parts=current,previous=previous,images=images,materials=data['materials'],
               vertices=base64.b64encode(np.array(vertices,'<f4').tobytes()).decode('ascii'),
               span=15.39,hinge=.747,deck=1.49,damage=list(DAMAGE),ranges=SWITCH)
    html=Path(__file__).with_suffix('.html').read_text('utf8')
    (OUT/'index.html').write_text(html.replace('/*MODEL*/null',json.dumps(model,separators=(',',':'))),'utf8')


def build(pir_fit=False):
    report=read(WORK/'blender.json')
    native=read(WORK/'verified.json')
    assert native['ships'][0]==sha(SHIP)
    assert report['reopened'] and report['levels']==native['levels']==sha(WORK/'levels.json')
    assert len(report['renders'])==21
    for name,value in report['renders'].items():
        assert sha(WORK/(name+'.png'))==value
    data=read(WORK/'levels.json')
    mats=data['materials']
    images={}
    for m in mats.values():
        if m['image']:
            path=WORK/m['image']
            images[path.name]=base64.b64encode(path.read_bytes()).decode('ascii')
            m['image']=path.name
    vertices=[]
    parts=geometry(data,vertices)
    model=dict(materials=mats,images=images,vertices=base64.b64encode(np.array(vertices,'<f4').tobytes()).decode('ascii'),
               parts=parts,span=15.39,hinge=.747,deck=1.49,damage=list(DAMAGE),ranges=SWITCH)
    destination=WORK
    if pir_fit:
        from li_pir_elite_pir_fit import FIT,PIR,MAT,SAMPLE
        destination=FIT
        fit=read(FIT/'fit.json')
        preview=read(FIT/'blender.json')
        assert fit['pirate']==sha(PIR) and fit['liberty']==sha(MAT) and fit['sample']==sha(SAMPLE)
        assert preview['fit']==sha(FIT/'fit.json') and preview['reopened']
        assert preview['scene']==sha(FIT/'li_pir_elite_pir_fit.blend')
        assert fit['scene']==report['scene'] and fit['levels']==native['levels']
        assert len(preview['renders'])==27
        for name,value in preview['renders'].items():
            assert sha(FIT/(name+'.png'))==value
        for path,digest in fit['images'].items():
            assert sha(FIT/path)==digest
            images[path]=base64.b64encode((FIT/path).read_bytes()).decode('ascii')
        model['pirate']=fit['materials']
        model['baseline']=WORK.name
    html=Path(__file__).with_suffix('.html').read_text('utf8')
    (destination/'index.html').write_text(html.replace('/*MODEL*/null',json.dumps(model,separators=(',',':'))),'utf8')


if __name__=='__main__':
    if '--uv' in sys.argv:
        compare_uv()
    else:
        build('--pir-fit' in sys.argv)
