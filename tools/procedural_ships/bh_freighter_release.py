"""BHF20 offline release. Read the pilot's CMP03, never write to the game."""
from collections import defaultdict
import json
from pathlib import Path
import struct
import sys
import uuid

import numpy as np
from scipy.spatial import ConvexHull

import bh_freighter_bhf20_cmp as proto
from bh_freighter_bhf20_cmp import (
    DONOR, NAME, WINGS, ENGINES, DOORS, audit, mesh, extract, decode,
    read, sha, folder, textnode, reference,
)

SRC = proto.OUT.with_name('bhf20_cmp_03')
MAT = proto.MAT.with_name('li_pir_playerships.mat')
INPUT = SRC / proto.REVIEW.name
PREVIOUS = SRC.parent.parent / NAME
INSTALLED = PREVIOUS / 'refit_01'
WORK = PREVIOUS / 'refit_02'
ASSETS = WORK / 'assets'
SIDES = ('port_sidepanel_lod1', 'starboard_sidepanel_lod1')
PARENT = dict(zip(WINGS, SIDES))
RECEIVERS = dict(zip(SIDES + ENGINES, ('DpPortsidepanel', 'DpStarboardsidepanel', 'DpEngine01', 'DpEngine02')))
SWITCH = (0, 250, 750, 10000)
REVIEW_HASH = 'e4277a06b17c5f25e913e65b4ef14d3aa2a5eb260bf8794636ffe134b3124740'


def save(name, value, pretty=False):
    (WORK / name).write_text(json.dumps(value, indent=2 if pretty else None) + '\n', encoding='utf8')


def source():
    assert sha(INPUT) == REVIEW_HASH, 'Reconcile newer manual controls first'
    assert sha(SRC / (NAME+'.blend')) == '9a5def5bdd2b851071ce3d84fc252a2024b798093ad2ee7570efd2ba07f3e2f6'
    hp = {h['name']: h for h in extract(INPUT)['hardpoints']}
    # Local positions. The grille lies 1.18 units inside the mouth of each bell.
    for key,axis,value in [('HpPilot',1,.84), ('HpEngine01',2,3.415),
                           ('HpEngine02',2,3.415), ('HpEngineGlow',2,9.055)]:
        point = hp[key]
        point['values']['Position'][axis] = value
        pos, = [c for c in point['tree']['children'] if c['name']=='Position']
        pos['hex'] = struct.pack('<3f',*point['values']['Position']).hex()
    return hp


def triangles(obj):
    return np.array([t for name,t in obj['triangles']])


def positions(obj):
    return triangles(obj)[:,:,:3].reshape(-1,3)


def controls(hp):
    result = []
    for name,h in hp.items():
        owner = h['owner']
        node = decode(h['tree'])
        if name in ('HpTurret02','HpTurret03'):
            i = int(name[-1])-2
            owner = SIDES[i]
            template = hp['HpTurret03']
            node = decode(template['tree'])
            node.name = name
            pos = np.array(template['values']['Position'],'<f4')
            if i == 0:
                pos[0] *= -1
            mesh.child(node,'Position').blob = pos.tobytes()
            for field,value in zip(('Min','Max'), [(-15,75),(-75,15)][i]):
                mesh.child(node,field).blob = struct.pack('<f',np.radians(value))
        if name == 'HpTurret05':
            owner = SIDES[1]
        if name == 'HpWeapon01':
            pos = np.array(h['values']['Position'],'<f4')
            pos[1] = -1.635
            mesh.child(node,'Position').blob = pos.tobytes()
        result.append((owner,h['kind'],node))
    return result


