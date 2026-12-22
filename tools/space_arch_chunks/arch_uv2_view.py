"""D3D9 comparison of actual exported UVs, plus the 21 km cut through Tekagi."""
import json
import struct
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy import ndimage
from PIL import Image
from arch_crown_view import player,section,CAMERA
from arch_crown import materials
import check_tekagi
from arch_uv2 import OUT, MODELS, DATA, STAGE, GAME, DETAIL, MAT, OLD, lod_mesh, native, read_channels, sha

RELEASE = json.loads((OUT/'export.json').read_text())
CASES = [('joint','arch',2),('plate','1b',0),('peak','2a',0),('slope','1a',0),('close','1b',0)]
# Approximation from the player's 2553 x 1440 window. Eye relative to
# (21000,-400,24500). The route marker is not a measurement of ruin distance.
EYE = np.array([-13410.,1610.,5540.,-63.40,10.05,-.2,1370.])
OFFSET = np.array([3046.5,600.,-2401.])-EYE[:3]
ROT = check_tekagi.basis(EYE)@np.diag([1,1,-1])


def frustum():
    path = STAGE/'DATA'/MODELS['tekagi']
    nodes = native.mesh.walk(native.mesh.read_tree(path.read_bytes())[1])
    ref, = (n.blob for name,n in nodes if name.endswith('/VMeshRef'))
    x,y,z,radius = struct.unpack_from('<4f',ref,44)
    center = np.array([x,y,z])
    depth = ((OFFSET+center)@ROT)[2]
    plane = depth+radius+64.
    groups = lod_mesh(path,0)[0]
    points = np.vstack([g['corners'][:,:,:3] for g in groups]).reshape(-1,3)
    assert np.linalg.norm(points-center,axis=1).max()<=radius+.01
    assert np.linalg.norm(OFFSET)<20000
    ranges = []
    for part in (groups[:4],groups[4:]):
        v = (np.vstack([g['corners'][:,:,:3] for g in part])+OFFSET)@ROT
        ranges.append([float(v[:,:,2].min()),float(v[:,:,2].max())])
    assert ranges[0][1]<21000 and ranges[1][0]<21000<ranges[1][1]<plane
    return dict(camera=EYE.tolist(),origin_distance=float(np.linalg.norm(OFFSET)),ranges=ranges,
                center=center.tolist(),radius=radius,depth=float(depth),plane=float(plane))


