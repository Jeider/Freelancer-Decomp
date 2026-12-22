"""Read the installed Sphere graph, including M06 solars and the Dyson field."""
from collections import Counter, defaultdict
from itertools import product
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sphere_power_site import DATA, FIELD, SYSTEM, MISSION, ini, sections, angles, vec, lod_mesh
from sphere_power_export import TOPIC, mesh, audit, sur, sur_check, sha, folder

OUT = TOPIC.parent/'collision'
RETAIL = Path('D:/Games/Freelancer_original/DATA')
BOXES = ('dyson_box_detail_fixed','dyson_medium_box','dyson_medium_box_airlock',
         'dyson_medium_box_fixed','dyson_medium_box_fixed2')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory():
    files = dict(ini(DATA.parent/'bin/freelancer.ini'))['data']
    catalog = {}
    for family in ('solar','asteroids','ships'):
        for file in files[family]:
            for kind,item in sections(DATA/file):
                if kind in ('solar','asteroid','ship','dynamicasteroid'):
                    catalog[item['nickname']] = item['da_archetype']
    objects = defaultdict(list)
    for kind,item in sections(SYSTEM):
        if kind=='object':
            objects[item['archetype']].append(item['nickname'])
    for kind,item in sections(MISSION):
        if kind=='msnsolar' and item.get('system','sphere')=='sphere':
            objects[item['archetype']].append(item['nickname'])
    # The [; block after the one active Cube entry contains an old 8-rock pattern.
    cube = dict(ini(FIELD))['cube']
    assert cube['asteroid'][0].startswith('dyson_smallbox_detail, 0.00000')
    objects['dyson_smallbox_detail'].append('sphere_field')
    uses = defaultdict(set)
    for key in files['universe']:
        universe = DATA/key
        for kind,system in sections(universe):
            if kind!='system':
                continue
            for tag,item in sections(universe.parent/system['file']):
                if tag=='object':
                    model = catalog.get(item.get('archetype'))
                    uses[model].add(system['nickname'])
                if tag=='asteroids':
                    for section,row in sections(DATA/item['file']):
                        if section=='cube':
                            for asteroid in row.get('asteroid',[]):
                                model = catalog.get(asteroid.split(',')[0].strip())
                                uses[model].add(system['nickname'])
    result = {}
    for nickname,names in objects.items():
        path = Path(catalog[nickname])
        model = DATA/path
        other = RETAIL/path
        collision = model.with_suffix('.sur')
        original = other.with_suffix('.sur')
        if path.stem not in result:
            result[path.stem] = dict(path=path.as_posix(),model=sha(model),
                sur=sha(collision) if collision.is_file() else None,
                retail_model=sha(other) if other.is_file() else None,
                retail_sur=sha(original) if original.is_file() else None,
                systems=sorted(uses[path.as_posix()]),objects={})
        assert path.as_posix()==result[path.stem]['path']
        result[path.stem]['objects'][nickname]=names
    return result


def triangles(path):
    if path.stem=='jump_hole':
        # The retail reference id is external. Only the local wire points are bound.
        raise ValueError('external mesh reference')
    return np.concatenate([g['corners'][:,:,:3] for g in lod_mesh(path)[0]]).astype(float)


