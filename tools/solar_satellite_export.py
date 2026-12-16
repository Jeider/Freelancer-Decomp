"""SA03 fit check. Separate solar and loadout generator, no installation or game configuration."""
import csv
import json
import struct
import uuid
from pathlib import Path
import numpy as np

from solar_plant_export import ROOT,DATA,audit,mesh,full,folder,textnode,reference,construct,sha,save
from solar_plant_export import hardpoints as hp_node
from solar_plant_collision import clear
from depot_terminal_dt16_cmp import sur,sur_check
from solar_satellite_model import build,hardpoints,SOCKETS,TEAL,IRON,STEEL,turn,distant,outlines

TOPIC = ROOT/'out/stations/solar_satellite'
OUT = TOPIC/'integration_04'
SCALE = 1.5
CACHE = TOPIC.parent/'tool_cache/solar_satellite/large'
ASSETS = OUT/'assets'
DONOR = DATA/'SOLAR/DOCKABLE/manufacturing_platform_lod.cmp'
LIBRARIES = [DATA/'SOLAR/solar_mat_misc01.mat',DATA/'FX/envmapbasic.mat']
TINTS = {TEAL:[.22,.55,.57],IRON:[.33,.32,.30]}


def materials(bodies):
    table = audit.material_table(LIBRARIES)
    palette = {}
    for body in bodies.values():
        for name in body.groups:
            mat = table[mesh.crc(STEEL if name in TINTS else name)]
            texture = mat['texture']
            assert 'metal' not in texture.lower() and mat['image'] is not None
            path = CACHE/(texture.split('.')[0].strip()+'.png')
            mat['image'].save(path)
            palette[name] = dict(texture=texture,image=str(path),
                                 color=TINTS.get(name,mat['colour']))
    return palette


def prototype(path,owners,levels,palette):
    salt = uuid.uuid4().hex[:12]
    lib,cmpnd = folder('VMeshLibrary'),folder('Cmpnd')
    root = folder('\\',lib,cmpnd)
    names = {m:m for m in palette}
    local = folder('Material library')
    for style,tint in TINTS.items():
        if any(style in levels[0][owner].groups for owner in owners):
            names[style] = f'sa03_{style}_{salt}'
            local.children.append(folder(names[style],textnode('Type','DcDt'),
                mesh.Node('Dc',np.array(tint,'<f4').tobytes()),
                textnode('Dt_name',palette[style]['texture']),mesh.Node('Dt_flags',struct.pack('<I',64))))
    root.children.append(local)
    mapping = {}
    for i,owner in enumerate(owners):
        name = 'Root' if i==0 else owner
        file = f'sa03_{salt}_{i}.3db'
        stem = f'sa03_{salt}_{i}'
        cmpnd.children.append(folder('Root' if not i else f'Part{i:04d}',
            textnode('File name',file),textnode('Object name',name),mesh.Node('Index',struct.pack('<I',i))))
        multi = folder('MultiLevel',mesh.Node('Switch2',struct.pack('<4f',0,200,600,300000)))
        node = folder(file,multi,hp_node(owner,hardpoints(SCALE),{}))
        root.children.append(node)
        row = dict(owner=owner,file=file,levels=[])
        mapping[name] = row
        for index,bodies in enumerate(levels):
            vms = f'{stem}_l{index}.vms'
            data = bodies[owner].groups
            groups = [dict(material=mesh.crc(names[m]),unused=0,corners=np.array(v)) for m,v in data.items()]
            blob,vertices = mesh.pack(groups)
            count = sum(map(len,data.values()))
            assert count<4096 and len(vertices)<16384
            row['levels'].append(dict(mesh=vms,crc=mesh.crc(vms),triangles=count,
                                      vertices=len(vertices),materials=[names[m] for m in data]))
            lib.children.append(folder(vms,mesh.Node('VMeshData',blob)))
            multi.children.append(folder(f'Level{index}',folder('VMeshPart',
                mesh.Node('VMeshRef',reference(vms,blob,vertices)))))
        points,pairs = outlines(owner)
        backing,base = mesh.pack([dict(groups[0],corners=groups[0]['corners'][:1])])
        extra = np.zeros((len(points),8),'<f4')
        extra[:,:3] = np.asarray(points)*SCALE
        extra[:,4] = 1
        buffer = bytearray(backing)
        struct.pack_into('<H',buffer,14,len(base)+len(points))
        wire = stem+'_wire.vms'
        lib.children.append(folder(wire,mesh.Node('VMeshData',bytes(buffer)+extra.tobytes())))
        header = struct.pack('<II4H',16,mesh.crc(wire),len(base),len(points),2*len(pairs),len(points))
        node.children.append(folder('VMeshWire',mesh.Node('VWireData',header+np.array(pairs,'<u2').tobytes())))
        row['wire'] = dict(mesh=wire,crc=mesh.crc(wire),edges=len(pairs))
    if 'Key' in owners:
        kind,blob = construct('Key',dict(parent='Root',pos=[0,0,0],axis=[0,0,1],opening=np.pi/2))
        # Both sets of chevrons turn the same captive spindle in either direction.
        blob = blob[:-8]+struct.pack('<ff',-np.pi/2,np.pi/2)
        cmpnd.children.append(folder('Cons',mesh.Node(kind,blob)))
    header,_ = mesh.read_tree(DONOR.read_bytes())
    path.write_bytes(mesh.write_tree(header,[root]))
    _,nodes = mesh.read_tree(path.read_bytes())
    flat = {p.lower():n.blob for p,n in mesh.walk(nodes)}
    clips = [b for p,b in flat.items() if '/animation/' in p and p.endswith('/frames')]
    assert not clips
    libs = {mesh.crc(p.split('/')[-2]):audit.decode(b) for p,b in flat.items() if p.endswith('/vmeshdata')}
    triangles = [{} for level in levels]
    for name,row in mapping.items():
        owner = row['owner']
        prefix = '/'+row['file'].lower()+'/'
        fields = {k.split(prefix)[1]:v for k,v in flat.items() if prefix in k}
        for h in hardpoints(SCALE):
            if h['owner']==owner:
                key = 'hardpoints/fixed/'+h['name'].lower()+'/'
                for field,attr in [('position','pos'),('orientation','orientation')]:
                    assert fields[key+field]==np.asarray(h[attr],'<f4').tobytes()
        wire = fields['vmeshwire/vwiredata']
        assert struct.unpack_from('<I',wire,4)[0]==row['wire']['crc'] in libs
        assert np.frombuffer(wire,'<u2',offset=16).max()<struct.unpack_from('<H',wire,10)[0]
        for index,level in enumerate(row['levels']):
            groups = audit.extract(fields[f'multilevel/level{index}/vmeshpart/vmeshref'],libs)
            assert [g['material'] for g in groups]==[mesh.crc(m) for m in level['materials']]
            corners = np.concatenate([g['corners'] for g in groups])
            original = np.concatenate(list(levels[index][owner].groups.values()))
            assert np.allclose(corners,original,atol=.00001)
            triangles[index][owner] = corners[:,:,:3].astype(float)
    if 'Key' in owners:
        joints = full.constructs(flat)
        assert len(joints)==1 and joints[0]['kind']=='rev'
        for angle in range(-90,91):
            rot,pos = full.matrices(joints,{'key':[np.deg2rad(angle)]})['key']
            assert np.allclose(rot,turn('z',angle)) and np.allclose(pos,0)
    return dict(salt=salt,parts=mapping,sha256=sha(path)),triangles


