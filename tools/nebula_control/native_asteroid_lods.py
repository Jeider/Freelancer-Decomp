"""Native asteroid LOD assets. Offline package; DATA writes use Pythonlancer DataFolder.

Partial VMeshRef ranges, both UV channels, fracture ownership and original LOD0
are preserved. The live game and Pythonlancer source assets are read-only inputs.
"""
from pathlib import Path
import argparse
import collections
import ctypes as C
import functools
import hashlib
import importlib.util
import json
import math
import re
import shutil
import struct as S
import subprocess
import sys
import uuid
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'tools'), str(Path(__file__).parent)]
from generate_station_lods import Node, read_tree, write_tree, child, crc as uncached_crc
from lod_uv_guard import UvGuard, area2, uv, density
from build_asf_hq import compiler_env
crc = functools.lru_cache(None)(uncached_crc)
GAME = Path('D:/Games/FL_MOD')
PL = GAME/'Assets/Pythonlancer'
TOP = ROOT/'out/graphics_settings/nebula_asteroid_mesh/lod'
OUT = TOP/'native'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def string(b):
    return b.split(b'\0', 1)[0].decode('ascii')

def walk(nodes, prefix=''):
    for n in nodes:
        p = prefix+'/'+n.name
        yield p, n
        yield from walk(n.children, p)

def sections(text):
    for match in re.finditer(r'(?ms)^\[([^\]\r\n]+)\][^\r\n]*\r?\n(.*?)(?=^\[[^\]\r\n]+\]|\Z)', text):
        values = collections.defaultdict(list)
        for line in match[2].splitlines():
            line = line.split(';', 1)[0]
            if '=' in line:
                k, v = line.split('=', 1)
                values[k.strip().lower()].append(v.strip())
        yield match[1].lower(), dict(values), match

def inventory():
    original = json.loads((TOP/'planning/inventory.json').read_text())
    result = {}
    for key, kind in [('models', 'dynamic'), ('super_models', 'super')]:
        for rel, rec in original[key].items():
            result[rel] = dict(rec, kind=kind)
    # These are explicit Pythonlancer template references, including the registered
    # lava super variant and static objects in missions/cutscenes/megacannon scenery.
    names = set()
    for f in ['templates/solar/asteroid.py', 'templates/solar/gas_crystal.py',
              'story/cutscenes/story_scenes/m13_csv.py', 'templates/dockable/megacannon.py']:
        text = '\n'.join(l.split('#',1)[0] for l in (PL/f).read_text(encoding='utf-8').splitlines())
        names.update(re.findall(r'\b(?:\w+_mineast_super\w*|\w+_static_large_ast\d+)\b', text))
    configs = {}
    launch = (GAME/'bin/freelancer.ini').read_text(encoding='cp1251')
    for _, v, _ in sections(launch):
        for key in ('solar', 'asteroids'):
            for rel in v.get(key, []):
                configs[rel.replace('\\', '/').lower()] = (GAME/'DATA'/rel.replace('\\','/')).read_bytes()
    for rel, content in configs.items():
        for kind, v, _ in sections(content.decode('cp1251')):
            name = v.get('nickname', [''])[0]
            model = v.get('da_archetype', [''])[0].replace('\\','/').lower()
            if name in names and model:
                path = GAME/'DATA'/model
                r = result.setdefault(model, dict(path=str(path), sha256=digest(path.read_bytes()),
                    archetypes=[], materials=[], systems=[], uses=[],
                    kind='super' if '_mineast_super' in name else 'static'))
                r['archetypes'] = sorted(set(r['archetypes']+[name]))
                r['materials'] = sorted(set(r['materials']+v.get('material_library',[])))
            if model in result:
                r = result[model]
                r.setdefault('config_entries', []).append(dict(file=rel, kind=kind, nickname=name,
                    ranges=v.get('lodranges', []), values=v))
    for rel, rec in result.items():
        assert digest(Path(rec['path']).read_bytes()) == rec['sha256'], 'Source changed: '+rel
    return result, configs

