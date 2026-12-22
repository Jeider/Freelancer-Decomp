"""Crown pass on the installed Arch series. Keep the station's sockets, SUR and shared MAT."""
import json
from pathlib import Path
import secrets
import struct
import subprocess
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from arch_release import (OUT as SILL, BASE, DATA, GAME, FILES, MODEL, MAT, CRC, IRON,
                          branch, child, Node, native, rename_parts, rewrite_backing,
                          write_tree, lod_mesh, materials, safe, folder, sha, check_rim)
import regolith_1a as first

OUT = SILL.parent/'crown'
STAGE = OUT/'stage'
MODELS = {'1a': MODEL, **FILES}
OLD = json.loads((SILL/'installation.json').read_text())
BEFORE = {k:v['model'] for k,v in OLD['files'].items()}
BEFORE['1a'] = BASE['inputs'][str(MODEL)]
DETAIL = OUT/'strata.dds'
WORK = OUT/'crowns.blend'


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def cut(verts, height):
    # Split across the entire section, interpolating UVs on each side of
    # every atlas seam. Use the same low-to-high order on shared edges.
    y = verts[:,:,1]
    crossing = (y.min(1) < height) & (y.max(1) > height)
    result = []
    for tri in verts[crossing]:
        low, high = [], []
        for i in range(3):
            a, b = tri[i], tri[(i+1)%3]
            if a[1] <= height:
                low.append(a)
            if a[1] >= height:
                high.append(a)
            if min(a[1],b[1]) < height < max(a[1],b[1]):
                if a[1] > b[1]:
                    a,b = b,a
                q = a + (b-a)*((height-a[1])/(b[1]-a[1]))
                q[1] = height
                low.append(q)
                high.append(q)
        for points in (low, high):
            result.append([points[0],points[1],points[2]])
            if len(points)==4:
                result.append([points[0],points[2],points[3]])
    if not result:
        return verts
    return np.concatenate([verts[~crossing],np.array(result)])


def crown(key, groups, level):
    xyz = np.vstack([g['corners'][:,:,:3] for g in groups])
    y = xyz[:,:,1]
    bottom, top = y.min(), y.max()
    height = top-bottom
    start = top-.205*height
    # Both feet of the arch and all the palace fittings keep their coordinates.
    if key=='arch':
        start = 741.
    if key=='palace':
        start = top
    if key=='spur':
        start = top-.105*height
    for g in groups:
        v = g['corners'].copy()
        if start < top:
            upper = start+.61*(top-start)
            if level==0:
                v = cut(v,start)
                v = cut(v,upper)
            elif level==1:
                v = cut(v,start)
            h = v[:,:,1]
            if level==0:
                h -= .105*np.maximum(h-start,0) + .13*np.maximum(h-upper,0)
            else:
                h -= (.105+.13*.39)*np.maximum(h-start,0)
        g['corners'] = v

    # Only blend neighbouring, upward-facing facets on the cap. At the ledges
    # keep the native crease between the lit plane and its dark return.
    v = np.vstack([g['corners'] for g in groups])
    p = v[:,:,:3]
    face = unit(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]))
    a = unit(np.roll(p,1,axis=1)-p)
    b = unit(np.roll(p,-1,axis=1)-p)
    angles = np.arccos(np.clip(np.sum(a*b,axis=2),-1,1))
    _,indices = np.unique(p.reshape(-1,3),axis=0,return_inverse=True)
    order = np.argsort(indices.ravel())
    groups_at_point = np.split(order,np.cumsum(np.bincount(indices.ravel()))[:-1])
    normal = v.reshape(-1,8)[:,3:6]
    for corners in groups_at_point:
        f = corners//3
        h = (p[f[0],corners[0]%3,1]-bottom)/height
        if h < .57:
            continue
        fade = min(1., (h-.57)/.23)
        n = face[f]
        weights = (n@n.T > .43)*angles.ravel()[corners][None,:]
        weights[:,n[:,1] < -.04] = 0
        amount = .86*fade*np.clip((n[:,1]+.015)/.36,0,1)
        select = amount > 0
        if select.any():
            blend = unit(weights[select]@n)
            amount = amount[select,None]
            normal[corners[select]] = unit(n[select]*(1-amount)+blend*amount)
    normal[:] = unit(normal)
    assert np.isfinite(v).all() and (face[:,None]*v[:,:,3:6]).sum(2).min()>.22
    pos = 0
    for g in groups:
        end = pos+len(g['corners'])
        g['corners'] = v[pos:end]
        pos = end


