"""Build the LF47 working geometry, then export verified offline CMPs for review."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct
import sys
import uuid

import numpy as np
import full_ship_audit as full
import li_elite as mesh
import li_freighter_lf47 as ship
from archive_authoring_controls import decode, extract
from bw_elite_b04_uv_09 import intersections
from bw_freighter_bactrian_cmp_01 import joint, channel
from depot_terminal_dt16_cmp import folder, textnode, reference
from li_freighter_lf47 import (OUT, NAME, ORIGINS, FIXED, SLIDES, ENGINES, DOORS,
                               RHINO, DONOR, MAT, SIDES, TOPIC, audit)

ANGLE = 1.83259
REVIEW = OUT / (NAME + '_review_open.cmp')
ANIMATED = OUT / (NAME + '.cmp')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(file):
    return json.loads((OUT/file).read_text(encoding='utf8'))


def save(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')


def controls(parts):
    # Keep the pirate Rhino's HP owners, angular limits and orientations.
    # Place surface points against the actual meshes in flight coordinates.
    points = extract(DONOR)['hardpoints']
    assert len(points) == 63
    hp = {p['name']:p for p in points}
    placed = {}

    def place(name, position):
        row = hp[name]
        assert name not in placed
        local = np.array(position)-ORIGINS[row['owner']]
        placed[name] = np.asarray(local,'<f4')

    def surface(name, axis, sign, a, b):
        owner = hp[name]['owner']
        at = np.array([a,b])-np.delete(ORIGINS[owner],axis)
        low,high = intersections([dict(groups=parts[owner])],axis,at)
        pos = np.insert(at,axis,(high if sign>0 else low)+sign*.012)
        place(name,pos+ORIGINS[owner])

    for name in ('HpCockpit','HpPilot'):
        place(name,hp[name]['values']['Position']+ship.CABIN_MOVE)
    place('HpEngineGlow',[0,.73,20.44])
    place('HpBayDoor01',[0,3.64,-.90])
    place('HpBayDoor02',[0,6.42,-.90])
    place('HpTop',[0,5.82,6.51])
    place('HpTractor_Source',[0,-.66,-14.74])
    place('HpHeadlight',[0,-.66,-14.74])
    surface('HpRunningLight01',2,-1,0.,-.66)
    surface('HpRunningLight02',2,-1,0.,1.24)
    surface('HpRunningLight03',1,-1,0.,-4.60)
    surface('HpRadar01',1,-1,0.,-3.63)
    surface('HpShield01',1,1,0.,-6.49)
    surface('HpWeapon01',1,-1,0.,-10.14)
    surface('HpMiscGun01',1,1,0.,-8.28)
    surface('HpTurret01',1,1,0.,4.43)
    surface('HpTurret04',1,-1,0.,12.25)
    surface('HpTurret05',1,-1,3.987,1.67)
    surface('HpCM01',0,-1,.61,10.72)
    surface('HpMine01',0,1,.61,10.72)
    for i,s in enumerate(SIDES):
        y = ORIGINS[ENGINES[i]][1]
        place('HpEngine0'+str(i+1),[0,y,14.515])
        place('DpEngine0'+str(i+1),[0,y,13.69])
        place(('DpPortsidepanel','DpStarboardsidepanel')[i],[s*1.80,.29,1.45])
        surface('HpWeapon0'+str(i+2),1,1,s*2.00,-9.41)
        surface('HpTurret0'+str(i+2),0,s,-2.05,1.65)
        surface('HpTurret0'+str(i+8),0,s,1.42,11.67)
        surface('HpThruster0'+str(i+1),1,-1,s*3.47,1.68)
        surface('HpRunningLight0'+str(i+4),1,-1,s*1.56,6.61)
        surface(('HpRunningLight07','HpRunningLight06')[i],1,1,s*.63,-7.77)
        surface('HpDocklight0'+str(i+1),1,1,s*1.585,6.36)
        surface('HpContrail0'+str(i+1),2,1,s*4.07,-2.13)
        surface('HpContrail0'+str(i+3),2,1,s*1.29,-4.88)
        surface('HpContrail0'+str(i+5),2,1,s*1.53,4.91)
    for row in points:
        if row['name'] in placed:
            local = placed[row['name']]
            row['values']['Position'] = local.tolist()
            for field in row['tree']['children']:
                if field['name']=='Position':
                    field['hex'] = local.tobytes().hex()
        else:
            assert row['name'] in ('HpCockpitEx','HpMount') or np.linalg.norm(row['values']['Position']) < .2
    return dict(hardpoints=points, moved=sorted(placed), slides=SLIDES, doors=DOORS,
                fixed=FIXED, angle=ANGLE, parents=dict(zip(SLIDES,FIXED)))


def prepare():
    if REVIEW.exists() or ANIMATED.exists() or (OUT/(NAME+'.blend')).exists():
        raise FileExistsError('Keep issued files. Start a new revision from the current review controls.')
    (OUT/'textures').mkdir(exist_ok=True,parents=True)
    selection = json.loads((TOPIC/'selection.json').read_text(encoding='utf8'))
    for ref in selection['selected_concepts']:
        assert ref['art_sha256']==sha(Path(ref['art']))
    for path,digest in [(DONOR,'cf1c7e5ae3ca850f5313258bed0f2556472cfd66eb7ad4b83aaaa6e7988ca450'),
                        (RHINO,'6e5180fae94b0dadba62de96d3ff1987a3b604cd4a3d3d0058680cec987e520a'),
                        (MAT,'3977b98d4f55ccb9625fe0e8d3bf3b90d0609b3ec968277cff895c69631deeb8')]:
        assert sha(path)==digest, 'Review changed input '+str(path)
    objects,mats = ship.geometry()
    parts = {owner:defaultdict(list) for owner in ORIGINS}
    edit,used,textures = [],{},set()
    for (owner,label),triangles in objects.items():
        local = []
        for name,t in triangles:
            material = mats[mesh.crc(name)]
            texture = material['texture']
            assert material['name']==name
            if 'metal' in (name+texture).lower():
                assert label=='Cargo hold' or label.startswith('Hatch ')
            filename = None
            if texture:
                filename = 'textures/'+Path(texture).stem+'.png'
                if texture not in textures:
                    material['image'].save(OUT/filename)
                    textures.add(texture)
            else:
                assert name=='L_glass'
            used[name] = dict(image=filename,colour=material['colour'].tolist(),texture=texture)
            corners = t.copy()
            corners[:,:3] -= ORIGINS[owner]
            tri = corners.astype('<f4')
            assert np.isfinite(tri).all()
            assert np.linalg.norm(np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]))>1e-8
            if texture:
                assert abs(np.linalg.det(tri[1:,6:]-tri[:1,6:]))>1e-10,(label,tri)
            parts[owner][mesh.crc(name)].append(tri)
            local.append((name,tri.tolist()))
        edit.append(dict(owner=owner,label=label,triangles=local))
    origins = {k:np.asarray(p).tolist() for k,p in ORIGINS.items()}
    data = dict(origins=origins,objects=edit,materials=used)
    (OUT/'geometry.json').write_text(json.dumps(data),encoding='utf8')
    groups = {k:[dict(corners=ts) for ts in v.values()] for k,v in parts.items()}
    save('controls.json', controls(groups))
    paths = [RHINO,DONOR,MAT,DONOR.with_suffix('.sur'),*DONOR.parent.glob('*.3db')]
    manifest = dict(name=NAME,revision='LF47/01',sources={str(p):sha(p) for p in paths},
                    concepts=selection['selected_concepts'],triangles=sum(map(len,objects.values())),
                    geometry=sha(OUT/'geometry.json'),controls=sha(OUT/'controls.json'),
                    parts=origins,materials=used)
    save('manifest.json',manifest)
    print(manifest['triangles'],len(edit),len(used))


def rig(animated):
    fixed,rev,pris = [],[],[]
    scripts = {name:[] for name in ('Sc_extend wing','Sc_launch extend','Sc_open baydoor')}
    for owner,origin in ORIGINS.items():
        if owner=='Root':
            continue
        if owner in SLIDES:
            i = SLIDES.index(owner)
            parent = FIXED[i]
            if animated:
                s = SIDES[i]
                pris.append(joint(parent,owner,'Pris',[-s,.2,0],axis=[s,-.2,0]))
                scripts['Sc_extend wing'].append(channel(owner,parent,[(0,1),(2,0)],i))
                scripts['Sc_launch extend'].append(channel(owner,parent,[(0,0),(5,0),(7,1)],i))
            else:
                fixed.append(joint(parent,owner,'Fix'))
        elif owner in DOORS and animated:
            i = DOORS.index(owner)
            rev.append(joint('Root',owner,'Rev',origin,axis=[0,0,-SIDES[i]],limits=(0,ANGLE)))
            scripts['Sc_open baydoor'].append(channel(owner,'Root',[(0,0),(2,ANGLE)],i))
        else:
            fixed.append(joint('Root',owner,'Fix',origin))
    cons = folder('Cons',mesh.Node('Fix',b''.join(fixed)))
    animation = None
    if animated:
        cons.children.extend([mesh.Node('Rev',b''.join(rev)),mesh.Node('Pris',b''.join(pris))])
        animation = folder('Animation',folder('Script',*[folder(k,*v) for k,v in scripts.items()]))
    return cons,animation


def export(path,parts,points,animated):
    salt = uuid.uuid4().hex[:12]
    library = folder('VMeshLibrary')
    cmpnd = folder('Cmpnd')
    root = folder('\\',library,cmpnd)
    resources = {}
    for idx,(owner,groups) in enumerate(parts.items()):
        stem = 'lf47_'+owner.lower()+'_'+salt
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
            nodes = [decode(h['tree']) for h in points if h['owner']==owner and h['kind']==kind]
            if nodes:
                mounts.children.append(folder(kind,*nodes))
        if mounts.children:
            part.children.append(mounts)
        root.children.append(part)
        resources[owner] = dict(file=file,mesh=vms,crc=mesh.crc(vms),file_crc=mesh.crc(file),
                                vertices=len(vertices),triangles=count,groups=len(groups))
    cons,animation = rig(animated)
    cmpnd.children.append(cons)
    if animation:
        root.children.append(animation)
    header,_ = mesh.read_tree(DONOR.read_bytes())
    with path.open('xb') as f:
        f.write(mesh.write_tree(header,[root]))
    return dict(path=str(path),sha256=sha(path),salt=salt,resources=resources,animated=animated)


def verify(report,parts,points):
    path = Path(report['path'])
    assert sha(path)==report['sha256']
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
    donor = {h['name']:h for h in extract(DONOR)['hardpoints']}
    assert len(actual)==len(controls['hardpoints'])==len(points)==len(donor)==63
    for p in points:
        h = actual[p['name']]
        src = donor[p['name']]
        assert (h['owner'],h['kind'])==(src['owner'],src['kind'])
        assert h['tree']==p['tree'] and h['values']==p['values']
        for field in src['values']:
            if field!='Position':
                assert h['values'][field]==src['values'][field]
    joints = full.constructs(flat)
    channels = full.channels(flat,joints)
    assert len(joints)==len(parts)-1 and len(channels)==(6 if report['animated'] else 0)
    assert all(c['finite'] and c['native_size_valid'] and c['bound_joint'] and
               c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    report.update(verified_meshes=len(parts),exact_float32_roundtrip=True,hardpoints=len(actual),
                  joints=len(joints),channels=len(channels))
    return controls


def build():
    if REVIEW.exists() or ANIMATED.exists():
        raise FileExistsError('Keep issued CMPs. Read user edits from the review file before the next export.')
    manifest = read('manifest.json')
    review = read('review.json')
    assert not review['intersections'] and review['frames']==337 and review['reopened']
    assert sha(OUT/(NAME+'.blend'))==review['blend_sha256']
    assert sha(OUT/'geometry.json')==manifest['geometry']==review['geometry']
    assert sha(OUT/'controls.json')==manifest['controls']
    assert all(sha(Path(file))==digest for file,digest in manifest['sources'].items())
    data = read('geometry.json')
    assert all(np.array_equal(data['origins'][k],v) for k,v in ORIGINS.items())
    points = read('controls.json')['hardpoints']
    materials = audit.material_table([MAT])
    groups = {name:defaultdict(list) for name in ORIGINS}
    for obj in data['objects']:
        for name,triangle in obj['triangles']:
            mid = mesh.crc(name)
            assert materials[mid]['name']==name
            assert materials[mid]['texture']==data['materials'][name]['texture']
            groups[obj['owner']][mid].append(triangle)
    parts = {owner:[dict(material=mid,unused=0,corners=np.array(tris,'<f4'))
                    for mid,tris in rows.items()] for owner,rows in groups.items()}
    manifest['blend'] = review['blend_sha256']
    manifest['exports'] = []
    for path,animated in [(REVIEW,False),(ANIMATED,True)]:
        report = export(path,parts,points,animated)
        manifest['exports'].append(report)
        save('manifest.json',manifest)
        verified = verify(report,parts,points)
        if not animated:
            save('review_controls.json',verified)
        print(path.name,report['salt'],report['hardpoints'],report['channels'])
    ids = [r[k] for ex in manifest['exports'] for r in ex['resources'].values() for k in ('crc','file_crc')]
    assert len(set(ids))==len(ids)
    save('manifest.json',manifest)


if __name__=='__main__':
    if sys.argv[1:]==['prepare']:
        prepare()
    elif sys.argv[1:]==['export']:
        build()
    else:
        raise SystemExit('Choose prepare or export. Use blender_workspace between the two steps.')
