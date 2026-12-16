"""Offline export from the reopened LF47/07 Blender. Keep runtime assets separate."""
from collections import defaultdict
from pathlib import Path
import struct
import sys
import uuid
import numpy as np
from li_freighter_lf47_02 import CABIN
from li_freighter_lf47_07 import (NAME,DONOR,OUT,BLEND,SHIP,RELEASE,ASSETS,ORIGINS,RECEIVERS,SUFFIX,
    SIDES,SLIDES,FIXED,DOORS,ENGINES,GLASS,ANGLE,read,write,sha,audit)
from li_freighter_lf47_cmp import (joint,channel,folder,textnode,reference,mesh,full,decode,extract,
    intersections)
from bh_freighter_release import write as emit

REVIEW=RELEASE/(NAME+'_review_open.cmp')
MODEL=ASSETS/(NAME+'.cmp')
RANGES=(0,1000,5000,10000)


def damage_path(owner):
    return ASSETS/(NAME+'_dmg_'+SUFFIX[owner]+'.3db')


def triangles(obj):
    return np.array([t for mat,t in obj['triangles']])


def controls(level):
    points=extract(DONOR)['hardpoints']
    hp={h['name']:h for h in points}
    geometry=defaultdict(list)
    for row in level:
        geometry[row['owner']].append(dict(corners=triangles(row)))
    positions={}
    def place(name,position):
        row=hp[name]
        assert name not in positions
        local=np.asarray(np.asarray(position)-ORIGINS[row['owner']],'<f4')
        row['values']['Position']=local.tolist()
        for field in row['tree']['children']:
            if field['name']=='Position':
                field['hex']=local.tobytes().hex()
        positions[name]=np.asarray(position).tolist()

    def surface(name,axis,sign,a,b):
        owner=hp[name]['owner']
        low,high=intersections([dict(groups=geometry[owner])],axis,[a,b])
        place(name,np.insert(np.array([a,b],float),axis,(high if sign>0 else low)+sign*.012))

    for name in ('HpCockpit','HpPilot'):
        place(name,hp[name]['values']['Position']+CABIN)
    place('HpBayDoor01',[0,4.43,6.32])
    place('HpBayDoor02',[4.14,4.43,6.32])
    place('HpTop',[0,6.12,6.32])
    place('HpEngineGlow',[0,1.38,21.32])
    for owner,name in RECEIVERS.items():
        place(name,ORIGINS[owner])
    for name in ('HpTractor_Source','HpHeadlight','HpRunningLight01'):
        surface(name,2,-1,0.,-.19)
    surface('HpRunningLight02',2,-1,0.,1.24)
    surface('HpRunningLight03',1,-1,0.,-4.60)
    surface('HpRadar01',1,-1,0.,-3.63)
    surface('HpShield01',1,1,0.,-6.49)
    surface('HpWeapon01',1,-1,0.,-10.14)
    surface('HpMiscGun01',1,1,0.,-8.28)
    surface('HpTurret01',1,1,0.,4.43)
    surface('HpTurret04',1,-1,0.,12.25)
    surface('HpTurret05',1,-1,3.98,1.67)
    surface('HpCM01',0,-1,.61,10.72)
    surface('HpMine01',0,1,.61,10.72)
    for i,s in enumerate(SIDES):
        y=ORIGINS[ENGINES[i]][1]
        place('HpEngine0'+str(i+1),[0,y,15.12])
        surface('HpWeapon0'+str(i+2),1,1,s*2.,-9.41)
        surface('HpTurret0'+str(i+2),0,s,-1.015,.90)
        surface('HpTurret0'+str(i+8),0,s,1.42,11.67)
        surface('HpThruster0'+str(i+1),1,-1,s*3.47,1.68)
        surface('HpRunningLight0'+str(i+4),1,-1,s*1.56,6.61)
        surface(('HpRunningLight07','HpRunningLight06')[i],1,1,s*.63,-7.77)
        surface('HpDocklight0'+str(i+1),1,1,s*1.585,6.36)
        surface('HpContrail0'+str(i+1),2,1,s*4.07,-1.13)
        surface('HpContrail0'+str(i+3),2,1,s*1.29,-4.88)
        surface('HpContrail0'+str(i+5),2,1,s*1.53,4.91)
    assert len(points)==63 and len(hp)==63
    assert all(h['name'] in positions or h['name'] in ('HpCockpitEx','HpMount') or
               np.linalg.norm(h['values']['Position'])<.2 for h in points)
    return points,positions