def distance_mesh(owner,objects,budget,label):
    # Select the most protruding support points until the silhouette fits.
    p = np.unique(np.concatenate([positions(o) for o in objects]),axis=0)
    if label=='Shoulder':
        # A convex bridge between the two raised ducts must stay below the HP.
        p[:,1] = np.minimum(p[:,1],.602)
        p = np.unique(p,axis=0)
    if owner.startswith('port'):
        # Match support vertices on both halves even for equally distant edges.
        p = p[np.lexsort((p[:,2],p[:,1],-p[:,0]))]
    center = (p.max(0)+p.min(0))/2
    ids = list(set([*p.argmax(0),*p.argmin(0)]))
    while True:
        hull = ConvexHull(p[ids])
        eq = hull.equations
        errors = (p @ eq[:,:3].T+eq[:,3]).max(1)
        if len(ids)>=budget or errors.max()<.002:
            break
        ids.append(int(errors.argmax()))
    tris = []
    for face,plane in zip(hull.simplices,hull.equations):
        t = p[ids][face]
        normal = plane[:3]
        if np.dot(normal,np.cross(t[1]-t[0],t[2]-t[0]))<0:
            t = t[::-1]
        axis = np.argmax(abs(normal))
        plane_uv = np.delete(t-center,axis,axis=1)
        size = np.delete(np.ptp(p,axis=0),axis)
        if normal[1]>.55 or label=='Casing':
            mat = 'liberty1_256'
            uv = plane_uv/max(6,size[0]/.61,size[1]/.47)+[.33,.55]
        else:
            mat = 'elite_256LB'
            uv = plane_uv/max(6,size[0]/.95,size[1]/.46)+[.5,.752]
        if owner=='glass_lod1':
            mat = 'L_glass'
        elif label=='Wound':
            mat = 'Li_dmg'
            uv = np.delete(t,axis,axis=1)/4.3+[.43,.65]
        tris.append([mat,np.column_stack([t,[normal]*3,uv]).tolist()])
    return dict(owner=owner,label=label,triangles=tris)


def distant_bell(owner):
    """Keep the grille behind HpEngine at LOD2, even with an eight-sided rim."""
    import bh_freighter_bhf20_02 as hull

    key = (owner,'Bell')
    rings = [hull.round_ring(0,0,z,r,8) for z,r in
             [(1.08,1.30),(4.59,1.04),(4.59,.90),(3.41,.70)]]
    for band,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(8):
            j = (i+1)%8
            radial = a[i]+a[j]-2*a.mean(0)
            out = [radial,hull.AFT,-radial][band]
            hull.paint(key,[a[i],a[j],b[j],b[i]],out,'drive',a[j]-a[i])
    hull.paint(key,rings[-1],hull.AFT,'grille',hull.RIGHT)
    return dict(owner=owner,label='Bell',triangles=[[m,t.tolist()] for m,t in hull.objects.pop(key)])


def distant(data):
    far = []
    objects = data['objects']
    def build(owner,labels,budget,title):
        selected = [o for o in objects if o['owner']==owner and o['label'] in labels]
        assert len(selected)==len(labels)
        far.append(distance_mesh(owner,selected,budget,title))
    build('Root',['Centre intake','Ventral keel','port brow','starboard brow'],24,'Prow')
    build('Root',['LI window frame','Canopy saddle'],12,'Saddle')
    build('glass_lod1',['LI glazing'],19,'Glass')
    build('Root',['Continuous dorsal fairing'],21,'Fairing')
    build('Root',['Cargo body','Stern eyebrow','port rolled coaming','starboard rolled coaming'],22,'Hold')
    for i,side in enumerate(('port ','starboard ')):
        build(DOORS[i],['Roof hatch'],10,'Hatch')
        build('Root',[side+'ventral fin',side+'drive pylon'],17,'Keel')
        build('Root',[side+'intake ramp'],12,'Ramp')
        build(WINGS[i],[side+'sliding foreplane'],16,'Sliding block')
        build(SIDES[i],[side+'foredeck'],12,'Socket')
        build(SIDES[i],[side+'swept shoulder',side+'chine duct',side+'swept cutwater'],18,'Shoulder')
        build(ENGINES[i],['Octagonal intake and casing'],20,'Casing')
        far.append(distant_bell(ENGINES[i]))
    save('far.json',far)
    return far


