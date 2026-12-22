"""Use the staged or installed native models for near and far D3D9 comparisons."""
import json
import struct
import sys
import numpy as np
from PIL import Image
from arch_release import FILES, OUT, STAGE, DATA, MAT, CRC, IRON, materials, lod_mesh, sha
from check_tekagi import basis

PROBE = OUT.parent.parent/'review/ku_tgk'


def prepare():
    report = json.loads((OUT/'export.json').read_text())
    root = DATA if (OUT/'installation.json').exists() else STAGE/'DATA'
    inputs = json.loads((PROBE/'inputs.json').read_text())
    camera = np.array(inputs['camera'])
    rot = basis(camera)@np.diag([1,1,-1])
    sun = -np.array([24046.5,200.,22099.])
    sun = sun/np.linalg.norm(sun)@rot
    cases = [('near','tekagi',0,0),('ruins','tekagi',0,21000),('rock','1b',2,31000),
             ('base','arch',2,31000),('palace','palace',0,31000)]
    with (PROBE/'distance.bin').open('wb') as out:
        def block(blob):
            out.write(struct.pack('<I',len(blob)))
            out.write(blob)
        f = camera[-1]
        out.write(struct.pack('<8fI',f/624,f/480,-48/624,160/480,*sun,0,9))
        for name,key,lod,dist in cases:
            path = root/FILES[key]
            assert sha(path.read_bytes())==report['files'][key]['model']
            maps = {**materials(path),**materials(MAT)}
            mesh = lod_mesh(path,lod)[0]
            if key=='arch':
                mesh = mesh[:-3]
            if key=='palace':
                mesh = mesh[6:]
            for state in (['on','off'] if dist else ['on']):
                block(('series_'+name+'_'+state+'.png').encode())
                out.write(struct.pack('<I',len(mesh)))
                for group in mesh:
                    # Batch atlas names do not opt into an asteroid object scope.
                    # At 31 km the standalone rocks keep the scaled coarse tier.
                    radius = dict(arch=5600.,**{'1b':3100.}).get(key,0.)
                    lod_scale = 8 if radius else 1
                    strength = 2.4 if radius or group['material']==CRC(IRON) else 0
                    style = [strength,4500*lod_scale,5850*lod_scale,radius*.1 if radius else 6,
                             3,0,radius,.136,0,1,0,0,300*lod_scale,350*lod_scale,500*lod_scale,2500*lod_scale]
                    out.write(struct.pack('<20f',*style,0,0,1.3,0))
                    block(maps[group['material']]['blob'])
                    block(b'')
                    v = group['corners'].astype(float)
                    if dist:
                        v[:,:,:3] = v[:,:,:3]@rot+[0,0,dist]
                    else:
                        v[:,:,:3] = (v[:,:,:3]+[3046.5,600.,-2401.]-camera[:3])@rot
                    v[:,:,3:6] = v[:,:,3:6]@rot
                    out.write(struct.pack('<I',len(v)))
                    out.write(v.astype('<f4').tobytes())


def measure():
    report = {}
    for key in ['ruins','rock','base','palace']:
        a,b = [np.asarray(Image.open(PROBE/f'series_{key}_{state}.png'),dtype=int)[:,:,:3] for state in ('on','off')]
        mask = (a!=a[0,0]).any(-1)
        assert np.array_equal(mask,(b!=b[0,0]).any(-1))
        diff = abs(a-b).max(-1)[mask]
        report[key] = dict(pixels=len(diff),changed=int((diff>0).sum()),strong=int((diff>8).sum()),
                           pct=round(100*float((diff>0).mean()),3))
    print(report)
    (OUT/'distance.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    if 'measure' in sys.argv:
        measure()
    else:
        prepare()
