"""Space Arch 1A only. Build from checked Blender arrays with external Ku Tgk IDs."""
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import secrets
import stat
import struct
import subprocess
import sys

import numpy as np

from layered_1a import BASE, DATA, MAT, SOURCE_SHA, native
from debris_audit import lod_mesh, materials
from debris_release import branch
from generate_station_lods import Node, write_tree

OUT = BASE/'15_asteroid/native'
WORK = OUT/'arch_ast1_ku_tgk.blend'
GAME = DATA.parent
MODEL = Path('SOLAR/MISC/arch_ast1.3db')
SOLARS = Path('SOLAR/solararch.ini')
SOURCE = MAT.parent/'arch_ast1.3db'
STAGE = OUT/'stage'
NAMES = ['arch_ast1','arch_ast2']
IDS = [native.mesh.crc(name) for name in NAMES]
COUNTS = [7400,3800,1150,440]
RANGES = [0,12000,25000,50000,100000]
UNCHANGED = {
    MAT:'d2917ac080011743f62401bbff633072506cc99d64bbe429985f94b98ea16ece',
    SOURCE:SOURCE_SHA,
    DATA/MODEL.with_suffix('.sur'):'74acee1d83d68cac0f8594ea4a984df442293c08208e0c0381eec18ac1e5aa53',
    DATA/'SOLAR/MISC/arch_ast2.3db':'018d318bdbb95a1706873b35f537468a3d97195c6190214d4da53bc41c086558'
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(path):
    assert path.is_absolute() and path.resolve()==path
    for part in (path,*path.parents):
        if part.exists():
            assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,part
    return path


def folder(root):
    path = GAME/'Assets/Pythonlancer/tools/data_folder.py'
    assert sha(path.read_bytes())=='eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d'
    spec = importlib.util.spec_from_file_location('data_folder',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DataFolder(root=safe(root))


def source_data():
    for path,checksum in UNCHANGED.items():
        assert sha(safe(path).read_bytes())==checksum,path
    old,levels,warnings = lod_mesh(SOURCE)
    assert levels=={0:289} and not warnings
    assert [g['material'] for g in old]==IDS
    assert [len(g['corners']) for g in old]==[166,123]
    original = json.loads((BASE/'04/authoring.json').read_text())['original']
    xyz = np.concatenate([g['corners'][:,:,:3] for g in old])
    assert np.array_equal(xyz[:,:,[0,2,1]]*[1,-1,1],
                          np.asarray(original['vertices'])[original['faces']])
    maps = materials(MAT)
    for mid in IDS:
        assert maps[mid]['texture']=='rock3c.tga' and maps[mid]['kind']=='DetailMapMaterial'
        assert maps[mid]['blob'].startswith(b'DDS ')
    data = np.load(OUT/'verified.npz')
    assert str(data['source'])==sha(WORK.read_bytes())
    return data


def export(data, salt, names=NAMES, embedded=()):
    header,roots = native.mesh.read_tree(SOURCE.read_bytes())
    reference = next(n.blob for k,n in native.mesh.walk(roots) if k.endswith('/VMeshRef'))
    levels = [Node('Switch2',struct.pack('<5f',*RANGES))]
    libraries = []
    for i in range(4):
        corners = data['mesh'+str(i)]
        assignments = data['mat'+str(i)]
        groups = []
        for j, name in enumerate(names):
            part = corners[assignments==j]
            if len(part):
                groups.append(dict(material=native.mesh.crc(name),corners=part,unused=204))
        assert sum(len(g['corners']) for g in groups)==len(corners)
        blob,vertices = native.mesh.pack(groups)
        name = f'arch_ast1_{salt}_l{i}.vms'
        ref = native.mesh.make_ref(reference,name,blob,vertices)
        levels.append(branch('Level'+str(i),branch('VMeshPart',Node('VMeshRef',ref))))
        libraries.append(branch(name,Node('VMeshData',blob)))
    root = branch(chr(92),branch('VMeshLibrary',*libraries),branch('MultiLevel',*levels),*embedded)
    return write_tree(header,[root])


def verify(path, data, salt, names=NAMES, work=WORK, embedded=()):
    payload = path.read_bytes()
    header,roots = native.mesh.read_tree(payload)
    assert [n.name for n in roots[0].children]==['VMeshLibrary','MultiLevel']+[n.name for n in embedded]
    flat = {key:n.blob for key,n in native.mesh.walk(roots)}
    expected = {key:n.blob for key,n in native.mesh.walk([branch(chr(92),*embedded)])} if embedded else {}
    assert len(flat)==9+len(expected)
    for key,blob in expected.items():
        assert flat[key]==blob
    assert next(b for k,b in flat.items() if k.endswith('/Switch2'))==struct.pack('<5f',*RANGES)
    rows = []
    for i,count in enumerate(COUNTS):
        scene,lods,warnings = lod_mesh(path,i)
        assert not warnings and lods==dict(enumerate(COUNTS))
        used = np.unique(data['mat'+str(i)])
        assert [g['material'] for g in scene]==[native.mesh.crc(names[j]) for j in used]
        for j,g in zip(used,scene):
            expected = data['mesh'+str(i)][data['mat'+str(i)]==j]
            assert len(expected)>0 and np.array_equal(g['corners'],expected)
        name = f'arch_ast1_{salt}_l{i}.vms'
        crc = native.mesh.crc(name)
        ref = next(b for k,b in flat.items() if k.endswith(f'Level{i}/VMeshPart/VMeshRef'))
        blob = next(b for k,b in flat.items() if k.endswith(name+'/VMeshData'))
        flags,primitive,groups,indices,fvf,n = struct.unpack_from('<II4H',blob)
        assert (flags,primitive,groups,indices,fvf)==(1,4,len(used),count*3,0x112)
        assert struct.unpack_from('<II6H',ref)==(60,crc,0,n,0,indices,0,groups)
        assert len(blob)==16+12*groups+2*indices+32*n
        mesh = np.concatenate([g['corners'] for g in scene])
        assert np.isfinite(mesh).all()
        xyz = mesh[:,:,:3]
        delta = xyz[:,1:]-xyz[:,:1]
        normal = np.cross(delta[:,0],delta[:,1])
        assert np.min(np.sum(normal[:,None,:]*mesh[:,:,3:6],axis=2))>0
        assert np.max(abs(np.linalg.norm(mesh[:,:,3:6],axis=2)-1))<.00001
        bounds = np.frombuffer(ref,'<f4',10,20)
        assert np.max(np.linalg.norm(xyz-bounds[6:9],axis=2))<=bounds[9]+.001
        edges = Counter((tuple(a),tuple(b)) for tri in xyz for a,b in zip(tri,np.roll(tri,-1,axis=0)))
        assert all(edges[b,a]==number==1 for (a,b),number in edges.items())
        uv = mesh[:,:,6:]
        duv = uv[:,1:]-uv[:,:1]
        assert np.min(abs(np.linalg.det(duv)))>1.e-7
        axes = np.linalg.svd(np.linalg.pinv(delta) @ duv,compute_uv=False)
        stretch = (axes[:,0]/axes[:,1]).max()
        assert stretch<1.74
        rows.append(dict(resource=name,crc=hex(crc),vertices=n,indices=indices,triangles=count,
                         max_uv_stretch=round(float(stretch),5),
                         by_material=np.bincount(data['mat'+str(i)],minlength=len(names)).tolist()))
    assert len({r['crc'] for r in rows})==4
    assert sum(r['vertices'] for r in rows)<65536
    return dict(model_sha256=sha(payload),source_sha256=SOURCE_SHA,blend=str(work),
                blend_sha256=str(data['source']),salt=salt,resources=rows,switch=RANGES,
                materials={name:hex(native.mesh.crc(name)) for name in names},
                unchanged={str(p):s for p,s in UNCHANGED.items()})


def ranges(before):
    # This one static archetype overrides the model's Switch2 distances.
    start = b'nickname = space_arch_chunk1a\r\n'
    assert before.count(start)==1
    entry = before.split(start)[1].split(b'\r\n[Solar]')[0]
    assert b'DA_archetype = solar\\misc\\arch_ast1.3db\r\n' in entry
    assert b'material_library = solar\\asteroids_mod\\ku_tgk\\ast_ku_tgk.mat\r\n' in entry
    old = b'\r\nLODranges = 0, 100000\r\n'
    new = b'\r\nLODranges = '+b', '.join(str(d).encode('ascii') for d in RANGES)+b'\r\n'
    assert entry.count(old)==1
    start_at = before.index(old,before.index(start))
    result = before[:start_at]+new+before[start_at+len(old):]
    assert result[:start_at]+old+result[start_at+len(new):]==before
    return result


def build():
    data = source_data()
    assert sha((DATA/MODEL).read_bytes())==SOURCE_SHA
    ranges((DATA/SOLARS).read_bytes())
    stage = folder(STAGE)
    target = safe(STAGE/'DATA'/MODEL)
    assert stage.data_path(MODEL)==target and not target.exists()
    assert not (OUT/'export.json').exists()
    salt = secrets.token_hex(6)
    stage.sync_data_file(MODEL,export(data,salt))
    report = verify(target,data,salt)
    (OUT/'export.json').write_text(json.dumps(report,indent=2))
    print(report)


def install():
    report = json.loads((OUT/'export.json').read_text())
    assert not (OUT/'installation.json').exists()
    stage = folder(STAGE)
    live = folder(GAME)
    path = safe(STAGE/'DATA'/MODEL)
    assert path==stage.data_path(MODEL)
    assert verify(path,source_data(),report['salt'])==report
    for rel in (MODEL,SOLARS):
        assert live.data_path(rel)==safe(DATA/rel)
    before = {rel:(DATA/rel).read_bytes() for rel in (MODEL,SOLARS)}
    assert sha(before[MODEL])==SOURCE_SHA
    after = {MODEL:path.read_bytes(),SOLARS:ranges(before[SOLARS])}
    assert sha(after[MODEL])==report['model_sha256']
    processes = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    for exe in (b'freelancer.exe',b'flserver.exe',b'freelancer_window.exe'):
        if b'"'+exe+b'"' in processes:
            raise RuntimeError('Running: '+exe.decode())
    changed = []
    try:
        for rel,content in after.items():
            assert (DATA/rel).read_bytes()==before[rel]
            changed.append(rel)
            live.sync_data_file(rel,content)
            assert (DATA/rel).read_bytes()==content
        assert verify(DATA/MODEL,source_data(),report['salt'])==report
        assert (DATA/SOLARS).read_bytes()==after[SOLARS]
    except BaseException:
        for rel in reversed(changed):
            current = (DATA/rel).read_bytes()
            if current==after[rel] or after[rel].startswith(current):
                live.sync_data_file(rel,before[rel])
                assert (DATA/rel).read_bytes()==before[rel]
        raise
    report['installed'] = {str(DATA/rel):dict(before=sha(before[rel]),after=sha(after[rel])) for rel in after}
    (OUT/'installation.json').write_text(json.dumps(report,indent=2))
    assert safe(path)==stage.data_path(MODEL) and path.read_bytes()==after[MODEL]
    stage.remove_data_file(MODEL)
    assert not path.exists()
    print('Installed and verified',report['installed'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks require normal Python mode')
    if sys.argv[1:]==['build']:
        build()
    elif sys.argv[1:]==['install']:
        install()
    elif sys.argv[1:]==['verify']:
        report = json.loads((OUT/'export.json').read_text())
        assert verify(DATA/MODEL,source_data(),report['salt'])==report
        print('Verified',report['model_sha256'])
    else:
        raise SystemExit('Specify build, install or verify')

