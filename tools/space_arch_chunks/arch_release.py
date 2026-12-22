"""Native Arch models. Keep hardware, HUD wires, hardpoints and external MATs."""
import json
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from arch_beds import OUT, DATA, FILES, CHUNKS, NAMES, MAT, MODEL, safe, sha, lod_mesh
from ku_tgk_1a import native, Node, branch, write_tree, materials, folder, GAME, SOLARS
from regolith_1a import libraries

STAGE = OUT/'stage'
IRON = 'ast_rock_dynamic1'
CRC = native.mesh.crc
BASE = json.loads((OUT/'sources.json').read_text())
GEOMETRY = np.load(OUT/'beds.npz')
VERIFIED = np.load(OUT/'verified.npz')
PAGES = json.loads((OUT/'maps.json').read_text())
RANGES = {
    '1b':[0,12000,25000,50000,100000],
    '2a':[0,6000,15000,50000],
    '2b':[0,6000,15000,100000],
    'arch':[0,10000,20000,300000],
    'tekagi':[0,100000],
    'palace':[0,100000],
}
for key in CHUNKS[3:]:
    RANGES[key] = [0,3500,10000,100000]


def check_sources():
    for rel,digest in BASE['inputs'].items():
        assert sha(safe(DATA/rel).read_bytes())==digest,rel
    assert sha((OUT/'rocks.blend').read_bytes())==str(VERIFIED['source'])
    assert sha((OUT/'beds.npz').read_bytes())==BASE['beds']
    for label,check in PAGES.items():
        key,name = label.split('_')
        assert sha((OUT/key/(name+'_upload.dds')).read_bytes())==check
    assert len(set(PAGES.values()))==33


def iron_mips():
    # Keep the existing compressed 512 -> 1 mip chain for the tiny seams on
    # archetypes which do not load Ku Tgk. Avoid eight more 2K allocations.
    source = materials(MAT)[CRC(IRON)]['blob']
    assert source[84:88]==b'DXT1' and struct.unpack_from('<II',source,12)==(2048,2048)
    header = bytearray(source[:128])
    struct.pack_into('<III',header,12,512,512,131072)
    struct.pack_into('<I',header,28,10)
    return bytes(header)+source[128+2097152+524288:]


def rock(key,lod,tag,pages,use_shared):
    stem = key+str(lod)
    mesh = VERIFIED[stem]
    slots = GEOMETRY[stem+'_s']
    groups = []
    for slot,label in enumerate(['breccia','regolith','iron','crown']):
        corners = mesh[slots==slot]
        if not len(corners):
            continue
        name = f'{tag}_{key}_{label}'
        if slot==2:
            if use_shared:
                name = IRON
            else:
                pages[name] = iron_mips()
        else:
            pages[name] = (OUT/key/(label+'_upload.dds')).read_bytes()
        groups.append(dict(material=CRC(name),corners=corners,unused=204))
    return groups


def tekagi(tag,pages):
    groups,_,warnings = lod_mesh(DATA/MODEL)
    assert not warnings
    source = materials(DATA/MODEL)
    for i,g in enumerate(groups):
        if g['material']!=CRC(IRON):
            name = tag+'_1a_'+str(i)
            pages[name] = source[g['material']]['blob']
            g['material'] = CRC(name)
        g['unused'] = 204
    other = rock('1b',0,tag,pages,True)
    # Native rotation about Y, measured from each original centre to the batch centre.
    for block,offset,yaw in [(groups,[-3046.5,-600.,2401.],-70),(other,[3046.5,600.,-2401.],-60)]:
        r = Rotation.from_euler('y',yaw,degrees=True).as_matrix()
        for g in block:
            v = g['corners']
            v[:,:,:3] = v[:,:,:3]@r.T+offset
            v[:,:,3:6] = v[:,:,3:6]@r.T
    return groups+other


def child(node,name):
    result, = [c for c in node.children if c.name==name]
    return result


def geometry_report(mesh,closed):
    v = mesh.astype(float)
    assert np.isfinite(v).all()
    xyz = v[:,:,:3]
    edges = xyz[:,1:]-xyz[:,:1]
    normal = np.cross(edges[:,0],edges[:,1])
    dots = np.sum(normal[:,None]*v[:,:,3:6],axis=2)
    assert dots.min()>0,dots.min()
    assert abs(np.linalg.norm(v[:,:,3:6],axis=2)-1).max()<.0001
    duv = v[:,1:,6:]-v[:,:1,6:]
    assert abs(np.linalg.det(duv)).min()>0
    axes = np.linalg.svd(np.linalg.pinv(edges)@duv,compute_uv=False)
    stretch = float((axes[:,0]/axes[:,1]).max())
    assert stretch<1.78,stretch
    _,indices = np.unique(xyz.reshape(-1,3),axis=0,return_inverse=True)
    faces = indices.reshape(-1,3)
    directed = np.column_stack((faces.ravel(),np.roll(faces,-1,axis=1).ravel()))
    assert len(np.unique(directed,axis=0))==len(directed)
    boundary = 2*len(np.unique(np.sort(directed,axis=1),axis=0))-len(directed)
    if closed:
        assert boundary==0,boundary
    return dict(triangles=len(v),boundary=boundary,max_stretch=round(stretch,5))


