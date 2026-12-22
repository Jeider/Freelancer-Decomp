"""Write the three-level static 3DBs and zero-id SURs to a new offline version."""
from collections import Counter
import csv
import json
from pathlib import Path
import struct
import sys
import uuid

import numpy as np

from sphere_power_model import ORIGIN, AXES, BELT
from sphere_power_layout import build
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/procedural_ships'))
from depot_terminal_dt16_cmp import DATA, audit, mesh, folder, reference, sha, sur, sur_check

TOPIC = ROOT/'out/stations/sphere_dyson/power_block'
LIBRARY = DATA/'SOLAR/Solar_mat_dyson.mat'
DONOR = DATA/'SOLAR/MISC/sphere_shield_gen01.3db'
SWITCH = (0, 6000, 12500, 30000)


def library(folder_path):
    _, roots = mesh.read_tree(LIBRARY.read_bytes())
    flat = {key.lower():node.blob for key,node in mesh.walk(roots)}
    result = {}
    for key,blob in flat.items():
        if '/material library/detailmap_dyson_' not in key or not key.endswith('/dt_name'):
            continue
        name = key.split('/')[-2]
        if name.split('dyson_')[1] not in ('skin05','skin03','skin01','dtl2_128'):
            continue
        dt = mesh.string(blob)
        bt = mesh.string(flat[key[:-7]+'bt_name'])
        assert 'metal' not in (name+dt+bt).lower()
        assert bt.lower()=='dyson_marble_dtl01_4k.tga'
        def payload(texture):
            return next(data for field,data in flat.items() if field.endswith('/texture library/'+texture.lower()+'/mips'))
        assert payload(bt).startswith(b'DDS ')
        dds = folder_path/(name+'.dds')
        dds.write_bytes(payload(dt))
        result[name] = dict(dt=dt,bt=bt,crc=mesh.crc(name),dds=dds.name,sha256=sha(dds))
    assert len(result)==4
    return result


def native(section):
    groups = []
    for name,faces in section.faces.items():
        t = np.array(faces)
        t[:,:,:3] = (t[:,:,:3]-section.pivot)*AXES
        t[:,:,3:6] *= AXES
        groups.append(dict(material=mesh.crc(name),corners=t.astype('<f4'),unused=204))
    return groups


def level(section, resource, palette):
    groups = native(section)
    assert set(section.faces)<=set(palette)
    blob, vertices = mesh.pack(groups)
    count = sum(len(g['corners']) for g in groups)
    assert count < 4096 and len(vertices)<16384
    # Match the actual city meshes' two texture coordinate sets. The detail
    # layer tiles more frequently than the plating, independently of Dt UVs.
    head = bytearray(blob[:-32*len(vertices)])
    struct.pack_into('<H',head,12,0x212)
    detail = vertices[:,6:]*3.0
    data = bytes(head)+np.column_stack((vertices,detail)).astype('<f4').tobytes()
    ref = reference(resource,data,vertices)
    info = dict(resource=resource,crc=mesh.crc(resource),triangles=count,
                vertices=len(vertices),materials=list(section.faces))
    return data, ref, info


def check_level(groups):
    t = np.concatenate([g['corners'] for g in groups])
    a,b = t[:,1:,:3]-t[:,:1,:3],t[:,1:,6:]-t[:,:1,6:]
    normal = np.cross(a[:,0],a[:,1])
    area = np.linalg.norm(normal,axis=1)
    assert area.min()>.001 and np.isfinite(t).all()
    assert ((normal/area[:,None])*t[:,0,3:6]).sum(1).min()>.99999
    scales = np.linalg.svd(np.linalg.pinv(a) @ b,compute_uv=False)
    assert scales[:,1].min()>1.e-6
    edges = Counter()
    for tri in t[:,:,:3]:
        p,q,r = [v.tobytes() for v in tri]
        edges.update([(p,q),(q,r),(r,p)])
    assert all(edges[q,p]==n for (p,q),n in edges.items())
    belt = [g for g in groups if g['material']==mesh.crc(BELT)]
    if belt:
        v = belt[0]['corners'][:,:,7]
        assert v.min()>.36 and v.max()<.98
    return dict(max_uv_stretch=round(float((scales[:,0]/scales[:,1]).max()),3),
                min_area=round(float(area.min()/2),4),unpaired_edges=0)