def stone(groups, key):
    if key=='arch':
        return [g for g in groups if g['part']==groups[0]['part']]
    if key=='palace':
        return groups[6:]
    return groups


def groups_for(key,level):
    if key=='tekagi':
        pair = []
        for part,offset,yaw in [('1a',[-3046.5,-600.,2401.],-70),('1b',[3046.5,600.,-2401.],-60)]:
            block = groups_for(part,0)
            r = Rotation.from_euler('y',yaw,degrees=True).as_matrix()
            for g in block:
                v = g['corners']
                v[:,:,:3] = v[:,:,:3]@r.T+offset
                v[:,:,3:6] = v[:,:,3:6]@r.T
            pair.extend(block)
        source = lod_mesh(DATA/MODELS[key])[0]
        assert len(source)==len(pair)
        for g,old in zip(pair,source):
            g['material'] = old['material']
        return pair
    groups = lod_mesh(DATA/MODELS[key],level)[0]
    if key=='palace':
        crown('palace',groups[6:10],level)
        crown('spur',groups[10:],level)
    else:
        crown(key,stone(groups,key),level)
    return groups


def detail_rates(key, groups, local):
    # The physical size of one UV unit differs per atlas. Aim for smaller
    # grains on the regolith, larger mottling on exposed slab tops.
    rates = {}
    for g in stone(groups,key):
        mid = g['material']
        if mid==CRC(IRON):
            continue
        name = local[mid]['name']
        if name.endswith('_iron'):
            continue
        v = g['corners']
        x = v[:,1:,:3]-v[:,:1,:3]
        uv = v[:,1:,6:]-v[:,:1,6:]
        scale = np.sqrt(np.linalg.norm(np.cross(x[:,0],x[:,1]),axis=1)/abs(np.linalg.det(uv)))
        period = 415 if name.endswith(('_crown','_3')) or '_crown_' in name else 310
        if 'regolith' in name or name.endswith('_1'):
            period = 235
        rates[name] = float(max(4,round(np.median(scale)/period)))
    return rates


def set_materials(root, tag, rates):
    grain = tag+'_grain.tga'
    tex = child(root,'Texture library')
    tex.children.append(branch(grain,Node('MIPS',DETAIL.read_bytes())))
    for mat in child(root,'Material library').children:
        if mat.name not in rates:
            continue
        kind = child(mat,'Type')
        assert native.mesh.string(kind.blob)=='DcDt'
        kind.blob = b'DetailMapMaterial\0'
        mat.children.extend([Node('Dm_flags',struct.pack('<I',64)),Node('Dm_name',grain.encode()+b'\0'),
                             Node('TileRate',struct.pack('<f',rates[mat.name]))])


def fix_support(root, part):
    # The coarse rock retains all five original cutouts. Reference only the
    # three mating surfaces from L1, omitting its three decoration groups.
    levels = child(part,'MultiLevel')
    middle = child(child(child(levels,'Level1'),'VMeshPart'),'VMeshRef')
    far = child(child(child(levels,'Level2'),'VMeshPart'),'VMeshRef')
    size,mid,start,count,index,nrefs,first_group,ng = struct.unpack_from('<II6H',middle.blob)
    assert (start,count,index,nrefs,first_group,ng)==(1639,1439,2820,2286,3,6)
    lib, = [lib for lib in child(root,'VMeshLibrary').children if CRC(lib.name)==mid]
    _,groups,_ = native.decode(child(lib,'VMeshData').blob)
    selected = groups[first_group:first_group+3]
    assert [g[3] for g in selected]==[144,336,1050]
    count = max(g[2] for g in selected)+1
    far.blob = struct.pack('<II6H',size,mid,start,count,index,sum(g[3] for g in selected),
                           first_group,3)+middle.blob[20:]