def rig(animated,origins=ORIGINS,roof_angle=None,roof_travel=None):
    fixed,rev,pris=[],[],[]
    scripts={name:[] for name in ('Sc_extend wing','Sc_launch extend','Sc_open baydoor')}
    ease=[(t/24,.5-.5*np.cos(t*np.pi/48)) for t in range(49)]
    for owner,origin in origins.items():
        if owner=='Root':
            continue
        if owner in SLIDES:
            i=SLIDES.index(owner)
            parent=FIXED[i]
            if animated:
                travel=np.array([.52*SIDES[i],-.104,0])
                d=np.linalg.norm(travel)
                pris.append(joint(parent,owner,'Pris',-travel,axis=travel/d,limits=(0,d)))
                retract=[(t,(1-q)*d) for t,q in ease]
                extend=[(0,0)]+[(5+t,q*d) for t,q in ease]
                scripts['Sc_extend wing'].append(channel(owner,parent,retract,i))
                scripts['Sc_launch extend'].append(channel(owner,parent,extend,i))
            else:
                fixed.append(joint(parent,owner,'Fix'))
        elif owner in DOORS and animated and roof_travel is not None:
            i=DOORS.index(owner)
            pris.append(joint('Root',owner,'Pris',origin,axis=[SIDES[i],0,0],limits=(0,roof_travel)))
            opening=[(t,roof_travel*q) for t,q in ease]
            scripts['Sc_open baydoor'].append(channel(owner,'Root',opening,i))
        elif owner==DOORS[1] and roof_angle is not None:
            fixed.append(joint(DOORS[0],owner,'Fix'))
        elif owner==DOORS[0] and animated and roof_angle is not None:
            rev.append(joint('Root',owner,'Rev',origin,axis=[-1,0,0],limits=(0,roof_angle)))
            opening=[(t,roof_angle*q) for t,q in ease]
            scripts['Sc_open baydoor'].append(channel(owner,'Root',opening,0))
        elif owner in DOORS and animated:
            i=DOORS.index(owner)
            rev.append(joint('Root',owner,'Rev',origin,axis=[0,0,SIDES[i]],limits=(0,ANGLE)))
            opening=[(t,ANGLE*q) for t,q in ease]
            scripts['Sc_open baydoor'].append(channel(owner,'Root',opening,i))
        else:
            fixed.append(joint('Root',owner,'Fix',origin))
    cons=folder('Cons',mesh.Node('Fix',b''.join(fixed)))
    animation=None
    if animated:
        if rev:
            cons.children.append(mesh.Node('Rev',b''.join(rev)))
        cons.children.append(mesh.Node('Pris',b''.join(pris)))
        animation=folder('Animation',folder('Script',*[folder(k,*v) for k,v in scripts.items()]))
    return cons,animation