def verify(path,key,recipe):
    source = OUT.parent/'native_sources/DATA'/FILES[key]
    if not source.exists():
        source = DATA/FILES[key]
    assert sha(safe(source).read_bytes())==BASE['inputs'][str(FILES[key])]
    old = native.mesh.read_tree(source.read_bytes())[1]
    new = native.mesh.read_tree(path.read_bytes())[1]
    flat = dict(native.mesh.walk(new))
    prev = dict(native.mesh.walk(old))
    for k,node in prev.items():
        dest = k
        for before,after in recipe['renamed'].items():
            dest = dest.replace('/'+before+'/', '/'+after+'/')
        if k.endswith(('/VMeshRef','/Switch2','/File name')):
            continue
        if k.endswith('/VMeshData') and key in ['tekagi','palace','1b']:
            continue
        if k.endswith('/VWireData'):
            assert node.blob[:4]+node.blob[8:]==flat[dest].blob[:4]+flat[dest].blob[8:]
            continue
        assert node.blob==flat[dest].blob,k
    backing = {}
    for k,n in flat.items():
        if k.endswith('/VMeshData'):
            name = k.split('/')[-2]
            assert recipe['salt'] in name
            assert CRC(name) not in backing
            backing[CRC(name)] = n.blob
        if k.endswith('/File name'):
            assert recipe['salt'] in native.mesh.string(n.blob)
    assert len(backing)==len(recipe['resources'])
    for k,n in flat.items():
        if k.endswith('/VWireData'):
            assert struct.unpack_from('<I',n.blob,4)[0] in backing
        if k.endswith('/VMeshRef'):
            _,mid,start,count,index,nrefs,first,ng = struct.unpack_from('<II6H',n.blob)
            _,_,groups,refs,fvf,nv = struct.unpack_from('<II4H',backing[mid])
            assert start+count<=nv and index+nrefs<=refs and first+ng<=groups
            if fvf==0x112:
                assert (start,count,index,nrefs,first,ng)==(0,nv,0,refs,0,groups)
                vertices = native.decode(backing[mid])[0][:,:3]
                b = np.frombuffer(n.blob,'<f4',10,20)
                assert np.max(np.linalg.norm(vertices-b[6:9],axis=1))<=b[9]+.002
    local = materials(path)
    for name,row in recipe['pages'].items():
        mat = local[CRC(name)]
        assert mat['kind']=='DcDt' and mat['texture']==row['texture']
        assert sha(mat['blob'])==row['sha256']
        blob = mat['blob']
        width = struct.unpack_from('<I',blob,16)[0]
        assert blob[84:88]==b'DXT1' and struct.unpack_from('<I',blob,28)[0]==width.bit_length()
        assert len(blob)==128+sum(max(1,width>>(i+2))**2*8 for i in range(width.bit_length()))
    if key in CHUNKS:
        switch, = [n.blob for k,n in flat.items() if k.endswith('/Switch2')]
        assert list(np.frombuffer(switch,'<f4'))==RANGES[key]
    records = []
    for lod in range(len(RANGES[key])-1):
        scene,counts,warnings = lod_mesh(path,lod)
        assert not warnings and len(counts)==len(RANGES[key])-1
        hardware = []
        if key=='arch':
            hardware = lod_mesh(source,lod)[0][3:]
            stone = scene[:len(scene)-len(hardware)]
            unchanged = scene[len(stone):]
        elif key=='palace':
            base = lod_mesh(source)[0]
            hardware = [base[i] for i in (0,3,5,6,8,9)]
            unchanged = scene[:6]
            stone = scene[6:]
        else:
            stone = scene
            unchanged = []
        assert len(unchanged)==len(hardware)
        for a,b in zip(unchanged,hardware):
            assert a['material']==b['material'] and np.array_equal(a['corners'],b['corners'])
        assert all(g['material'] in local or g['material']==CRC(IRON) for g in stone)
        mesh = np.vstack([g['corners'] for g in stone])
        record = geometry_report(mesh,key not in ['arch','palace'])
        if key=='tekagi':
            assert len(mesh)==7400+BASE['counts']['1b'][0]
            pages = {}
            expected = tekagi('sa_'+recipe['salt'],pages)
            assert len(stone)==len(expected)
            for a,b in zip(stone,expected):
                assert a['material']==b['material']
                assert np.array_equal(a['corners'],b['corners'].astype('<f4'))
        else:
            expected = []
            for part in (['palace','spur'] if key=='palace' else [key]):
                stem = part+str(lod)
                slots = GEOMETRY[stem+'_s']
                expected.extend(VERIFIED[stem][slots==j] for j in range(4))
            diff = abs(np.vstack(expected)-mesh)
            assert diff[:,:,:3].max()<.001 and diff[:,:,3:].max()<1.e-5
        record.update(hardware=counts[lod]-len(mesh),total=counts[lod])
        records.append(record)
    return dict(file=str(FILES[key]),model=sha(path.read_bytes()),bytes=path.stat().st_size,
                lods=records,distances=RANGES[key],**recipe)