def export(key):
    source = safe(DATA/MODELS[key])
    assert sha(source.read_bytes())==BEFORE[key], source
    header,roots = native.mesh.read_tree(source.read_bytes())
    root, = roots
    salt = secrets.token_hex(6)
    tag = 'ac_'+salt
    libs = child(root,'VMeshLibrary')
    transforms,warnings = native.transforms(roots)
    assert not warnings
    counts = lod_mesh(source)[1]
    rates = detail_rates(key,lod_mesh(source)[0],materials(source))
    set_materials(root,tag,rates)
    if key=='arch':
        rock_part, station = [p for p in root.children if p.name.endswith('.3db')]
        rot,offset = transforms[rock_part.name]
        fix_support(root,station)
    for level in counts:
        groups = groups_for(key,level)
        if key=='arch':
            groups = stone(groups,key)
            inv = np.linalg.inv(rot).T
            for g in groups:
                v = g['corners']
                v[:,:,:3] = (v[:,:,:3]-offset)@inv
                v[:,:,3:6] = v[:,:,3:6]@inv
        for g in groups:
            g['unused'] = 204
        blob,vertices = native.mesh.pack(groups)
        refs = [node for path,node in native.mesh.walk(roots) if path.endswith('/VMeshRef')
                and (len(counts)==1 or '/Level'+str(level)+'/' in path)
                and (key!='arch' or '/'+rock_part.name+'/' in path)]
        ref, = refs
        mid = struct.unpack_from('<I',ref.blob,4)[0]
        lib, = [lib for lib in libs.children if CRC(lib.name)==mid]
        child(lib,'VMeshData').blob = blob
        ref.blob = native.mesh.make_ref(ref.blob,lib.name,blob,vertices)
    mapping = {}
    rewrite_backing(root,tag,mapping)
    rename_parts(root,tag,mapping)
    return write_tree(header,roots),dict(salt=salt,renamed=mapping,rates=rates,
        resources={lib.name:hex(CRC(lib.name)) for lib in libs.children},grain=tag+'_grain.tga')