def ledges(data):
    """Read both terminal IVP triangles and solid convex volumes, including wrappers."""
    root, = struct.unpack_from('<I',data,32)
    assert 48<=root<len(data) and root%16==0
    assert struct.unpack_from('<I',data,28)[0]>>8==len(data)
    stack = [root]
    nodes = set()
    while stack:
        at = stack.pop()
        assert at not in nodes and root<=at<=len(data)-28 and (at-root)%28==0
        nodes.add(at)
        right,delta,x,y,z,r,a,b,c,_ = struct.unpack_from('<ii4f4B',data,at)
        assert np.isfinite([x,y,z,r]).all() and r>0
        if right:
            stack.extend((at+right,at+28))
        if not delta:
            assert right
            continue
        start = at+delta
        assert 48<=start<root and start%16==0
        offset,owner,flags,count,_ = struct.unpack_from('<iIIHH',data,start)
        assert 2<=count<4096 and count%2==0 and start+16*(count+1)<=root
        assert offset%16==0 and start+offset>=48
        faces = np.frombuffer(data,'<u4',4*count,start+16).reshape(count,4)
        assert np.array_equal(faces[:,0]&4095,np.arange(count))
        assert np.all(((faces[:,0]>>12)&4095)<count)
        refs = faces[:,1:]
        indices = refs&65535
        # Edge deltas count 32 bit words and skip each next face header.
        step = ((refs>>16)&32767).astype(int)
        step[step>=16384] -= 32768
        loc = np.arange(4*count).reshape(-1,4)[:,1:]
        other = loc+step
        assert other.min()>0 and other.max()<4*count and (other%4!=0).all()
        pair = (other//4,other%4-1)
        assert np.array_equal(step[pair],-step)
        assert np.array_equal(indices[pair],np.roll(indices,-1,axis=1))
        ids,mapping = np.unique(indices.ravel(),return_inverse=True)
        assert len(ids)==2+count//2
        n = int(ids[-1])+1
        assert start+offset+16*n<=root
        points = np.frombuffer(data,'<f4',n*4,start+offset).reshape(-1,4)[ids,:3].astype(float)
        assert np.isfinite(points).all()
        excess = (abs(points-[x,y,z])-np.array([a,b,c])*r/250).max()
        yield bool(right),owner,points,mapping.reshape(-1,3),float(excess)
    assert len(nodes)*28+root==len(data)


def faces(data):
    for wrap,owner,pts,idx,excess in ledges(data):
        if not wrap:
            yield pts[idx]


def inspect(raw):
    parts = sur_check.read_sur(raw)
    assert parts and len({key for key,items in parts})==len(parts)
    lengths = Counter()
    clients = set()
    worst = box_error = 0.
    degenerate = 0
    for part,items in parts:
        data = dict(items)[b'surf']
        for wrap,owner,p,f,excess in ledges(data):
            if not wrap:
                lengths['sheet' if len(p)==3 else 'solid'] += 1
                clients.add(owner)
            else:
                lengths['wrap'] += 1
            box_error = max(box_error,excess)
            tri = p[f]
            # The native verifier subtracts float positions before promotion.
            edges = (tri[:,1:].astype('<f4')-tri[:,:1].astype('<f4')).astype(float)
            normals = np.cross(edges[:,0],edges[:,1])
            lengths_n = np.linalg.norm(normals,axis=1)
            degenerate += int((lengths_n<1.e-9).sum())
            if len(p)>3:
                normals /= np.maximum(lengths_n,1.e-30)[:,None]
                error = (normals@p.T).max(1)-(normals*tri[:,0]).sum(1)
                worst = max(worst,float(error.max()))
    return dict(parts=len(parts),root=parts[0][0],clients=sorted(clients),**lengths,
                degenerate=degenerate,convex_error=round(worst,6),box_error=round(box_error,6))


def static(hulls):
    body,lo,hi = sur.encode_surface(hulls)
    head = struct.pack('<4sfII',b'vers',2.,0,3)+b'!fxdexts'+struct.pack('<6f',*lo,*hi)
    return head+b'surf'+struct.pack('<I',len(body))+body


def surface_data(raw):
    (pid,items), = sur_check.read_sur(raw)
    assert pid==0
    return dict(items)[b'surf']


def box_points(low,high):
    return np.array(list(product(*zip(low,high))),float)


def sector_points(tri,step,index):
    # Intersect every triangle with the two radial half-planes of this sector.
    # Slight overlap at shared radial cuts. Snap the output below 1 mm to
    # keep the native float subtraction exact on long, thin triangles.
    a,b = index*step-.001,(index+1)*step+.001
    result = []
    for polygon in tri:
        for normal in ([-np.sin(a),np.cos(a),0],[np.sin(b),-np.cos(b),0]):
            distance = polygon@np.round(normal,12)
            if distance.min()>=0:
                continue
            if distance.max()<0:
                polygon = []
                break
            clipped = []
            for j,p in enumerate(polygon):
                if (distance[j]>=0)!=(distance[j-1]>=0):
                    t = distance[j-1]/(distance[j-1]-distance[j])
                    clipped.append(polygon[j-1]+t*(p-polygon[j-1]))
                if distance[j]>=0:
                    clipped.append(p)
            polygon = np.array(clipped)
        result.extend(polygon)
    return np.round(np.array(result)*1024)/1024


def box_hulls(name,tri,old):
    vertices = np.unique(tri.reshape(-1,3),axis=0)
    if name=='dyson_box_detail_fixed':
        # Replacing the offset collision of the pre-centred 4 km model.
        return [sur.make_hull(box_points(vertices.min(0),vertices.max(0)),0)]
    if name=='dyson_medium_box_fixed2':
        # Keep the whole old oversized skin including both plugs. A 1654 m
        # solid in the same hull seals corners and seams at the 1650 m pitch.
        skin = np.concatenate(list(faces(surface_data(old)))).reshape(-1,3)
        assert np.allclose(np.ptp(skin,axis=0),1.05*np.ptp(vertices,axis=0),atol=.01)
        guard = box_points([-827]*3,[827]*3)
        return [sur.make_hull(np.vstack((skin,guard)),0)]
    if name=='dyson_medium_box_airlock':
        # Partition around the Z bore. Never join opposite walls in one solid.
        return [sur.make_hull(sector_points(tri,np.pi/10,i),0) for i in range(20)]
    assert name in ('dyson_medium_box','dyson_medium_box_fixed')
    return [sur.make_hull(vertices,0)]


def branch(hulls):
    if len(hulls)==1:
        h = hulls[0]
        return sur.Node(h.points.min(0),h.points.max(0),h)
    centers = np.array([h.points.mean(0) for h in hulls])
    axis = np.argmax(np.ptp(centers,axis=0))
    order = np.argsort(centers[:,axis],kind='stable')
    middle = len(order)//2
    left = branch([hulls[j] for j in order[:middle]])
    right = branch([hulls[j] for j in order[middle:]])
    return sur.Node(np.minimum(left.lo,right.lo),np.maximum(left.hi,right.hi),left=left,right=right)


def skin(tri):
    sides = np.array([[0,1,2],[0,2,1]])
    return [sur.Hull(face,sides,0) for face in tri]


def recook(hulls,original):
    # Avoid the small-set pair search for structures with hundreds of IVP leaves.
    root = branch(hulls)
    if root.left:
        pts = np.concatenate([h.points for h in hulls])
        root.hull = sur.make_hull(np.round(pts*2048)/2048,0,True)
    body,lo,hi = sur.encode_surface(hulls,root)
    if original:
        # Keep the existing mass centre and inertia, especially on moving parts.
        center = np.frombuffer(original,'<f4',3).astype(float)
        radius = max(np.linalg.norm(h.points-center,axis=1).max() for h in hulls)
        body = original[:24]+struct.pack('<f',radius*(1+1.e-6))+body[28:]
    return body,struct.pack('<6f',*lo,*hi)


REPROJECT = {'space_control_tower','space_industriala','space_tube_fix','space_short_tube','space_industrialc',
             'space_girderc','beast_generator_alt','sphere_dyson_tunnel','sphere_dyson_adapter',
             'sphere_dyson_tunnel_short'}


def repair(name,tri,original,owners=None):
    if name in BOXES:
        return static(box_hulls(name,tri,original))
    if name in ('hamburg_core','checker'):
        body,bounds = recook(skin(tri),None)
        return struct.pack('<4sfII',b'vers',2.,0,3)+b'!fxdexts'+bounds+b'surf'+struct.pack('<I',len(body))+body
    parts = sur_check.read_sur(original)
    result = bytearray(original[:8])
    for pid,items in parts:
        if name.startswith('m06_hacker_'):
            # Short layers share their source with a 29-button panel. Keep only
            # authored CMP parts, with each surviving button payload unchanged.
            if pid not in owners:
                continue
            result.extend(struct.pack('<II',pid,len(items)))
            for tag,block in items:
                result.extend(tag)
                if tag==b'surf':
                    result.extend(struct.pack('<I',len(block)))
                else:
                    assert tag in (b'!fxd',b'exts')
                result.extend(block)
            continue
        source = dict(items)[b'surf']
        if name=='polygon':
            assert pid in owners and len(tri)==2 and np.allclose(tri[0],tri[1],atol=.00001)
            h, = skin(tri[:1])
            h.hull_id = pid
            hulls = [h]
            source = None
        elif name in REPROJECT:
            assert len(parts)==1 and pid==0
            hulls = skin(tri)
        elif name=='nav_buoy_long':
            hulls = [sur.make_hull(tri.reshape(-1,3),0)]
        else:
            hulls = []
            for wrap,owner,pts,indices,_ in ledges(source):
                if wrap:
                    continue
                if len(pts)==3:
                    hulls.append(sur.Hull(pts,indices,owner))
                else:
                    if name.startswith('sph_'):
                        pts = np.round(pts*2048)/2048
                    hulls.append(sur.make_hull(pts,owner))
        body,bounds = recook(hulls,source)
        result.extend(struct.pack('<II',pid,len(items)))
        for tag,data in items:
            result.extend(tag)
            if tag==b'exts':
                result.extend(bounds)
            elif tag==b'surf':
                result.extend(struct.pack('<I',len(body))+body)
            else:
                assert tag==b'!fxd'
    return bytes(result)


def needs_repair(name,item,report):
    if name in BOXES or name in ('hamburg_core','nav_buoy_long','checker','polygon'):
        return True
    if name.startswith('m06_hacker_') and name.endswith(('_layer_03','_valid')):
        return True
    if item['retail_sur']==item['sur'] or item['path'].startswith('ships/'):
        return False
    return report['degenerate'] or report['convex_error']>.002 or report['box_error']>.001


def check_box(name,tri,raw,old):
    hulls = [ConvexHull(p) for w,owner,p,f,e in ledges(surface_data(raw)) if not w]
    points = np.vstack((tri.reshape(-1,3),tri.mean(1),((tri+np.roll(tri,1,axis=1))/2).reshape(-1,3)))
    gaps = np.full(len(points),np.inf)
    for h in hulls:
        planes = h.equations
        dist = (points@planes[:,:3].T+planes[:,3]).max(1)
        gaps = np.minimum(gaps,dist)
    assert gaps.max()<.002
    result = dict(samples=len(gaps),uncovered=int((gaps>.002).sum()),max_outside_m=max(0.,float(gaps.max())))
    if name=='dyson_medium_box_airlock':
        bore = min(ConvexHull(h.points[:,:2]).equations[:,2].max() for h in hulls)
        assert bore>154
        for i in range(20):
            pts = sector_points(tri,np.pi/10,i)
            assert any(np.max(pts@h.equations[:,:3].T+h.equations[:,3])<.002 for h in hulls)
        result['bore_radius_m'] = float(bore)
    else:
        h, = hulls
        eq = h.equations
        result['inscribed_halfsize'] = float(np.min(-eq[:,3]/abs(eq[:,:3]).sum(1)))
        if name=='dyson_medium_box_fixed2':
            step = int(dict(ini(FIELD))['field']['cube_size'][0])
            assert step==1650
            prev = np.concatenate(list(faces(surface_data(old)))).reshape(-1,3)
            assert np.max(prev@eq[:,:3].T+eq[:,3])<.002
            result['protected_old_points'] = len(prev)
            result['overlap_m'] = 2*result['inscribed_halfsize']-step
            assert result['overlap_m']>=3.999
    return result


def shape_fit(tri,raw):
    # Test all corners, midpoints and centroids against the union of closed
    # convex solids and individual two-sided faces.
    pts = np.unique(np.vstack((tri.reshape(-1,3),tri.mean(1),
                              ((tri+np.roll(tri,1,axis=1))/2).reshape(-1,3))),axis=0)
    count = len(pts)
    for wrap,owner,v,f,_ in ledges(surface_data(raw)):
        if wrap or not len(pts):
            continue
        take = ((pts>=v.min(0)-.002)&(pts<=v.max(0)+.002)).all(1)
        if not take.any():
            continue
        if len(v)==3:
            a,b,c = v
            normal = np.cross(b-a,c-a)
            normal /= np.linalg.norm(normal)
            inside = np.abs((pts[take]-a)@normal)<=.002
            for start,end in ((a,b),(b,c),(c,a)):
                side = np.cross(normal,end-start)
                inside &= ((pts[take]-start)@side>=-.002*np.linalg.norm(side))
        else:
            eq = ConvexHull(v).equations
            inside = (pts[take]@eq[:,:3].T+eq[:,3]<=.002).all(1)
        take[take] = inside
        pts = pts[~take]
    return dict(samples=count,outside=len(pts))
