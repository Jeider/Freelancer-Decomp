"""Reproduce the Arch player's view from five silhouettes and inspect the native staged meshes."""
import json
import struct
import numpy as np
from scipy.spatial.transform import Rotation
from scipy import ndimage
from PIL import Image
from arch_crown import OUT, MODELS, DATA, STAGE, DETAIL, MAT, lod_mesh, materials, stone, sha

RELEASE = json.loads((OUT/'export.json').read_text())
# Rotate-view camera fitted to the Arch, 1A, 1B, 2A and 2B silhouette bounds.
CAMERA = [173.83,-4.47,.10,22054.86,1369.48,721.98,734.25]


def player():
    a,e,bank,z,f,u,v = CAMERA
    view = Rotation.from_euler('YXZ',[a,e,bank],degrees=True).as_matrix()
    arch = Rotation.from_euler('xyz',[0,-71,2],degrees=True).as_matrix()
    rot = arch.T@view@np.diag([1,1,-1])
    offset = np.array([(u-1276.5)*z/f,(735.5-v)*z/f,z])
    return rot,offset


def section(path,level,station):
    # Front-face raster coverage, no colour matching. Include only gaps
    # inside the projected silhouette below the two intentional arch arms.
    w,h = 620,570
    mask = np.zeros((h,w),bool)
    groups = lod_mesh(path,level)[0]
    groups = stone(groups,'arch')+station
    xyz = np.vstack([g['corners'][:,:,:3] for g in groups])
    rot,offset = player()
    v = xyz@rot+offset
    screen = [1276.5,735.5]+v[:,:,:2]*[CAMERA[4],-CAMERA[4]]/v[:,:,2:]
    for a,b,c in screen-[370.5,575.5]:
        d,e = b-a,c-a
        den = d[0]*e[1]-d[1]*e[0]
        if den>=0:
            continue
        lo = np.minimum(np.minimum(a,b),c)
        hi = np.maximum(np.maximum(a,b),c)
        x0,y0 = np.maximum(0,np.ceil(lo)).astype(int)
        x1,y1 = np.minimum([w,h],1+np.floor(hi)).astype(int)
        if x0>=x1 or y0>=y1:
            continue
        y,x = np.ogrid[y0:y1,x0:x1]
        s = (x-a[0])*e[1]-(y-a[1])*e[0]
        u = (y-a[1])*d[0]-(x-a[0])*d[1]
        mask[y0:y1,x0:x1] |= (s<=0)&(u<=0)&(s+u>=den)
    holes = ndimage.binary_fill_holes(mask)&~mask
    return int(holes[685-575:,:].sum())


def prepare():
    old = DATA/MODELS['arch']
    new = STAGE/'DATA'/MODELS['arch']
    rows = {}
    for label,path in [('before',old),('after',new)]:
        rows[label] = []
        for i in range(3):
            groups = lod_mesh(path,i)[0]
            station = [g for g in groups if g['part']==groups[-1]['part']]
            rows[label].append(section(path,i,station))
    print(rows)
    assert rows['before'][2]>150 and rows['after']==[0,0,0]
    (OUT/'coverage.json').write_text(json.dumps(dict(camera=CAMERA,pixels=rows),indent=2))
    shared = {**materials(MAT),**materials(DATA/'solar/solar_mat_dockable01.mat')}
    cases = [('joint','arch',2),('plate','1b',0),('peak','2a',0),('slope','1a',0),('close','1b',0)]
    with (OUT/'distance.bin').open('wb') as out:
        def block(blob):
            out.write(struct.pack('<I',len(blob)))
            out.write(blob)
        sun = np.array([-.62,.90,-.54])
        out.write(struct.pack('<8fI',1260/624,1260/480,0,0,*(sun/np.linalg.norm(sun)),0,len(cases)*2))
        for shot,key,lod in cases:
            for label,root in [('before',DATA),('after',STAGE/'DATA')]:
                path = root/MODELS[key]
                row = RELEASE[key]
                assert sha(path.read_bytes())==row[label]
                maps = {**shared,**materials(path)}
                groups = lod_mesh(path,lod)[0]
                block(f'{shot}_{label}.png'.encode())
                out.write(struct.pack('<I',len(groups)))
                for g in groups:
                    m = maps[g['material']]
                    rate = row['rates'].get(m['name'],0.) if label=='after' else 0
                    radius = dict(arch=5600,**{'1a':3450,'1b':3100,'2a':850})[key]
                    style = [2.4,36000,46800,radius*.1,3,0,radius,.136,0,1,0,0,2400,2800,4000,20000]
                    out.write(struct.pack('<20f',*style,float(rate>0),0,1.19,rate))
                    block(m['blob'])
                    block(DETAIL.read_bytes() if rate else b'')
                    v = g['corners'].copy()
                    if shot=='joint':
                        rot,offset = player()
                        xyz = v[:,:,:3]@rot+offset
                        # Magnify the central sockets while leaving eye rays unchanged.
                        xyz[:,:,:2] = (xyz[:,:,:2]*CAMERA[4]+xyz[:,:,2:]*[1276.5-717,791-735.5])*2.6/1260
                    else:
                        rot = Rotation.from_euler('YX',[24,-24],degrees=True).as_matrix()@np.diag([1,1,-1])
                        aim,dist = dict(plate=([400,-730,200],6060), peak=([0,5,0],1890),
                                        slope=([100,-1370,0],7050),close=([50,240,850],2480))[shot]
                        xyz = (v[:,:,:3]-aim)@rot+[0,0,dist]
                    v[:,:,:3] = xyz
                    v[:,:,3:6] = v[:,:,3:6]@rot
                    out.write(struct.pack('<I',len(v)))
                    out.write(v.astype('<f4').tobytes())


if __name__=='__main__':
    prepare()

