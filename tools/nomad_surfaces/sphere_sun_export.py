"""Build and validate a single wall emitter in memory. No game writes."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct
import uuid

import numpy as np
from scipy.spatial import ConvexHull

from sphere_power_export import (TOPIC, LIBRARY, SWITCH, sha, audit, mesh, sur,
                                 sur_check, reference, folder, check_level)
from sphere_power_site import DATA, play_space

OUT = TOPIC.parent/'sun/emitter_01'
CONCEPT = TOPIC.parent/'sun/round_02'
OLD = DATA/'SOLAR/MISC/sphere_core.3db'
NAME = 'sph_sun_emitter'
POS = np.array([-21000,0,2000])
ROT = np.array([[0,-1,0],[1,0,0],[0,0,1]])
SUN = np.array([-21500,0,2000])
MATERIALS = ('detailmap_dyson_skin01','detailmap_dyson_skin03','detailmap_dyson_skin05',
             'detailmap_dyson_dtl2_128','sphere_beast_gen1','sphere_beast_gen2','sphere_beast_energy1')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def materials():
    assert sha(LIBRARY)=='b01a6183ed59952650bdeebdb2a741cf86afa71ae322efa7d1f4125c186a834b'
    fields = {k.lower():n.blob for k,n in mesh.walk(mesh.read_tree(LIBRARY.read_bytes())[1])}
    result = {}
    for name in MATERIALS:
        base = '/\\/material library/'+name+'/'
        textures = {}
        for key in ('dt_name','bt_name'):
            if base+key in fields:
                tex = mesh.string(fields[base+key]).lower()
                assert 'metal' not in tex
                data = fields['/\\/texture library/'+tex+'/mips']
                assert data[:4]==b'DDS '
                textures[tex] = digest(data)
        assert base+'dt_name' in fields and 'metal' not in name
        result[name] = dict(crc=mesh.crc(name),textures=textures)
    return result


def pack_level(rows,geometry,resource):
    parts = defaultdict(list)
    for row in rows:
        corners = geometry[row['key']]
        for slot,mat in enumerate(row['materials']):
            selection = corners[np.array(row['ids'])==slot]
            if len(selection):
                parts[mat].append(selection)
    assert set(parts)==set(MATERIALS)
    groups = []
    detail = {}
    for mat,batch in parts.items():
        t = np.concatenate(batch)
        groups.append(dict(material=mesh.crc(mat),corners=t[:,:,:8],unused=204))
        for vertex in t.reshape(-1,10):
            key = vertex[:8].tobytes()
            uv = vertex[8:].tobytes()
            assert detail.setdefault(key,uv)==uv
    checks = check_level(groups)
    blob,verts = mesh.pack(groups)
    # The second set is independent on the cropped blue trim.
    head = bytearray(blob[:-32*len(verts)])
    struct.pack_into('<H',head,12,0x212)
    data = bytes(head)+b''.join(v.tobytes()+detail[v.tobytes()] for v in verts)
    ref = reference(resource,data,verts)
    count = sum(len(g['corners']) for g in groups)
    assert len(verts)<65536 and count*3<65536
    row = dict(resource=resource,crc=mesh.crc(resource),triangles=count,vertices=len(verts),
               materials=list(parts),checks=checks)
    return data,ref,row,groups


def controls(root):
    return {k:n.blob for k,n in mesh.walk([root]) if '/Hardpoints/' in k}


def verify_model(raw,original,levels,expected):
    _,(root,) = mesh.read_tree(raw)
    hp = controls(root)
    assert hp==controls(original) and len(hp)==10
    for i in range(1,6):
        assert any(k.endswith('/HpFx0%d/Position'%i) for k in hp)
    assert {node.name for node in root.children}=={'VMeshLibrary','MultiLevel','Hardpoints'}
    flat = {key.lower():node.blob for key,node in mesh.walk([root])}
    assert struct.unpack('<4f',next(data for k,data in flat.items() if k.endswith('/switch2')))==SWITCH
    resources = {mesh.crc(k.split('/')[-2]):audit.decode(data)
                 for k,data in flat.items() if k.endswith('/vmeshdata')}
    assert len(resources)==3
    for i,row in enumerate(levels):
        ref = next(data for k,data in flat.items() if k.endswith(f'/level{i}/vmeshpart/vmeshref'))
        assert struct.unpack_from('<I',ref,4)[0]==row['crc']
        saved = audit.extract(ref,resources)
        for group,read in zip(expected[i],saved,strict=True):
            assert group['material']==read['material']
            assert np.array_equal(group['corners'],read['corners'])
        data = next(b for k,b in flat.items() if k.endswith('/'+row['resource']+'/vmeshdata'))
        assert digest(data)==row['sha256']
        assert struct.unpack_from('<H',data,12)[0]==0x212
    return {k:v.hex() for k,v in hp.items()}


def collision(rows,geometry):
    # Cover the wall, face and four fingers separately. Never bridge the cross.
    batches = defaultdict(list)
    for level in rows:
        for row in level:
            label = row['label']
            pts = geometry[row['key']][:,:,:3].reshape(-1,3)
            if label in ('Mount foot','Mount throat','Mount collar'):
                key = label
            elif label in ('Wall anchor','Rear bevel','Black reveal','Stepped rim','Rim facing'):
                key = 'wall'
            elif label in ('Socket','Bezel','Inner shadow','Hot band','Shield','Emitter face','Pupil','Iris','Ray'):
                key = 'emitter'
            else:
                x,y,z = pts.mean(0)
                key = ('upper' if x>0 else 'lower')+('_right' if z>0 else '_left')
                if label in ('Collar','Shoulder','Flange'):
                    key += '_root'
            batches[key].append(pts)
    assert len(batches)==(13 if 'Mount foot' in batches else 10)
    hulls = [sur.make_hull(np.concatenate(points),0) for points in batches.values()]
    payload,lo,hi = sur.encode_surface(hulls)
    header = struct.pack('<4sfII',b'vers',2.,0,3)+b'!fxdexts'+struct.pack('<6f',*lo,*hi)
    return header+b'surf'+struct.pack('<I',len(payload))+payload,list(batches)


def verify_surface(data,groups,expected_leaves=10):
    (part,) = sur_check.read_sur(data)
    assert part[0]==0 and b'!fxd' in dict(part[1])
    leaves = sur_check.leaf_hulls(dict(part[1])[b'surf'])
    assert len(leaves)==expected_leaves and all(mid==0 for mid,h in leaves)
    pending = np.concatenate([g['corners'][:,:,:3] for level in groups for g in level])
    total = len(pending)
    clouds = []
    for i,(_,hull) in enumerate(leaves):
        eq = hull.equations
        inside = ((pending@eq[:,:3].T+eq[:,3]) < .003).all(axis=(1,2))
        pending = pending[~inside]
        clouds.append((str(i),hull.points[hull.vertices]@ROT.T+POS))
    assert not len(pending),len(pending)
    gaps = {k:v['min_m'] for k,v in play_space(clouds).items()}
    gaps['sun_180'] = round(float(min(ConvexHull(v-SUN).equations[:,3].max() for k,v in clouds))-180,1)
    assert min(gaps.values())>0,gaps
    # Compare to all collision leaves of the current K/M/B equipment.
    near = np.inf
    for item in json.loads((TOPIC/'gk_04/manifest.json').read_text())['sections']:
        path = DATA/'SOLAR/MISC/DYSON'/item['sur']['file']
        assert sha(path)==item['sur']['sha256']
        (_,chunks), = sur_check.read_sur(path.read_bytes())
        for _,hull in sur_check.leaf_hulls(dict(chunks)[b'surf']):
            adj = hull.points[hull.vertices]+item['position']
            for k,cloud in clouds:
                bound = np.maximum(adj.min(0)-cloud.max(0),cloud.min(0)-adj.max(0))
                if bound.max()>near:
                    continue
                diff = (cloud[:,None,:]-adj).reshape(-1,3)
                near = min(near,ConvexHull(diff).equations[:,3].max())
    gaps['KMB'] = round(float(near),1)
    assert near>0
    return dict(covered_triangles=total,leaves=len(leaves),clearance_m=gaps)


def build(out=OUT,concept=CONCEPT/'wall_sun_03.blend'):
    source = json.loads((out/'authoring.json').read_text())
    assert sha(OLD)==source['core']=='a9f1ea159c5f4c560a6458dd4df35aaef25d09076e66a217a17f635b55b9323a'
    assert sha(out/(NAME+'.blend'))==source['working']
    assert sha(concept)==source['source']
    assert sha(out/'authoring.npz')==source['geometry']
    geo = np.load(out/'authoring.npz')
    header,(old,) = mesh.read_tree(OLD.read_bytes())
    salt = uuid.uuid4().hex[:12]
    lib = folder('VMeshLibrary')
    lod = folder('MultiLevel',mesh.Node('Switch2',struct.pack('<4f',*SWITCH)))
    levels,groups = [],[]
    for i,level in enumerate(source['levels']):
        resource = f'{NAME}_{salt}_l{i}.vms'
        data,ref,item,original = pack_level(level,geo,resource)
        lib.children.append(folder(resource,mesh.Node('VMeshData',data)))
        lod.children.append(folder(f'Level{i}',folder('VMeshPart',mesh.Node('VMeshRef',ref))))
        item['sha256'] = digest(data)
        levels.append(item)
        groups.append(original)
    hp = next(n for n in old.children if n.name=='Hardpoints')
    raw = mesh.write_tree(header,[folder('\\',lib,lod,hp)])
    controls = verify_model(raw,old,levels,groups)
    surface,labels = collision(source['levels'],geo)
    info = verify_surface(surface,groups,len(labels))
    report = dict(name=NAME,salt=salt,source=source['source'],working=source['working'],
                  previous_core=source['core'],library=sha(LIBRARY),materials=materials(),
                  fixed=controls,position=POS.tolist(),rotate=[0,0,90],ranges=SWITCH,
                  levels=levels,sha256=digest(raw),sur=dict(sha256=digest(surface),parts=labels,**info))
    print('Verified',len(controls)//2,'HP, triangles',[r['triangles'] for r in levels],info,flush=True)
    return raw,surface,report


if __name__=='__main__':
    build()