def wedge(a,b,profile):
    return [[r*np.cos(t),r*np.sin(t),z] for t in np.radians([a,b]) for r,z in profile]


def shell():
    # Keep the bearing hollow. A single convex hull of the hub would trap the spindle.
    for i in range(12):
        yield wedge(30*i-15,30*i+15,[(1.34,-7),(10.2,-7.16),(12.82,-4.65),
                                      (12.82,4.65),(10.2,7.16),(1.34,7)])
    for rot in SOCKETS:
        # Include the raised feeds on the two outer cheeks, keeping the stop at R18.
        seat = [(5.48,10.5),(5.70,11.40),(4.34,13.4),(4.34,18)]
        yield np.array([[r*np.cos(t),r*np.sin(t),z] for t in np.radians(np.arange(8)*45-22.5)
                        for r,z in seat])@rot.T
        # The two big inspection windows are open between the retaining rings.
        for i in range(16):
            wall = i in (0,1,6,7,8,9,14,15)
            intervals = [(17.8,29)] if wall else [(17.8,18.55),(27.88,29)]
            for start,end in intervals:
                outside = 4.28 if i in (0,7,8,15) else 4.12
                p = [(3.12,start),(outside,start),(outside,end),(3.12,end)]
                yield np.array(wedge(i*22.5,(i+1)*22.5,p))@rot.T
        for angle in (45,135,225,315):
            rail = [[x,y,z] for x in (3.31,3.95) for y in (-.58,.58) for z in (18.22,28.19)]
            yield np.array(rail)@turn('z',angle).T@rot.T