def outline(owner):
    lines=[]
    def line(*points):
        lines.extend(zip(points,points[1:]))
    def loop(points):
        line(*points,points[0])
    def rings(frames):
        for frame in frames:
            loop(frame)
        for i in range(len(frames[0])):
            line(*(frame[i] for frame in frames))

    if owner=='Root':
        rings([[(-w,b,z),(w,b,z),(w,t,z),(-w,t,z)] for z,w,b,t in
               [(-14.35,1.42,-.75,.95),(-11.3,2.18,-1.85,2.03),(-5,2.27,-2.3,3.16),
                (9.25,2.29,-2.18,3.16),(13.72,1.75,-.53,3.32)]])
        for s in SIDES:
            line((s*1.52,3.16,-5.8),(s*1.79,4.76,3.6),(s*1.75,6.1,4.6),
                 (s*1.75,6.1,8.36),(s*1.98,5.04,9.52),(s*1.82,3.32,13.72))
            line((s*1.36,-1.8,-7.77),(s*1.36,-5.19,-9.6),(s*1.36,-5.19,-7.68),
                 (s*1.55,-3.22,-5.07),(s*1.55,-3.22,7),(s*1.55,-2.1,9.2))
            line((s*1.35,.95,-14.35),(s*2.15,.82,-15.04),(s*2.34,1.23,-11.64))
        for y,z,w in ((6.1,4.6,1.75),(6.1,8.36,1.75),(-5.19,-9.6,1.36),(-5.19,-7.68,1.36)):
            line((-w,y,z),(w,y,z))
    elif owner==GLASS:
        rings([[(-w,b,z),(w,b,z),(w*.66,t,z),(-w*.66,t,z)] for z,w,b,t in
               [(-13.54,.73,1.82,2.67),(-12.4,1.22,1.83,3.48),(-11.45,1.16,2.,3.35)]])
    elif owner in ENGINES:
        y=ORIGINS[owner][1]
        rings([[(w*np.cos(a),y+h*np.sin(a),z) for a in np.arange(6)*np.pi/3]
                 for w,h,z in [(.87,.75,13.28),(1.14,.962,14.4),(.985,.842,15.11)]])
    else:
        s=np.sign(ORIGINS[owner][0])
        if owner in DOORS:
            loop([(1.84*s,5.34,4.07),(1.84*s,5.34,8.59),(2*s,3.6,8.59),(2*s,3.6,4.07)])
        if owner in SLIDES:
            crown=[(s*x,y,z) for x,y,z in [(2.6,.1,-4.76),(2.6,1.75,-3.47),(2.6,2.6,-.64),
                   (2.6,2.6,2.44),(2.6,1.75,5.27),(2.6,.1,6.56),(2.6,-1.47,3.78),(2.6,-1.47,-2)]]
            tip=[(s*4.25,-1.02,-.42),(s*4.25,-.36,.1),(s*4.25,-.36,1.7),
                 (s*4.25,-1.02,2.22),(s*4.25,-1.67,1.7),(s*4.25,-1.67,.1)]
            loop(crown)
            loop(tip)
            for i,j in enumerate((0,0,1,2,3,3,4,5)):
                line(crown[i],tip[j])
        if owner in FIXED:
            loop([(s*2.52,-1.49,-7.08),(s*2.62,2.41,-5.03),(s*2.7,3.05,-2.18),
                  (s*2.7,3.05,9.77),(s*2.7,2.14,10.16),(s*2.7,2.14,-2.13),
                  (s*2.52,1.8,-4.25),(s*2.52,-1.79,-6.36)])
    return np.array(lines)-ORIGINS[owner]


def wire(part,lib,vms,lines):
    pos,ids=np.unique(lines.reshape(-1,3).round(5),axis=0,return_inverse=True)
    seed=np.zeros((1,3,8))
    seed[0,1,0]=seed[0,2,1]=.001
    seed[:,:,5]=1
    raw,verts=mesh.pack([dict(corners=seed,material=mesh.crc('pir_freighter1'),unused=204)])
    extra=np.zeros((len(pos),8),'<f4')
    extra[:,:3]=pos
    extra[:,4]=1
    blob=bytearray(raw)
    struct.pack_into('<H',blob,14,len(verts)+len(pos))
    lib.children.append(folder(vms,mesh.Node('VMeshData',bytes(blob)+extra.tobytes())))
    payload=struct.pack('<II4H',16,mesh.crc(vms),len(verts),len(pos),ids.size,len(pos))
    part.children.append(folder('VMeshWire',mesh.Node('VWireData',payload+ids.astype('<u2').tobytes())))


