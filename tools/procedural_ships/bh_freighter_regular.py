"""Offline BHF20 Refit 02 in the original Liberty material library."""
from collections import Counter
import json
import os
from pathlib import Path
import struct
import uuid

from bh_freighter_release import WORK as REFIT, NAME as SOURCE, audit, extract, mesh, read, sha, write
import bh_freighter_collision as bc
import check_bhf20_native as native

NAME = 'bh_freighter'
OUT = REFIT.parents[1]/NAME
ASSETS = OUT/'assets'
SHIPS = Path('D:/Games/FL_MOD/DATA/SHIPS')
LIVE = SHIPS/'BOUNTY_HUNTER'/SOURCE
MAT = SHIPS/'LIBERTY/li_playerships.mat'
MAT_HASH = '3977b98d4f55ccb9625fe0e8d3bf3b90d0609b3ec968277cff895c69631deeb8'
BLEND = REFIT/(SOURCE+'.blend')


def save(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2),encoding='utf8')


def palette():
    assert sha(MAT)==MAT_HASH==sha(LIVE.parent/MAT.name)
    table = audit.material_table([MAT])
    colors = {}
    mapping = {}
    for key,source in read(REFIT/'palette.json').items():
        mat = table[mesh.crc(key)]
        assert mat['name']==key
        assert mat['texture']==source['texture'].removeprefix('pir_')
        picture = None
        if mat['texture']:
            picture = 'palette/'+Path(mat['texture']).stem+'.png'
            assert mat['image'] is not None
            if not (OUT/picture).exists():
                mat['image'].save(OUT/picture)
        colors[key] = dict(name=key,texture=mat['texture'],kind=mat['kind'],image=picture,
                           colour=mat['colour'].tolist())
        mapping[source['name']] = key
    assert len(mapping)==12 and len(set(mapping.values()))==12
    assert {a for a,b in mapping.items() if a==b}=={'engine_grill01','weaponplate2'}
    save('palette.json',colors)
    return colors,mapping


def rebind(nodes,names,materials):
    # Only the group header CRC changes in a VMeshData. Keep the entire vertex
    # stream, group ranges, index order and wire backing coordinates byte-exact.
    ids = {mesh.crc(a):mesh.crc(b) for a,b in names.items()}
    keys = {mesh.crc(a):mesh.crc(b) for a,b in materials.items()}
    used = Counter()
    for node in nodes[0].children:
        if node.name.endswith('.3db'):
            node.name = names[node.name]
    for node in mesh.child(nodes[0],'VMeshLibrary').children:
        node.name = names[node.name]
    for path,node in mesh.walk(nodes):
        if node.name=='File name':
            node.blob = names[mesh.string(node.blob)].encode('ascii')+b'\0'
        elif node.name=='VMeshData':
            blob = bytearray(node.blob)
            for i,(crc,start,end,count,pad) in enumerate(audit.decode(node.blob)[1]):
                struct.pack_into('<I',blob,16+12*i,keys[crc])
                used[keys[crc]] += 1
            node.blob = bytes(blob)
        elif node.name in ('VMeshRef','VWireData'):
            blob = bytearray(node.blob)
            crc = struct.unpack_from('<I',blob,4)[0]
            struct.pack_into('<I',blob,4,ids[crc])
            node.blob = bytes(blob)
    return used


def resources(root):
    lib = mesh.child(root,'VMeshLibrary')
    table = {mesh.crc(n.name):n.name for n in lib.children}
    assert len(table)==len(lib.children)
    parts = {mesh.string(n.blob) for path,n in mesh.walk([root]) if path.endswith('/File name')}
    assert parts=={n.name for n in root.children if n.name.endswith('.3db')}
    refs = []
    counts = [0,0,0]
    wire = 0
    models = {mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in lib.children}
    for path,n in mesh.walk([root]):
        if n.name not in ('VMeshRef','VWireData'):
            continue
        key = struct.unpack_from('<I',n.blob,4)[0]
        refs.append(table[key])
        if n.name=='VWireData':
            wire += struct.unpack_from('<H',n.blob,12)[0]//2
        else:
            level = int(path.split('/')[-3].removeprefix('Level'))
            counts[level] += sum(len(g['corners']) for g in audit.extract(n.blob,models))
    assert sorted(refs)==sorted(table.values())
    return sorted(parts|set(refs)),counts,wire


