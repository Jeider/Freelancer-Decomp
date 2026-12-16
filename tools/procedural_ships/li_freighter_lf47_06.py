"""LF47/06, cosmetic side trim and solid panels on the verified /05 shell."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

from li_freighter_lf47_04 import MAT, audit, crc
from li_freighter_lf47_05 import (OUT as SOURCE, WORK, ART, L, C, D, F, sha,
    objects, plate, face, join, rectangle, Z)

OUT=SOURCE.parent/'lf47_06'
BLEND='li_pir_freighter_06.blend'
SHA='b713a80d0b6ec0bed56bfcb39234f38885f68e540ac5b09353b76456754aa15e'
GEOMETRY='bb6dde1dac70977e5c53b50096ab3fbf64e113df5c6e1b2f657b4d73907e809e'
ART.update({
    'rail panel':(D,303,855,818,904),
    'deck panel':(D,178,765,634,859),
    'keel panel':(D,280,373,754,466),
    'corner detail':(L,801,29,1000,209),
    'nose intake':(C+'D',548,30,648,246),
    'warning decal':('weaponplate2',154,154,870,870),
})


def inset(row,index,expected,role,turn=0):
    name,points=row['faces'][index]
    assert name==expected
    t=np.array(points)
    assert len(t)==4
    t[:,6:]=np.roll(rectangle(role),turn,axis=0)/1024
    row['faces'][index]=(ART[role][0],t.astype('<f4').tolist())


def side_trim(source):
    # Keep the outline against the casting. Give the red hexagon a solid
    # centre. Its front stays inside the original folded and flight widths.
    rows=source['faces']
    key=source['owner'],'R Fan lens'
    base=np.array(rows[0][1])
    objects[key].append((rows[0][0],base))
    def ring(index,x):
        p=np.array([rows[i][1][0][:3] for i in range(index,index+6)])
        p[:,0]=x
        return p
    inner=ring(1,4.11)
    bevel=ring(7,4.218)
    rim=ring(13,4.268)
    red=ring(19,4.268)
    red[:,1]=inner[:,1]*.683+inner[:,1].mean()*.317
    red[:,2]=inner[:,2]*.637+inner[:,2].mean()*.363
    panel=red.copy()
    panel[:,0]=4.247
    panel[:,1:]=red[:,1:]*.954+red[:,1:].mean(0)*.046
    join(key,inner,bevel,'blue')
    join(key,bevel,rim,'cream')
    join(key,rim,red,'race')
    join(key,red,panel,'cast')
    plate(key,panel,'graphite',Z)

    # Original artwork on a flat square face. The four tapered sides are
    # unwrapped in their own planes. Keep the centre aligned with the fan.
    key=source['owner'],'R Fan pylon'
    center=inner.mean(0)
    def square(x,span):
        return np.array([[x,center[1]+dy*span,center[2]+dz*span]
                         for dy,dz in [(1,-1),(1,1),(-1,1),(-1,-1)]])
    foot=square(4.227,.416)
    belt=square(4.263,.402)
    cap=square(4.45,.311)
    top=square(4.47,.294)
    plate(key,foot,'graphite',Z,True)
    join(key,foot,belt,'cast')
    join(key,belt,cap,['cream','indigo','graphite','indigo'])
    join(key,cap,top,'cream')
    face(key,top,'warning decal',rectangle('warning decal'))


def prepare():
    if (OUT/BLEND).exists():
        raise FileExistsError('Keep working Blender edits')
    assert sha(SOURCE/WORK)==SHA and sha(SOURCE/'geometry_05.json')==GEOMETRY
    doc=json.loads((SOURCE/'geometry_05.json').read_text())
    for path,digest in doc['sources'].items():
        assert sha(Path(path))==digest
    parts={o['label']:o for o in doc['objects']}
    hull=parts['Main pressure hull']
    for i in [71,87]:
        inset(hull,i,D,'rail panel')
    for i in [450,489,502,541]:
        inset(hull,i,F,'corner detail')
    inset(hull,213,F,'deck panel')
    inset(parts['Transverse belly'],333,F,'keel panel')
    inset(parts['Forecastle'],303,F+'W','nose intake',1)

    objects.clear()
    side_trim(parts['R Fan lens'])
    for side in ['R','L']:
        owner=parts[side+' Fan lens']['owner']
        for name in [' Fan lens',' Fan pylon']:
            faces=[]
            for material,coords in objects[parts['R Fan lens']['owner'],'R'+name]:
                p=coords.copy()
                if side=='L':
                    p=p[::-1].copy()
                    p[:,[0,3]]*=-1
                elif material=='weaponplate2':
                    # Preserve the lettering on both sides of the ship.
                    p[:,6]=1-p[:,6]
                faces.append((material,p.astype('<f4').tolist()))
            label=side+name
            parts[label]=dict(label=label,owner=owner,faces=faces)

    atlas='weaponplate2'
    info=audit.material_table([MAT])[crc(atlas)]
    png='reference/'+atlas+'.png'
    with Image.open(SOURCE.parent/'lf47_03'/png) as image:
        assert np.array_equal(np.asarray(image),np.asarray(info['image']))
    assert info['name']==atlas
    doc['materials'][atlas]=dict(library=MAT.name,image=png,
        texture=info['texture'],colour=info['colour'].tolist())
    doc.update(objects=list(parts.values()),source=SHA)
    assert set(doc['materials'])=={m for o in doc['objects'] for m,t in o['faces']}
    OUT.mkdir(exist_ok=True,parents=True)
    (OUT/'geometry_06.json').write_text(json.dumps(doc))
    print('LF47/06',len(parts),len(doc['materials']))


if __name__=='__main__':
    prepare()