def wire(owner,origin):
    lines = []
    def line(*points):
        lines.extend(zip(points,points[1:]))
    if owner=='Root':
        for s in (-1,1):
            line((0,0,-10.4),(s*1.76,0,-10.3),(s*2,.52,-5.3),(s*2.35,.8,-2.25),
                 (s*2.52,3.8,1.94),(s*2.36,3.9,8.9),(0,3.9,9.12))
            line((s*1.76,0,-10.3),(s*1.65,-1.36,-10),(s*2.25,-1.64,1.75),
                 (s*2.28,-1.12,8.8),(s*2.36,3.9,8.9))
            line((s*2.25,-1.64,1.75),(s*3.1,-3.04,5.4),(s*3.25,-3.04,6.45),(s*2.28,-1.12,8.8),(0,-1.1,8.8))
            line((0,.24,-7.42),(s*1.15,.42,-6.15),(s*1.3,1.67,-4.58),
                 (s*1.47,1.8,-2.3),(s*1.82,4.42,1.98),(s*1.95,4.46,8.53),(0,4.46,8.53))
    elif owner=='glass_lod1':
        line((-1.15,.42,-6.15),(0,2.18,-5.04),(1.15,.42,-6.15))
    elif owner in SIDES:
        s = (-1,1)[SIDES.index(owner)]
        line((s*1.76,0,-10.3),(s*3.54,-.22,-9.8),(s*3.54,.48,-5.53),
             (s*6.09,.24,-5.48),(s*5.36,.2,-1.58),(s*4.52,.04,1.52),(s*3.2,.09,2.26),(s*2.35,.8,-2.25))
        line((s*6.09,.24,-5.48),(s*5.81,-1.33,-5.24),(s*4.4,-1.52,1.42),(s*4.52,.04,1.52))
        line((s*3.54,.48,-5.53),(s*2,.52,-5.3))
    elif owner in WINGS:
        s = (-1,1)[WINGS.index(owner)]
        line((s*3.54,-.22,-9.8),(s*7.10,-.24,-7.73),(s*7.10,-.28,-5.65),(s*3.54,.48,-5.53))
        line((s*7.1,-.24,-7.73),(s*7,-1.26,-7.52),(s*7,-1.26,-5.71),(s*7.1,-.28,-5.65))
    elif owner in ENGINES:
        rings = []
        for z,r in [(3.3,1.21),(6.88,1.35),(10.2,1.08)]:
            ring = [(origin[0]+r*np.cos(t),origin[1]+r*np.sin(t),z) for t in np.arange(8)*np.pi/4]
            line(*ring,ring[0])
            rings.append(ring)
        for k in range(0,8,2):
            line(*(ring[k] for ring in rings))
    return np.array(lines).reshape(-1,2,3)-origin


def wire_mesh(part,library,resource,lines):
    # Same private backing layout as the working BW HUD wire.
    pos,ids = np.unique(lines.reshape(-1,3).round(5),axis=0,return_inverse=True)
    seed = np.zeros((1,3,8))
    seed[0,1,0] = seed[0,2,1] = .001
    seed[:,:,5] = 1
    raw,verts = mesh.pack([dict(corners=seed,material=mesh.crc('pir_freighter1'),unused=204)])
    extra = np.zeros((len(pos),8),'<f4')
    extra[:,:3] = pos
    extra[:,4] = 1
    blob = bytearray(raw)
    struct.pack_into('<H',blob,14,len(verts)+len(pos))
    library.children.append(folder(resource,mesh.Node('VMeshData',bytes(blob)+extra.tobytes())))
    payload = struct.pack('<II4H',16,mesh.crc(resource),len(verts),len(pos),len(ids),len(pos))
    part.children.append(folder('VMeshWire',mesh.Node('VWireData',payload+ids.astype('<u2').tobytes())))


def levels(library,stem,objects,resources):
    multi = folder('MultiLevel',mesh.Node('Switch2',np.array(SWITCH,'<f4').tobytes()))
    for i,items in enumerate(objects):
        groups = group(items)
        vms = stem+'_'+str(i)+'.vms'
        blob,vertices = mesh.pack(groups)
        count = sum(len(g['corners']) for g in groups)
        assert count*3<=65535 and len(vertices)<16384
        library.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        ref = mesh.Node('VMeshRef',reference(vms,blob,vertices))
        multi.children.append(folder('Level'+str(i),folder('VMeshPart',ref)))
        resources[vms] = dict(crc=mesh.crc(vms),triangles=count,vertices=len(vertices),groups=len(groups))
    return multi


