"""Give only the existing cabin walls of bh_freighter a two-sided material."""
from collections import Counter
import json
import os
from pathlib import Path
import uuid
import numpy as np

from bh_freighter_regular import (OUT as BASE, MAT, MAT_HASH, REFIT, SHIPS, audit,
                                   extract, mesh, native, read, rebind, resources, sha, write)
from bh_freighter_release import reference

OUT = BASE/'cockpit_01'
LIVE = SHIPS/'BOUNTY_HUNTER/BH_FREIGHTER'
PL = SHIPS.parents[1]/'Assets/Pythonlancer/assets/ships/bounty_hunter/bh_freighter'
CMP = 'bh_freighter.cmp'
BLEND = BASE/'bh_freighter.blend'
PILOT = SHIPS.parent/'EQUIPMENT/MODELS/PILOT/ship_pilot_trent.3db'
WALLS = {'freighter1':'freighter1_2side', 'liberty1_256':'liberty1_256_2side'}


def save(name, value):
    (OUT/name).write_text(json.dumps(value,indent=2),encoding='utf8')


def source():
    manifest = read(BASE/'manifest.json')
    assert sha(MAT)==manifest['library_sha256']==MAT_HASH
    assert sha(BLEND)==read(BASE/'scene.json')['sha256']
    for name,digest in read(BASE/'installation.json')['verified'].items():
        assert sha(LIVE/name)==sha(PL/name)==sha(BASE/'assets'/name)==digest, name
    table = audit.material_table([MAT])
    for old,new in WALLS.items():
        a,b = table[mesh.crc(old)], table[mesh.crc(new)]
        assert a['kind']=='DcDt' and b['kind']=='DcDtTwo'
        assert a['texture']==b['texture'] and np.array_equal(a['colour'],b['colour'])
        manifest['palette'][new] = dict(manifest['palette'][old], name=new,kind=b['kind'])
    assert table[mesh.crc('L_glass')]['kind']=='DcDtOcOt'
    manifest.update(revision='BHF20 Refit 02 / cockpit 01',source_blend=str(BLEND),
                    source_blend_sha256=sha(BLEND),materials=WALLS,installed=False)
    return manifest


def panels(level):
    frame, = [o for o in level if o['owner']=='Root' and o['label']=='LI window frame']
    return {(mesh.crc(mat),np.asarray(tri,'<f4').tobytes()):mesh.crc(WALLS[mat])
            for mat,tri in frame['triangles'] if mat in WALLS}


def regroup(groups, selected):
    # Match the author's original triangles including UV seams and split normals.
    # A full material group would also select unrelated exterior hull panels.
    by_material = {}
    pending = selected.copy()
    for group in groups:
        key = group['material']
        for tri in group['corners'].astype('<f4'):
            material = pending.pop((key,tri.tobytes()),key)
            by_material.setdefault(material,[]).append(tri)
    assert not pending
    return [dict(material=key,unused=0,corners=np.stack(tris)) for key,tris in by_material.items()]


def signature(groups):
    return Counter((g['material'],tri.tobytes()) for g in groups for tri in g['corners'].astype('<f4'))


def root_level(root, index, info):
    name = list(info['meshes'])[index]
    multi = mesh.child(mesh.child(root,info['file']),'MultiLevel')
    level = mesh.child(multi,'Level'+str(index))
    ref = mesh.child(mesh.child(level,'VMeshPart'),'VMeshRef')
    vms = mesh.child(mesh.child(mesh.child(root,'VMeshLibrary'),name),'VMeshData')
    groups = audit.extract(ref.blob,{mesh.crc(name):audit.decode(vms.blob)})
    return name,ref,vms,groups


