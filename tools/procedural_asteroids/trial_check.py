"""Audit the written 3DB silhouettes, shape-bearing edges and unmodified SUR hulls."""
from pathlib import Path
import numpy as np
from numpy.linalg import norm
import csv
import json
import struct
import sys
import retail_plan as plan
from trial_shapes import OUT,WORK,VIEW,MODELS,REVISED,FIELDS,retail,source_work
from trial_export import DEST,sha,read

sys.path.insert(0,str(plan.ROOT/'tools/tradelane'))
from docking_surface import parts


def collision(path):
    # Read each convex leaf, not the broad phase wrapper.
    [(part,chunks)] = parts(path.read_bytes())
    assert part==0
    data = dict(chunks)[b'surf']
    stack = [struct.unpack_from('<I',data,32)[0]]
    triangles = []
    while stack:
        at = stack.pop()
        right,ledge = struct.unpack_from('<ii',data,at)
        if right:
            stack.extend((at+28,at+right))
            continue
        row = at+ledge
        start,client,flags,count,_ = struct.unpack_from('<iIIHH',data,row)
        assert not client and flags&255==4
        for i in range(count):
            face = []
            for j in range(3):
                vertex, = struct.unpack_from('<H',data,row+20+i*16+4*j)
                face.append(struct.unpack_from('<3f',data,row+start+16*vertex))
            triangles.append(face)
    return np.array(triangles)


def depth(triangles,radius,side=192):
    # Orthographic first intersection from +Z. One scale for all three surfaces.
    zbuf = np.full((side,side),-np.inf)
    scale = side*.48/radius
    projected = triangles.copy()
    projected[:,:,:2] = projected[:,:,:2]*scale+side/2
    for a,b,c in projected:
        x0,y0 = np.floor(np.minimum.reduce((a,b,c))[:2]).astype(int)
        x1,y1 = np.ceil(np.maximum.reduce((a,b,c))[:2]).astype(int)
        u,v = b-a,c-a
        det = u[0]*v[1]-u[1]*v[0]
        if abs(det)<.00001:
            continue
        x,y = np.ogrid[x0:x1,y0:y1]
        k = ((x+.5-a[0])*v[1]-(y+.5-a[1])*v[0])/det
        m = ((y+.5-a[1])*u[0]-(x+.5-a[0])*u[1])/det
        z = a[2]+k*u[2]+m*v[2]
        piece = zbuf[x0:x1,y0:y1]
        np.maximum(piece,z,out=piece,where=(k>=0)&(m>=0)&(k+m<=1))
    return zbuf


def measure(key):
    source = retail(key)
    file = DEST/source.name
    before,faces,_ = plan.mesh(source)
    points,f,info = plan.mesh(file)
    hull = collision(source.with_suffix('.sur'))
    surfaces = [before[faces],points[f],hull]
    radius = max(norm(p,axis=2).max() for p in surfaces)
    views = [VIEW,np.eye(3),np.roll(np.eye(3),1,axis=0),np.roll(np.eye(3),2,axis=0)]
    deltas = [[],[]]
    overlap = [[],[]]
    for view in views+[-m for m in views]:
        images = [depth(t@view.T,radius) for t in surfaces]
        sur = np.isfinite(images[2])
        for i in range(2):
            rock = np.isfinite(images[i])
            shared = rock & sur
            deltas[i].extend(images[2][shared]-images[i][shared])
            overlap[i].append(shared.sum()/(rock | sur).sum())
    a,b,c = points[f].transpose(1,0,2)
    normals = np.cross(b-a,c-a)
    normals /= norm(normals,axis=1)[:,None]
    pairs = {(x,y):i for i,face in enumerate(f) for x,y in zip(face,np.roll(face,-1))}
    angles = np.degrees(np.arccos(np.clip([normals[i]@normals[pairs[b,a]]
                                           for (a,b),i in pairs.items() if a<b],-1,1)))
    assert len(angles)*2==f.size
    assert np.allclose(points.min(0),before.min(0)) and np.allclose(points.max(0),before.max(0))
    header,material,v,idx = read(file)
    assert header[4]==0x252 and np.all(np.isfinite(v)) and (idx>=0).all() and (idx<len(v)).all()
    assert abs(norm(v[idx,3:6],axis=2)-1).max()<.0001
    result = dict(name=source.stem,triangles=info['tri'],edges=len(angles),
                  flat=int((angles<.1).sum()),median_angle=round(float(np.median(angles)),2))
    for i,tag in enumerate(('before','trial')):
        result[tag+'_iou_min'] = round(float(min(overlap[i])),4)
        result[tag+'_p95_depth_m'] = round(float(np.percentile(np.abs(deltas[i]),95)),2)
        result[tag+'_early_gt5m_percent'] = round(float(np.mean(np.array(deltas[i])>5)*100),2)
    print(*result.values())
    return result


def main():
    report = json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    for row in report['models']:
        assert row['sha256']==sha(DEST/(row['name']+'.3db'))
    if REVISED or FIELDS:
        from trial_quarry import PATCHES
    for key in MODELS:
        if not (REVISED or FIELDS) or not key.startswith('minedout_'):
            continue
        primary,secondary,front_lines,side_lines = PATCHES[key.split('_')[-1]]
        data = np.load(source_work(key)/(key+'_low.npz'))
        _,_,v,f = read(DEST/retail(key).name)
        uv = v[f,6:8]
        assert np.allclose(uv,data['uv'])
        cut = data['source_faces']
        crust = uv[~np.isin(cut,primary+secondary)]
        assert crust[:,:,1].min()>.44 and crust[:,:,1].max()<1
        for group,tracks in [(primary,front_lines),(secondary,side_lines)]:
            if not group:
                continue
            patch = uv[np.isin(cut,group)]
            assert patch[:,:,1].max()<.38
            for u in tracks:
                # The bottom of each pass has real mesh edges along the mark.
                on_track = np.abs(patch[:,:,0]*256-u)<.001
                assert (on_track.sum(axis=1)==2).any(),u
            print('Tool passes',len(tracks),'triangles',len(patch))
    rows = [measure(k) for k in MODELS]
    plan.write_csv(OUT/'geometry.csv',rows)
    with (OUT/'cubes.csv').open(encoding='utf-8-sig') as file:
        fields = list(csv.DictReader(file))
    assert len(fields)==286
    assert all(int(x['indices'])==int(x['trial'])*3<=16384 and
               int(x['worst_partial'])<=5461 and int(x['vertices'])<=65535 for x in fields)
    print('Edges',sum(r['edges'] for r in rows),'below 0.1 degrees',sum(r['flat'] for r in rows))


if __name__=='__main__':
    main()