def write(path,header,root,salt,resources):
    path.write_bytes(mesh.write_tree(header,[root]))
    _,ns = mesh.read_tree(path.read_bytes())
    flat = {key.lower():node.blob for key,node in mesh.walk(ns)}
    assert not any('texture library' in k or 'material library' in k for k in flat)
    blobs = {mesh.crc(n.name):mesh.child(n,'VMeshData').blob for n in mesh.child(ns[0],'VMeshLibrary').children}
    assert len(blobs)==len(mesh.child(ns[0],'VMeshLibrary').children)
    for k,b in flat.items():
        if k.endswith(('vmeshref','vwiredata')):
            crc = struct.unpack_from('<I',b,4)[0]
            assert crc in blobs
            if k.endswith('vwiredata'):
                start,n,ni,_ = struct.unpack_from('<4H',b,8)
                assert len(b)==16+2*ni and np.frombuffer(b,'<u2',offset=16).max()<n
                assert start+n==struct.unpack_from('<H',blobs[crc],14)[0]
    return dict(path=str(path),sha256=sha(path),salt=salt,resources=resources)


def export(path,header,origins,geometry,hp,animated):
    salt = uuid.uuid4().hex[:12]
    library,cmpnd = folder('VMeshLibrary'),folder('Cmpnd')
    root = folder('\\',library,cmpnd)
    resources = {}
    points = controls(hp)
    for idx,(owner,origin) in enumerate(origins.items()):
        stem = 'bh20_'+owner+'_'+salt
        file = stem+'.3db'
        info = resources[owner] = dict(file=file,file_crc=mesh.crc(file),meshes={})
        selected = [[o for o in items if o['owner']==owner] for items in geometry]
        multi = levels(library,stem,selected,info['meshes'])
        part = folder(file,multi)
        cmpnd.children.append(folder('Root' if idx==0 else f'Part{idx:04d}',
            textnode('File name',file),textnode('Object name',owner),mesh.Node('Index',struct.pack('<I',idx))))
        mounts = folder('Hardpoints')
        for kind in ('Fixed','Revolute'):
            nodes = [node for parent,k,node in points if parent==owner and kind==k]
            if nodes:
                mounts.children.append(folder(kind,*nodes))
        if mounts.children:
            part.children.append(mounts)
        lines = wire(owner,origin)
        if len(lines):
            resource = stem+'_wire.vms'
            wire_mesh(part,library,resource,lines)
            info.update(wire=resource,wire_crc=mesh.crc(resource),edges=len(lines))
        root.children.append(part)
    cons,animation = proto.rig(origins,read(proto.OUT/'motion.json'),animated,PARENT)
    cmpnd.children.append(cons)
    if animation:
        root.children.append(animation)
    report = write(path,header,root,salt,resources)
    report['animated'] = animated
    controls_out = extract(path)
    assert len(controls_out['hardpoints'])==len(hp)==63
    for h in controls_out['hardpoints']:
        if h['name'] not in ('HpWeapon01','HpTurret02','HpTurret03'):
            assert h['tree']==hp[h['name']]['tree']
    if animated:
        save('controls.json',controls_out,True)
    return report