def build():
    check_sources()
    assert not (OUT/'installation.json').exists()
    before = safe(DATA/SOLARS).read_bytes()
    after = static_ranges(before)
    stage = folder(STAGE)
    report = dict(blend=str(OUT/'rocks.blend'),source=str(VERIFIED['source']),
                  static_before=sha(before),static_after=sha(after),files={})
    ids = set()
    for key,rel in FILES.items():
        target = safe(STAGE/'DATA'/rel)
        assert stage.data_path(rel)==target
        content,recipe = export(key,secrets.token_hex(6))
        stage.sync_data_file(rel,content)
        assert target.read_bytes()==content
        result = verify(target,key,recipe)
        private = set(recipe['resources']) | set(recipe['pages']) | set(recipe['renamed'].values())
        for name in private:
            assert CRC(name) not in ids
            ids.add(CRC(name))
        report['files'][key] = result
        print(key,[r['total'] for r in result['lods']],result['bytes'],flush=True)
    (OUT/'export.json').write_text(json.dumps(report,indent=2))


def rename_parts(root,tag,mapping):
    for i,part in enumerate(c for c in root.children if c.name.endswith('.3db')):
        new = f'{tag}_{i}.3db'
        old = part.name
        files = [n for k,n in native.mesh.walk([root]) if k.endswith('/File name') and native.mesh.string(n.blob)==old]
        assert len(files)==1
        files[0].blob = new.encode('ascii')+b'\0'
        part.name = new
        mapping[old] = new


def rewrite_backing(root,tag,mapping):
    # The original 0x212 mesh is still referenced by hardware or HUD wire indices.
    remap = {}
    for i,lib in enumerate(child(root,'VMeshLibrary').children):
        name = f'{tag}_base{i}.vms'
        mapping[lib.name] = name
        remap[CRC(lib.name)] = CRC(name)
        lib.name = name
    for k,n in native.mesh.walk([root]):
        if k.endswith(('/VWireData','/VMeshRef')):
            old = struct.unpack_from('<I',n.blob,4)[0]
            n.blob = n.blob[:4]+struct.pack('<I',remap[old])+n.blob[8:]


def add_level(lib,groups,old,name):
    blob,vertices = native.mesh.pack(groups)
    ref = native.mesh.make_ref(old,name,blob,vertices)
    lib.children.append(branch(name,Node('VMeshData',blob)))
    return ref