def convert(source,target,record,mapping,private):
    assert sha(source)==record['sha256']
    raw = source.read_bytes()
    header,nodes = mesh.read_tree(raw)
    names,counts,edges = resources(nodes[0])
    salt = uuid.uuid4().hex[:12]
    assert all(record['salt'] in n for n in names)
    renamed = {n:n.replace(SOURCE,NAME).replace(record['salt'],salt) for n in names}
    for name in renamed.values():
        key = mesh.crc(name)
        assert key not in private
        private.add(key)
    used = rebind(nodes,renamed,mapping)
    # Keep the release manifest layout for the ship, its wire data and the caps.
    def meshes(old):
        return {renamed[k]:dict(v,crc=mesh.crc(renamed[k])) for k,v in old.items()}
    if source.suffix=='.cmp':
        index = {}
        for owner,part in record['resources'].items():
            file = renamed[part['file']]
            entry = dict(file=file,file_crc=mesh.crc(file),meshes=meshes(part['meshes']))
            if 'wire' in part:
                wire = renamed[part['wire']]
                entry.update(wire=wire,wire_crc=mesh.crc(wire),edges=part['edges'])
            index[owner] = entry
    else:
        index = meshes(record['resources'])
    result = write(target,header,nodes[0],salt,index)
    new_header,loaded = mesh.read_tree(target.read_bytes())
    assert resources(loaded[0])==(sorted(renamed.values()),counts,edges)
    assert all(SOURCE not in n for n in renamed.values())
    for path,n in mesh.walk(loaded):
        if n.name=='VMeshData':
            for group in audit.decode(n.blob)[1]:
                assert group[0] in used
    # Revert only the two allowed substitutions in memory. All remaining bytes
    # must match the installed file, including animation, damage pivots and HPs.
    rebind(loaded,{v:k for k,v in renamed.items()},{v:k for k,v in mapping.items()})
    assert mesh.write_tree(new_header,loaded)==raw
    result.update(source=str(source),source_sha256=record['sha256'],resource_names=renamed,
                  counts=counts,edges=edges,reverse_byte_check=True,
                  material_groups={k:used[mesh.crc(k)] for k in mapping.values() if used[mesh.crc(k)]})
    if source.suffix=='.cmp':
        result['animated'] = record['animated']
        before,after = extract(source),extract(target)
        assert len(after['hardpoints'])==63
        assert after['hardpoints']==[dict(h,source_submodel=renamed[h['source_submodel']])
                                     for h in before['hardpoints']]
        assert counts==[6338,2906,648] and edges==140
        if record['animated']:
            save('controls.json',after)
    return result


def build():
    if ASSETS.exists():
        raise FileExistsError('Keep issued bh_freighter and any manual changes')
    verified = read(REFIT/'installation.json')['verified']
    old = read(REFIT/'manifest.json')
    assert len(verified)==10
    for name,digest in verified.items():
        assert sha(LIVE/name)==digest==sha(REFIT/'assets'/name), name
    assert sha(BLEND)==read(REFIT/'scene.json')['sha256']
    ASSETS.mkdir(parents=True)
    (OUT/'palette').mkdir()
    colors,mapping = palette()
    report = dict(name=NAME,revision='BHF20 Refit 02',installed=False,
                  source_blend=str(BLEND),source_blend_sha256=sha(BLEND),
                  library=str(MAT),library_sha256=sha(MAT),palette=colors,materials=mapping,
                  exports=[],caps={},sur=old['sur'],sur_files={})
    for key in ('triangles','draws','switch','parents','receivers'):
        report[key] = old[key]
    private = set()
    for entry in [*old['exports'],*old['caps'].values()]:
        root = mesh.read_tree(Path(entry['path']).read_bytes())[1][0]
        private.update(mesh.crc(n) for n in resources(root)[0])
    for entry in old['exports']:
        source = Path(entry['path'])
        if entry['animated']:
            source = LIVE/source.name
            target = ASSETS/(NAME+'.cmp')
        else:
            target = OUT/(NAME+'_review_open.cmp')
        report['exports'].append(convert(source,target,entry,mapping,private))
    for owner,entry in old['caps'].items():
        source = LIVE/Path(entry['path']).name
        target = ASSETS/source.name.replace(SOURCE,NAME)
        cap = convert(source,target,entry,mapping,private)
        cap['sur_sha256'] = entry['sur_sha256']
        report['caps'][owner] = cap
    for name,digest in verified.items():
        if not name.endswith('.sur'):
            continue
        source = LIVE/name
        target = ASSETS/name.replace(SOURCE,NAME)
        target.write_bytes(source.read_bytes())
        assert sha(target)==digest
        parts = bc.sur_parts(target.read_bytes())
        for part,chunks in parts:
            bc.surface(dict(chunks)[b'surf'])
        report['sur_files'][target.name] = digest
    assert len(report['sur_files'])==5
    assert len(list(ASSETS.iterdir()))==10
    entries = [*report['exports'],*report['caps'].values()]
    assert len({f['salt'] for f in entries})==6
    assert {k for f in entries for k in f['material_groups']}==set(colors)
    assert all(sha(LIVE/n)==v for n,v in verified.items())
    save('manifest.json',report)
    for f in entries:
        print(Path(f['path']).name, f['counts'],f['salt'])