def geometry(level,owner,origins=ORIGINS):
    by_mat=defaultdict(list)
    for row in level:
        if row['owner']==owner:
            for mat,t in row['triangles']:
                by_mat[mat].append(t)
    groups=[]
    assert by_mat,owner
    for mat,corners in by_mat.items():
        v=np.array(corners)
        v[:,:,:3]-=origins[owner]
        v=v.astype('<f4')
        a=v[:,1:,:3]-v[:,:1,:3]
        assert np.isfinite(v).all() and np.linalg.norm(np.cross(a[:,0],a[:,1]),axis=1).min()>1e-8
        assert np.linalg.norm(v[:,:,3:6],axis=2).min()>.99
        if mat!='pir_L_glass':
            assert np.min(np.abs(np.linalg.det(v[:,1:,6:]-v[:,:1,6:])))>1e-10,(mat,owner)
        groups.append(dict(material=mesh.crc(mat),unused=0,corners=v))
    return groups


def multilevel(library,owner,levels,stem,ranges,resources,origins=ORIGINS):
    multi=folder('MultiLevel',mesh.Node('Switch2',np.array(ranges,'<f4').tobytes()))
    for i,level in enumerate(levels):
        vms=stem+'_'+str(i)+'.vms'
        groups=geometry(level,owner,origins)
        blob,vertices=mesh.pack(groups)
        count=sum(len(g['corners']) for g in groups)
        assert count*3<=65535 and len(vertices)<16384
        library.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        ref=mesh.Node('VMeshRef',reference(vms,blob,vertices))
        multi.children.append(folder('Level'+str(i),folder('VMeshPart',ref)))
        resources[vms]=dict(crc=mesh.crc(vms),triangles=count,vertices=len(vertices),
                            groups=len(groups),owner=owner,level=i)
    return multi


def build_ship(levels,points,animated,origins=ORIGINS,roof_angle=None,contour=outline,roof_travel=None):
    salt=uuid.uuid4().hex[:12]
    lib=folder('VMeshLibrary')
    cmpnd=folder('Cmpnd')
    root=folder('\\',lib,cmpnd)
    resources={}
    for index,owner in enumerate(origins):
        stem='lf47_'+owner.lower()+'_'+salt
        file=stem+'.3db'
        multi=multilevel(lib,owner,levels,stem,RANGES,resources,origins)
        part=folder(file,multi)
        cmpnd.children.append(folder('Root' if not index else f'Part{index:04d}',
            textnode('File name',file),textnode('Object name',owner),mesh.Node('Index',struct.pack('<I',index))))
        resources[file]=dict(owner=owner,crc=mesh.crc(file))
        mounts=folder('Hardpoints')
        for kind in ('Fixed','Revolute'):
            nodes=[decode(p['tree']) for p in points if p['owner']==owner and p['kind']==kind]
            if nodes:
                mounts.children.append(folder(kind,*nodes))
        if mounts.children:
            part.children.append(mounts)
        vms=stem+'_wire.vms'
        lines=contour(owner)
        wire(part,lib,vms,lines)
        resources[vms]=dict(owner=owner,crc=mesh.crc(vms),edges=len(lines))
        root.children.append(part)
    cons,animation=rig(animated,origins,roof_angle,roof_travel)
    cmpnd.children.append(cons)
    if animation:
        root.children.append(animation)
    return root,salt,resources


def build_cap(owner,levels,points):
    salt=uuid.uuid4().hex[:12]
    lib=folder('VMeshLibrary')
    stem='lf47_dmg_'+SUFFIX[owner]+'_'+salt
    resources={}
    multi=multilevel(lib,owner,levels,stem,(0,500,2300 if owner in ENGINES else 2200),resources)
    receiver=next(p for p in points if p['name']==RECEIVERS[owner])
    rotation=next(c for c in receiver['tree']['children'] if c['name']=='Orientation')
    link=folder('DpConnect',mesh.Node('Position',bytes(12)),mesh.Node('Orientation',bytes.fromhex(rotation['hex'])))
    return folder('\\',lib,multi,folder('Hardpoints',folder('Fixed',link))),salt,resources


