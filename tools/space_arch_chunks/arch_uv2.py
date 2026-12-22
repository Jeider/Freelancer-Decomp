"""Independent, bed-aligned Bt coordinates for the installed Arch Crown series."""
from datetime import datetime
import json
import secrets
import struct
import subprocess
import sys
import numpy as np
from arch_beds import PROFILES
from bank_1a import BASIS
from arch_crown import (OUT as CROWN, MODELS, DATA, GAME, CRC, MAT, DETAIL, WORK as SOURCE, child,
                        check_dependencies, folder, lod_mesh, native, rename_parts, rewrite_backing,
                        safe, sha, stone, unit, write_tree)

OUT = CROWN.parent/'uv2'
WORK = OUT/'arch_uv2.blend'
STAGE = OUT/'stage'
OLD = json.loads((CROWN/'installation.json').read_text())
PERIOD = 256.0  # metres per 512px tile, also on the small loose fragments


def bed_normal(key):
    # From the actual sculpt profiles. Convert Blender Z-up to game Y-up.
    if key=='1a':
        n = unit(np.array([-.219,-.031,1.])@BASIS)
    else:
        dip,angle = np.radians(PROFILES[key][:2])
        n = np.array([-np.sin(dip)*np.cos(angle),-np.sin(dip)*np.sin(angle),np.cos(dip)])
    return np.array([n[0],n[2],-n[1]])