def prepare():
    check_tekagi.OUT = OUT
    check_tekagi.detail_source()
    coverage = {}
    for label,root in [('before',DATA),('after',STAGE/'DATA')]:
        path = root/MODELS['arch']
        coverage[label] = []
        for i in range(3):
            groups = lod_mesh(path,i)[0]
            station = [g for g in groups if g['part']==groups[-1]['part']]
            coverage[label].append(section(path,i,station))
        assert coverage[label]==[0,0,0]
    clip = frustum()
    print(clip)
    (OUT/'coverage.json').write_text(json.dumps(dict(arch=coverage,tekagi=clip),indent=2))
    shared = {**materials(MAT),**materials(DATA/'solar/solar_mat_dockable01.mat')}
    cases = [(shot,key,lod,label,250000.) for shot,key,lod in CASES for label in ('before','after')]
    cases += [('clip','tekagi',0,label,z) for label,z in [('before',21000.),('after',clip['plane']),('reference',100000.)]]
    with (OUT/'distance.bin').open('wb') as out:
        def block(blob):
            out.write(struct.pack('<I',len(blob)))
            out.write(blob)
        sun = np.array([-.62,.90,-.54])
        out.write(struct.pack('<8fI',1260/624,1260/480,0,0,*(sun/np.linalg.norm(sun)),0,len(cases)))
        for shot,key,lod,label,far in cases:
            # Isolate the cut by drawing the same UV2 CMP in all three views.
            old = label=='before' and shot!='clip'
            path = (DATA if old else STAGE/'DATA')/MODELS[key]
            row = RELEASE[key]
            assert sha(path.read_bytes())==row['before' if old else 'after']
            maps = {**shared,**materials(path)}
            groups = lod_mesh(path,lod)[0]
            raw = [] if old else read_channels(path,row)[lod]
            block(f'{shot}_{label}.png'.encode())
            out.write(struct.pack('<fI',far,len(groups)))
            for i,g in enumerate(groups):
                m = maps[g['material']]
                rate = OLD['files'][key]['rates'].get(m['name'],0.) if old else 0
                if m['name'] in row['materials'].values():
                    rate = -1.
                radius = dict(arch=5600,tekagi=6165,**{'1a':3450,'1b':3100,'2a':850})[key]
                style = [2.4,36000,46800,radius*.1,3,0,radius,.136,0,1,0,0,2400,2800,4000,20000]
                out.write(struct.pack('<20f',*style,float(rate!=0),0,1.19,rate))
                block(m['blob'])
                block(DETAIL.read_bytes() if rate else b'')
                ch = raw[i]['corners'][:,:,8:] if i<len(raw) else g['corners'][:,:,6:8]
                v = np.concatenate([g['corners'],ch],axis=2).astype(float)
                if shot=='joint':
                    rot,offset = player()
                    xyz = v[:,:,:3]@rot+offset
                    xyz[:,:,:2] = (xyz[:,:,:2]*CAMERA[4]+xyz[:,:,2:]*[1276.5-717,791-735.5])*2.6/1260
                elif shot=='clip':
                    rot = ROT
                    xyz = (v[:,:,:3]+OFFSET)@rot
                    xyz[:,:,:2] = (xyz[:,:,:2]*EYE[6]+xyz[:,:,2:]*[1276.5-1355,737-735.5])*1.63/1260
                else:
                    rot = Rotation.from_euler('YX',[24,-24],degrees=True).as_matrix()@np.diag([1,1,-1])
                    aim,dist = dict(plate=([400,-730,200],6060), peak=([0,5,0],1890),
                                    slope=([100,-1370,0],7050),close=([50,240,850],2480))[shot]
                    xyz = (v[:,:,:3]-aim)@rot+[0,0,dist]
                v[:,:,:3] = xyz
                v[:,:,3:6] = v[:,:,3:6]@rot
                out.write(struct.pack('<I',len(v)))
                out.write(v.astype('<f4').tobytes())


def measure():
    def read(name):
        return np.asarray(Image.open(OUT/(name+'.png')).convert('RGB'),dtype=int)
    def mask(im):
        return (im!=[18,25,37]).any(2)
    result = {}
    for shot,key,lod in CASES:
        a,b = read(shot+'_before'),read(shot+'_after')
        pixels = mask(a)
        assert np.array_equal(pixels,mask(b)),shot
        change = np.abs(a-b).max(2)[pixels]
        assert change.max()>0
        holes = ndimage.binary_fill_holes(pixels)&~pixels
        if shot=='joint':
            assert not holes[205:].any()
        result[shot] = dict(pixels=len(change),changed=int((change>0).sum()),
                            peak=int(change.max()),gaps=int(holes.sum()))
    a,b,ref = [mask(read('clip_'+mode)) for mode in ('before','after','reference')]
    restored = int((b&~a).sum())
    assert restored>5000 and not (a&~b).any()
    assert np.array_equal(b,ref)
    result['clip'] = dict(restored=restored,old=int(a.sum()),new=int(b.sum()),missing=int((ref&~b).sum()))
    result['files'] = {p.name:sha(p.read_bytes()) for p in OUT.glob('*.png')}
    result['export'] = sha((OUT/'export.json').read_bytes())
    result['shader'] = sha((GAME/'DATA_EXTRA/SHADERS/surface_material.hlsl').read_bytes())
    (OUT/'gpu.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!='files'})


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:
        prepare()
    elif sys.argv[1:]==['measure']:
        measure()
    else:
        raise SystemExit('Specify prepare or measure')

