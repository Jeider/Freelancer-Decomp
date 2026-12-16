"""Export rigid debris 3DB/SUR pairs and verify the actual written geometry offline."""
import json
from pathlib import Path
from itertools import product
import secrets
import struct
import sys
import numpy as np
from numpy.linalg import norm
from scipy.spatial import ConvexHull

from debris_series import OUT, TITLES, family, study
from debris_studies_check import hits, TESTS, X, Y, Z
from debris_audit import native, lod_mesh, sur_parts, surface
from train_sur import build as sur
from generate_station_lods import Node, write_tree

DEST = OUT/'DATA/SOLAR/ASTEROIDS_MOD/DEBRIS'
SWITCH = (0.,180.,1000000.)
PROBES = dict(TESTS)
PROBES.update({
    'D97': [('fork gap',(-8,0,0),Y,False),('upper tine',(-8,0,9),Y,True)],
    'D98': [('spokes gap',(12,0,5),Y,False),('rim',(2,0,19),Y,True)],
    'D103': [('open lower frame',(8,0,-13),Y,False),('upper frame',(8,0,2),Y,True)],
    'D112': [('hole',(0,0,0),Y,False),('side',(14,0,0),Y,True)],
    'D117': [('floor gap',(4,1,0),Z,False),('edge',(12,11,0),Z,True)],
    'D118': [('triangle',(3,0,6),Y,False),('post',(15,0,0),Y,True)],
    'D128': [('under chord',(-1,0,-13),Y,False),('chord',(0,0,-6),Y,True)],
    'D131': [('mouth',(13,0,3),Y,False),('upright',(-16,0,3),Y,True)],
    'D132': [('triangle',(-6,0,4),Y,False),('pillar',(-12,0,10),Y,True)],
    'D144': [('rails',(5,0,7),Y,False),('centre',(4,0,1),Y,True)],
})


def game(p):
    return np.asarray(p)[...,[0,2,1]]*[1,1,-1]


def triangles(parts):
    # The drawing coordinates use Blender's lower-left UV convention.
    groups = []
    for part in parts:
        points = game(part['vertices'])
        for indices,chart in part['faces']:
            p = points[indices]
            uv = np.array(chart)
            uv[:,1] = 1-uv[:,1]
            for i in range(1,len(indices)-1):
                ids = [0,i,i+1]
                a,b,c = p[ids]
                normal = np.cross(b-a,c-a)
                assert norm(normal)>1.e-6,part['name']
                normal = np.tile(normal/norm(normal),(3,1))
                groups.append(np.column_stack((p[ids],normal,uv[ids])))
    return np.array(groups,dtype='<f4')


def branch(name,*children):
    node = Node(name)
    node.children = list(children)
    return node


def write_model(path,data,salt,switch=SWITCH):
    header = native.mesh.read_tree(Path(data['source']['filename']).read_bytes())[0]
    mat = int(data['source']['id'],16)
    levels = [Node('Switch2',struct.pack('<3f',*switch))]
    libs,resources,original = [],[],[]
    for i,key in enumerate(('LOD0','LOD1')):
        corners = triangles(data[key])
        original.append(corners)
        group = dict(corners=corners,material=mat,unused=204)
        blob,vertices = native.mesh.pack([group])
        name = f'{path.stem}_{salt}_l{i}.vms'
        ref = native.mesh.make_ref(bytes(60),name,blob,vertices)
        levels.append(branch('Level'+str(i),branch('VMeshPart',Node('VMeshRef',ref))))
        libs.append(branch(name,Node('VMeshData',blob)))
        resources.append(dict(name=name,crc=native.mesh.crc(name),triangles=len(corners),vertices=len(vertices)))
    root = branch(chr(92),branch('VMeshLibrary',*libs),branch('MultiLevel',*levels))
    path.write_bytes(write_tree(header,[root]))
    return resources,original