def decode(blob):
    flags, primitive, ng, ni, fvf, nv = S.unpack_from('<II4H', blob)
    assert flags == 1 and primitive == 4 and fvf in (0x112, 0x212)
    width = 6+2*((fvf>>8)&15)
    at = 16+12*ng
    end = at+2*ni+4*width*nv
    assert len(blob) in (end, end+1, (end+3)&~3) and not any(blob[end:]), 'Invalid mesh padding'
    vertices = np.frombuffer(blob, '<f4', nv*width, at+2*ni).reshape(nv,width)
    indices = np.frombuffer(blob, '<u2', ni, at).astype(np.int32)
    groups = [S.unpack_from('<I4H', blob, 16+12*i) for i in range(ng)]
    assert sum(g[3] for g in groups) == ni and ni%3 == 0
    return vertices, groups, indices, fvf

def extract(ref, libs):
    size, mid, start, count, ix, end_or_count, first, ng = S.unpack_from('<II6H', ref)
    assert size == 60 and len(ref) == 60
    verts, groups, indices, fvf = libs[mid]
    subset = groups[first:first+ng]
    assert len(subset) == ng and sum(g[3] for g in groups[:first]) == ix
    nindices = sum(g[3] for g in subset)
    assert end_or_count in (nindices, ix+nindices), 'Unsupported partial index span'
    result = []
    for mat, lo, hi, n, unused in subset:
        ids = indices[ix:ix+n].reshape(-1,3)+start+lo
        assert ids.min() >= start and ids.max() < start+count and ids.max() < len(verts)
        assert (indices[ix:ix+n] <= hi-lo).all()
        result.append(dict(material=mat, corners=verts[ids].copy(), unused=unused))
        ix += n
    return result, fvf

def model(path):
    header, roots = read_tree(path.read_bytes())
    flat = dict(walk(roots))
    libs = {crc(p.split('/')[-2]): decode(n.blob) for p,n in flat.items() if p.lower().endswith('/vmeshdata')}
    names = {}
    for p,n in flat.items():
        if '/cmpnd/' in p.lower() and p.lower().endswith('/file name'):
            names[string(n.blob).lower()] = string(flat[p.rsplit('/',1)[0]+'/Object name'].blob)
    parts = []
    for p,n in flat.items():
        if not p.lower().endswith('/vmeshref'): continue
        if re.search(r'/level[1-9]\d*/',p,re.I): continue
        owner = p.split('/')[2] if path.suffix.lower()=='.cmp' else roots[0].name
        groups,fvf = extract(n.blob, libs)
        parts.append(dict(owner=owner, name=names.get(owner.lower(),'Root'), path=p,
                          ref=n.blob, groups=groups, fvf=fvf))
    assert parts
    return header, roots, parts

def build_simplifier():
    build = OUT/'tool_cache'; build.mkdir(parents=True, exist_ok=True)
    dll = build/'asteroid_simplify.dll'
    sources = [ROOT/'tools/nebula_control/native_asteroid_simplify.cpp'] + [ROOT/'tools/vendor/meshoptimizer'/n for n in
        ('simplifier.cpp','vcacheoptimizer.cpp','allocator.cpp')]
    stamp = digest(b''.join(p.read_bytes() for p in sources+[ROOT/'tools/vendor/meshoptimizer/meshoptimizer.h']))
    if not dll.exists() or not (build/'source.sha256').exists() or (build/'source.sha256').read_text()!=stamp:
        compiler,env = compiler_env()
        compiler = compiler.parent/'x64'
        env['LIB'] = env['LIB'].replace('/x86','/x64').replace('\\x86','\\x64')
        cmd = [str(compiler/'cl.exe'),'/nologo','/O2','/EHsc','/MD','/LD','/std:c++17',*map(str,sources),
               '/Fo'+str(build)+'/', '/Fe'+str(dll)]
        with (build/'build.log').open('wb') as log:
            r = subprocess.run(cmd,cwd=build,env=env,stdout=log,stderr=subprocess.STDOUT)
        if r.returncode: print((build/'build.log').read_text(errors='replace'))
        r.check_returncode(); (build/'source.sha256').write_text(stamp)
    d = C.CDLL(str(dll))
    d.asteroid_simplify.argtypes = [C.POINTER(C.c_uint),C.POINTER(C.c_uint),C.c_size_t,
        C.POINTER(C.c_float),C.c_size_t,C.c_size_t,C.POINTER(C.c_float),C.c_size_t,
        C.POINTER(C.c_ubyte),C.c_size_t,C.c_float,C.POINTER(C.c_float)]
    d.asteroid_simplify.restype = C.c_size_t
    d.asteroid_shape.argtypes = [C.POINTER(C.c_uint),C.POINTER(C.c_uint),C.c_size_t,
        C.POINTER(C.c_float),C.c_size_t,C.c_size_t,C.c_float,C.POINTER(C.c_float)]
    d.asteroid_shape.restype = C.c_size_t
    return d