def damage_assets(header):
    caps = read(WORK/'fractures.json')
    if caps==read(PREVIOUS/'fractures.json') and read(WORK/'palette.json')==read(PREVIOUS/'palette.json'):
        report = read(PREVIOUS/'manifest.json')['caps']
        for info in report.values():
            path = Path(info['path'])
            assert sha(path)==info['sha256']
            dest = ASSETS/path.name
            dest.write_bytes(path.read_bytes())
            info['path'] = str(dest)
        save('caps.json',read(PREVIOUS/'caps.json'))
        return report
    report = {}
    for owner,cap in caps.items():
        objects = cap.pop('objects')
        far = distance_mesh(owner,objects[:1],14,'Wound')
        mid = distance_mesh(owner,objects[:1],30,'Wound')
        cap['levels'] = [objects,[mid,*objects[1::2]],[far]]
        stem = NAME+'_dmg_'+owner.removesuffix('_lod1')
        salt = uuid.uuid4().hex[:12]
        library = folder('VMeshLibrary')
        resources = {}
        multi = levels(library,stem+'_'+salt,cap['levels'],resources)
        connect = folder('DpConnect',mesh.Node('Position',bytes(12)),
                         mesh.Node('Orientation',np.eye(3,dtype='<f4').tobytes()))
        root = folder('\\',library,multi,folder('Hardpoints',folder('Fixed',connect)))
        report[owner] = write(ASSETS/(stem+'.3db'),header,root,salt,resources)
    save('caps.json',caps)
    return report


def build():
    hp = source()
    if (WORK/'manifest.json').exists():
        for previous in read(WORK/'manifest.json')['exports']:
            path = Path(previous['path'])
            if path.exists() and sha(path)!=previous['sha256']:
                raise ValueError(f'Preserve newer controls from {path} before rebuilding')
    data = read(WORK/'geometry.json')
    if data['materials']!=read(WORK/'palette.json'):
        raise ValueError('Run prepare for the updated MAT first')
    origins = {k:np.array(v['origin'],float) for k,v in data['parts'].items()}
    geometry = [data['objects'],read(WORK/'medium.json'),distant(data)]
    header,_ = mesh.read_tree(INPUT.read_bytes())
    exports = [export(ASSETS/(NAME+'.cmp'),header,origins,geometry,hp,True),
               export(WORK/proto.REVIEW.name,header,origins,geometry,hp,False)]
    caps = damage_assets(header)
    counts = [sum(len(o['triangles']) for o in objects) for objects in geometry]
    draws = [sum(len(group([o for o in level if o['owner']==owner])) for owner in origins) for level in geometry]
    print(counts,draws)
    save('manifest.json',dict(exports=exports,caps=caps,triangles=counts,draws=draws,switch=SWITCH,
         sources={str(p):sha(p) for p in (INPUT,MAT,DONOR,DONOR.with_suffix('.sur'),SRC/(NAME+'.blend'),
             proto.OUT/'motion.json',SRC.with_name('bhf20_cmp_02')/'geometry.json')},
         parents=PARENT,receivers=RECEIVERS,palette=data['materials'],installed=False),True)


def pirate(name):
    if name in ('weaponplate2','engine_grill01'):
        return name
    return 'pir_'+name


def group(objects):
    by = defaultdict(list)
    for obj in objects:
        for name,tri in obj['triangles']:
            by[name].append(tri)
    return [dict(material=mesh.crc(pirate(k)), unused=0, corners=np.array(v,'<f4')) for k,v in by.items()]