def read_model(path,data,original,switch=SWITCH):
    nodes = native.mesh.read_tree(path.read_bytes())[1]
    flat = list(native.mesh.walk(nodes))
    assert len(flat)==5
    assert next(v.blob for k,v in flat if k.endswith('/Switch2'))==struct.pack('<3f',*switch)
    result = []
    for i,expected in enumerate(original):
        scene,lods,warnings = lod_mesh(path,i)
        assert not warnings and len(scene)==1 and len(lods)==2
        g = scene[0]
        assert g['material']==int(data['source']['id'],16)
        p = g['corners']
        assert np.isfinite(p).all() and np.array_equal(p,expected)
        xyz = p[:,:,:3]
        a,b,c = xyz.transpose(1,0,2)
        assert (np.sum(np.cross(b-a,c-a)*p[:,0,3:6],axis=1)>1.e-6).all()
        uv = p[:,:,6:8]
        assert (np.abs(np.linalg.det(uv[:,1:]-uv[:,:1]))>1.e-10).all()
        ref = next(v.blob for k,v in flat if k.endswith(f'Level{i}/VMeshPart/VMeshRef'))
        bounds = np.frombuffer(ref,'<f4',10,20)
        assert np.max(norm(xyz-bounds[6:9],axis=2))<=bounds[9]+1.e-4
        if not i:
            dims = np.ptp(xyz,axis=(0,1))
            assert abs(dims.max()-data.get('length',50))<1.e-4
            if 'length' in data:
                assert max(dims[1:])<=100.0001
        # The two directions of each geometric edge must occur equally often.
        from collections import Counter
        shell = xyz
        last = data[f'LOD{i}'][-1]
        if last.get('liner'):
            shell = xyz[:-2*len(last['faces'])]
        edges = Counter((tuple(a),tuple(b)) for tri in shell for a,b in zip(tri,np.roll(tri,-1,axis=0)))
        assert all(edges[b,a]==count for (a,b),count in edges.items())
        result.append(xyz)
    return result


def read_hulls(blob):
    # Read leaf ledges only. The broad phase wrapper encloses all the gaps.
    nodes, = struct.unpack_from('<I',blob,32)
    stack = [nodes]
    shapes = []
    while stack:
        at = stack.pop()
        right,ledge = struct.unpack_from('<ii',blob,at)
        if right:
            stack.extend([at+28,at+right])
            continue
        row = at+ledge
        start,client,flags,count,_ = struct.unpack_from('<iIIHH',blob,row)
        assert client==0 and flags&255==4
        mesh = []
        for i in range(count):
            face = row+16+i*16
            word, = struct.unpack_from('<I',blob,face)
            assert word&4095==i and word>>12<count
            tri = []
            for j in range(3):
                pos = face+4+j*4
                vertex,delta = struct.unpack_from('<HH',blob,pos)
                if delta&0x4000:
                    delta -= 0x8000
                reverse = pos+4*delta
                other = struct.unpack_from('<H',blob,reverse)[0]
                assert other==struct.unpack_from('<H',blob,face+4+4*((j+1)%3))[0]
                tri.append(struct.unpack_from('<3f',blob,row+start+16*vertex))
            mesh.append(tri)
        shapes.append(np.array(mesh))
    return shapes


def simplify_cell(xyz):
    # Try a box in the plane of the largest faces. Use it only where it
    # removes vertices and closely follows the existing convex section.
    h = ConvexHull(xyz)
    if len(h.vertices)<=8:
        return xyz
    a,b,c = xyz[h.simplices].transpose(1,0,2)
    area = norm(np.cross(b-a,c-a),axis=1)
    best = xyz
    volume = 1.33*h.volume
    for i in np.argsort(area)[-5:]:
        normal = h.equations[i,:3]
        for u in (b[i]-a[i],c[i]-b[i],a[i]-c[i]):
            axis = u/norm(u)
            basis = np.stack((axis,np.cross(normal,axis),normal))
            projected = xyz@basis.T
            dims = np.ptp(projected,axis=0)
            if np.prod(dims)>=volume:
                continue
            box = np.array(list(product(*zip(projected.min(0),projected.max(0)))))@basis
            if np.max(box@h.equations[:,:3].T+h.equations[:,3])>1.3:
                continue
            volume = np.prod(dims)
            best = box
    return best


