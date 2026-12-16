"""Check the real triangular faces and proposed convex pieces offline."""
import json
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull
from debris_studies import OUT, IDS, TOPIC, X, Y, Z, sha, validate_sources

VIEWS = ('study','angle','clay','distance','front','side','top','bottom','back','reverse')

# Rays given in local construction coordinates before uniform scaling.
TESTS = {
    'D122': [('bore',(-10.6,0,-10),Y,False), ('window',(-1,0,6),Y,False),
             ('spoke',(-9.45,0,6),Y,True), ('rim',(-8,0,18),Y,True)],
    'D130': [('valley',(2,0,6),Y,True), ('low seam',(5,0,-5),Y,True),
             ('above lip',(-12,0,12),Y,False), ('barrel cheek',(-10,0,-1),Y,True)],
    'D136': [('under overhang',(0,-1,-1),X,False),('roof',(0,-6,0),Z,True),
             ('diagonal',(-13,-6,0),X,True),('skin',(0,0,0),Y,True)],
    'D139': [('deck clearance',(-2,0,-6),Y,False),('upper',(0,0,2),Y,True),
             ('lower',(0,0,-14),Y,True),('column',(15.7,0,21),Y,True)]
}


def triangles(part):
    p = np.array(part['vertices'])
    tris = []
    for face in part['faces']:
        ids = face[0] if isinstance(face[0],list) else face
        for i in range(1,len(ids)-1):
            tris.append(p[[ids[0],ids[i],ids[i+1]]])
    return np.array(tris)


def hits(start,delta,target):
    # Vectorised Moller-Trumbore on closed segments.
    a,b,c = target.transpose(1,0,2)
    e,f = b-a,c-a
    cross = np.cross(delta,f)
    det = np.sum(cross*e,axis=-1)
    good = abs(det)>1.e-9
    det = np.where(good,det,1.)
    r = start-a
    u = np.sum(r*cross,axis=-1)/det
    q = np.cross(r,e)
    v = np.sum(q*delta,axis=-1)/det
    t = np.sum(q*f,axis=-1)/det
    eps = 1.e-6
    return good & (u>=-eps) & (v>=-eps) & (u+v<=1+eps) & (t>=-eps) & (t<=1+eps)


def contacts(parts):
    surfaces = [triangles(part) for part in parts]
    bounds = [(t.min((0,1)),t.max((0,1))) for t in surfaces]
    links = []
    for i,one in enumerate(surfaces):
        for j,two in enumerate(surfaces[:i]):
            if np.any(bounds[i][1]<bounds[j][0]-1.e-5) or np.any(bounds[j][1]<bounds[i][0]-1.e-5):
                continue
            for first,second in [(one,two),(two,one)]:
                edges = np.roll(first,-1,axis=1)-first
                if hits(first.reshape(-1,1,3),edges.reshape(-1,1,3),second).any():
                    links.append((i,j))
                    break
    connected = {0}
    for _ in parts:
        for i,j in links:
            if i in connected or j in connected:
                connected.update((i,j))
    return [p['name'] for i,p in enumerate(parts) if i not in connected]


def check(name,source):
    folder = OUT/name
    data = json.loads((folder/'geometry.json').read_text('utf8'))
    assert data['source']==source
    scene = json.loads((folder/'scene.json').read_text('utf8'))
    path = folder/(name+'.blend')
    assert scene['id']==name and scene['reopened'] and scene['sha256']==sha(path)
    points = np.vstack([part['vertices'] for part in data['LOD0']])
    assert abs(np.ptp(points,axis=0).max()-50)<1.e-5
    assert np.allclose(points.min(0),-points.max(0))
    planes = [ConvexHull(o['vertices']).equations for o in data['collision']]
    outside = [np.max(points@eq[:,:3].T+eq[:,3],axis=1) for eq in planes]
    assert np.min(outside,axis=0).max()<1.e-4, name
    checks = {}
    for key in ('LOD0','LOD1','collision'):
        parts = data[key]
        mesh = np.concatenate([triangles(p) for p in parts])
        assert len(mesh)==scene['triangles'][key]
        if key!='collision':
            free = contacts(parts)
            assert not free,(name,key,'detached',free)
        checks[key] = {}
        for label,point,axis,expected in TESTS[name]:
            center = (point-np.array(data['center']))*data['scale']
            along = [bool(hits(center-sign*axis*100,sign*axis*200,mesh).any()) for sign in (-1,1)]
            assert along==[expected,expected],(name,key,label,along,expected)
            checks[key][label] = along
    renders = {}
    for view in VIEWS:
        image = folder/(view+'.png')
        with Image.open(image) as preview:
            assert preview.size==(1000,1000)
            preview.verify()
        renders[view] = sha(image)
    return dict(blend=str(path),scene=scene,source=source,stats=data['stats'],
                geometry_sha256=sha(folder/'geometry.json'),render_sha256=renders,
                connected_levels=True,collision_covered_vertices=len(points),ray_hits=checks)


if __name__=='__main__':
    models = json.loads((TOPIC/'inventory.json').read_text('utf8'))['models']
    report = {}
    for number,name in enumerate(IDS,1):
        report[name] = check(name,validate_sources(models,number))
        print(name,report[name]['stats'],report[name]['ray_hits']['collision'])
    (OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