def test_motion(joints,channels,animated,out=OUT,origins=ORIGINS):
    frames=read(out/'motion.json')
    # Blender transforms world-space vertices. Constructs act on part-local points.
    convert=np.array([[1,0,0],[0,0,1],[0,-1,0]])
    worst=0.
    def compare(pose,key,frame):
        nonlocal worst
        rot,offset=pose[key.lower()]
        m=np.array(frames[key][frame-1])
        actual=convert@m[:3,:3]@convert.T
        xyz=actual@origins[key]+convert@m[:3,3]
        worst=max(worst,float(np.max(abs(actual-rot))),float(np.max(abs(xyz-offset))))
        assert worst<.00001,(frame,key,actual,rot,xyz,offset)
    base=full.matrices(joints)
    for key in frames:
        compare(base,key,49 if animated else 1)
    if animated:
        for c in channels:
            assert c['finite'] and c['native_size_valid'] and c['bound_joint']
            assert c['monotonic_times'] and not c.get('parent_mismatch')
            key=c['child']
            first={'sc_extend wing':1,'sc_launch extend':61,'sc_open baydoor':241}[c['script']]
            for i in range(round(24*c['duration'])+1):
                x=np.interp(i/24,c['times'],np.array(c['values'])[:,0])
                pose=full.matrices(joints,{key.lower():[x]})
                compare(pose,key,first+i)
                if key in DOORS:
                    compare(pose,key,361-i)
                    if len(channels)==5:
                        compare(pose,DOORS[1],first+i)
                        compare(pose,DOORS[1],361-i)
    return worst


def check(nodes,resources,levels,points,owner=None,animated=False,out=OUT,origins=ORIGINS,num_channels=6):
    root=nodes[0]
    flat={p.lower():n.blob for p,n in mesh.walk(nodes)}
    assert not any('material library' in p or 'texture library' in p for p in flat)
    lib=mesh.child(root,'VMeshLibrary')
    table={mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob) for n in lib.children}
    assert len(table)==len(lib.children)
    ids={mesh.crc(n):n for n in resources}
    assert len(ids)==len(resources)
    verified=set()
    materials=set()
    counts=[0]*len(levels)
    for path,blob in flat.items():
        if not path.endswith(('/vmeshref','/vwiredata')):
            continue
        crc=struct.unpack_from('<I',blob,4)[0]
        vms=ids[crc]
        entry=resources[vms]
        obj=entry['owner']
        if not owner:
            assert resources[path.split('/')[2]]['owner']==obj
        assert crc in table and vms not in verified
        verified.add(vms)
        if path.endswith('/vwiredata'):
            assert entry['edges']*2==struct.unpack_from('<H',blob,12)[0]
            continue
        i=entry['level']
        assert '/level'+str(i)+'/' in path
        groups=geometry(levels[i],obj,origins)
        native=audit.extract(blob,table)
        assert len(native)==len(groups)
        for before,after in zip(groups,native):
            assert before['material']==after['material']
            assert np.array_equal(before['corners'],after['corners'])
            counts[i]+=len(after['corners'])
            materials.add(after['material'])
    assert len(verified)==len(table)
    names=read(out/'geometry.json')['materials']
    if owner:
        names={k:v for k,v in names.items() if v['library']==SHIP.name}
    known={mesh.crc(k):k for k in names}
    report=dict(counts=counts,materials=sorted(known[k] for k in materials),exact_float32_roundtrip=True)
    if owner:
        dp=next(p for p in points if p['name']==RECEIVERS[owner])
        ref=next(c for c in dp['tree']['children'] if c['name']=='Orientation')
        link=mesh.child(mesh.child(mesh.child(root,'Hardpoints'),'Fixed'),'DpConnect')
        assert mesh.child(link,'Orientation').blob.hex()==ref['hex']
        assert mesh.child(link,'Position').blob==bytes(12)
        assert np.allclose(dp['values']['Position'],ORIGINS[owner],atol=1.e-6)
        report.update(receiver=RECEIVERS[owner],matched_connect=True)
    else:
        joints=full.constructs(flat)
        channels=full.channels(flat,joints)
        assert len(joints)==9 and len(channels)==(num_channels if animated else 0)
        err=test_motion(joints,channels,animated,out,origins)
        report.update(joints=joints,channels=len(channels),max_motion_error=err,
            edges=sum(v.get('edges',0) for v in resources.values()))
    return report