def engine_mounts(data):
    """Keep the pylons on the survivor. Leave each octagonal intake and bell unobstructed."""
    import bh_freighter_bhf20_02 as hull

    items = data['objects']
    items[:] = [o for o in items if not o['label'].endswith(
        ('inlet web','keel shoe','rising engine strake','drive pylon','ventral fin'))]
    for s,side in hull.sides:
        mount = ('Root',side+' drive pylon')
        fin = ('Root',side+' ventral fin')
        # A single chamfered saddle reaches the inner flat of the pod. It tapers
        # back into the hull before the round nozzle starts at station 6.72.
        hull.loft(mount,[
            (1.16,s*2.39,.35,-.58,.41,.22),
            (2.37,s*2.46,.36,-1.15,.85,.18),
            (3.15,s*2.50,.39,-1.34,1.19,.15),
            (4.34,s*2.49,.42,-1.53,1.55,.16),
            (6.14,s*2.49,.42,-1.54,1.54,.16),
            (6.66,s*2.47,.40,-1.30,1.19,.13)],
            ['slate','jade','joint','edge','pad','edge','joint','jade'])
        # Keep the fin's deep tip and inset, but close its aft edge against
        # the casing. The nose of the fin stops below the lower intake lip.
        rings = []
        for z,high,low,w,tip,edge in [
                (3.15,-.80,-1.72,.62,.48,.22),
                (4.06,-.97,-2.30,.99,.42,.29),
                (5.28,-.96,-3.08,1.13,.32,.31),
                (6.32,-.96,-3.08,1.10,.30,.31),
                (6.69,-1.02,-1.88,.94,.46,.24),
                (6.85,-.97,-1.36,.72,.44,.15)]:
            rings.append(np.array([[s*(3.28+u),v,z] for u,v in [
                (-w,high),(w,high),(w,high-edge),(tip,low),(-tip,low),(-w,high-edge)]]))
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            hull.link(fin,a,b,['joint','edge','ivory','panel','hull','edge'],skip=(2,) if i==2 else ())
            if i==2:
                hull.recess(fin,[a[2],b[2],b[3],a[3]],s*hull.RIGHT-.38*hull.UP,'ivory','edge',.085,.76,.8)
        hull.paint(fin,rings[0],-hull.AFT,'panel')
        hull.paint(fin,rings[-1],hull.AFT,'jade')
        for key in (mount,fin):
            faces = [[mat,t.tolist()] for mat,t in hull.objects.pop(key)]
            items.append(dict(owner=key[0],label=key[1],triangles=faces))


def prepare():
    from bh_freighter_refit_uv import map_panels

    hp = source()
    for model in read(PREVIOUS/'manifest.json')['exports']:
        assert sha(Path(model['path']))==model['sha256']
    assert sha(PREVIOUS/(NAME+'.blend'))==read(PREVIOUS/'scene.json')['sha256']
    live = Path('D:/Games/FL_MOD/DATA/SHIPS/BOUNTY_HUNTER')/NAME/(NAME+'.cmp')
    assert sha(live)==read(INSTALLED/'validation.json')['files'][live.name], 'Reconcile installed HP edits'
    assert sha(INSTALLED/proto.REVIEW.name)==read(INSTALLED/'manifest.json')['exports'][1]['sha256']
    assert sha(INSTALLED/(NAME+'.blend'))==read(INSTALLED/'scene.json')['sha256']
    ASSETS.mkdir(parents=True,exist_ok=True)
    data = read(SRC.with_name('bhf20_cmp_02') / 'geometry.json')
    materials = audit.material_table([MAT])
    data['materials']['Li_dmg'] = {}
    for key in data['materials']:
        name = pirate(key)
        mat = materials[mesh.crc(name)]
        assert mat['name']==name
        image = None
        if mat['texture']:
            image = 'palette/'+Path(mat['texture']).stem+'.png'
            (WORK/'palette').mkdir(exist_ok=True)
            mat['image'].save(WORK/image)
        data['materials'][key] = dict(name=name,texture=mat['texture'],image=image,colour=mat['colour'].tolist())
    save('palette.json',data['materials'],True)
    data['parts'] = {'Root':data['parts']['Root'], **{s:dict(origin=[0,0,0]) for s in SIDES}, **data['parts']}
    items = data['objects']
    for i,side in enumerate(('port','starboard')):
        for obj in items:
            if obj['label'] in [side+' '+s for s in ('foredeck','swept shoulder','chine duct','swept cutwater')]:
                assert obj['owner']=='Root'
                obj['owner'] = SIDES[i]
    engine_mounts(data)
    # Clear the rear edge of the detachable foredeck (Y=.60). Move just
    # the four upper vertices of this station, including their seam copies.
    for obj in items:
        if obj['label'].endswith(' brow'):
            for mat,tri in obj['triangles']:
                for v in tri:
                    if abs(v[2]+5.2)<.0001 and v[1]>0:
                        v[1] += .075
    save('uv.json',map_panels(data),True)
    # Invert the small wing seat around its own face. Keep its original UVs.
    pad = next(o for o in items if o['label']=='HpWeapon02 seat')
    before = hp['HpWeapon02']['values']['Position']
    after = next(n for _,_,n in controls(hp) if n.name=='HpWeapon01')
    center = np.frombuffer(mesh.child(after,'Position').blob,'<f4')
    faces = []
    for name,t in pad['triangles']:
        a = np.array(t)
        a[:,:3] = (a[:,:3]-before)*[-1,-1,1]+center
        a[:,3:6] *= [-1,-1,1]
        faces.append((name,a.tolist()))
    items.append(dict(label='HpWeapon01 seat', owner='Root', triangles=faces))
    data['objects'] = [o for o in items if o['label'] not in ('HpTurret02 seat','HpTurret03 seat')]
    save('geometry.json',data)
    caps = {}
    for owner,dp in RECEIVERS.items():
        values = hp[dp]['values']
        origin = np.array(values['Position'])
        rot = np.array(values['Orientation']).reshape(3,3)
        pieces = fracture(data,owner)
        for obj in pieces:
            for name,tri in obj['triangles']:
                for v in tri:
                    v[:3] = ((v[:3]-origin) @ rot).tolist()
                    v[3:6] = (v[3:6] @ rot).tolist()
        caps[owner] = dict(dp=dp,origin=origin.tolist(),rotation=rot.tolist(),objects=pieces)
    save('fractures.json',caps)
    print('Prepared',len(data['objects']),'intact meshes and',len(caps),'bodies')