def export(key,salt):
    path = DATA/FILES[key]
    header,roots = native.mesh.read_tree(path.read_bytes())
    root, = roots
    tag = 'sa_'+salt
    libs = child(root,'VMeshLibrary')
    pages = {}
    mapping = {}
    old = next(n.blob for k,n in native.mesh.walk(roots) if k.endswith('/VMeshRef'))
    if key in CHUNKS:
        if key=='1b':
            libs.children.clear()
        else:
            rewrite_backing(root,tag,mapping)
        levels = [Node('Switch2',struct.pack('<%df'%len(RANGES[key]),*RANGES[key]))]
        for lod in range(len(RANGES[key])-1):
            groups = rock(key,lod,tag,pages,key=='1b')
            name = f'{tag}_l{lod}.vms'
            ref = add_level(libs,groups,old,name)
            levels.append(branch('Level'+str(lod),branch('VMeshPart',Node('VMeshRef',ref))))
        root.children[root.children.index(child(root,'VMeshPart'))] = branch('MultiLevel',*levels)
    elif key=='arch':
        transforms,warnings = native.transforms(roots)
        assert not warnings
        part, = [p for p in root.children if p.name.startswith('asteroid_')]
        r,offset = transforms[part.name]
        inv = np.linalg.inv(r).T
        rewrite_backing(root,tag,mapping)
        levels = child(part,'MultiLevel')
        for lod in range(3):
            block = child(levels,'Level'+str(lod))
            node = child(child(block,'VMeshPart'),'VMeshRef')
            groups = rock(key,lod,tag,pages,False)
            for g in groups:
                v = g['corners']
                v[:,:,:3] = (v[:,:,:3]-offset)@inv
                v[:,:,3:6] = v[:,:,3:6]@inv
            node.blob = add_level(libs,groups,node.blob,f'{tag}_l{lod}.vms')
        rename_parts(root,tag,mapping)
    else:
        lib, = libs.children
        mapping[lib.name] = tag+'_l0.vms'
        libs.children.clear()
        if key=='tekagi':
            groups = tekagi(tag,pages)
        else:
            assert key=='palace'
            original = lod_mesh(path)[0]
            groups = [original[i] for i in (0,3,5,6,8,9)]
            for g in groups:
                g['unused'] = 204
            groups.extend(rock('palace',0,tag,pages,True))
            groups.extend(rock('spur',0,tag,pages,True))
        node, = [n for k,n in native.mesh.walk(roots) if k.endswith('/VMeshRef')]
        node.blob = add_level(libs,groups,old,tag+'_l0.vms')
        rename_parts(root,tag,mapping)
    for library in libraries(pages):
        if key=='palace':
            child(root,library.name).children.extend(library.children)
        else:
            root.children.append(library)
    recipe = dict(salt=salt,renamed=mapping,resources={lib.name:hex(CRC(lib.name)) for lib in libs.children},
                  pages={k:dict(crc=hex(CRC(k)),texture=k+'.tga',sha256=sha(d)) for k,d in pages.items()})
    return write_tree(header,roots),recipe


def static_ranges(before):
    # Only the hand-written Arch block, as for the previously released 1A.
    # Preserve the generated batch sections verbatim.
    result = before
    for key in CHUNKS:
        header = ('nickname = '+NAMES[key]+'\r\n').encode()
        assert result.count(header)==1
        start = result.index(header)
        end = result.index(b'\r\n[Solar]',start)
        assert str(FILES[key]).encode() in result[start:end].lower()
        old = ('\r\nLODranges = 0, '+str(RANGES[key][-1])+'\r\n').encode()
        assert result[start:end].count(old)==1
        new = ('\r\nLODranges = '+', '.join(map(str,RANGES[key]))+'\r\n').encode()
        pos = result.index(old,start,end)
        result = result[:pos]+new+result[pos+len(old):]
    assert sum(a!=b for a,b in zip(before.splitlines(),result.splitlines()))==8
    return result


def perimeter(triangles):
    points,indices = np.unique(triangles.reshape(-1,3),axis=0,return_inverse=True)
    faces = indices.reshape(-1,3)
    directed = np.column_stack((faces.ravel(),np.roll(faces,-1,axis=1).ravel()))
    edges,counts = np.unique(np.sort(directed,axis=1),axis=0,return_counts=True)
    assert counts.max()==2
    return points[edges[counts==1]]


def check_rim(key,path):
    original = GEOMETRY[key+'_base'][:940].astype(float)
    ring = perimeter(original)
    assert len(ring)==92
    if key=='palace':
        remove = (ring[:,:,0]>450)&(ring[:,:,0]<840)&(ring[:,:,2]>0)
        ring = ring[~remove.all(axis=1)]
        assert len(ring)==88
    start = ring[:,0]
    axis = ring[:,1]-start
    length = np.linalg.norm(axis,axis=1)
    report = []
    for lod in range(len(RANGES[key])-1):
        scene = lod_mesh(path,lod)[0]
        if key=='arch':
            scene = scene[:3 if lod==2 else 4]
        else:
            scene = scene[6:]
        xyz = np.vstack([g['corners'][:,:,[0,2,1]] for g in scene])*[1,-1,1]
        edges = perimeter(xyz)
        samples = np.vstack([edges[:,0],edges[:,1],edges.mean(1)])
        delta = samples[:,None]-start
        t = np.clip(np.sum(delta*axis,axis=2)/length**2,0,1)
        error = np.linalg.norm(delta-t[:,:,None]*axis,axis=2).min(1).max()
        diff = abs(np.linalg.norm(edges[:,1]-edges[:,0],axis=1).sum()-length.sum())
        assert error<.002 and diff<.05,(error,diff)
        report.append(dict(lod=lod,edge_count=len(edges),max_error_m=float(error),length_error_m=float(diff)))
    return report


