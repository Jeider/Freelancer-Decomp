"""Build solar_plant_big in out only. Never installs the model or generates an INI."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import struct
import sys
import uuid

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/procedural_ships'))
from depot_terminal_dt16_cmp import DATA, audit, full, mesh, folder, textnode, reference, sha
from solar_plant_lods import ATLAS, BLADES, HUB, SLIDE, reductions, sector

TOPIC = ROOT/'out/stations/solar_plant'
OUT = TOPIC/'solar_plant_big'
ASSETS = OUT/'assets'
CMP = ASSETS/'solar_plant_big.cmp'
SUR = CMP.with_suffix('.sur')
SOURCE = TOPIC/'prototype_03/source/geometry.json'
BLEND = TOPIC/'prototype_03/solar_plant_stuttgart_03.blend'
ORIGINAL = DATA/'solar/misc/solar_plant_anim.cmp'
STOCK = ORIGINAL.with_name('solar_plant.3db')
SWITCH = [0,2500,6000,300000]
OPEN = 'Sc_port dock open'


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=lambda v:v.tolist())+'\n',encoding='utf8')


def retail_lods():
    assert sha(STOCK)=='06add0fef587cf2d690344083ca65e973d685ce36b9d5ef7721e55ace292db49'
    _,nodes = mesh.read_tree(STOCK.read_bytes())
    flat = {p.lower():n.blob for p,n in mesh.walk(nodes)}
    libs = {mesh.crc(p.split('/')[-2]):audit.decode(b) for p,b in flat.items() if p.endswith('/vmeshdata')}
    return [audit.extract(b,libs) for p,b in sorted(flat.items()) if p.endswith('/vmeshref')]


def source_model(model,inputs):
    # The same per-corner arrays were used to author and verify working Blend 03.
    pieces = {'Root':dict(pos=[0,0,0])}
    near = defaultdict(lambda:defaultdict(list))
    for part in model['pieces']:
        if part['section']=='Test':
            continue
        name = part['name']
        if part['section']=='Doors':
            if SLIDE not in pieces:
                pieces[SLIDE] = dict(pos=[0,0,0],parent='Root',axis=[0,0,1],travel=8.91)
            pieces[name] = dict(part,parent=SLIDE)
        elif name in BLADES or name==HUB:
            pieces[name] = part
        else:
            assert part['pos']==[0,0,0]
            name = part['parent']
        for group in part['groups']:
            mid = int(inputs['materials'][group['material']]['crc'])
            near[name][mid].extend(group['corners'])
    return pieces,reductions(near,retail_lods())


def bindings(inputs,levels):
    used = {mid for level in levels for groups in level.values() for mid in groups}
    files = [Path(p) for p in inputs['hashes'] if p.endswith('.mat') and 'ships' not in p.lower()]
    table = audit.material_table(files)
    sources, textures, refs = {},{},defaultdict(dict)
    for path in files:
        _,nodes = mesh.read_tree(path.read_bytes())
        for p,n in mesh.walk(nodes):
            name,field = p.lower().split('/')[-2:]
            if '/material library/' in p.lower() and mesh.crc(name) in used:
                sources.setdefault(mesh.crc(name),str(path))
                if field.endswith('_name'):
                    refs[mesh.crc(name)][field] = mesh.string(n.blob).lower()
            if '/texture library/' in p.lower() and field in ('mips','mip0'):
                textures.setdefault(name,str(path))
    deps = {}
    for mid in sorted(used):
        m = table[mid]
        assert m['image'] is not None and not m['texture'].startswith('metal'),m['name']
        deps[mid] = dict(material=m['name'],library=sources[mid],texture=m['texture'],
                         maps={field:dict(texture=t,library=textures[t]) for field,t in refs[mid].items()})
    assert deps[ATLAS]['material'].lower()=='solar_plant_lod_textures'
    assert table[ATLAS]['image'].size==(256,256)
    return deps


def hardpoints(owner,points,original):
    kinds = defaultdict(list)
    for h in points:
        if h['owner']!=owner:
            continue
        node = folder(h['name'])
        if h['kind']=='Revolute':
            for field in original[h['name']]['tree']['children']:
                if field['name'] in ('Axis','Min','Max'):
                    node.children.append(mesh.Node(field['name'],bytes.fromhex(field['hex'])))
        node.children.append(mesh.Node('Orientation',np.array(h['orientation'],'<f4').tobytes()))
        node.children.append(mesh.Node('Position',np.array(h['pos'],'<f4').tobytes()))
        kinds[h['kind']].append(node)
    return folder('Hardpoints',*[folder(t,*nodes) for t,nodes in kinds.items()])


def construct(name,p):
    prefix = struct.pack('<64s64s',p['parent'].encode(),name.encode())
    rotation = Rotation.from_euler('x',p.get('tilt',0),degrees=True).as_matrix().flatten()
    if name==SLIDE:
        kind,axis,limit = 'Pris',p['axis'],p['travel']
    elif 'opening' in p:
        kind,axis,limit = 'Rev',p['axis'],p['opening']
    elif p.get('turn'):
        kind,axis,limit = 'Rev',[0,0,p['turn']],np.deg2rad(40)
    else:
        return 'Fix',prefix+np.array([*p['pos'],*rotation],'<f4').tobytes()
    data = [*p['pos'],0,0,0,*rotation,*axis,0,limit]
    return kind,prefix+np.array(data,'<f4').tobytes()


def animation(pieces):
    def script(name,times,tracks):
        clip = folder(name)
        for i,(child,values) in enumerate(tracks.items()):
            header = struct.pack('<IfI',len(times),-1,1)
            frames = np.column_stack((times,values)).astype('<f4').tobytes()
            clip.children.append(folder(f'Joint map {i}',textnode('Parent name',pieces[child]['parent']),
                textnode('Child name',child),folder('Channel',mesh.Node('Header',header),mesh.Node('Frames',frames))))
        return clip

    door = pieces['door_port1_lod1']
    angle = np.linspace(0,door['opening'],101)
    tracks = {SLIDE:7.07*np.sin(angle)+1.84*(1-np.cos(angle))}
    for name,p in pieces.items():
        if 'opening' in p:
            tracks[name] = angle
    clips = [script(OPEN,np.linspace(0,door['seconds'],101),tracks)]
    for name in ['Sc_solar_fold','Sc_solar_unfold']:
        with (TOPIC/'full_fold'/(name+'.csv')).open(encoding='utf-8-sig') as file:
            rows = list(csv.DictReader(file))
        times = [float(row['time_s']) for row in rows]
        tracks = {blade:[float(row[blade+'_rad']) for row in rows] for blade in BLADES if pieces[blade]['turn']}
        clips.append(script(name,times,tracks))
    return folder('Animation',folder('Script',*clips))


def outlines(name,far):
    if name in BLADES:
        p = sector(name,4)
        return p[:5]+p[5:][::-1],[(i,(i+1)%10) for i in range(10)]
    # Only the outer edges of the original low resolution body. Do not
    # repeat the inner triangles or keep an immobile second copy of the fan.
    normals = defaultdict(list)
    points = {}
    for tri in far[ATLAS]:
        a,b,c = np.asarray(tri)[:,:3]
        normal = np.cross(b-a,c-a)
        normal /= np.linalg.norm(normal)
        for p,q in [(a,b),(b,c),(c,a)]:
            edge = tuple(sorted((tuple(p.round(2)),tuple(q.round(2)))))
            normals[edge].append(normal)
    pairs = []
    for (a,b),ns in normals.items():
        if np.linalg.norm(np.subtract(a,b))<8:
            continue
        if len(ns)>1 and abs(ns[0]@ns[1])>.78:
            continue
        pairs.append([points.setdefault(a,len(points)),points.setdefault(b,len(points))])
    return list(points),pairs


def pack_cmp(model,inputs,pieces,levels):
    salt = uuid.uuid4().hex[:12]
    original = {h['name']:h for h in inputs['plant']['hp']}
    lib,cmpnd = folder('VMeshLibrary'),folder('Cmpnd')
    root = folder('\\',lib,cmpnd)
    cons = defaultdict(bytearray)
    mapping = {}
    for i,(name,part) in enumerate(pieces.items()):
        stem = f'spb_{salt}_{i:02d}'
        file = stem+'.3db'
        record = dict(file=file,origin=part['pos'],levels=[])
        mapping[name] = record
        cmpnd.children.append(folder('Root' if not i else f'Part{i:04d}',
            textnode('File name',file),textnode('Object name',name),mesh.Node('Index',struct.pack('<I',i))))
        if i:
            kind,blob = construct(name,part)
            cons[kind].extend(blob)
        node = folder(file)
        root.children.append(node)
        hp = hardpoints(name,model['points'],original)
        if hp.children:
            node.children.append(hp)
        if name==SLIDE:
            # Pure translation parent. The four leaves carry the render meshes.
            node.children.append(folder('Hardpoints'))
            continue
        multi = folder('MultiLevel',mesh.Node('Switch2',struct.pack('<4f',*SWITCH)))
        node.children.append(multi)
        for index,level in enumerate(levels):
            groups = [dict(material=m,unused=0,corners=np.array(tris)) for m,tris in sorted(level[name].items())]
            blob,verts = mesh.pack(groups)
            count = sum(len(g['corners']) for g in groups)
            assert count<4096 and len(verts)<16384
            vms = f'{stem}_l{index}.vms'
            lib.children.append(folder(vms,mesh.Node('VMeshData',blob)))
            multi.children.append(folder(f'Level{index}',folder('VMeshPart',
                mesh.Node('VMeshRef',reference(vms,blob,verts)))))
            record['levels'].append(dict(mesh=vms,crc=mesh.crc(vms),triangles=count,
                                         vertices=len(verts),draw_groups=len(groups)))
        if name in BLADES or name=='Root':
            points,pairs = outlines(name,levels[2][name])
            backing,base = mesh.pack([dict(groups[0],corners=groups[0]['corners'][:1])])
            extra = np.zeros((len(points),8),'<f4')
            extra[:,:3] = points
            extra[:,4] = 1
            buffer = bytearray(backing)
            struct.pack_into('<H',buffer,14,len(base)+len(points))
            wire = stem+'_wire.vms'
            lib.children.append(folder(wire,mesh.Node('VMeshData',bytes(buffer)+extra.tobytes())))
            header = struct.pack('<II4H',16,mesh.crc(wire),len(base),len(points),2*len(pairs),len(points))
            node.children.append(folder('VMeshWire',mesh.Node('VWireData',header+np.array(pairs,'<u2').tobytes())))
            record['wire'] = dict(mesh=wire,crc=mesh.crc(wire),edges=len(pairs))
    cmpnd.children.append(folder('Cons',*[mesh.Node(t,bytes(data)) for t,data in cons.items()]))
    root.children.append(animation(pieces))
    header = mesh.read_tree(ORIGINAL.read_bytes())[0]
    CMP.write_bytes(mesh.write_tree(header,[root]))
    return salt,mapping


def read_cmp(path):
    _,nodes = mesh.read_tree(path.read_bytes())
    flat = {p.lower():n.blob for p,n in mesh.walk(nodes)}
    libs = {mesh.crc(p.split('/')[-2]):audit.decode(b) for p,b in flat.items() if p.endswith('/vmeshdata')}
    joints = full.constructs(flat)
    channels = full.channels(flat,joints)
    assert len(channels)==13 and all(c['bound_joint'] and c['native_size_valid'] for c in channels)
    levels = [{},{},{}]
    owners = {}
    for key,b in flat.items():
        if not key.endswith('/object name'):
            continue
        owner = mesh.string(b)
        file = mesh.string(flat[key.rsplit('/',1)[0]+'/file name']).lower()
        owners[owner] = file
        if owner==SLIDE:
            continue
        for i,level in enumerate(levels):
            ref = flat[f'/\\/{file}/multilevel/level{i}/vmeshpart/vmeshref']
            level[owner] = audit.extract(ref,libs)
    return levels,joints,flat,owners


def main():
    from solar_plant_collision import collision,verify
    ASSETS.mkdir(exist_ok=True,parents=True)
    inputs = json.loads((TOPIC/'prototype_01/source/input.json').read_text(encoding='utf8'))
    assert sha(BLEND)=='aabb272281aed3a80c3b7a16e3e41f012ee5be1a1cff9b418e6901201a68610b'
    assert sha(SOURCE)=='580fd8142d235b567b0ddafc2e3025eee9ed69228d592a74db9ff55c400eb396'
    for path,digest in inputs['hashes'].items():
        if '/solar/' in Path(path).as_posix().lower() or path.endswith('envmapbasic.mat'):
            assert sha(Path(path))==digest,path
    model = json.loads(SOURCE.read_text(encoding='utf8'))
    pieces,levels = source_model(model,inputs)
    deps = bindings(inputs,levels)
    salt,mapping = pack_cmp(model,inputs,pieces,levels)
    decoded,joints,flat,owners = read_cmp(CMP)
    assert set(owners)==set(pieces)
    totals = []
    for i,level in enumerate(decoded):
        count = 0
        for name,groups in level.items():
            assert len(groups)==len(levels[i][name])
            for group in groups:
                c = np.array(group['corners'])
                count += len(c)
                assert np.isfinite(c).all()
                assert np.array_equal(c,np.asarray(levels[i][name][group['material']],'<f4'))
                a,b,d = c[:,:,:3].transpose(1,0,2)
                assert (np.linalg.norm(np.cross(b-a,d-a),axis=1)>1.e-9).all(),(i,name)
        totals.append(count)
    assert sum('/hardpoints/' in p and p.endswith('/position') for p in flat)==len(model['points'])==35
    for hp in model['points']:
        key = '/\\/'+owners[hp['owner']]+'/hardpoints/'+hp['kind'].lower()+'/'+hp['name'].lower()
        assert flat[key+'/position']==np.array(hp['pos'],'<f4').tobytes()
        assert flat[key+'/orientation']==np.array(hp['orientation'],'<f4').tobytes()
    print('Triangles',totals,'materials',len(deps))
    sur_report = collision(SUR,decoded[0],joints)
    checks = verify(SUR,decoded,joints,flat)
    manifest = dict(name=CMP.stem,source={str(p):sha(p) for p in [BLEND,SOURCE,STOCK,ORIGINAL,
        TOPIC/'full_fold/Sc_solar_fold.csv',TOPIC/'full_fold/Sc_solar_unfold.csv']},
        cmp=str(CMP),cmp_sha256=sha(CMP),sur=sur_report,salt=salt,resource_mapping=mapping,
        triangles=totals,switch2=SWITCH,materials=deps,points=model['points'],
        scripts={OPEN:100/30,'Sc_solar_fold':6,'Sc_solar_unfold':6},
        checks=checks,installed=False,game_launched=False)
    save(OUT/'manifest.json',manifest)


if __name__=='__main__':
    main()