def torn_shell(owner,label,rings,skin):
    # Rings run from the buried upper corner out over the torn face, back under.
    # First and last sections are closed with fans, including the underside.
    rings = np.array(rings)
    count = rings.shape[1]
    result = []
    def face(points,mat,uv):
        p = np.array(points)
        n = np.cross(p[1]-p[0],p[2]-p[0])
        n /= np.linalg.norm(n)
        if owner.startswith('port'):
            p = p[::-1]*[-1,1,1]
            n *= [-1,1,1]
            uv = uv[::-1]
        result.append([mat, np.column_stack((p,[n]*3,uv)).tolist()])

    for j in range(len(rings)-1):
        for k in range(count):
            nxt = (k+1)%count
            quad = np.array([rings[j,k], rings[j+1,k], rings[j+1,nxt], rings[j,nxt]])
            # Z cross X is up. Burnt edge bands continue through each tooth.
            if k in skin:
                mat = skin[k]
                uv = quad[:,[2,0]]/[5.6,5.6]+[.4,.15]
            else:
                mat = 'Li_dmg'
                light = (.15,.16,.51,.26,.62,.21,.10,.53) if count==8 else (.12,.44,.68,.37)
                uv = np.column_stack((quad[:,2]/2.3,[light[k],light[k],light[nxt],light[nxt]]))
            for idx in ([0,1,2],[0,2,3]):
                face(quad[idx],mat,uv[idx])
    for end in (0,-1):
        ring = rings[end]
        center = ring.mean(0)
        for k in range(count):
            t = np.array([center,ring[k-1],ring[k]])
            if end:
                t = t[::-1]
            face(t,'Li_dmg',t[:,:2]*.16+[.15,.62])
    return dict(owner=owner,label=label,triangles=result)


