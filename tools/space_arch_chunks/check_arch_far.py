"""Compare D3D9 far-pass depth states at identical camera poses, with CW culling."""
import json
import struct
import sys
import numpy as np
from PIL import Image
from check_tekagi import OUT, DATA, BATCH, MAT, MODEL, native, materials, lod_mesh, basis, ORIGIN, pose, SOLARS


def cases():
    report = json.loads((OUT/'inputs.json').read_text())
    camera = np.array(report['camera'])
    _,r = native.mesh.read_tree(MAT.read_bytes())
    maps = {key.split('/')[-2].lower():n.blob for key,n in native.mesh.walk(r) if key.endswith('/MIPS')}
    old = pose(lod_mesh(BATCH)[0],[24046.5,200,22099],[0,0,0])
    table = {**materials(MAT),**materials(DATA/MODEL)}
    tech = [(g['corners'],maps['rock3c.tga'],maps['rock_detail.tga2']) for g in old]
    rows = [('pair',tech,21000,0)]
    for level in range(4):
        groups = pose(lod_mesh(DATA/MODEL,level)[0],ORIGIN,[0,-70,0])
        rows.append(('arch'+str(level),[(g['corners'],table[g['material']]['blob'],b'') for g in groups],31000,report['radius']))
    rot = basis(camera)@np.diag([1,1,-1])
    sun = -np.array([24046.5,200.,22099.])
    sun = sun/np.linalg.norm(sun)@rot
    with (OUT/'distance.bin').open('wb') as out:
        def block(blob):
            out.write(struct.pack('<I',len(blob)))
            out.write(blob)
        # 4x focal length to inspect the distant meshes at the same pixel scale.
        out.write(struct.pack('<8fI',5488/624,5488/480,0,-.4,*sun,0,len(rows)*2))
        for name,groups,distance,radius in rows:
            lod = 8 if radius else 1
            for z in ('on','off'):
                block(('far_'+name+'_'+z+'.png').encode())
                out.write(struct.pack('<I',len(groups)))
                for mesh,base,detail in groups:
                    style = [2.4,4500*lod,5850*lod,radius*.1 if radius else 6,3,0,radius,.136,0,1,0,0,
                             300*lod,350*lod,500*lod,2500*lod]
                    out.write(struct.pack('<20f',*style,bool(detail),0,1.3,0))
                    block(base)
                    block(detail)
                    v = mesh.copy()
                    v[:,:,:3] = mesh[:,:,:3]@rot+[0,0,distance]
                    v[:,:,3:6] = mesh[:,:,3:6]@rot
                    out.write(struct.pack('<I',len(v)))
                    out.write(v.astype('<f4').tobytes())


def measure():
    report = {}
    for key in ('pair','arch0','arch1','arch2','arch3'):
        a,b = [np.asarray(Image.open(OUT/f'far_{key}_{z}.png'),dtype=int)[:,:,:3] for z in ('on','off')]
        mask = (a!=a[0,0]).any(-1)
        diff = abs(a-b).max(-1)[mask]
        report[key] = dict(pixels=len(diff),changed=int((diff>0).sum()),strong=int((diff>8).sum()),
                           pct=round(100*float((diff>0).mean()),3))
    print(report)
    (OUT/'distance.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    if 'measure' in sys.argv:
        measure()
    else:
        cases()

