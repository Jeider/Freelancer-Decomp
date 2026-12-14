"""Offline BHF20 CMP/01. The review file is the user's next hardpoint source."""
from collections import defaultdict
import json
import struct
import uuid

import numpy as np
from archive_authoring_controls import decode, extract
from bh_freighter_bhf20 import TOPIC, SOURCE, LIBRARY, NAME, mesh, audit, full, sha
from bw_freighter_bactrian_cmp_01 import joint, channel
from bw_elite_b04_uv_09 import intersections
from depot_terminal_dt16_cmp import folder, textnode, reference

STUDY = TOPIC/'freighter/prototypes/bhf20_05'
OUT = STUDY.with_name('bhf20_cmp_01')
DONOR = audit.DATA/SOURCE
MAT = audit.DATA/LIBRARY
REVIEW = OUT/(NAME+'_review_open.cmp')
ANIMATED = OUT/(NAME+'_animated.cmp')
WINGS = ('port_wing_lod1','starboard_wing_lod1')
DOORS = ('baydoor01_lod1','baydoor02_lod1')
ENGINES = ('port_engine_lod1','starboard_engine_lod1')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def save(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')


def groups_by_part(data):
    materials = audit.material_table([MAT])
    parts = {owner:defaultdict(list) for owner in data['parts']}
    for obj in data['objects']:
        for name,triangle in obj['triangles']:
            mid = mesh.crc(name)
            mat = materials[mid]
            assert mat['name']==name and mat['texture']==data['materials'][name]['texture']
            if mat['texture']:
                assert mat['image'] is not None
            if 'metal' in (name+mat['texture']).lower():
                assert obj['label'] in ('Cargo bay','Roof hatch')
            parts[obj['owner']][mid].append(triangle)
    return {owner:[dict(material=mid,unused=0,corners=np.array(tris,'<f4'))
                   for mid,tris in groups.items()] for owner,groups in parts.items()}


def hardpoints(data,parts,donor):
    # All placements use native flight coordinates here. Convert once, into the
    # local frame shared by review, animation and Blender.
    origins = {k:np.array(p['origin']) for k,p in data['parts'].items()}
    targets = {}
    def place(name,position,owner='Root',method='layout',orientation=None):
        assert name not in targets
        targets[name] = dict(owner=owner,position=np.asarray(position)-origins[owner],
                             method=method,orientation=orientation)

    def skin(name,axis,side,at,owner='Root'):
        local = np.array(at)-np.delete(origins[owner],axis)
        low,high = intersections([dict(groups=parts[owner])],axis,local)
        hit = (low if side<0 else high)+.012*side
        place(name,np.insert(local,axis,hit)+origins[owner],owner,'surface')

    for h in read(STUDY/'controls.json')['hardpoints']:
        values = h['values']
        owner = h['owner']
        place(h['name'],origins[owner]+values['Position'],owner,'study05',values.get('Orientation'))

    place('HpCockpit',[0,1.66,-6.14])
    place('HpPilot',[0,1.18,-5.24])
    place('HpCockpitEx',[0,7.8,31.0])
    place('HpMount',[0,-3.11,0])
    place('HpTop',[0,4.78,5.1])
    place('HpBayDoor01',[0,4.29,5.045])
    place('HpBayDoor02',[0,6.42,5.045])
    place('HpEngineGlow',[0,.29,14.45])
    place('HpHeadlight',[0,-.55,-10.39])
    place('HpTractor_Source',[0,-.79,-10.39])
    place('HpRunningLight01',[0,-.265,-10.37])
    skin('HpRunningLight02',1,1,[0.,8.40])
    skin('HpRunningLight03',1,-1,[0.,-4.43])
    skin('HpShield01',1,1,[0.,-2.08])
    skin('HpRadar01',1,-1,[0.,-3.20])
    # LI includes extra markers. Keep them editable without adding new geometry.
    skin('HpWeapon01',1,-1,[0.,-7.66])
    skin('HpMiscGun01',1,1,[0.,-8.73])
    skin('HpTurret04',1,-1,[0.,7.48])
    skin('HpTurret05',1,-1,[2.82,-2.14])
    skin('HpCM01',0,-1,[1.93,8.48])
    skin('HpMine01',0,1,[1.93,8.48])
    for i,side in enumerate((-1,1)):
        wing = WINGS[i]
        place('HpMass0'+str(i+1),origins[ENGINES[i]],ENGINES[i],'local zero')
        place('DpEngine0'+str(i+1),[side*3.1,.29,5.64])
        place(('DpPortsidepanel','DpStarboardsidepanel')[i],[side*3.54,-.62,-7.54])
        skin('HpDocklight0'+str(i+1),1,1,[side*1.98,2.38])
        skin('HpThruster0'+str(i+1),1,-1,[side*3.32,-1.65])
        skin('HpRunningLight0'+str(i+4),1,-1,[side*3.34,5.50])
        skin('HpRunningLight0'+str(i+6),0,side,[-.48,-7.13],wing)
        skin('HpContrail0'+str(i+1),2,1,[side*6.96,-.54],wing)
        skin('HpContrail0'+str(i+3),2,1,[side*3.34,-2.92])
        skin('HpContrail0'+str(i+5),2,1,[side*1.94,4.04])
        skin('HpTurret0'+str(i+8),0,side,[1.26,8.96])

    result = []
    for src in donor:
        name = src['name']
        node = decode(src['tree'])
        if name in targets:
            entry = targets.pop(name)
            owner,method = entry['owner'],entry['method']
            mesh.child(node,'Position').blob = np.array(entry['position'],'<f4').tobytes()
            if entry['orientation'] is not None:
                mesh.child(node,'Orientation').blob = np.array(entry['orientation'],'<f4').tobytes()
        else:
            assert src['owner']=='Root' and np.linalg.norm(src['values']['Position'])<.2, name
            owner,method = 'Root','donor'
        result.append((owner,src['kind'],node,method))
    assert not targets and len(set(h[2].name for h in result))==len(donor)==63
    return result


def rig(origins,motion,animated,parents=None):
    fixed,rev,pris = [],[],[]
    scripts = {name:[] for name in ('Sc_extend wing','Sc_launch extend','Sc_open baydoor')}
    fps = motion['fps']
    for name,origin in origins.items():
        if name=='Root':
            continue
        parent = (parents or {}).get(name,'Root')
        if animated and name in WINGS:
            i = WINGS.index(name)
            side = (-1,1)[i]
            x = np.array(motion['transforms'][name])[:,0,3]
            rest = origin.copy()
            rest[0] = x[48]
            extent = (origin[0]-rest[0])*side
            assert np.isclose(extent,1.02)
            pris.append(joint(parent,name,'Pris',rest,axis=[side*extent,0,0]))
            # Native Sc_extend wing retracts on docking. Launch waits five seconds.
            values = np.clip((x-x[48])/(x[0]-x[48]),0,1)
            dock = [(t/fps,v) for t,v in enumerate(values[:49])]
            launch = [(0.,0.)]+[(5+t/fps,v) for t,v in enumerate(values[60:109])]
            scripts['Sc_extend wing'].append(channel(name,parent,dock,i))
            scripts['Sc_launch extend'].append(channel(name,parent,launch,i))
        elif animated and name in DOORS:
            i = DOORS.index(name)
            transforms = np.array(motion['transforms'][name])[120:169,:,:3]
            r = transforms[-1]
            axis = np.array([r[2,1]-r[1,2],r[0,2]-r[2,0],r[1,0]-r[0,1]])
            axis /= np.linalg.norm(axis)
            sine = transforms[:,[2,0,1],[1,2,0]]-transforms[:,[1,2,0],[2,0,1]]
            angles = np.arctan2(sine @ axis,np.trace(transforms,axis1=1,axis2=2)-1)
            assert np.isclose(np.degrees(angles[-1]),105)
            rev.append(joint('Root',name,'Rev',origin,axis=axis,limits=(0.,angles[-1])))
            keys = [(t/fps,v) for t,v in enumerate(angles)]
            scripts['Sc_open baydoor'].append(channel(name,'Root',keys,i))
        else:
            fixed.append(joint(parent,name,'Fix',origin))
    cons = folder('Cons',mesh.Node('Fix',b''.join(fixed)))
    animation = None
    if animated:
        cons.children.extend([mesh.Node('Rev',b''.join(rev)),mesh.Node('Pris',b''.join(pris))])
        animation = folder('Animation',folder('Script',*[folder(k,*v) for k,v in scripts.items()]))
    return cons,animation


def export(path,header,parts,origins,points,motion,animated):
    salt = uuid.uuid4().hex[:12]
    library = folder('VMeshLibrary')
    cmpnd = folder('Cmpnd')
    root = folder('\\',library,cmpnd)
    resources = {}
    for idx,(owner,groups) in enumerate(parts.items()):
        stem = 'bhf20_'+owner.lower()+'_'+salt
        file,vms = stem+'.3db',stem+'.vms'
        blob,vertices = mesh.pack(groups)
        count = sum(len(g['corners']) for g in groups)
        assert count*3<=65535 and len(vertices)<16384
        library.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        ref = mesh.Node('VMeshRef',reference(vms,blob,vertices))
        lod = folder('Level0',folder('VMeshPart',ref))
        part = folder(file,folder('MultiLevel',mesh.Node('Switch2',struct.pack('<2f',0,100000)),lod))
        cmpnd.children.append(folder('Root' if idx==0 else f'Part{idx:04d}',
            textnode('File name',file),textnode('Object name',owner),mesh.Node('Index',struct.pack('<I',idx))))
        mounts = folder('Hardpoints')
        for kind in ('Fixed','Revolute'):
            nodes = [node for parent,k,node,_ in points if parent==owner and kind==k]
            if nodes:
                mounts.children.append(folder(kind,*nodes))
        if mounts.children:
            part.children.append(mounts)
        root.children.append(part)
        resources[owner] = dict(file=file,mesh=vms,crc=mesh.crc(vms),file_crc=mesh.crc(file),
                                vertices=len(vertices),triangles=count,groups=len(groups))
    cons,animation = rig(origins,motion,animated)
    cmpnd.children.append(cons)
    if animation:
        root.children.append(animation)
    with path.open('xb') as f:
        f.write(mesh.write_tree(header,[root]))
    return dict(path=str(path),sha256=sha(path),salt=salt,resources=resources,animated=animated)


def verify(path,report,parts,points,motion):
    controls = extract(path)
    _,nodes = mesh.read_tree(path.read_bytes())
    flat = {p.lower():n.blob for p,n in mesh.walk(nodes)}
    assert not any('material library' in p or 'texture library' in p for p in flat)
    resources = report['resources']
    assert controls['components']=={r['file']:owner for owner,r in resources.items()}
    library = mesh.child(nodes[0],'VMeshLibrary')
    libs = {mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in library.children}
    assert len(libs)==len(parts)
    for name,res in resources.items():
        ref = flat['/\\/'+res['file']+'/multilevel/level0/vmeshpart/vmeshref']
        assert struct.unpack_from('<I',ref,4)[0]==res['crc']
        loaded = audit.extract(ref,libs)
        assert len(loaded)==len(parts[name])
        for before,after in zip(parts[name],loaded):
            assert before['material']==after['material']
            assert np.array_equal(before['corners'],after['corners'])
    actual = {h['name']:h for h in controls['hardpoints']}
    assert len(actual)==len(controls['hardpoints'])==len(points)
    for owner,kind,node,method in points:
        h = actual[node.name]
        assert (h['owner'],h['kind'])==(owner,kind)
        assert {v['name']:v['hex'] for v in h['tree']['children']}=={v.name:v.blob.hex() for v in node.children}
        assert np.isfinite(h['values']['Position']).all()
        assert np.isclose(np.linalg.det(np.reshape(h['values']['Orientation'],(3,3))),1,atol=.0001)
    joints = full.constructs(flat)
    channels = full.channels(flat,joints)
    assert len(joints)==len(parts)-1 and len(channels)==(6 if report['animated'] else 0)
    assert all(c['finite'] and c['native_size_valid'] and c['bound_joint'] and
               c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    errors = {}

    def compare(script,time,frame):
        keys = {c['child'].lower():[np.interp(time,c['times'],np.ravel(c['values']))]
                for c in channels if c['script']==script}
        if script=='sc_open baydoor':
            # Cargo is opened after launch with both wings extended.
            keys.update({c['child'].lower():c['last'] for c in channels if c['script']=='sc_launch extend'})
        matrices = full.matrices(joints,keys)
        for name,rows in motion['transforms'].items():
            rot,offset = matrices[name.lower()]
            target = np.array(rows[frame-1])
            err = float(np.max(np.abs(np.column_stack((rot,offset))-target)))
            errors[script] = max(errors.get(script,0.),err)
            assert err<.00002,(script,name,frame,err)
    compare('no_playback',0.,49 if report['animated'] else 1)
    if report['animated']:
        compare('sc_launch extend',0.,49)
        compare('sc_launch extend',4.99,49)
        for t in range(49):
            compare('sc_extend wing',t/24,1+t)
            compare('sc_launch extend',5+t/24,61+t)
            compare('sc_open baydoor',t/24,121+t)
    report.update(verified_meshes=len(parts),exact_float32_roundtrip=True,hardpoints=len(actual),
                  joints=len(joints),channels=len(channels),max_transform_error=errors)
    return controls


def build():
    if REVIEW.exists() or ANIMATED.exists():
        raise FileExistsError('Keep CMP/01 for manual editing. Reconcile live review HPs in a new revision.')
    motion = read(OUT/'motion.json')
    for source,key in [(NAME+'.blend','blend'),('geometry.json','geometry'),('controls.json','controls')]:
        assert sha(STUDY/source)==motion[key]
    study = read(STUDY/'manifest.json')
    assert sha(MAT)==study['mat_sha256']
    data = read(STUDY/'geometry.json')
    origins = {k:np.array(p['origin']) for k,p in data['parts'].items()}
    assert list(origins)[0]=='Root'
    parts = groups_by_part(data)
    donor = extract(DONOR)['hardpoints']
    points = hardpoints(data,parts,donor)
    header = mesh.read_tree(DONOR.read_bytes())[0]
    exports = []
    for path in (REVIEW,ANIMATED):
        report = export(path,header,parts,origins,points,motion,path==ANIMATED)
        controls = verify(path,report,parts,points,motion)
        if path==REVIEW:
            review = controls
            save('authoring_controls.json',review)
        else:
            assert report['salt']!=exports[0]['salt']
            assert [(p['owner'],p['kind'],p['tree']) for p in review['hardpoints']]==[
                (p['owner'],p['kind'],p['tree']) for p in controls['hardpoints']]
        exports.append(report)
        print(path,len(controls['hardpoints']),report['max_transform_error'])
    methods = {node.name:method for owner,kind,node,method in points}
    save('manifest.json',dict(stage='BHF20 CMP/01 offline HP review',hp_authority=str(REVIEW),
        blend=str(STUDY/(NAME+'.blend')),blend_sha256=motion['blend'],geometry_sha256=motion['geometry'],
        donor=str(DONOR),donor_sha256=sha(DONOR),shared_mat=str(MAT),mat_sha256=sha(MAT),
        triangles=study['triangles'],lods=1,installed=False,sur=False,damage=False,wire=False,
        placement=methods,exports=exports))


if __name__=='__main__':
    build()