def export(entry, ids, palette, selections):
    src = LIVE/CMP if entry['animated'] else Path(entry['path'])
    assert sha(src)==entry['sha256']
    header,nodes = mesh.read_tree(src.read_bytes())
    original,counts,edges = resources(nodes[0])
    salt = uuid.uuid4().hex[:12]
    names = {n:n.replace(entry['salt'],salt) for n in original}
    assert all(salt in name for name in names.values())
    for name in names.values():
        assert mesh.crc(name) not in ids
        ids.add(mesh.crc(name))
    same = {k:k for k in palette}
    rebind(nodes,names,same)
    index = {}
    for owner,old in entry['resources'].items():
        part = dict(old,file=names[old['file']])
        part['file_crc'] = mesh.crc(part['file'])
        part['meshes'] = {names[n]:dict(info,crc=mesh.crc(names[n])) for n,info in old['meshes'].items()}
        if 'wire' in old:
            part['wire'] = names[old['wire']]
            part['wire_crc'] = mesh.crc(part['wire'])
        index[owner] = part
    changes = []
    for lod,selected in enumerate(selections):
        name,ref,vms,original_groups = root_level(nodes[0],lod,index['Root'])
        updated = regroup(original_groups,selected)
        changes.append((ref.blob,vms.blob,signature(updated)))
        vms.blob,vertices = mesh.pack(updated)
        ref.blob = reference(name,vms.blob,vertices)
        index['Root']['meshes'][name].update(vertices=len(vertices),groups=len(updated))
        assert len(updated)==len(original_groups)+1
    target = OUT/'stage'/CMP if entry['animated'] else OUT/src.name
    target.parent.mkdir(exist_ok=True)
    assert not target.exists(),target
    result = write(target,header,nodes[0],salt,index)
    h,loaded = mesh.read_tree(target.read_bytes())
    assert resources(loaded[0])==(sorted(names.values()),counts,edges)
    assert counts==[6338,2906,648] and edges==140
    actual = extract(target)
    assert actual['hardpoints']==[dict(hp,source_submodel=names[hp['source_submodel']])
                                   for hp in extract(src)['hardpoints']]
    if entry['animated']:
        save('controls.json',actual)
    # Compare every changed triangle, then prove byte equality on everything else.
    for lod,(ref_blob,vms_blob,expected) in enumerate(changes):
        name,ref,vms,groups = root_level(loaded[0],lod,index['Root'])
        assert signature(groups)==expected
        ref.blob,vms.blob = ref_blob,vms_blob
    rebind(loaded,{v:k for k,v in names.items()},same)
    assert mesh.write_tree(h,loaded)==src.read_bytes()
    groups = entry['material_groups'].copy()
    groups['liberty1_256_2side'] = 2
    result.update(source=str(src),source_sha256=sha(src),animated=entry['animated'],
                  material_groups=groups,resource_names=names,counts=counts,edges=edges,
                  reverse_byte_check=True,changed_faces=[len(s) for s in selections]+[0])
    return result


def preview_pilot():
    # Offline camera reference. FClientShipGameobj subtracts HpConnect in ship space.
    actor = extract(LIVE/CMP)
    mount, = [hp for hp in actor['hardpoints'] if hp['name']=='HpPilot']
    assert mount['owner']=='Root'
    hp = mount['values']
    nodes = mesh.read_tree(PILOT.read_bytes())[1]
    root = nodes[0]
    offset, = [n.blob for k,n in mesh.walk(nodes) if k.endswith('/HpConnect/Position')]
    origin = np.array(hp['Position'])-np.frombuffer(offset,'<f4')
    rotation = np.reshape(hp['Orientation'],(3,3))
    lib = {mesh.crc(item.name):audit.decode(mesh.child(item,'VMeshData').blob)
           for item in mesh.child(root,'VMeshLibrary').children}
    ref = mesh.child(mesh.child(root,'VMeshPart'),'VMeshRef')
    table = audit.material_table([PILOT])
    folder = OUT/'preview'
    folder.mkdir(exist_ok=True)
    colors = {}
    triangles = []
    for group in audit.extract(ref.blob,lib):
        material = table[group['material']]
        name = material['name']
        path = folder/(name+'.png')
        material['image'].save(path)
        colors[name] = dict(image=path.name,colour=material['colour'].tolist(),kind=material['kind'])
        t = group['corners'].astype(float)
        t[:,:,:3] = t[:,:,:3]@rotation.T+origin
        t[:,:,3:6] = t[:,:,3:6]@rotation.T
        triangles.extend((name,face.tolist()) for face in t)
    save('preview/pilot.json',dict(source=str(PILOT),sha256=sha(PILOT),label='Review pilot',
                                   colors=colors,triangles=triangles))


def main():
    report = source()
    OUT.mkdir(exist_ok=True)
    selections = [panels(read(REFIT/'geometry.json')['objects']),panels(read(REFIT/'medium.json'))]
    assert [len(s) for s in selections]==[78,40]
    ids = {mesh.crc(name) for e in [*report['exports'],*report['caps'].values()]
           for name in e['resource_names'].values()}
    report['exports'] = [export(entry,ids,report['palette'],selections) for entry in report['exports']]
    report['draws'] = [45,43,21]
    save('manifest.json',report)
    env = os.environ.copy()
    env['PATH'] = str(native.GAME/'bin')+';'+env['PATH']
    results = [native.validate(Path(entry['path']),entry['animated'],env) for entry in report['exports']]
    save('native_check.json',results)
    preview_pilot()
    print('Unchanged geometry, UVs and controls. Updated 78 + 40 wall triangles.')


if __name__=='__main__':
    main()
