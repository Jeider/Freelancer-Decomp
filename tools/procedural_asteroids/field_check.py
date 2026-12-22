"""Verify exported resources and run the actual client finish selector on merged cubes."""
import csv
import io
import json
from pathlib import Path
import struct
import subprocess
import numpy as np

import retail_plan as plan
from refine import encode_vertices
from study import compiler_env
from trial_shapes import FIELDS, OUT, WORK, MODELS, SHARP, retail
from trial_export import DEST, read, sha


def resources(row, salt, ids):
    source = retail(row['key'])
    current = plan.CURRENT/plan.MODELS/source.name
    target = DEST/source.name
    assert sha(source)==row['source_sha256'] and sha(current)==row['current_sha256']
    assert sha(target)==row['sha256']
    assert sha(current.with_suffix('.sur'))==row['sur_sha256']==sha(source.with_suffix('.sur'))
    nodes = plan.nodes(target)
    old = plan.nodes(current)
    for label in ('Switch2','Position','Orientation'):
        assert [n.blob for n in nodes if n.name==label]==[n.blob for n in old if n.name==label]
    assert plan.mesh(target)[2]['hp']==plan.mesh(current)[2]['hp']
    names = [n.name for n in nodes if n.name.endswith('.vms')]
    assert names==([name for _,name in row['lod_map']] or [row['vms']])
    refs = [n.blob for n in nodes if n.name=='VMeshRef']
    previous = [n.blob for n in old if n.name=='VMeshRef']
    assert len(names)==len(refs)==len(previous)
    for i,name in enumerate(names):
        crc = plan.utf.crc(name)
        assert salt in name and crc not in ids and struct.unpack_from('<I',refs[i],4)[0]==crc
        ids.add(crc)
        if i:
            assert refs[i][:4]+refs[i][8:]==previous[i][:4]+previous[i][8:]
    assert [n.blob for n in nodes if n.name=='VMeshData'][1:]==[n.blob for n in old if n.name=='VMeshData'][1:]
    wire = next(n.blob for n in nodes if n.name=='VWireData')
    original = next(n.blob for n in plan.nodes(source) if n.name=='VWireData')
    assert wire[4:8]==refs[0][4:8] and wire[:4]+wire[8:]==original[:4]+original[8:]
    h,material,v,f = read(target)
    _,base,before,_ = read(source)
    assert h[4]==0x252 and material==base and material[0]==read(current)[1][0]
    assert np.array_equal(v[:len(before),:3],before[:,:3])
    if f.min()<len(before):
        # A flat, unchanged glass corner may pack to exactly the same bytes
        # as a wire vertex. Verify position, normal, both UV sets and colour.
        assert SHARP and row['key'].startswith('badlands_') and before.shape[1]==8
        shared = np.unique(f[f<len(before)])
        expected = np.c_[before[shared],before[shared,6:8],np.ones((len(shared),4))]
        assert np.array_equal(v[shared],expected)
    if SHARP:
        # A retained VWire prefix alone says nothing about the rendered tips.
        original = set(map(tuple,plan.mesh(source)[0]))
        assert original.issubset(set(map(tuple,v[f.ravel(),:3]))),source
        with np.load(WORK/(row['key']+'_low.npz')) as mesh:
            assert np.array_equal(v[f,6:10],mesh['uv'].astype('f'))
            assert np.array_equal(v[f,:3],mesh['points'][mesh['faces']].astype('f'))
        edge = np.roll(v[f,:3],1,axis=1)-v[f,:3]
        area2 = np.linalg.norm(np.cross(edge[:,0],edge[:,1]),axis=1)
        longest = np.sort(np.linalg.norm(edge,axis=2),axis=1)[:,1:]
        assert (area2/longest.prod(axis=1)).min()>np.sin(np.radians(1)),source
    for start in (6,8):
        uv = v[f,start:start+2]
        a,b = uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
        assert np.all(np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])>0)


def chunk(path):
    h,_,v,f = read(path)
    # CopyVertexData supplies default white diffuse for uncoloured models.
    # The field's rotations and offsets do not change this channel or the indices.
    if h[4]==0x112:
        v = np.c_[v,v[:,6:8]]
    if h[4]!=0x252:
        v = np.c_[v,np.ones((len(v),4))]
    return encode_vertices(v,0x252),f.ravel()