def export():
    levels=read(RELEASE/'levels.json')
    if (OUT/'manifest.json').exists():
        trial=read(OUT/'manifest.json')
        for key in ('animated','review'):
            assert sha(Path(trial[key]['path']))==trial[key]['sha256'],'Inspect manual HP edits'
    data=read(OUT/'geometry.json')
    assert levels['sha256']==sha(BLEND)==read(OUT/'review.json')['sha256']
    assert read(OUT/'review.json')['geometry']==sha(OUT/'geometry.json')
    for path,digest in data['sources'].items():
        assert sha(Path(path))==digest
    points,positions=controls(levels['ship'][0])
    header,_=mesh.read_tree(DONOR.read_bytes())
    files={MODEL:build_ship(levels['ship'],points,True),REVIEW:build_ship(levels['ship'],points,False)}
    owners={}
    for owner,lods in levels['caps'].items():
        path=damage_path(owner)
        owners[path]=owner
        files[path]=build_cap(owner,lods,points)
    if any(p.exists() for p in files) or (RELEASE/'manifest.json').exists():
        raise FileExistsError('Keep issued exports. Inspect newer controls before another revision.')
    for path,(root,salt,resources) in files.items():
        assert all(salt in k for k in resources)
        owner=owners.get(path)
        lods=levels['caps'][owner] if owner else levels['ship']
        nodes=mesh.read_tree(mesh.write_tree(header,[root]))[1]
        print('Check',path.name,check(nodes,resources,lods,points,owner,path==MODEL)['counts'])
    if '--check' in sys.argv:
        return
    ASSETS.mkdir(exist_ok=True)
    manifest=dict(revision='LF47/07',sources=data['sources'],blend=sha(BLEND),
                  levels=sha(RELEASE/'levels.json'),caps={},ranges=RANGES)
    baseline={p['name']:p for p in extract(DONOR)['hardpoints']}
    for path,(root,salt,resources) in files.items():
        owner=owners.get(path)
        lods=levels['caps'][owner] if owner else levels['ship']
        report=emit(path,header,root,salt,resources)
        nodes=mesh.read_tree(path.read_bytes())[1]
        report.update(check(nodes,resources,lods,points,owner,path==MODEL))
        if owner:
            manifest['caps'][owner]=report
        else:
            ctrl=extract(path)
            assert ctrl['components']=={k:v['owner'] for k,v in resources.items() if k.endswith('.3db')}
            loaded={h['name']:h for h in ctrl['hardpoints']}
            assert len(loaded)==len(ctrl['hardpoints'])==len(points)==63
            for point in points:
                name=point['name']
                assert loaded[name]['tree']==point['tree']
                original=baseline[name]
                for field in ('owner','kind'):
                    assert loaded[name][field]==original[field]
                for k,v in original['values'].items():
                    if k!='Position':
                        assert loaded[name]['values'][k]==v
            report.update(hardpoints=len(loaded))
            manifest['animated' if path==MODEL else 'review']=report
            if path==MODEL:
                ctrl['flight_placements']=positions
                write(RELEASE/'controls.json',ctrl,2)
    write(RELEASE/'manifest.json',manifest,2)
    print('Verified offline',manifest['animated']['sha256'])


if __name__=='__main__':
    export()
