"""Trial release of the chosen Space Arch 1A texture study. One 3DB only."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

import ku_tgk_finish as last
import ku_tgk_1a as model
from ku_tgk_1a import DATA, MAT, MODEL, Node, branch, folder, materials, native, safe, sha

OUT = last.OUT.parent/'f_regolith'
WORK = OUT/'arch_ast1_game.blend'
STAGE = OUT/'stage'
BEFORE = '39a5f1c60ac6d5542fa8171c92af24fff49b5daf5bd06511de676679bff4db9d'
CRC = native.mesh.crc


def libraries(pages):
    # Match the opaque DcDt used for ast_rock_dynamic1 in Ku Tgk.
    shaders = []
    textures = []
    for name,payload in pages.items():
        diffuse = name+'.tga'
        shaders.append(branch(name,Node('Dt_flags',struct.pack('<I',64)),
                              Node('Dt_name',diffuse.encode('ascii')+b'\0'),Node('Type',b'DcDt\0')))
        textures.append(branch(diffuse,Node('MIPS',payload)))
    return branch('Material library',*shaders),branch('Texture library',*textures)


def check(path,salt):
    model.source_data()
    last.current_arch()
    data = np.load(OUT/'verified.npz')
    assert str(data['source'])==sha(WORK.read_bytes())
    names = data['names'].tolist()
    assert names[2]=='ast_rock_dynamic1'
    before = np.load(last.OUT/'verified.npz')
    prior = json.loads((last.OUT/'export.json').read_text())
    assert prior['model_sha256']==BEFORE
    bake = json.loads((OUT/'bake.json').read_text())
    assert salt==bake['salt']
    assert sha((last.OUT/'arch_ast1_texture_study.blend').read_bytes())==bake['source']
    compressed = json.loads((OUT/'compression.json').read_text())
    local = materials(path)
    shared = materials(MAT)
    assert len(local)==3 and not local.keys() & shared.keys()
    pages = {}
    bindings = {}
    for row in bake['pages']:
        slot = row['slot']
        name = names[slot]
        assert name=='a1_'+row['name']+'_'+salt and row['overlaps']==0
        mat = local[CRC(name)]
        diffuse = name+'.tga'
        assert mat['name']==name and mat['texture']==diffuse and mat['kind']=='DcDt'
        payload = mat['blob']
        assert sha(payload)==compressed[row['name']]['_upload']['sha256']
        assert payload[:4]==b'DDS ' and payload[84:88]==b'DXT1'
        assert struct.unpack_from('<II',payload,12)==(2048,2048)
        assert struct.unpack_from('<I',payload,28)==(12,)
        assert len(payload)==128+sum(max(1,512>>i)**2*8 for i in range(12))
        pages[name] = payload
        bindings[name] = dict(texture=diffuse,crc=hex(CRC(diffuse)),sha256=sha(payload),
                              slot=slot,format='DXT1',size=2048,mips=12)
    assert len(set(sha(payload) for payload in pages.values()))==3
    bindings[names[2]] = last.read_materials()[names[2]]
    report = model.verify(path,data,salt,names,WORK,libraries(pages))
    report.update(previous=BEFORE,study_sha256=bake['source'],bindings=bindings,bytes=path.stat().st_size)
    for i,resource in enumerate(report['resources']):
        mesh = data['mesh'+str(i)]
        old = before['mesh'+str(i)]
        faces = data['mat'+str(i)]
        assert np.array_equal(faces,before['mat'+str(i)])
        assert np.array_equal(mesh[:,:,:6],old[:,:,:6])
        assert np.array_equal(mesh[faces==2],old[faces==2])
        uv = mesh[faces!=2,:,6:]
        assert uv.min()>0 and uv.max()<1
        resource['area_percent'] = prior['resources'][i]['area_percent']
    return report


def arch_bindings(report):
    references = json.loads((last.OUT/'references.json').read_text())
    private = []
    for name,row in report['bindings'].items():
        if name!='ast_rock_dynamic1':
            private.extend((name,row['texture']))
    private.extend(r['resource'] for r in report['resources'])
    ids = {CRC(name) for name in private}
    assert len(ids)==len(private)
    # Check the object libraries used in Arch for identity collisions.
    hits = []
    for filename in references['files']:
        path = Path(filename)
        if path==DATA/MODEL:
            continue
        _,roots = native.mesh.read_tree(path.read_bytes())
        for key,node in native.mesh.walk(roots):
            parts = key.lower().split('/')
            if parts[-3] in ('material library','texture library','vmeshlibrary'):
                assert CRC(parts[-2]) not in ids,(key,path)
                if parts[-2]=='ast_rock_dynamic1':
                    hits.append(path)
    assert set(hits)=={MAT}
    (OUT/'references.json').write_text(json.dumps(dict(files=references['files'],private=private,
        collisions=[],iron=str(MAT)),indent=2))


def build():
    prior = json.loads((last.OUT/'export.json').read_text())
    assert prior['model_sha256']==BEFORE and last.check(DATA/MODEL,prior['salt'])==prior
    stage = folder(STAGE)
    target = safe(STAGE/'DATA'/MODEL)
    assert stage.data_path(MODEL)==target and not target.exists()
    assert not (OUT/'export.json').exists()
    bake = json.loads((OUT/'bake.json').read_text())
    data = np.load(OUT/'verified.npz')
    names = data['names'].tolist()
    pages = {}
    for row in bake['pages']:
        name = names[row['slot']]
        pages[name] = (OUT/(row['name']+'_upload.dds')).read_bytes()
    blob = model.export(data,bake['salt'],names,libraries(pages))
    stage.sync_data_file(MODEL,blob)
    report = check(target,bake['salt'])
    arch_bindings(report)
    (OUT/'export.json').write_text(json.dumps(report,indent=2))
    print(report['model_sha256'],report['bytes'],report['resources'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks require normal Python mode')
    if sys.argv[1:]==['build']:
        build()
    elif sys.argv[1:]==['install']:
        last.install(OUT,BEFORE,check)
    elif sys.argv[1:]==['review']:
        last.review(OUT,check)
    else:
        raise SystemExit('Specify build, install or review')