def merge(stream, slots, meshes, finish):
    vertices = bytearray()
    indices = []
    for name in slots:
        data,idx = meshes[name]
        indices.append(idx+len(vertices)//44)
        vertices.extend(data)
    indices = np.concatenate(indices)
    count = len(vertices)//44
    assert 0<=indices.min()<=indices.max()<count<=plan.VERTEX_CAP
    assert len(indices)<=plan.INDEX_CAP
    stream.write(struct.pack('<III',count,len(indices),finish))
    stream.write(vertices)
    stream.write(indices.astype('<u2').tobytes())
    return count,len(indices)


def main():
    if not FIELDS:
        raise SystemExit('Use --fields to verify the complete set.')
    manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    models = manifest['models']
    assert [r['key'] for r in models]==list(MODELS)
    assert len(list(DEST.glob('*.3db')))==len(models)
    ids = set()
    for row in models:
        resources(row,manifest['salt'],ids)

    fields,_,_ = plan.fields()
    with (OUT/'cubes.csv').open(encoding='utf-8-sig') as file:
        audit = list(csv.DictReader(file))
    assert len(fields)==len(audit)==286
    finishes = {r['name']:r['finish'] for r in models}
    installed = {}
    if SHARP:
        previous = {}
        for folder in (OUT.parent.parent,OUT.parent):
            manifest_before = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
            for r in manifest_before['models']:
                previous[r['name']] = r
        for r in previous.values():
            path = plan.CURRENT/plan.MODELS/(r['name']+'.3db')
            assert sha(path)==r['sha256'],path
            installed[r['name']] = r['finish']
        finishes = {**installed,**finishes}
    names = {name for field in fields for name in field['slots']}
    assert finishes.keys()<=names
    old = {name:chunk(plan.CURRENT/plan.MODELS/(name+'.3db')) for name in names}
    new = old.copy()
    stream = io.BytesIO()
    stream.write(struct.pack('<I',len(models)+2*len(fields)))
    for row in models:
        name,finish = row['name'],row['finish']
        new[name] = chunk(DEST/(name+'.3db'))
        merge(stream,[name],new,finish)
    marked = mixed = 0
    for field,row in zip(fields,audit):
        assert field['set']==row['source'] and field['file']==row['file']
        slots = field['slots']
        classes = {finishes.get(name,0) for name in slots}
        finish = next(iter(classes)) if len(classes)==1 else 0
        marked += int(finish!=0)
        mixed += int(len(classes)>1)
        old_classes = {installed.get(name,0) for name in slots}
        old_finish = next(iter(old_classes)) if len(old_classes)==1 else 0
        if SHARP:
            assert finish==old_finish
        _,before = merge(stream,slots,old,old_finish)
        nv,ni = merge(stream,slots,new,finish)
        assert before==3*int(row['installed']) and nv==int(row['vertices']) and ni==int(row['indices'])
        worst = sum(max(len(old[k][1]),len(new[k][1])) for k in slots)
        assert worst==3*int(row['worst_partial'])<=plan.INDEX_CAP
        assert sum(max(len(old[k][0]),len(new[k][0])) for k in slots)<=44*plan.VERTEX_CAP

    compiler,env = compiler_env()
    subprocess.run([str(compiler/'cl.exe'),'/nologo','/EHsc','/O2','/std:c++17',
                    '/I'+str(plan.ROOT/'src/include'),str(Path(__file__).with_suffix('.cpp').resolve()),
                    '/Fefield_check.exe'],cwd=WORK,env=env,check=True)
    subprocess.run([str(WORK/'field_check.exe')],cwd=WORK,input=stream.getvalue(),check=True)
    stats = dict(salt=manifest['salt'],models=len(models),vms=len(ids),cubes=len(fields),
                 touched=sum(int(r['updated_slots'])>0 for r in audit),tagged=marked,mixed=mixed,
                 peak_triangles=max(int(r['trial']) for r in audit),
                 peak_vertices=max(int(r['vertices']) for r in audit),
                 worst_partial=max(int(r['worst_partial']) for r in audit))
    (OUT/'checks.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
    print(stats)


if __name__=='__main__':
    main()