def fracture(data,owner):
    side = owner.startswith('port')
    engine = owner in ENGINES
    # The retained strip follows the rising intake ramp. Sample actual casing
    # sections so the damaged skin has the original fore/aft taper and height.
    if engine:
        labels = ['Octagonal intake and casing']
        rows = [(3.17,3.8),(3.38,4.35),(3.7,3.89),(3.97,4.47),(4.34,4.04),
                (4.72,4.28),(5.14,3.81),(5.31,4.12),(5.8,3.74),(6.1,4.12),(6.54,3.57),(6.78,3.44)]
    else:
        labels = ['starboard foredeck','starboard swept shoulder']
        rows = [(-10.,2.34),(-9.77,2.53),(-9.31,2.58),(-9.19,2.87),(-9.08,2.85),
                (-8.75,2.48),(-8.16,2.39),(-7.26,2.48),(-7.18,2.75),(-6.73,2.67),
                (-6.67,2.42),(-5.51,2.48),(-5.32,3.08),(-5.14,3.11),(-4.27,2.76),
                (-3.81,2.74),(-3.16,2.99),(-2.95,2.87),(-2.15,3.02),(-1.98,3.41),
                (-1.81,3.48),(-1.68,3.11),(-.61,3.15),(-.42,3.32),(.11,3.68),(.62,3.61),
                (1.38,3.35),(1.92,3.11),(2.19,2.91)]
    src = [o for o in data['objects'] if o['label'] in labels and not o['owner'].startswith('port')]
    shell = group(src)
    if engine:
        for g in shell:
            g['corners'][:,:,:3] += data['parts'][ENGINES[1]]['origin']
    rng = np.random.default_rng(216+int(side)+2*int(engine))
    rings = []
    for j,(z,x) in enumerate(rows):
        if side and 0<j<len(rows)-1:
            x += rng.uniform(-.07,.08)+.12*np.sin(2.4*z)
        if not engine and z < -3.76:
            # Cover the unbroken brow behind the wound even at the deepest notches.
            brow = np.interp(z,[-10.45,-9.92,-7.75,-6.59,-5.2,-3.76],
                               [2.12,2.17,2.32,2.37,2.37,2.46])
            x = max(x,brow+.365)
        inner = 2.85 if engine else np.interp(z,[-10,-5.5,-1,2.2],[1.68,1.81,1.91,2.1])
        probe = 3.74 if engine else min(2.24,inner+.38)
        low,high = proto.intersections([dict(groups=shell)],1,np.array([probe,z]))
        top = high-.035
        bottom = low+.05
        assert top-bottom>.6,(owner,z,top,bottom)
        a = rng.uniform(-.07,.08)
        b = rng.uniform(-.14,.20)
        mid = (top+bottom)/2
        rings.append([(inner,top-.08,z),(x-.22,top,z),(x+a,top-.11,z),
                      (x-.28+b*.3,mid+.28,z),(x-.24+a,mid-.29,z),
                      (x+b,bottom+.135,z),(x-.25,bottom,z),(inner,bottom+.09,z)])
    result = [torn_shell(owner,'Split casing' if engine else 'Fractured chine',rings,
                         {0:'freighter1' if engine else 'liberty1_256',6:'freighter1D'})]
    # Short lifted edges are rooted in the section, with a different fold on each side.
    for j,index in enumerate([2,6,9] if engine else [3,9,13,19,25]):
        a = np.array(rings[index])
        z = a[0,2]
        x = a[2,0]-.48
        y = a[1,1]-.21
        width = rng.uniform(.18,.53)
        rise = rng.uniform(.23,.48)
        lip = []
        for dz,ext in [(-.16,.60),(-.07,1),(.19,.75),(.28,.18)]:
            tip = x+.33+ext*width
            h = y+rise*ext
            lip.append([(x,y,z+dz),(tip,h,z+dz),(tip,h-.065,z+dz),(x,y-.095,z+dz)])
        result.append(torn_shell(owner,'Peeled edge '+str(j+1),lip,{0:'freighter1D'}))
    # Internal spars stop at the torn edge. Each one starts inside the stump.
    for j,index in enumerate([3,5,8] if engine else [2,6,10,14,18,22,25]):
        ring = np.array(rings[index])
        h = ring[3,1]-.12+rng.uniform(-.15,.16)
        z = ring[0,2]
        start = ring[0,0]+.04
        end = ring[3,0]+rng.uniform(.24,.5)
        spar = []
        for dz,offset in [(-.105,0),(.08,.14)]:
            spar.append([(start,h,z+dz),(end+offset,h+.08,z+dz),
                         (end-.05,h-.14,z+dz),(start,h-.17,z+dz)])
        result.append(torn_shell(owner,'Rib '+str(j+1),spar,{0:'freighter1D'}))
    return result


if __name__=='__main__':
    {'prepare':prepare,'build':build}[sys.argv[1]]()