def install():
    check_sources()
    assert not (OUT/'installation.json').exists()
    report = json.loads((OUT/'export.json').read_text())
    assert report['source']==str(VERIFIED['source'])
    stage = folder(STAGE)
    live = folder(GAME)
    before = {}
    after = {}
    for key,rel in FILES.items():
        path = safe(STAGE/'DATA'/rel)
        assert path==stage.data_path(rel)
        recipe = report['files'][key]
        assert verify(path,key,{k:recipe[k] for k in ('salt','renamed','resources','pages')})==recipe
        before[rel] = safe(DATA/rel).read_bytes()
        assert sha(before[rel])==BASE['inputs'][str(rel)]
        after[rel] = path.read_bytes()
        assert sha(after[rel])==recipe['model']
    before[SOLARS] = safe(DATA/SOLARS).read_bytes()
    assert sha(before[SOLARS])==report['static_before']
    after[SOLARS] = static_ranges(before[SOLARS])
    assert sha(after[SOLARS])==report['static_after']
    shader = GAME/'DATA_EXTRA/SHADERS/rock_relief.hlsli'
    receipt = OUT.parent.parent/'review/ku_tgk/shader_installation.json'
    assert sha(shader.read_bytes())==json.loads(receipt.read_text())['after']
    for rel in after:
        assert safe(DATA/rel)==live.data_path(rel)
    rims = {key:check_rim(key,STAGE/'DATA'/FILES[key]) for key in ('arch','palace')}
    # Native authoring inputs for the next sculpt and the original equipment/UVs.
    # No generated INI and no compiled build or rollback copies are kept.
    original = folder(OUT.parent/'native_sources')
    for rel in FILES.values():
        reference = safe(original.data_path(rel))
        if not reference.exists():
            original.sync_data_file(rel,before[rel])
        assert reference.read_bytes()==before[rel]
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
        for rel,payload in after.items():
            assert safe(DATA/rel).read_bytes()==payload
        for rel,digest in BASE['inputs'].items():
            if Path(rel) not in after:
                assert sha(safe(DATA/rel).read_bytes())==digest
        for key,rel in FILES.items():
            _,counts,warnings = lod_mesh(DATA/rel)
            assert not warnings and list(counts.values())==[r['total'] for r in report['files'][key]['lods']]
        assert rims=={key:check_rim(key,DATA/FILES[key]) for key in rims}
    except BaseException:
        for rel in reversed(changed):
            current = (DATA/rel).read_bytes()
            if after[rel].startswith(current):
                live.sync_data_file(rel,before[rel])
                assert (DATA/rel).read_bytes()==before[rel]
        raise
    report['installed'] = {str(DATA/rel):dict(before=sha(before[rel]),after=sha(content)) for rel,content in after.items()}
    report.update(rims=rims,shader=sha(shader.read_bytes()),game_launched=False)
    (OUT/'installation.json').write_text(json.dumps(report,indent=2))
    for rel in FILES.values():
        path = safe(stage.data_path(rel))
        assert path==STAGE/'DATA'/rel and path.read_bytes()==after[rel]
        stage.remove_data_file(rel)
        assert not path.exists()
    print('Verified',len(FILES),'native models and eight static Arch LOD entries')


def verify_installed():
    report = json.loads((OUT/'installation.json').read_text())
    assert sha((OUT/'rocks.blend').read_bytes())==report['source']==str(VERIFIED['source'])
    assert sha((GAME/'DATA_EXTRA/SHADERS/rock_relief.hlsli').read_bytes())==report['shader']
    for path,entry in report['installed'].items():
        assert sha(safe(Path(path)).read_bytes())==entry['after'],path
    for rel,digest in BASE['inputs'].items():
        if Path(rel) not in FILES.values():
            assert sha(safe(DATA/rel).read_bytes())==digest
    for key,rel in FILES.items():
        row = report['files'][key]
        recipe = {k:row[k] for k in ('salt','renamed','resources','pages')}
        assert verify(DATA/rel,key,recipe)==row
        assert not safe(STAGE/'DATA'/rel).exists()
        if key in report['rims']:
            assert check_rim(key,DATA/rel)==report['rims'][key]
        print('Verified',key,row['model'][:12])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    if sys.argv[1:]==['build']:
        build()
    elif sys.argv[1:]==['install']:
        install()
    elif sys.argv[1:]==['verify']:
        verify_installed()
    else:
        raise SystemExit('Specify build, install or verify')