def check_native():
    env = os.environ.copy()
    env['PATH'] = str(native.GAME/'bin')+';'+env['PATH']
    results = [native.validate(Path(f['path']),f['animated'],env)
               for f in read(OUT/'manifest.json')['exports']]
    dll = native.GAME/'bin/EngBase.dll'
    save('native_check.json',dict(engbase=str(dll),dll_sha256=sha(dll),checks=results))


def validate():
    import numpy as np
    from PIL import Image
    from check_bhf20_release import topology

    report = read(OUT/'manifest.json')
    scene = read(OUT/'scene.json')
    playback = read(OUT/'native_check.json')['checks']
    assert scene['sha256']==sha(OUT/(NAME+'.blend')) and scene['reopened']
    assert scene['markers']==63 and scene['meshes']==171 and scene['frames']==241
    assert sha(MAT)==report['library_sha256']==sha(LIVE.parent/MAT.name)
    textures = audit.material_table([MAT])
    colors = report['palette']
    for name,info in colors.items():
        current = textures[mesh.crc(name)]
        assert current['name']==name and current['texture']==info['texture']
        assert 'pir_' not in name+info['texture']
        if info['image']:
            file = OUT/info['image']
            assert sha(file)==scene['packed'][file.name]
            with Image.open(file) as image:
                assert np.array_equal(image,current['image'])
    geometry = read(REFIT/'geometry.json')
    levels = [geometry['objects'],read(REFIT/'medium.json'),read(REFIT/'far.json')]
    for level in levels:
        for obj in level:
            for name,tri in obj['triangles']:
                if 'metal' in (name+colors[name]['texture']).lower():
                    assert obj['label'] in ('Cargo bay','Roof hatch')
    angles = read(REFIT/'caps.json')
    private = set()
    hashes = {}
    groups = Counter()
    for entry in [*report['exports'],*report['caps'].values()]:
        path = Path(entry['path'])
        assert sha(path)==entry['sha256'] and entry['reverse_byte_check']
        hashes[path.name] = sha(path)
        root = mesh.read_tree(path.read_bytes())[1][0]
        names,totals,edges = resources(root)
        assert sorted(entry['resource_names'].values())==names
        for name in names:
            assert entry['salt'] in name and mesh.crc(name) not in private
            private.add(mesh.crc(name))
        lib = mesh.child(root,'VMeshLibrary')
        models = {mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in lib.children}
        for verts,draws,indices in models.values():
            for key,first,last,count,pad in draws:
                material = textures[key]['name']
                assert material in colors
                groups[material] += 1
        if path.suffix=='.cmp':
            parts = extract(path)['components']
            assert edges==140 and totals==report['triangles']
            assert len(extract(path)['hardpoints'])==63
            source = levels
        else:
            owner, = [k for k,v in report['caps'].items() if v['path']==entry['path']]
            parts = {'':owner}
            source = angles[owner]['levels']
        for filename,owner in parts.items():
            parent = mesh.child(root,filename) if filename else root
            multi = mesh.child(parent,'MultiLevel')
            for i,level in enumerate(source):
                part = mesh.child(mesh.child(multi,'Level'+str(i)),'VMeshPart')
                decoded = audit.extract(mesh.child(part,'VMeshRef').blob,models)
                expected = {}
                for obj in level:
                    if obj['owner']==owner:
                        for mat,tri in obj['triangles']:
                            expected.setdefault(mesh.crc(mat),[]).append(tri)
                assert [g['material'] for g in decoded]==list(expected)
                for g in decoded:
                    assert np.array_equal(g['corners'],np.array(expected[g['material']],'<f4'))
                if not filename:
                    topology(np.concatenate([g['corners'] for g in decoded]))
    assert set(groups)==set(colors)
    for check,model in zip(playback,report['exports'],strict=True):
        assert check['sha256']==model['sha256'] and check['hardpoints']==63
    for name,digest in report['sur_files'].items():
        hashes[name] = sha(ASSETS/name)
        assert hashes[name]==digest==sha(LIVE/name.replace(NAME,SOURCE))
    assert {f.name for f in ASSETS.iterdir()}==set(hashes)-{NAME+'_review_open.cmp'}
    for name,digest in read(REFIT/'installation.json')['verified'].items():
        assert sha(LIVE/name)==digest
    assert sha(BLEND)==report['source_blend_sha256']
    save('validation.json',dict(files=hashes,library=str(MAT),material_groups=groups,
         private_resource_crcs=len(private),triangles=report['triangles'],wire=140,
         triangles_uv_normals_exact=True,all_caps_closed=True,sur_unchanged=True,
         native=playback,working_scene=scene,installed=False))
    print('Verified',len(hashes),'files including open review,',len(private),'private resources')


if __name__=='__main__':
    import sys
    if '--validate' in sys.argv:
        validate()
    else:
        build()
        check_native()