def collision(path,near,far,readback):
    # The closed inner and outer pipes own distinct convex leaves per mitre.
    # LOD1 uses points on the LOD0 or LOD2 solids. Check its coverage below.
    cells = []
    lower = iter(zip(far.labels,far.cells))
    for label,cloud in zip(near.labels,near.cells):
        if label!='Sleeve':
            other,points = next(lower)
            assert label==other
            cloud = np.vstack([cloud,points])
        cells.append((cloud-near.pivot)*AXES)
    assert next(lower,None) is None
    hulls = [sur.make_hull(cloud,0) for cloud in cells]
    blob,lo,hi = sur.encode_surface(hulls)
    header = struct.pack('<4sfII',b'vers',2.,0,3)+b'!fxdexts'+struct.pack('<6f',*lo,*hi)
    path.write_bytes(header+b'surf'+struct.pack('<I',len(blob))+blob)
    (part,) = sur_check.read_sur(path.read_bytes())
    assert part[0]==0 and b'!fxd' in dict(part[1])
    leaves = sur_check.leaf_hulls(dict(part[1])[b'surf'])
    assert len(leaves)==len(hulls) and all(mid==0 for mid,h in leaves)
    # Every triangle must fit wholly in a single serialized convex leaf.
    xyz = np.concatenate([g['corners'][:,:,:3] for level in readback for g in level])
    pending = xyz
    for _,hull in leaves:
        eq = hull.equations
        inside = ((pending @ eq[:,:3].T + eq[:,3]) < .003).all(axis=(1,2))
        pending = pending[~inside]
    assert not len(pending),(path,len(pending))
    return dict(file=path.name,sha256=sha(path),leaves=len(leaves),
                verified_triangles=len(xyz),labels=near.labels)


def export(out):
    target = out/'assets'
    target.mkdir(parents=True,exist_ok=True)
    source = out/'source'
    source.mkdir(exist_ok=True)
    palette = library(source)
    header, _ = mesh.read_tree(DONOR.read_bytes())
    salt = uuid.uuid4().hex[:12]
    report = dict(salt=salt,library=str(LIBRARY),library_sha256=sha(LIBRARY),
                  materials=palette,levels=SWITCH,sections=[])
    crc = set()
    for near,mid,far in zip(build(0),build(1),build(2),strict=True):
        assert near.name==mid.name==far.name
        assert np.array_equal(near.pivot,mid.pivot) and np.array_equal(near.pivot,far.pivot)
        path = target/(near.name+'.3db')
        position = (ORIGIN+near.pivot*AXES).astype(int).tolist()
        lib = folder('VMeshLibrary')
        lod = folder('MultiLevel',mesh.Node('Switch2',struct.pack('<4f',*SWITCH)))
        row = dict(name=near.name,position=position,rotate=[0,0,0],model=path.name,levels=[])
        for i,section in enumerate([near,mid,far]):
            name = f'{near.name}_{salt}_l{i}.vms'
            data,ref,info = level(section,name,palette)
            assert info['crc'] not in crc
            crc.add(info['crc'])
            lib.children.append(folder(name,mesh.Node('VMeshData',data)))
            lod.children.append(folder(f'Level{i}',folder('VMeshPart',mesh.Node('VMeshRef',ref))))
            row['levels'].append(info)
        path.write_bytes(mesh.write_tree(header,[folder('\\',lib,lod)]))
        row['sha256'] = sha(path)
        _,nodes = mesh.read_tree(path.read_bytes())
        flat = {k.lower():n.blob for k,n in mesh.walk(nodes)}
        assert not any('material library' in k or 'texture library' in k for k in flat)
        assert any(p.endswith('/switch2') and struct.unpack('<4f',b)==SWITCH for p,b in flat.items())
        resources = {mesh.crc(k.split('/')[-2]):audit.decode(b) for k,b in flat.items() if k.endswith('/vmeshdata')}
        decoded = []
        for i,section in enumerate((near,mid,far)):
            ref = next(b for p,b in flat.items() if p.endswith(f'/level{i}/vmeshpart/vmeshref'))
            assert struct.unpack_from('<I',ref,4)[0]==row['levels'][i]['crc']
            groups = audit.extract(ref,resources)
            for original,result in zip(native(section),groups,strict=True):
                assert result['material']==original['material']
                assert np.array_equal(result['corners'],original['corners'])
            row['levels'][i].update(check_level(groups))
            decoded.append(groups)
        row['sur'] = collision(path.with_suffix('.sur'),near,far,decoded)
        report['sections'].append(row)
        print(path.name,position,[r['triangles'] for r in row['levels']],row['sur']['leaves'])
    with (out/'placement.csv').open('w',newline='',encoding='utf8') as file:
        writer = csv.writer(file)
        writer.writerow(['section','model','collision','x','y','z','rx','ry','rz'])
        for row in report['sections']:
            writer.writerow([row['name'],row['model'],row['sur']['file'],*row['position'],*row['rotate']])
    (out/'manifest.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    out = TOPIC/f'gk_{int(sys.argv[1]):02d}'
    assert not (out/'manifest.json').exists(), 'Select a new version for another export'
    export(out)