def validate(path,key,recipe):
    assert sha(safe(path).read_bytes())==recipe['after']
    _,roots = native.mesh.read_tree(path.read_bytes())
    flat = dict(native.mesh.walk(roots))
    root, = roots
    libs = {CRC(lib.name):child(lib,'VMeshData').blob for lib in child(root,'VMeshLibrary').children}
    assert len(libs)==len(recipe['resources'])
    for k,node in flat.items():
        if k.endswith('/File name'):
            assert recipe['salt'] in native.mesh.string(node.blob)
        if k.endswith('/VWireData'):
            assert struct.unpack_from('<I',node.blob,4)[0] in libs
        if k.endswith('/VMeshRef'):
            _,mid,start,count,index,nrefs,first_group,ng = struct.unpack_from('<II6H',node.blob)
            _,_,groups,refs,fvf,nv = struct.unpack_from('<II4H',libs[mid])
            assert start+count<=nv and index+nrefs<=refs and first_group+ng<=groups
            if fvf==0x112:
                assert (start,count,index,nrefs,first_group,ng)==(0,nv,0,refs,0,groups)
                vertices = native.decode(libs[mid])[0][:,:3]
                b = np.frombuffer(node.blob,'<f4',10,20)
                assert np.max(np.linalg.norm(vertices-b[6:9],axis=1))<=b[9]+.002
    for name,value in recipe['rates'].items():
        mat = child(child(root,'Material library'),name)
        assert native.mesh.string(child(mat,'Type').blob)=='DetailMapMaterial'
        assert native.mesh.string(child(mat,'Dm_name').blob)==recipe['grain']
        assert child(mat,'Dm_flags').blob==struct.pack('<I',64)
        assert struct.unpack('<f',child(mat,'TileRate').blob)[0]==value
    assert child(child(child(root,'Texture library'),recipe['grain']),'MIPS').blob==DETAIL.read_bytes()
    reports = []
    for level in range(len(lod_mesh(path)[1])):
        groups,counts,warnings = lod_mesh(path,level)
        assert not warnings
        mesh = np.vstack([g['corners'] for g in stone(groups,key)])
        assert np.isfinite(mesh).all()
        v = mesh.astype(float)
        e = v[:,1:,:3]-v[:,:1,:3]
        n = unit(np.cross(e[:,0],e[:,1]))
        normal = v[:,:,3:6]
        dot = float((n[:,None]*normal).sum(2).min())
        assert dot > .1 and abs(np.linalg.norm(normal,axis=2)-1).max()<.0002,(key,level,dot)
        duv = v[:,1:,6:]-v[:,:1,6:]
        assert abs(np.linalg.det(duv)).min()>0,(key,level)
        axes = np.linalg.svd(np.linalg.pinv(e)@duv,compute_uv=False)
        stretch = axes[:,0]/axes[:,1]
        _,f = np.unique(v[:,:,:3].reshape(-1,3),axis=0,return_inverse=True)
        f = f.reshape(-1,3)
        pairs = np.column_stack((f.ravel(),np.roll(f,-1,1).ravel()))
        assert len(np.unique(pairs,axis=0))==len(pairs)
        boundaries = 2*len(np.unique(np.sort(pairs,axis=1),axis=0))-len(pairs)
        if key not in ('arch','palace'):
            assert boundaries==0,(key,level,boundaries)
        reports.append(dict(triangles=len(mesh),total=counts[level],boundary=boundaries,
                            normal_min=round(dot,4),stretch=round(float(stretch.max()),3)))
    if key in ('arch','palace'):
        assert check_rim(key,path)==OLD['rims'][key]
    return reports


def compare(path,key,recipe):
    src = DATA/MODELS[key]
    assert sha(src.read_bytes())==recipe['before']
    old = dict(native.mesh.walk(native.mesh.read_tree(src.read_bytes())[1]))
    new = dict(native.mesh.walk(native.mesh.read_tree(path.read_bytes())[1]))
    for k,node in old.items():
        dest = k
        for was,now in recipe['renamed'].items():
            dest = dest.replace('/'+was+'/', '/'+now+'/')
        if k.endswith(('/File name','/VMeshRef')):
            continue
        if k.endswith('/VMeshData') and struct.unpack_from('<H',node.blob,12)[0]==0x112:
            continue
        if k.endswith('/VWireData'):
            assert node.blob[:4]+node.blob[8:]==new[dest].blob[:4]+new[dest].blob[8:]
            continue
        if k.endswith('/Type') and k.split('/')[-2] in recipe['rates']:
            continue
        assert node.blob==new[dest].blob,k
    for level in lod_mesh(src)[1]:
        a = lod_mesh(src,level)[0]
        if key=='arch' and level==2:
            a = a[:3]+lod_mesh(src,1)[0][4:7]
        b = lod_mesh(path,level)[0]
        assert len(a)==len(b)
        for i,(x,y) in enumerate(zip(a,b)):
            assert x['material']==y['material']
            if (key=='arch' and y['part']==b[-1]['part']) or (key=='palace' and i<6):
                assert np.array_equal(x['corners'],y['corners'])


