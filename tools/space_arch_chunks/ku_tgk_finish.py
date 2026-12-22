"""One-off material layout correction for the installed Space Arch 1A only."""
import json
import secrets
import struct
import subprocess
import sys
import numpy as np

import ku_tgk_1a as old
from ku_tgk_1a import BASE, DATA, MAT, MODEL, SOLARS, native, sha, safe, folder
from debris_audit import sections, lod_mesh, describe
from debris_views import view,load_textures

OUT = BASE/'15_asteroid/ku_layers'
WORK = OUT/'arch_ast1_layers.blend'
STAGE = OUT/'stage'
NAMES = ['arch_ast1','ku_tgk_xast_b','ast_rock_dynamic1','mat_ktgk_co']
BEFORE = 'e6d7ce0e05b652d1458d01e2e8d0ff7514ea35f11dd134aff2d5e46635f9d3f5'


def read_materials():
    # Match the actual texture payloads, not just distinct material IDs.
    props = {key:{} for key in NAMES}
    textures = {}
    _,roots = native.mesh.read_tree(MAT.read_bytes())
    for path,node in native.mesh.walk(roots):
        parent,name = path.lower().split('/')[-2:]
        if parent in props:
            props[parent][name] = node.blob
        if name=='mips':
            textures[parent] = sha(node.blob)
    result = {}
    for key,p in props.items():
        diffuse = native.mesh.string(p['dt_name'])
        detail = native.mesh.string(p['dm_name']) if 'dm_name' in p else None
        kind = native.mesh.string(p['type'])
        if detail:
            assert kind=='DetailMapMaterial' and struct.unpack('<f',p['tilerate'])==(8.,)
        else:
            assert kind=='DcDt'
        result[key] = dict(diffuse=diffuse,detail=detail,kind=kind,
                           diffuse_sha256=textures[diffuse],detail_sha256=textures.get(detail))
    assert len({r['diffuse_sha256'] for r in result.values()})==3
    assert len({r['detail_sha256'] for r in result.values() if r['detail']})==2
    return result


def current_arch():
    record, = [r for t,r in sections(DATA/SOLARS) if t=='solar' and r.get('nickname')=='space_arch_chunk1a']
    assert DATA/record['da_archetype']==DATA/MODEL and [int(v) for v in record['lodranges'].split(',')]==old.RANGES
    assert [DATA/p for p in record['material_library']]==[MAT]
    return record


def check(path,salt):
    original = old.source_data()
    current_arch()
    data = np.load(OUT/'verified.npz')
    assert str(data['source'])==sha(WORK.read_bytes())
    assert str(data['source'])=='ef03e2413a0c5d261b75caf40b0019e177c30e7d891103098a7c308a7c581719'
    report = old.verify(path,data,salt,NAMES,WORK)
    report['previous'] = BEFORE
    report['bindings'] = read_materials()
    for i,row in enumerate(report['resources']):
        mesh = data['mesh'+str(i)]
        assert np.array_equal(mesh[:,:,:6],original['mesh'+str(i)][:,:,:6])
        faces = data['mat'+str(i)]
        a,b,c = mesh[:,:,:3].astype(float).transpose(1,0,2)
        areas = np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
        row['area_percent'] = (np.bincount(faces,weights=areas,minlength=len(NAMES))*100/areas.sum()).round(4).tolist()
        assert np.flatnonzero(row['by_material']).tolist()==([0,1,2,3] if i<2 else [0,1,3])
        if i<2:
            assert .3<row['area_percent'][2]<1.5
    return report


def build():
    assert sha((DATA/MODEL).read_bytes())==BEFORE
    assert old.verify(DATA/MODEL,old.source_data(),json.loads((old.OUT/'export.json').read_text())['salt'])==json.loads((old.OUT/'export.json').read_text())
    stage = folder(STAGE)
    target = safe(STAGE/'DATA'/MODEL)
    assert target==stage.data_path(MODEL) and not target.exists()
    assert not (OUT/'export.json').exists()
    data = np.load(OUT/'verified.npz')
    salt = secrets.token_hex(6)
    stage.sync_data_file(MODEL,old.export(data,salt,NAMES))
    report = check(target,salt)
    (OUT/'export.json').write_text(json.dumps(report,indent=2))
    print(report['model_sha256'],report['resources'])


def install(out=OUT, before_sha=BEFORE, verify=check):
    report = json.loads((out/'export.json').read_text())
    assert not (out/'installation.json').exists()
    stage = folder(out/'stage')
    live = folder(old.GAME)
    path = safe(out/'stage/DATA'/MODEL)
    assert stage.data_path(MODEL)==path and verify(path,report['salt'])==report
    target = safe(DATA/MODEL)
    assert live.data_path(MODEL)==target
    before = target.read_bytes()
    after = path.read_bytes()
    assert sha(before)==before_sha and sha(after)==report['model_sha256']
    ini = sha((DATA/SOLARS).read_bytes())
    processes = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    for name in (b'freelancer.exe',b'flserver.exe',b'freelancer_window.exe'):
        if b'"'+name+b'"' in processes:
            raise RuntimeError('Running: '+name.decode())
    assert target.read_bytes()==before
    try:
        live.sync_data_file(MODEL,after)
        assert target.read_bytes()==after and verify(target,report['salt'])==report
        assert sha((DATA/SOLARS).read_bytes())==ini
    except BaseException:
        if after.startswith(target.read_bytes()):
            live.sync_data_file(MODEL,before)
            assert target.read_bytes()==before
        raise
    report.update(installed=str(target),solararch_unchanged=ini)
    (out/'installation.json').write_text(json.dumps(report,indent=2))
    assert safe(path)==stage.data_path(MODEL) and path.read_bytes()==after
    stage.remove_data_file(MODEL)
    assert not path.exists()
    print('Verified and installed',target,report['model_sha256'])


def review(out=OUT, verify=check):
    report = json.loads((out/'export.json').read_text())
    path = DATA/MODEL if (out/'installation.json').exists() else out/'stage/DATA'/MODEL
    assert verify(path,report['salt'])==report
    record = current_arch()
    row = dict(path=str(path),records=[dict(kind='solar',**record)])
    describe(row,*lod_mesh(path))
    textures = load_textures(row)
    assert len(textures)==len(report['materials']) and all(t['textured'] for t in row['materials'])
    for i in range(4):
        scene,_,_ = lod_mesh(path,i)
        camera = (.52,.31,1.)
        for group in scene:
            c = group['corners']
            front = np.cross(c[:,1,:3]-c[:,0,:3],c[:,2,:3]-c[:,0,:3])@camera>0
            group['corners'] = c[front]
        view(scene,textures,camera,960).save(out/f'native{i}.png')
    (out/'model.json').write_text(json.dumps(row,indent=2))
    print(path,report['model_sha256'],row['lods'],row['materials'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks require normal Python mode')
    if sys.argv[1:]==['build']:
        build()
    elif sys.argv[1:]==['install']:
        install()
    elif sys.argv[1:]==['review']:
        review()
    else:
        raise SystemExit('Specify build, install or review')