def collision(path,bodies,triangles):
    raw = bytearray(b'vers'+struct.pack('<f',2))
    parts = {}
    labels = {}
    for owner,tris in triangles.items():
        name = 'Root' if owner=='Generator' else owner
        labels[mesh.crc(name)] = owner
        parts[name] = sur.Part(name,tris,{},'Root' if owner=='Key' else None)
        clouds = shell() if owner=='Root' else bodies[owner].cells.values()
        hulls = [sur.make_hull(np.unique(np.round(np.asarray(p)*SCALE,5),axis=0),mesh.crc(name)) for p in clouds]
        blob,lo,hi = sur.encode_surface(hulls)
        raw.extend(struct.pack('<II',mesh.crc(name),3))
        raw.extend(b'!fxd')
        raw.extend(b'exts'+struct.pack('<6f',*lo,*hi))
        raw.extend(b'surf'+struct.pack('<I',len(blob))+blob)
    path.write_bytes(raw)
    coverage = sur_check.validate(path,parts,independent_parts={'Key'})
    solids = {}
    for pid,chunks in sur_check.read_sur(path.read_bytes()):
        assert b'!fxd' in dict(chunks)
        hulls = sur_check.leaf_hulls(dict(chunks)[b'surf'])
        assert all(i==pid for i,h in hulls)
        solids[labels[pid]] = [h.points[h.simplices] for i,h in hulls]
    return dict(sha256=sha(path),coverage=coverage,hulls={k:len(v) for k,v in solids.items()}),solids


def clearance(tris):
    # Bound the entire continuous turn with three coaxial cylinders, including collars.
    # Compare against the original design dimensions for every LOD and SUR.
    tris = {owner: geometry/SCALE for owner,geometry in tris.items()}
    root = tris['Root']
    clear(root,np.zeros(3),1.15,40,'spindle')
    key = tris['Key']
    radial = np.linalg.norm(key[:,:,:2],axis=2).max(1)
    z = abs(key[:,:,2]).min(1)
    assert ((radial<=1.1501)|((radial<=4.051)&(z>=7.089))|
            ((radial<=7.38)&(z>=7.389))).all()
    for sign in (-1,1):
        clear(root,[0,0,sign*10],4.051,-sign*2.911,'collar')
        clear(root,[0,0,sign*10],7.38,-sign*2.611,'grip')
    cell = tris['Generator'].reshape(-1,3)
    assert np.linalg.norm(cell[:,:2],axis=1).max()<=2.5001 and abs(cell[:,2]).max()<=6.0001
    for i,rot in enumerate(SOCKETS,1):
        clear(np.concatenate([root,key])@rot,[0,0,42],3,-24,f'slot {i}')
        assert np.allclose(np.linalg.det(rot),1)


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    ASSETS.mkdir(parents=True,exist_ok=True)
    bodies = build()
    levels = [bodies,distant(1),distant(2)]
    # All three meshes keep their original UVs, normals and triangle order.
    # Collision point clouds are scaled separately at SUR export.
    for level in levels:
        for body in level.values():
            for triangles in body.groups.values():
                for triangle in triangles:
                    triangle[:,:3] *= SCALE
    palette = materials(bodies)
    files,visual,physics = {},[{} for level in levels],{}
    for stem,owners in [('solar_satellite_core_big',['Root','Key']),('solar_satellite_generator_big',['Generator'])]:
        path = ASSETS/(stem+'.cmp')
        files[path.name],triangles = prototype(path,owners,levels,palette)
        for combined,part in zip(visual,triangles):
            combined.update(part)
        path = path.with_suffix('.sur')
        files[path.name],hulls = collision(path,bodies,triangles[0])
        physics.update(hulls)
    for level in visual:
        clearance(level)
    clearance({k:np.concatenate(v) for k,v in physics.items()})
    with (OUT/'hardpoints.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['owner','name','X','Y','Z']+[f'r{i}{j}' for i in range(3) for j in range(3)])
        for hp in hardpoints(SCALE):
            writer.writerow([hp['owner'],hp['name'],*hp['pos'],*np.ravel(hp['orientation'])])
    sources = [Path(__file__),ROOT/'tools/solar_satellite_model.py',DONOR,*LIBRARIES,TOPIC/'art/v03/selector_study.blend',TOPIC/'references/reference_map.json']
    for name in ('solararch.ini','select_equip.ini'):
        source = ROOT/'tools/solar_satellite'/name
        sources.append(source)
        (OUT/name).write_bytes(source.read_bytes())
    save(OUT/'manifest.json',dict(stage='SA03 integration 04 | 150% | L0-L2',scale=SCALE,files=files,sources={str(p):sha(p) for p in sources},
         palette=palette,points=hardpoints(SCALE),axis='+Z',degrees=[-90,0,90],generator_centres_m=[36,45,54],
         clear_bore_diameter_m=6*SCALE,free_grip_radius_m=7.38*SCALE,checked=['decoded CMP','decoded SUR']))
    preview = dict(scale=SCALE,lods=[{k:v.groups for k,v in level.items()} for level in levels[1:]],
                   groups={k:v.groups for k,v in bodies.items()},surfaces=physics,
                   points=hardpoints(SCALE),palette=palette)
    (CACHE/'review.json').write_text(json.dumps(preview,default=lambda v:v.tolist()),encoding='utf8')
    print({k:v.get('hulls',v.get('salt')) for k,v in files.items()})


if __name__=='__main__':
    main()
