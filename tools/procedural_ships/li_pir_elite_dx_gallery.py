"""Generate the local review page with a WebGL copy of the checked assembly."""
from collections import defaultdict
import base64
import json
import sys
from pathlib import Path
import numpy as np

from li_pir_elite_dx import OUT as FIRST,sha

VERSION = next((v for v in (6,5,4,3,2) if f'--v{v}' in sys.argv),1)
OUT = FIRST.parent/f'dx37_dx38_{VERSION:02}'


def elite_regions(data,surface):
    # The detached parts have their own transforms. Their UVs remain
    # local to the same Liberty sheet in every pose.
    regions=defaultdict(list)
    anchors={tuple(p) for p in surface['elite_sill'][1]}
    for obj in data['objects']:
        label=obj['label']
        for mat,points in obj['faces']:
            if mat not in ('elite_256','elite_256LB'):
                continue
            p=np.array(points)
            if p[:,0].mean()<=0:
                continue
            uv=p[:,3:5]*1024
            if label=='Airframe' and all(tuple(v) in anchors for v in uv.round()):
                key='joint'
            elif label=='Airframe' and uv[:,1].max()<224:
                key='frieze'
            elif label=='Airframe' and mat=='elite_256LB' and uv[:,1].min()<440:
                key='pad'
            elif label=='Fin' and uv[:,0].min()>827:
                key='crest'
            elif label in ('Fixed root','Sliding panel') and mat=='elite_256LB':
                a,b,c=p[:3,:3]
                key='panels' if np.cross(b-a,c-a)[1]>0 else 'underside'
            else:
                continue
            regions[key].append(uv.round(2).tolist())
    assert len(regions['joint'])==11 and len(regions['frieze'])==4
    assert len(regions['crest'])==2
    if VERSION==6:
        assert len(regions['pad'])==2 and len(regions['panels'])==10
    else:
        assert len(regions['panels'])==8
    references=json.loads((FIRST.parent/'dx37_dx38_05'/'entry_reference.json').read_text())
    return dict(regions,**references)


def build():
    report=json.loads((OUT/'blender.json').read_text())
    assert report['reopened'] and not report['collisions'] and not report['loose']
    assert sha(OUT/'geometry.json')==report['geometry']
    scene=f'li_pir_elite_{VERSION:02}.blend'
    assert sha(OUT/scene)==report['sha256']
    assert len(report['renders'])=={1:16,2:18,3:22,4:26,5:26,6:31}[VERSION]
    if VERSION>=4:
        surface=json.loads((OUT/'surface.json').read_text())
        assert surface['geometry']==report['geometry'] and surface['scene']==report['sha256']
        assert surface['connected'] and surface['unmatched_edges']==0
    if VERSION>1:
        prev=f'{VERSION-1:02}'
        folder=FIRST.parent/('dx37_dx38_'+prev)
        before=json.loads((folder/'blender.json').read_text())
        assert before['sha256']==report['comparison']['scene']==sha(folder/f'li_pir_elite_{prev}.blend')
        for name,digest in before['renders'].items():
            assert sha(folder/(name+'.png'))==digest
        for name in report['renders'].keys()-before['renders'].keys():
            assert sha(OUT/(prev+'_'+name+'.png'))==report['comparison'][name]
    for name,digest in report['renders'].items():
        assert sha(OUT/(name+'.png'))==digest
    data=json.loads((OUT/'geometry.json').read_text())
    groups=defaultdict(list)
    for obj in data['objects']:
        for mat,points in obj['faces']:
            p=np.array(points)
            for i in range(1,len(p)-1):
                t=p[[0,i,i+1]]
                if t.shape[1]==5:
                    normal=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3])
                    normal/=np.linalg.norm(normal)
                    t=np.column_stack([t,[normal]*3])
                groups[obj['part'],mat].extend(t)
    images={info['image'] for info in data['materials'].values() if info['image']}
    textures={name:base64.b64encode((OUT/name).read_bytes()).decode('ascii') for name in sorted(images)}
    parts=[]
    buffer=[]
    for (name,mat),vertices in groups.items():
        parts.append([name,mat,len(buffer),len(vertices)])
        buffer.extend(vertices)
    assert len(buffer)==3*report['triangles']
    model=dict(materials=data['materials'],images=textures,parts=parts,
               revision=data.get('revision',1),span=report['bounds']['1'][0],
               hinge=data['hinge'],deck=data['deck'],
               vertices=base64.b64encode(np.array(buffer,'<f4').tobytes()).decode('ascii'))
    if VERSION>=5:
        model['regions']=elite_regions(data,surface)
    page=Path(__file__).with_name('li_pir_elite_dx.html').read_text('utf8')
    page=page.replace('/*MODEL*/null',json.dumps(model,separators=(',',':')))
    page=page.replace('{version}',f'{VERSION:02}').replace('{prev}',f'{VERSION-1:02}')
    page=page.replace('{triangles}',f"{report['triangles']:,}".replace(',',' '))
    for name,value in [('length',report['bounds']['1'][2]),('span',model['span']),('folded',report['bounds']['76'][0])]:
        page=page.replace('{'+name+'}',f'{value:.2f}'.replace('.',','))
    (OUT/'index.html').write_text(page,encoding='utf8')
    print(len(buffer)//3,'triangles in',len(parts),'material groups.',len(textures),'embedded maps.')


if __name__=='__main__':
    build()