def collision(data,path):
    pieces = []
    merged = 0
    for item in data['collision']:
        xyz = game(item['vertices'])
        label = item['name']
        if pieces and pieces[-1][0]==label and ('length' not in data or merged<2):
            # Merge the walls of small tubes in pairs, keeping the open shaft.
            prev = pieces[-1][1]
            together = np.vstack((prev,xyz))
            volume = ConvexHull(together).volume
            ratio = volume/(ConvexHull(prev).volume+ConvexHull(xyz).volume)
            if ratio<(1.26 if label=='Wheel sector' else 1.45):
                pieces[-1] = (label,together)
                merged += 1
                continue
        pieces.append((label,xyz))
        merged = 1
    # Quantisation before hull construction removes almost coplanar slivers.
    cells = []
    for label,xyz in pieces:
        if label not in ('Wheel sector','Hollow shaft and collar'):
            xyz = simplify_cell(xyz)
        xyz = np.round(xyz,2)
        cells.append(sur.make_hull(xyz,0))
    blob,lo,hi = sur.encode_surface(cells)
    raw = struct.pack('<4sfII',b'vers',2.,0,2)
    raw += b'exts'+struct.pack('<6f',*lo,*hi)
    raw += b'surf'+struct.pack('<I',len(blob))+blob
    path.write_bytes(raw)
    [(root,chunks)] = sur_parts(path.read_bytes())
    assert root==0
    body = dict(chunks)[b'surf']
    info = surface(body)
    shapes = read_hulls(body)
    assert len(shapes)==len(cells)==len(info['hulls'])
    return shapes


def verify(data,visual,shapes,probes=PROBES):
    last = data['LOD0'][-1]
    shell = visual[0][:-2*len(last['faces'])] if last.get('liner') else visual[0]
    p = shell.reshape(-1,3)
    distances = []
    for tri in shapes:
        eq = ConvexHull(tri.reshape(-1,3)).equations
        distances.append((p@eq[:,:3].T+eq[:,3]).max(1))
    error = np.min(distances,axis=0).max()
    assert error<.012,error
    checks = {}
    for label,point,axis,expected in probes.get(data['id'],[]):
        origin = game((point-np.array(data['center']))*data['scale'])
        direction = game(axis)*(data.get('length',50)*2)
        results = []
        for target in visual+[np.concatenate(shapes)]:
            for sign in (-1,1):
                results.append(bool(hits(origin-direction*sign,2*direction*sign,target).any()))
        assert all(r==expected for r in results),(label,results,expected)
        checks[label] = results
    return dict(probes=checks,excess_m=max(0.,float(error)),hulls=len(shapes),
                triangles=sum(map(len,shapes)))


def release(n,salt,source,out=OUT,probes=PROBES,switch=SWITCH):
    folder = out/'models'/f'D{n}'
    data = json.loads((folder/'geometry.json').read_text('utf8'))
    assert data['source']==source and data['id']==f'D{n}'
    path = out/'DATA/SOLAR/ASTEROIDS_MOD/DEBRIS'/f'dyn_debris_d{n}.3db'
    other = path.with_suffix('.sur')
    resources,original = write_model(path,data,salt,switch)
    visual = read_model(path,data,original,switch)
    shapes = collision(data,other)
    physics = verify(data,visual,shapes,probes)
    collision_mesh = []
    for i,tri in enumerate(shapes):
        points,indices = np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        verts = points[:,[0,2,1]]*[1,-1,1]
        collision_mesh.append(dict(name=f'Convex {i+1:02}',vertices=verts.tolist(),
                                   faces=indices.reshape(-1,3).tolist()))
    (folder/'sur.json').write_text(json.dumps(collision_mesh),encoding='utf8')
    return dict(name=data['id'],title=data['title'],source=source,stats=data['stats'],
                model=str(path),sha256=study.sha(path),sur=str(other),sur_sha256=study.sha(other),
                geometry_sha256=study.sha(folder/'geometry.json'),resources=resources,collision=physics)


def main():
    inv = json.loads((study.TOPIC/'inventory.json').read_text('utf8'))['models']
    sources = [study.validate_sources(inv,i) for i in range(1,5)]
    DEST.mkdir(parents=True,exist_ok=True)
    salt = secrets.token_hex(6)
    report = dict(salt=salt,switch=SWITCH,models=[])
    for n in sorted(TITLES):
        try:
            row = release(n,salt,sources[family(n)])
            report['models'].append(row)
        except Exception as exc:
            print(n,type(exc),exc,flush=True)
            if '--stop' in sys.argv:
                raise
    assert len(report['models'])==48
    crcs = [v['crc'] for m in report['models'] for v in m['resources']]
    assert len(set(crcs))==96
    (OUT/'release.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Verified',len(report['models']),'3DB / SUR pairs',salt)


if __name__=='__main__':
    main()