def shared_edges(p,normal):
    _,f = np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    f = f.reshape(-1,3)
    pairs = np.stack((f,np.roll(f,-1,1)),axis=2).reshape(-1,2)
    order = np.lexsort((pairs.max(1),pairs.min(1)))
    i = np.flatnonzero((pairs[order[:-1]]==pairs[order[1:],::-1]).all(axis=1))
    a,b = order[i],order[i+1]
    length = np.linalg.norm((p-np.roll(p,-1,1)).reshape(-1,3)[a],axis=1)
    cosine = (normal[a//3]*normal[b//3]).sum(1)
    return a,b,length,cosine


def join_planes(p,normal,candidates):
    # Join neighbours along long, shallow folds first. A whole connected patch
    # must share one acceptable projection, including its smallest triangles.
    a,b,length,cosine = shared_edges(p,normal)
    priority = length/(1.01-cosine)
    parent = list(range(len(p)))
    def root(i):
        while parent[i]!=i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for edge in np.argsort(-priority):
        if cosine[edge]<.88:
            continue
        x = root(a[edge]//3)
        y = root(b[edge]//3)
        if x!=y:
            shared = candidates[x]&candidates[y]
            if shared.any():
                candidates[x] = shared
                parent[y] = x
    return np.argmax(candidates[[root(i) for i in range(len(p))]],axis=1)


def project(key,levels):
    # Choose planes from large facets across ALL LODs. A point on a shared
    # plane keeps the same phase even where the atlas or material changes.
    p = np.vstack(levels)
    area = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    normals = unit(area)
    bed = bed_normal(key)
    axes = [bed,-bed]
    covered = abs(normals@bed) >= .94
    for i in np.argsort(-np.linalg.norm(area,axis=1)):
        if not covered[i]:
            axes.append(normals[i])
            covered |= normals@normals[i] >= .94
    axes = np.array(axes)
    # A shallow transition next to a broad slab should stay on that slab.
    # Only switch to a new projection if the old one exceeds 6.4% stretch.
    candidates = normals@axes.T >= .94
    pieces = []
    first = 0
    for xyz in levels:
        last = first+len(xyz)
        pieces.append(join_planes(xyz,normals[first:last],candidates[first:last]))
        first = last
    index = np.concatenate(pieces)
    assert np.min(np.sum(normals*axes[index],axis=1))>=.94
    u = np.cross(bed,axes)
    u[0] = u[1] = unit(np.cross([0,0,1.],bed))
    u = unit(u)
    v = np.cross(axes,u)
    frame = np.stack([u,v],axis=2)/PERIOD
    uv = (p@frame[index]).astype('<f4')
    return np.split(uv,np.cumsum(list(map(len,levels)))[:-1])


def layout():
    maps = {}
    for key,rel in MODELS.items():
        path = safe(DATA/rel)
        assert sha(path.read_bytes())==OLD['files'][key]['after'],key
        if key=='tekagi':
            # Batch geometry contains the same corners, already rotated.
            maps['tekagi_0_rock'] = np.vstack([maps['1a_0_rock'],maps['1b_0_rock']])
            continue
        levels = []
        for i in range(len(OLD['files'][key]['lods'])):
            groups = stone(lod_mesh(path,i)[0],key)
            if key=='palace':
                base = np.vstack([g['corners'][:,:,:3] for g in groups[:4]])
                spur = np.vstack([g['corners'][:,:,:3] for g in groups[4:]])
                maps['palace_0_rock'] = np.vstack([project(key,[base])[0],project('spur',[spur])[0]])
            else:
                levels.append(np.vstack([g['corners'][:,:,:3] for g in groups]))
        if levels:
            for i,uv in enumerate(project(key,levels)):
                maps[f'{key}_{i}_rock'] = uv
    return maps


def pack(groups):
    # Native 0x212. A UV2 seam can split an otherwise identical UV1 vertex.
    # Preserve the order of every triangle within its original draw group.
    vertices,indices,descriptors = [],[],[]
    for g in groups:
        rows = g['corners'].reshape(-1,10).astype('<f4')
        unique = {}
        start = len(vertices)
        for row in rows:
            key = row.tobytes()
            if key not in unique:
                unique[key] = len(unique)
                vertices.append(row)
            indices.append(unique[key])
        descriptors.append((g['material'],start,len(vertices)-1,len(rows),g['unused']))
    assert max(len(vertices),len(indices))<=65535
    blob = struct.pack('<II4H',1,4,len(groups),len(indices),0x212,len(vertices))
    blob += b''.join(struct.pack('<I4H',*g) for g in descriptors)
    return blob+np.array(indices,'<u2').tobytes()+np.array(vertices,'<f4').tobytes()


def decode(blob):
    # The general scene reader returns just UV1. Read the actual second
    # channel from the serialized vertices as well.
    _,groups,indices = native.decode(blob)
    _,_,ng,ni,fvf,nv = struct.unpack_from('<II4H',blob)
    assert fvf==0x212 and len(blob)==16+ng*12+ni*2+nv*40
    vertices = np.frombuffer(blob,'<f4',offset=16+ng*12+ni*2).reshape(nv,10)
    return vertices,groups,indices


def material_pass(root,key,tag):
    textures = child(root,'Texture library')
    old = OLD['files'][key]
    grain = tag+'_grain.tga'
    tex = child(textures,old['grain'])
    assert child(tex,'MIPS').blob==DETAIL.read_bytes()
    tex.name = grain
    names = {}
    for i,name in enumerate(old['rates']):
        mat = child(child(root,'Material library'),name)
        assert native.mesh.string(child(mat,'Type').blob)=='DetailMapMaterial'
        assert native.mesh.string(child(mat,'Dm_name').blob)==old['grain']
        # Match Ku Tgk's detailmap_ast_rock. Dacom maps detailmap_* to
        # BtDetailMapMaterial. Packed 0x40 selects UV0, 0x50 selects UV1.
        mat.name = 'detailmap_'+tag+'_'+str(i)
        names[name] = mat.name
        child(mat,'Type').blob = b'DcDtBt\0'
        child(mat,'Dt_flags').blob = struct.pack('<I',0x40)
        child(mat,'Dm_flags').blob = struct.pack('<I',0x50)
        child(mat,'Dm_flags').name = 'Bt_flags'
        child(mat,'Dm_name').blob = grain.encode()+b'\0'
        child(mat,'Dm_name').name = 'Bt_name'
        mat.children.remove(child(mat,'TileRate'))
    return grain,names


def export(key,uv):
    source = DATA/MODELS[key]
    assert sha(source.read_bytes())==OLD['files'][key]['after']
    header,roots = native.mesh.read_tree(source.read_bytes())
    root, = roots
    salt = secrets.token_hex(6)
    tag = 'su_'+salt
    libs = child(root,'VMeshLibrary')
    grain,names = material_pass(root,key,tag)
    remap = {CRC(a):CRC(b) for a,b in names.items()}
    active = {}
    for path,node in native.mesh.walk(roots):
        if not path.endswith('/VMeshRef'):
            continue
        mid = struct.unpack_from('<I',node.blob,4)[0]
        lib, = [lib for lib in libs.children if CRC(lib.name)==mid]
        mesh = child(lib,'VMeshData')
        if struct.unpack_from('<H',mesh.blob,12)[0]!=0x112:
            continue  # station hardware and wire backing retain their original streams
        level = int(path.split('/Level')[1][0]) if '/Level' in path else 0
        active[lib.name] = level
        channel = uv[f'{key}_{level}_rock']
        decoded = native.decode(mesh.blob)
        groups = native.extract(node.blob,{mid:decoded})
        offset = 0
        for i,g in enumerate(groups):
            g['unused'] = decoded[1][i][4]
            g['material'] = remap.get(g['material'],g['material'])
            v = g['corners']
            if key=='palace' and i<6:
                detail = v[:,:,6:8]
            else:
                detail = channel[offset:offset+len(v)]
                offset += len(v)
            g['corners'] = np.concatenate([v,detail],axis=2)
        assert offset==len(channel)
        mesh.blob = pack(groups)
        vertex_count = struct.unpack_from('<H',mesh.blob,14)[0]
        node.blob = node.blob[:10]+struct.pack('<H',vertex_count)+node.blob[12:]
    assert len(active)==len(OLD['files'][key]['lods'])
    renamed = {}
    rewrite_backing(root,tag,renamed)
    rename_parts(root,tag,renamed)
    return write_tree(header,roots),dict(salt=salt,renamed=renamed,materials=names,grain=grain,
        active={renamed[name]:level for name,level in active.items()},
        resources={lib.name:hex(CRC(lib.name)) for lib in libs.children})


def metrics(p,uv):
    edges = p[:,1:]-p[:,:1]
    normal = np.cross(edges[:,0],edges[:,1])
    area = np.linalg.norm(normal,axis=1)
    normal /= area[:,None]
    delta = uv[:,1:]-uv[:,:1]
    values = np.linalg.svd(np.linalg.pinv(edges)@delta,compute_uv=False)
    assert np.isfinite(values).all() and values.min()>0
    stretch = values[:,0]/values[:,1]
    pitch = 1/np.sqrt(values.prod(axis=1))
    # Compare UV phase modulo a full repeat at both ends of a shared edge.
    a,b,length,cosine = shared_edges(p,normal)
    tex = np.stack((uv,np.roll(uv,-1,1)),axis=2).reshape(-1,2,2)
    diff = tex[a]-tex[b,::-1]
    seam = np.max(abs(diff-np.rint(diff[:,:1])),axis=(1,2))>.00002
    flat = cosine>np.cos(np.radians(10))
    return dict(max_stretch=round(float(stretch.max()),5),
                min_m=round(float(pitch.min()),3),max_m=round(float(pitch.max()),3),
                avg_m=round(float(np.average(pitch,weights=area)),3),
                smooth_edges_m=int(length[flat].sum()),seams_m=int(length[seam&flat].sum()))



def read_channels(path,recipe):
    _,roots = native.mesh.read_tree(path.read_bytes())
    root, = roots
    libs = child(root,'VMeshLibrary').children
    assert {lib.name:hex(CRC(lib.name)) for lib in libs}==recipe['resources']
    data = {CRC(lib.name):child(lib,'VMeshData').blob for lib in libs}
    levels = {CRC(name):level for name,level in recipe['active'].items()}
    output = {}
    for name,node in native.mesh.walk(roots):
        if name.endswith('/VWireData'):
            assert struct.unpack_from('<I',node.blob,4)[0] in data
        if not name.endswith('/VMeshRef'):
            continue
        _,mid,start,count,index,nrefs,first,ng = struct.unpack_from('<II6H',node.blob)
        _,_,groups,refs,fvf,nv = struct.unpack_from('<II4H',data[mid])
        assert start+count<=nv and index+nrefs<=refs and first+ng<=groups
        if mid in levels:
            assert fvf==0x212 and (start,count,index,nrefs,first,ng)==(0,nv,0,refs,0,groups)
            out = native.extract(node.blob,{mid:decode(data[mid])})
            assert sum(len(g['corners'])*3 for g in out)==refs
            output[levels[mid]] = out
    assert len(output)==len(levels)
    return output


def compare(original,path,key,recipe):
    # Compare every original leaf except the updated bindings themselves.
    old = dict(native.mesh.walk(native.mesh.read_tree(original.read_bytes())[1]))
    new = dict(native.mesh.walk(native.mesh.read_tree(path.read_bytes())[1]))
    rename = {**recipe['renamed'],**recipe['materials'],OLD['files'][key]['grain']:recipe['grain']}
    for k,node in old.items():
        dest = '/'.join(rename.get(x,x) for x in k.split('/'))
        if k.endswith('/File name'):
            assert rename[native.mesh.string(node.blob)]==native.mesh.string(new[dest].blob)
        elif k.endswith(('/VMeshRef','/VWireData')):
            # Only the CRC and, for new vertex seams, the vertex count change.
            skip = 12 if k.endswith('/VMeshRef') else 8
            assert node.blob[:4]==new[dest].blob[:4] and node.blob[skip:]==new[dest].blob[skip:]
            assert node.blob[8:10]==new[dest].blob[8:10]
        elif k.endswith('/VMeshData') and k.split('/')[-2] in recipe['renamed'] and dest.split('/')[-2] in recipe['active']:
            assert struct.unpack_from('<H',node.blob,12)[0]==0x112
        elif k.split('/')[-2] in recipe['materials'] and k.split('/')[-1] in ('Type','Dm_name','Dm_flags','TileRate'):
            continue
        else:
            assert node.blob==new[dest].blob,k
    remap = {CRC(a):CRC(b) for a,b in recipe['materials'].items()}
    for level in range(len(recipe['active'])):
        a,counts,warnings = lod_mesh(original,level)
        b,new_counts,new_warnings = lod_mesh(path,level)
        assert not warnings and not new_warnings and counts==new_counts
        for g,h in zip(a,b,strict=True):
            assert remap.get(g['material'],g['material'])==h['material']
            assert np.array_equal(g['corners'],h['corners']),(key,level)


def validate(path,key,recipe):
    assert sha(safe(path).read_bytes())==recipe['after']
    _,roots = native.mesh.read_tree(path.read_bytes())
    library = child(roots[0],'Material library')
    tex = child(roots[0],'Texture library')
    assert child(child(tex,recipe['grain']),'MIPS').blob==DETAIL.read_bytes()
    rates = {}
    for old,name in recipe['materials'].items():
        mat = child(library,name)
        props = {n.name:n.blob for n in mat.children}
        assert name.startswith('detailmap_') and native.mesh.string(props['Type'])=='DcDtBt'
        assert native.mesh.string(props['Bt_name'])==recipe['grain']
        assert child(child(tex,native.mesh.string(props['Dt_name'])),'MIPS').blob.startswith(b'DDS ')
        assert props['Dt_flags']==struct.pack('<I',0x40) and props['Bt_flags']==struct.pack('<I',0x50)
        assert not {'TileRate','Dm_name','Dm_flags'}.intersection(props)
        rates[CRC(name)] = OLD['files'][key]['rates'][old]
    levels = read_channels(path,recipe)
    used = set()
    reports = []
    for level in range(len(levels)):
        groups = levels[level]
        selected = [g for g in groups if g['material'] in rates]
        used.update(g['material'] for g in selected)
        rows = np.vstack([g['corners'] for g in selected]).astype(float)
        assert np.isfinite(rows).all()
        before = np.vstack([g['corners'][:,:,6:8]*rates[g['material']] for g in selected])
        first = metrics(rows[:,:,:3],before)
        second = metrics(rows[:,:,:3],rows[:,:,8:])
        assert second['max_stretch']<1.07 and 255<second['min_m']<=second['max_m']<265,(key,level,second)
        assert abs(rows[:,:,8:]).max()<40
        reports.append(dict(triangles=sum(len(g['corners']) for g in groups),old=first,uv2=second))
    assert used==set(rates)
    return reports


def check_inputs():
    assert sha(SOURCE.read_bytes())==OLD['blend']
    assert sha(DETAIL.read_bytes())==OLD['detail']
    assert b'name = ^detailmap_.* = BtDetailMapMaterial' in (GAME/'bin/dacom.ini').read_bytes()
    check_dependencies()


def build():
    check_inputs()
    OUT.mkdir(exist_ok=True)
    assert not (OUT/'installation.json').exists()
    assert not WORK.exists()
    stage = folder(STAGE)
    result,channels = {},{}
    uv = layout()
    ids = set()
    for key,rel in MODELS.items():
        payload,recipe = export(key,uv)
        recipe.update(file=str(rel),before=OLD['files'][key]['after'],after=sha(payload),
                      bytes=len(payload),extra_bytes=len(payload)-(DATA/rel).stat().st_size)
        for name in [*recipe['resources'],*recipe['materials'].values(),recipe['grain']]:
            assert CRC(name) not in ids
            ids.add(CRC(name))
        path = safe(stage.data_path(rel))
        assert path==STAGE/'DATA'/rel
        stage.sync_data_file(rel,payload)
        compare(DATA/rel,path,key,recipe)
        recipe['levels'] = validate(path,key,recipe)
        for i,groups in read_channels(path,recipe).items():
            stem = f'{key}_{i}_rock'
            rock = groups[6:] if key=='palace' else groups
            saved = np.vstack([g['corners'][:,:,8:] for g in rock])
            assert np.array_equal(saved,uv[stem])
            channels[stem] = saved
        result[key] = recipe
        print(key,recipe['extra_bytes'],len(recipe['levels']),flush=True)
    assert len(channels)==34
    assert np.array_equal(channels['tekagi_0_rock'],np.vstack([channels['1a_0_rock'],channels['1b_0_rock']]))
    np.savez_compressed(OUT/'channels.npz',**channels)
    (OUT/'export.json').write_text(json.dumps(result,indent=2))


def installed():
    report = json.loads((OUT/'installation.json').read_text())
    assert sha(WORK.read_bytes())==report['blend']
    check_inputs()
    for key,rel in MODELS.items():
        row = report['files'][key]
        assert validate(DATA/rel,key,row)==row['levels']
        print('Verified',key,row['after'][:12])


def install():
    receipt = OUT/'installation.json'
    assert not receipt.exists()
    release = json.loads((OUT/'export.json').read_text())
    blender = json.loads((OUT/'blender.json').read_text())
    assert sha(WORK.read_bytes())==blender['blend'] and blender['source']==OLD['blend']
    assert len(blender['channels'])==34 and len(blender['materials'])==42
    coverage = json.loads((OUT/'coverage.json').read_text())
    assert coverage['arch']['after']==[0,0,0]
    gpu = json.loads((OUT/'gpu.json').read_text())
    assert gpu['export']==sha((OUT/'export.json').read_bytes())
    assert gpu['shader']==sha((GAME/'DATA_EXTRA/SHADERS/surface_material.hlsl').read_bytes())
    for name,digest in gpu['files'].items():
        assert sha((OUT/name).read_bytes())==digest
    report = dict(blend=blender['blend'],files=release,coverage=coverage,gpu=gpu,
                  extra_bytes=sum(row['extra_bytes'] for row in release.values()),
                  detail=sha(DETAIL.read_bytes()),game_launched=False)
    check_inputs()
    live,stage = folder(GAME),folder(STAGE)
    before,after = {},{}
    for key,rel in MODELS.items():
        assert rel.suffix.lower() in ('.3db','.cmp') and safe(DATA/rel)==live.data_path(rel)
        path = safe(stage.data_path(rel))
        assert path==STAGE/'DATA'/rel
        recipe = release[key]
        before[rel] = safe(DATA/rel).read_bytes()
        assert sha(before[rel])==OLD['files'][key]['after']==recipe['before']
        after[rel] = path.read_bytes()
        assert validate(path,key,recipe)==recipe['levels']
        compare(DATA/rel,path,key,recipe)
    processes = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    for exe in (b'freelancer.exe',b'flserver.exe',b'freelancer_window.exe'):
        if b'"'+exe+b'"' in processes:
            raise RuntimeError('Running: '+exe.decode())
    changed = []
    try:
        for rel,payload in after.items():
            assert (DATA/rel).read_bytes()==before[rel]
            changed.append(rel)
            live.sync_data_file(rel,payload)
            assert (DATA/rel).read_bytes()==payload
        for key,rel in MODELS.items():
            assert validate(DATA/rel,key,release[key])==release[key]['levels']
        check_inputs()
        report['installed'] = datetime.now().astimezone().isoformat()
        with receipt.open('x') as out:
            json.dump(report,out,indent=2)
    except BaseException:
        for rel in reversed(changed):
            if after[rel].startswith((DATA/rel).read_bytes()):
                live.sync_data_file(rel,before[rel])
                assert (DATA/rel).read_bytes()==before[rel]
        raise
    for rel,payload in after.items():
        path = safe(stage.data_path(rel))
        assert path==STAGE/'DATA'/rel and path.stat().st_nlink==1 and path.read_bytes()==payload
        stage.remove_data_file(rel)
        assert not path.exists()
    print('Installed and verified',len(changed),'models')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:]==['build']:
        build()
    elif sys.argv[1:]==['install']:
        install()
    elif sys.argv[1:]==['verify']:
        installed()
    else:
        raise SystemExit('Specify build, install or verify')