def build():
    assert not (OUT/'installation.json').exists()
    assert sha((SILL/'rocks.blend').read_bytes())==OLD['source']
    assert sha(first.WORK.read_bytes())==str(np.load(first.OUT/'verified.npz')['source'])
    assert sha(MAT.read_bytes())==BASE['inputs'][str(MAT.relative_to(DATA))]
    stage = folder(STAGE)
    result = {}
    resources = set()
    for key,rel in MODELS.items():
        payload,recipe = export(key)
        path = safe(stage.data_path(rel))
        stage.sync_data_file(rel,payload)
        recipe.update(file=str(rel),before=BEFORE[key],after=sha(payload),size=len(payload))
        assert not resources.intersection(recipe['resources'].values())
        resources.update(recipe['resources'].values())
        recipe['lods'] = validate(path,key,recipe)
        compare(path,key,recipe)
        print(key, [(r['total'],r['stretch']) for r in recipe['lods']], flush=True)
        result[key] = recipe
    (OUT/'export.json').write_text(json.dumps(result,indent=2))


def gpu_check():
    from PIL import Image
    from scipy import ndimage
    holes = {}
    for case in ('joint','plate','peak','close','slope'):
        holes[case] = {}
        for state in ('before','after'):
            shot = OUT/f'depth_3.6_{case}_{state}.png'
            image = np.array(Image.open(shot).convert('RGB'))
            mask = (image!=[18,25,37]).any(2)
            assert mask.sum()>100000
            inside = ndimage.binary_fill_holes(mask)&~mask
            if case=='joint':
                inside = inside[205:]  # omit the space between arch arms
            holes[case][state] = int(inside.sum())
    assert holes['joint']['before']>1500 and holes['joint']['after']==0
    assert holes['slope']['before']==holes['slope']['after']>0  # 1A natural opening
    assert all(holes[k]['after']==0 for k in ('plate','peak','close'))
    return holes


def check_dependencies():
    for rel,digest in BASE['inputs'].items():
        if Path(rel) not in MODELS.values():
            assert sha(safe(DATA/rel).read_bytes())==digest,rel
    first.last.current_arch()
    assert sha((DATA/MODEL.with_suffix('.sur')).read_bytes())==first.model.UNCHANGED[DATA/MODEL.with_suffix('.sur')]


def installed():
    report = json.loads((OUT/'installation.json').read_text())
    assert sha(WORK.read_bytes())==report['blend']
    check_dependencies()
    for key,rel in MODELS.items():
        row = report['files'][key]
        assert validate(DATA/rel,key,row)==row['lods']
        print('Verified',key,row['after'][:12])


def install():
    from datetime import datetime
    receipt = OUT/'installation.json'
    assert not receipt.exists()
    release = json.loads((OUT/'export.json').read_text())
    blender = json.loads((OUT/'blender.json').read_text())
    assert sha(WORK.read_bytes())==blender['source']
    assert len(blender['meshes'])==34
    assert not any(m['overlaps'] or m['min_dot']<.999 for m in blender['meshes'].values())
    coverage = json.loads((OUT/'coverage.json').read_text())
    assert coverage['pixels']['after']==[0,0,0]
    report = dict(blend=blender['source'],files=release,coverage=coverage,gpu=gpu_check(),
                  detail=sha(DETAIL.read_bytes()),game_launched=False)
    check_dependencies()
    live,stage = folder(GAME),folder(STAGE)
    before,after = {},{}
    for key,rel in MODELS.items():
        assert rel.suffix.lower() in ('.3db','.cmp') and safe(DATA/rel)==live.data_path(rel)
        path = safe(stage.data_path(rel))
        assert path==STAGE/'DATA'/rel
        recipe = release[key]
        before[rel] = safe(DATA/rel).read_bytes()
        assert sha(before[rel])==BEFORE[key]==recipe['before']
        after[rel] = path.read_bytes()
        assert validate(path,key,recipe)==recipe['lods']
        compare(path,key,recipe)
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
            assert validate(DATA/rel,key,release[key])==release[key]['lods']
        check_dependencies()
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
        assert path==STAGE/'DATA'/rel and path.read_bytes()==payload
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