def simplify_group(g, target, error, dll, guard=True, tiled=False):
    source = g['corners']; width=source.shape[-1]
    raw = source.astype('<f4').reshape(-1,width)
    verts, inverse = np.unique(raw, axis=0, return_inverse=True)
    verts = np.ascontiguousarray(verts, dtype=np.float32)
    indices = np.ascontiguousarray(inverse, dtype=np.uint32)
    out = np.empty_like(indices)
    weights = np.array([.05]*3+[1.]*(width-6), dtype=np.float32)
    locks = np.zeros(len(verts),dtype=np.uint8)
    err=C.c_float()
    def corners(a,uv):
        b=np.concatenate((a[...,:6],a[...,6+uv*2:8+uv*2]),axis=-1).astype('<f4')
        return [v.tobytes() for v in b.reshape(-1,8)]
    guards=[UvGuard([(g['material'],0,0)],[corners(source,uv)]) for uv in range((width-6)//2)] if guard else []
    checks=[]
    for attempt in range(20):
        n = dll.asteroid_simplify(out.ctypes.data_as(C.POINTER(C.c_uint)),
            indices.ctypes.data_as(C.POINTER(C.c_uint)),len(indices),verts.ctypes.data_as(C.POINTER(C.c_float)),
            len(verts),width,weights.ctypes.data_as(C.POINTER(C.c_float)),len(weights),
            locks.ctypes.data_as(C.POINTER(C.c_ubyte)),min(len(indices),max(4,int(target))*3),error,C.byref(err))
        assert n and n%3==0
        result = verts[out[:n]].reshape(-1,3,width)
        bad=set(); checks=[]
        for uv,uv_guard in enumerate(guards):
            cs=corners(result,uv); issues=collections.Counter()
            for i in range(len(result)):
                face=cs[i*3:i*3+3]
                issue=uv_guard.issue(g['material'],face) if not tiled else tiled_uv_issue(uv_guard,g['material'],face)
                if issue:
                    bad.update(map(int,out[i*3:i*3+3]));issues[issue]+=1
            checks.append(dict(ok=not issues,issues=dict(issues)))
        if not bad:break
        previous=locks.copy()
        # Lock the source one-ring too: locking just the three surviving corners
        # still allows their neighbours to collapse INTO them and deform the UV face.
        bad_positions={tuple(verts[i,:3]) for i in bad}
        touching=np.array([tuple(v[:3]) in bad_positions for v in verts])
        native_faces=indices.reshape(-1,3)
        locks[np.unique(native_faces[touching[native_faces].any(axis=1)])]=1
        if np.array_equal(previous,locks) or attempt==19:
            result=source.copy();checks=[dict(ok=True,restored_source=True)];break
    return dict(g,corners=result), dict(triangles=len(result),error=err.value,uv=checks,
        locked_vertices=int(locks.sum()),native_corners=True,tiled_texture=tiled)

def tiled_uv_issue(guard,material,face):
    # Rock images tile over the entire texture, unlike station/debris atlases.
    # An edge may leave the old curved chart's polygon without sampling another
    # painted feature. Still prohibit crossing islands, inverted charts and
    # collapsed/excessively stretched UV area. All retained corners are native.
    if guard.face_key(material,face) in guard.original_faces:return None
    common=set.intersection(*(guard.membership.get((material,v),set()) for v in face))
    if not common:return 'crossed_uv_islands'
    a=area2(*(uv(v) for v in face));den=density(face)
    for c in common:
        if len(guard.signs[c])==1 and (1 if a>0 else -1) not in guard.signs[c]:continue
        if c in guard.ranges:
            lo,hi=guard.ranges[c]
            if den is None or not lo*.25<=den<=hi*4:continue
        return None
    return 'uv_flip_or_excessive_stretch'

def shape_group(g,target,dll):
    """Very distant stone only: welded shape + local native texture projection.

    No atlas patches on debris/crystals are fed here. LOD0 is never remapped.
    Separate connected components retain at least a tetrahedron each.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    src=g['corners']; width=src.shape[-1]
    verts,indices=np.unique(src[...,:3].reshape(-1,3),axis=0,return_inverse=True)
    faces=indices.reshape(-1,3);edges=np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]))
    _,labels=connected_components(coo_matrix((np.ones(len(edges)),(edges[:,0],edges[:,1])),shape=(len(verts),len(verts))),directed=False)
    pieces=[];errors=[]
    for label in np.unique(labels):
        mask=labels[faces[:,0]]==label; original=src[mask]
        vs,ids=np.unique(original[...,:3].reshape(-1,3),axis=0,return_inverse=True)
        vs=np.ascontiguousarray(vs,dtype=np.float32);ids=np.ascontiguousarray(ids,dtype=np.uint32)
        out=np.empty_like(ids);err=C.c_float()
        wanted=min(len(original),max(8,round(target*len(original)/len(src))))
        n=dll.asteroid_shape(out.ctypes.data_as(C.POINTER(C.c_uint)),ids.ctypes.data_as(C.POINTER(C.c_uint)),
            len(ids),vs.ctypes.data_as(C.POINTER(C.c_float)),len(vs),wanted*3,1.,C.byref(err))
        assert n and n%3==0
        points=vs[out[:n]].reshape(-1,3,3);tri=original[...,:3].astype(float)
        a=tri[:,1]-tri[:,0];b=tri[:,2]-tri[:,0];normals=np.cross(a,b)
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1.e-20)
        centers=tri.mean(1);scale=max(np.ptp(vs,axis=0).max(),1.e-5)
        projected=[];projectors={}
        for ps in points:
            normal=np.cross(ps[1]-ps[0],ps[2]-ps[0]);normal/=max(np.linalg.norm(normal),1.e-20)
            axis=int(np.argmax(np.abs(normal)));side=1 if normal[axis]>=0 else -1;key=(axis,side)
            direction=np.eye(3)[axis]*side
            if key not in projectors:
                score=np.sum(((centers-vs.mean(0))/scale)**2,axis=1)+4*(1-normals@direction)
                pick=int(np.argmin(score));base=original[pick]
                transfer=np.linalg.pinv(np.stack((a[pick],b[pick]),axis=1)).T@np.stack((base[1,6:]-base[0,6:],base[2,6:]-base[0,6:]))
                projectors[key]=(base,transfer)
            base,transfer=projectors[key]
            # One continuous projection per facing region, not a new UV island
            # for every triangle. Identical corners now share native VB indices;
            # otherwise fewer triangles could INCREASE the vertex count.
            uv=(ps-base[0,:3])@transfer+base[0,6:]
            ns=[]
            for pos in ps:
                candidates=original.reshape(-1,width)
                candidates=candidates[np.all(candidates[:,:3]==pos,axis=1)]
                ns.append(candidates[np.argmax(candidates[:,3:6]@direction),3:6])
            projected.append(np.concatenate((ps,np.array(ns),uv),axis=1))
        pieces.extend(projected);errors.append(err.value)
    result=np.asarray(pieces,dtype=np.float32)
    return dict(g,corners=result),dict(triangles=len(result),error=max(errors),components=len(errors),
        native_corners=False,far_uv_reprojected=True)

def vertex_budget(groups):
    return sum(len(np.unique(g['corners'].reshape(-1,g['corners'].shape[-1]),axis=0)) for g in groups)

def geometry_audit(groups):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    ps=np.concatenate([g['corners'][...,:3] for g in groups])
    vs,ids=np.unique(ps.reshape(-1,3),axis=0,return_inverse=True);fs=ids.reshape(-1,3)
    edges=np.concatenate((fs[:,[0,1]],fs[:,[1,2]],fs[:,[2,0]]))
    counts=collections.Counter(tuple(sorted(e)) for e in edges)
    directed=collections.Counter(map(tuple,edges))
    nc,labels=connected_components(coo_matrix((np.ones(len(edges)),(edges[:,0],edges[:,1])),shape=(len(vs),len(vs))),directed=False)
    components=[]
    for k in range(nc):
        v=vs[labels==k];n=int((labels[fs[:,0]]==k).sum())
        components.append(dict(triangles=n,lo=v.min(0).tolist(),hi=v.max(0).tolist()))
    duplicate=len(fs)-len({tuple(sorted(f)) for f in fs})
    nested=[]
    for i,c in enumerate(components):
        for j,d in enumerate(components):
            if i!=j and np.all(np.array(c['lo'])>d['lo']) and np.all(np.array(c['hi'])<d['hi']):nested.append([i,j])
    return dict(triangles=len(fs),vertices=len(vs),components=components,duplicate_faces=duplicate,
        boundary_edges=sum(v==1 for v in counts.values()),nonmanifold_edges=sum(v>2 for v in counts.values()),
        unbalanced_edges=sum(directed[(a,b)]!=directed[(b,a)] for a,b in counts),
        nested_bounds_candidates=nested,deleted_triangles=0,
        internal_policy='Retained: closed fracture surfaces and nested parts are not proven accidental geometry.')

def transforms(roots):
    local={}
    for p,n in walk(roots):
        if p.lower().endswith('/cons/fix'):
            assert len(n.blob)%176==0
            for at in range(0,len(n.blob),176):
                b=n.blob[at:at+176];parent,name=string(b[:64]).lower(),string(b[64:128]).lower()
                f=np.frombuffer(b,'<f4',12,128).astype(float)
                local[name]=(parent,f[3:].reshape(3,3),f[:3])
    done={'root':(np.eye(3),np.zeros(3))}
    def resolve(name):
        if name in done:return done[name]
        parent,r,t=local[name];pr,pt=resolve(parent);done[name]=(pr@r,pr@t+pt);return done[name]
    for name in local:resolve(name)
    return done

def world_groups(parts,roots,level=0):
    matrices=transforms(roots);out=[]
    for p in parts:
        r,t=matrices.get(p['name'].lower(),(np.eye(3),np.zeros(3)))
        for g in p.get('levels',[p['groups']])[level]:
            a=g['corners'].copy();a[...,:3]=a[...,:3]@r.T+t;a[...,3:6]=a[...,3:6]@r.T
            out.append(dict(g,corners=a,part=p['name']))
    return out

def encode(groups,fvf):
    ds=[];ids=[];vertices=[];offset=0
    for g in groups:
        raw=np.ascontiguousarray(g['corners'],dtype='<f4').reshape(-1,g['corners'].shape[-1])
        vs,ix=np.unique(raw,axis=0,return_inverse=True)
        ds.append(S.pack('<I4H',g['material'],offset,offset+len(vs)-1,len(ix),g.get('unused',204)))
        ids.extend(ix);vertices.append(vs.tobytes());offset+=len(vs)
    assert offset<65536 and len(ids)<65536
    return S.pack('<II4H',1,4,len(groups),len(ids),fvf,offset)+b''.join(ds)+np.array(ids,dtype='<u2').tobytes()+b''.join(vertices)

def data_folder():
    spec=importlib.util.spec_from_file_location('asteroid_data_folder', PL/'tools/data_folder.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod.DataFolder(root=OUT/'package')

@functools.lru_cache(None)
def hidden_materials(material_paths,model_path):
    hidden=set()
    for path in [GAME/'DATA'/p.replace('\\','/') for p in material_paths]+[Path(model_path)]:
        for p,n in walk(read_tree(path.read_bytes())[1]):
            if '/material library/' in p.lower() and p.lower().endswith('/type') and string(n.blob).lower()=='none':
                hidden.add(crc(p.split('/')[-2]))
    return hidden

def export_model(header,roots,parts,ranges,salt):
    flat=dict(walk(roots));lib=next(n for p,n in flat.items() if p.lower().endswith('/vmeshlibrary'))
    for pi,p in enumerate(parts):
        direct=flat[p['path'].rsplit('/',1)[0]]
        if '/multilevel/' in p['path'].lower():
            ownerpath=re.split('/MultiLevel/',p['path'],flags=re.I)[0]
            owner=flat[ownerpath];old=child(owner,'MultiLevel')
            assert not any(n.name.lower().startswith('level') and n.name.lower()!='level0' for n in old.children)
            owner.children.remove(old)
        else:
            ownerpath=p['path'].split('/VMeshPart')[0]
            owner=flat[ownerpath];owner.children.remove(direct)
        ml=Node('MultiLevel');owner.children.append(ml)
        ml.children.append(Node('Switch2',S.pack('<'+'f'*len(ranges),*ranges)))
        l0=Node('Level0');l0.children.append(direct);ml.children.append(l0)
        for level,gs in enumerate(p['levels'][1:],1):
            name=f'ast_{salt}_p{pi}_l{level}.vms';blob=encode(gs,p['fvf'])
            resource=Node(name);resource.children.append(Node('VMeshData',blob));lib.children.append(resource)
            _,_,ng,ni,_,nv=S.unpack_from('<II4H',blob)
            ref=S.pack('<II6H',60,crc(name),0,nv,0,ni,0,ng)+p['ref'][20:]
            lvl=Node(f'Level{level}');vp=Node('VMeshPart');vp.children.append(Node('VMeshRef',ref));lvl.children.append(vp);ml.children.append(lvl)
    # Fresh export-private names, including original near and wire backing buffers.
    mapping={};crcs={}
    for p,n in walk(roots):
        if n.name.lower().endswith(('.vms','.3db')):
            old=n.name;new=Path(old).stem+'_'+salt+Path(old).suffix
            mapping[old]=new;crcs[crc(old)]=crc(new);n.name=new
    for p,n in walk(roots):
        if n.blob is None:continue
        if p.lower().endswith('/file name'):
            old=string(n.blob)
            if old in mapping:n.blob=mapping[old].encode()+b'\0'
        if p.lower().endswith(('/vmeshref','/vwiredata')):
            old=S.unpack_from('<I',n.blob,4)[0]
            if old in crcs:n.blob=n.blob[:4]+S.pack('<I',crcs[old])+n.blob[8:]
    return write_tree(header,roots),mapping

def switch_distances(parts,roots,count):
    ps=np.concatenate([g['corners'][...,:3].reshape(-1,3) for g in world_groups(parts,roots)])
    center=(ps.max(0)+ps.min(0))*.5;radius=float(np.linalg.norm(ps-center,axis=1).max())
    # Initial conservative radius-on-screen policy, refined from rendered contours.
    pixels=[180,100,55,30,13,6][:count-1]
    return radius,[0]+[round(radius*935.307/max(p,1),2) for p in pixels]+[1000000.]

def verify_export(source,output,expected):
    _,_,before=model(source);_,_,after=model(output)
    assert len(before)==len(after)==len(expected)
    for a,b in zip(before,after):
        assert a['name']==b['name'] and a['fvf']==b['fvf']
        assert len(a['groups'])==len(b['groups'])
        for ga,gb in zip(a['groups'],b['groups']):
            assert ga['material']==gb['material'] and np.array_equal(ga['corners'],gb['corners']), 'LOD0 changed'
    _,rs=read_tree(output.read_bytes());libs={crc(p.split('/')[-2]):decode(n.blob) for p,n in walk(rs) if p.lower().endswith('/vmeshdata')}
    actual=[]
    for p,n in walk(rs):
        if p.lower().endswith('/vmeshref'):
            gs,_=extract(n.blob,libs);level=int(re.search(r'/Level(\d+)/',p,re.I)[1]);actual.append((level,sum(len(g['corners']) for g in gs)))
            for g in gs:assert np.isfinite(g['corners']).all()
    for level in range(len(expected[0]['levels'])):
        assert sum(n for l,n in actual if l==level)==sum(len(g['corners']) for p in expected for g in p['levels'][level])
    # All gameplay leaves and native material/texture blobs remain unchanged.
    def preserved(path):
        return any(x in path.lower() for x in ('/cons/','/hardpoints/','/animation/','/material library/','/texture library/')) or path.lower().endswith('/object name')
    def canon(path):return re.sub(r'_[0-9a-f]{12}(?=\.3db)', '', path)
    a={canon(p):n.blob for p,n in walk(read_tree(source.read_bytes())[1]) if n.blob is not None and preserved(p)}
    b={canon(p):n.blob for p,n in walk(rs) if n.blob is not None and preserved(p)}
    assert a==b,'Gameplay/material leaf changed'
    return dict(lod0_exact=True,gameplay_leaves_exact=True,all_refs_resolved=True)

def generate(inv,dll,filter_text=''):
    stage=data_folder();cache={};records={}
    for rel,rec in inv.items():
        if filter_text and filter_text not in rel:continue
        path=Path(rec['path']);header,roots,parts=model(path)
        hidden=hidden_materials(tuple(rec['materials']),str(path))
        tiled=not any(s in rel for s in ('debris','badlands','nomad'))
        counts=[]
        for part in parts:
            part['audit']=geometry_audit(part['groups']);part['levels']=[part['groups']];part['checks']=[]
            for level,ratio in enumerate((.72,.45,.27,.14,.035,.005),1):
                # Per-fragment 8-face proxies left visible cracks/islands in the
                # intact super assembly in the 12-view GPU review. Keep more
                # surface on compounds; an intact single rock may go lower.
                if len(parts)>1 and level>=5:ratio={5:.10,6:.06}[level]
                gs=[];checks=[]
                for g in part['groups']:
                    if g['material'] in hidden:
                        gs.append(g);checks.append(dict(hidden_native_geometry_retained=True));continue
                    target=max(8,int(len(g['corners'])*ratio))
                    key=(digest(g['corners'].tobytes()),target,level,tiled)
                    if key not in cache:
                        cache[key]=shape_group(g,target,dll) if tiled and level>=5 else simplify_group(g,target,.3,dll,True,tiled)
                    candidate,check=cache[key];candidate=dict(candidate,material=g['material'])
                    # A seam-constrained stone may hit its minimum one tier early.
                    # Fill that tier with a less aggressive shape proxy, instead
                    # of jumping from ~100 faces straight to the 8-face endpoint.
                    if tiled and level==4 and len(candidate['corners'])>=len(part['levels'][-1][len(gs)]['corners']):
                        candidate,check=shape_group(g,max(24,int(len(g['corners'])*.10)),dll)
                    source_topology=geometry_audit([g]);candidate_topology=geometry_audit([candidate])
                    if (len(candidate_topology['components'])!=len(source_topology['components']) or
                            candidate_topology['unbalanced_edges']>source_topology['unbalanced_edges']):
                        candidate=part['levels'][-1][len(gs)]
                        check=dict(reused_previous=True,reason='component_or_boundary_protection')
                    gs.append(candidate);checks.append(check)
                if (sum(len(g['corners']) for g in gs)>=sum(len(g['corners']) for g in part['levels'][-1]) or
                        vertex_budget(gs)>=vertex_budget(part['levels'][-1])):
                    gs=part['levels'][-1];checks=[dict(reused_previous=True)]
                part['levels'].append(gs);part['checks'].append(checks)
        # No redundant whole-model levels. Parts still have a uniform level count.
        totals=[sum(len(g['corners']) for p in parts for g in p['levels'][l]) for l in range(7)]
        keep=[0]+[i for i in range(1,7) if totals[i]<totals[i-1]]
        for p in parts:p['levels']=[p['levels'][i] for i in keep]
        radius,ranges=switch_distances(parts,roots,len(keep))
        salt=uuid.uuid4().hex[:12]
        blob,mapping=export_model(header,roots,parts,ranges,salt)
        stage.sync_data_file(rel,blob);dest=stage.data_path(rel)
        validation=verify_export(path,dest,parts)
        records[rel]=dict(source=str(path),source_sha256=rec['sha256'],path=str(dest),sha256=digest(blob),
            kind=rec['kind'],salt=salt,resource_mapping=mapping,radius=radius,
            levels=[totals[i] for i in keep],candidate_levels=keep,switch2=ranges,
            parts=[dict(name=p['name'],audit=p['audit'],checks=p['checks'],
                levels=[sum(len(g['corners']) for g in gs) for gs in p['levels']]) for p in parts],
            validation=validation,materials=rec['materials'],config_entries=rec.get('config_entries',[]))
        (OUT/'manifest.json').write_text(json.dumps(dict(installed=False,models=records),indent=2),encoding='utf-8')
        print(rel,records[rel]['levels'],flush=True)
    return records

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--pilot',action='store_true');ap.add_argument('--filter',default=''); args=ap.parse_args()
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    inv,configs=inventory()
    (OUT/'inventory.json').write_text(json.dumps(inv,indent=2),encoding='utf-8')
    dll=build_simplifier()
    if args.pilot:
        for rel,r in inv.items():
            if Path(rel).name not in ('om15_ast_super.cmp','ast_o15_nrml_a.3db','ast_om15_large03.3db','ice_ast_super.cmp'):continue
            _,_,parts=model(Path(r['path']))
            for part in parts[:2]:
                print(rel,part['name'],sum(len(g['corners']) for g in part['groups']),flush=True)
                for ratio in (.65,.35,.18,.08,.03,.01):
                    for g in part['groups']:
                        _,info=simplify_group(g,max(8,len(g['corners'])*ratio),.3,dll)
                        print(ratio,info,flush=True)
    else:
        generate(inv,dll,args.filter)

if __name__=='__main__':main()
