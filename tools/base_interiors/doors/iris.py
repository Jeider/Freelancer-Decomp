"""Build the separate Bretonia iris prototype and replay it with EngBase."""
from math import cos, sin, pi
from pathlib import Path
import json
import struct
import numpy as np
from capture import DATA, OUT, model, sampler
from assets import child, crc, digest, geometry, read_tree, salt_resources, write_tree, transform, walk
from clips import keys, library_bytes, new_clip, scripts, target
from stations import add_part, get_parts, mesh_ref
from iris_mesh import CENTER, RADIUS, STROKE, STEP, SKEW, ARM, COUNT, PITCH
from iris_mesh import cam, casing, crank, leaf, polar, race, rotate
from iris_mesh import travel, SLIDE

SOURCE = DATA / 'BASES/BRETONIA/br_battleship_deck.cmp'
ORIGINAL = 'cd38f79d6764a351bc117e6a0318a03167f92a3b2c19e8f93d795e9d20f6cd85'
FOLDER = OUT / 'bretonia_iris'
FILE = FOLDER / SOURCE.name
LIB = FOLDER / 'br_iris.anm'
PIVOT_Z = -24.85
STEPS = 200
LEAVES = [f'DOOR{i+1}' for i in range(6)]
LEVERS = [f'IrisLink{i+1:02d}' for i in range(COUNT)]
STRIPS = [f'{n}_Slide{k}' for n in LEAVES for k in (1,2)]
NAMES = LEAVES + LEVERS + ['IrisRace','IrisFrame'] + STRIPS


def joint(name, pivot, rest):
    direction = 1 if rest<0 else -1
    matrix = [cos(rest),-sin(rest),0,sin(rest),cos(rest),0,0,0,1]
    return struct.pack('<64s64s20f',b'Root',name.encode(),*pivot,0,0,0,
                       *matrix,0,0,direction,0,abs(rest))


def construct():
    assert digest(SOURCE) == ORIGINAL, 'Re-check the installed deck before regenerating'
    header,(root,) = read_tree(SOURCE.read_bytes())
    original = child(scripts(root),'Sc_no loop')
    refs = {target(t):t for t in original.children}
    assert set(refs) == set(LEAVES[:4])
    duration = float(keys(refs['DOOR1'])[-1,0])
    parts = {p['name']:p for p in get_parts(root)}
    mats = child(root,'Material library').children
    light, = [n for n in mats if n.name.startswith('br_deck_yellow_light')]
    materials = {'door':parts['DOOR1']['groups'][0]['material'],'light':crc(light.name)}
    cons = child(child(root,'Cmpnd'),'Cons')
    rev = child(cons,'Rev')
    assert len(rev.blob) == 4*208
    rev.blob = b''
    # The four original door VMeshRefs share an otherwise unused private library.
    shared = child(root,'VMeshLibrary')
    key = struct.unpack_from('<I',parts['DOOR1']['ref'].blob,4)[0]
    assert [n for n,v in parts.items() if struct.unpack_from('<I',v['ref'].blob,4)[0]==key] == LEAVES[:4]
    shared.children = [g for g in shared.children if crc(g.name)!=key]
    fixed = child(cons,'Fix')
    fixed.blob += struct.pack('<64s64s12f',b'Root',b'IrisFrame', *CENTER[:2],0,*np.eye(3).flatten())
    add_part(root,'IrisFrame',casing().groups(materials))
    from assets import Node
    pris=Node('Pris',b'')
    cons.children.append(pris)
    slides={}
    for j,name in enumerate(LEAVES):
        plate, pivot = leaf(j,0)
        pos = [*(CENTER[:2]+pivot), -28.15-j*.173]
        groups = plate.groups(materials)
        if name in parts:
            parts[name]['ref'].blob = mesh_ref(root,name,groups)
        else:
            add_part(root,name,groups)
        rev.blob += joint(name,pos,-STROKE)
        for row in (1,2):
            part=STRIPS[2*j+row-1]
            slide,_=leaf(j,row)
            add_part(root,part,slide.groups(materials))
            slides[part]=row
            vector=rotate(SLIDE,j*pi/3)
            length=np.linalg.norm(vector)
            rest=travel(row,STROKE)*vector
            pris.blob += struct.pack('<64s64s20f',name.encode(),part.encode(),
                *rest,-row*.055,0,0,0,*np.eye(3).flatten(),*(-vector/length),0,
                0,travel(row,STROKE)*length)
    for j,name in enumerate(LEVERS):
        lever,pivot = crank(j)
        add_part(root,name,lever.groups(materials))
        rev.blob += joint(name,[*(CENTER[:2]+pivot),PIVOT_Z],-STROKE)
    add_part(root,'IrisRace',race().groups(materials))
    rev.blob += joint('IrisRace',[*CENTER[:2],0],cam(STROKE)-cam(0))
    # Keep the 3 1/3 s duration and open-at-rest convention. Drive the
    # ring from the actual angular position of the rollers at every key.
    u = np.linspace(0,1,101)
    angles = STROKE*(u*u*(3-2*u))
    opening,closing = [],[]
    for name in LEAVES+LEVERS+['IrisRace']+STRIPS:
        values = STROKE-angles
        if name=='IrisRace':
            values = np.array([cam(STROKE)-cam(t) for t in angles])
        elif name in slides:
            row=slides[name]
            values=np.array([travel(row,STROKE)-travel(row,t) for t in angles])*np.linalg.norm(SLIDE)
        ref = refs.get(name,refs['DOOR1'])
        opening.append((name,ref,np.column_stack([u*duration,values])))
        closing.append((name,ref,np.column_stack([u*duration,values[::-1]])))
    startup = new_clip(original,'no loop',opening)
    pair = [new_clip(original,'gate_open',opening),new_clip(original,'gate_close',closing)]
    for script in [startup,*pair]:
        for track in script.children:
            if target(track) in slides:
                child(track,'Parent name').blob=target(track).split('_')[0].encode()+b'\0'
    scripts(root).children = [startup,*pair]
    salt, mapping = salt_resources(root, 'br_iris')
    FOLDER.mkdir(parents=True,exist_ok=True)
    FILE.write_bytes(write_tree(header,[root]))
    LIB.write_bytes(library_bytes(header,root,pair))
    return dict(source=str(SOURCE),source_sha256=ORIGINAL,model=str(FILE),sha256=digest(FILE),
                library=str(LIB),library_sha256=digest(LIB),salt=salt,mapping=mapping,duration=duration,
                materials=materials,parts=NAMES)


def verify():
    raw = read_tree(FILE.read_bytes())[1][0]
    source = read_tree(SOURCE.read_bytes())[1][0]
    parts = {p['name']:p for p in get_parts(raw)}
    for old in get_parts(source):
        if old['name'] in LEAVES:
            continue
        new = parts[old['name']]
        assert old['ref'].blob[8:] == new['ref'].blob[8:]
        assert len(new['groups']) == len(old['groups'])
        for a,b in zip(new['groups'],old['groups']):
            assert a['material']==b['material'] and np.array_equal(a['corners'],b['corners'])
    for name in ('Material library','Texture library'):
        assert [(n.name,n.blob) for n in walk(child(raw,name))] == [(n.name,n.blob) for n in walk(child(source,name))]
    with sampler() as run:
        _,a=model(run,FILE,'Sc_no loop',STEPS)
        _,op=model(run,FILE,'Sc_gate_open',STEPS,LIB)
        _,cl=model(run,FILE,'Sc_gate_close',STEPS,LIB)
        installed=model(run,SOURCE)[1][-1]
    for n in set(installed)-set(LEAVES):
        assert np.allclose(installed[n],a[-1][n],atol=1e-5),n
    poses=np.array([[a[i][n] for n in NAMES] for i in range(STEPS+1)])
    reverse=np.array([[cl[STEPS-i][n] for n in NAMES] for i in range(STEPS+1)])
    same=np.array([[op[i][n] for n in NAMES] for i in range(STEPS+1)])
    assert np.max(abs(poses-same)) < 1e-5
    assert np.max(abs(poses-reverse)) < .00015
    for motion in [a,op,cl]:
        for n in NAMES:
            assert np.max(abs(motion[STEPS][n]-motion[STEPS+1][n]))<.0002, n
    for n in NAMES:
        assert np.max(abs(a[-1][n]-a[STEPS][n]))<.0002,n
        for g in parts[n]['groups']:
            data=g['corners']
            assert np.isfinite(data).all()
            normals=np.cross(data[:,1,:3]-data[:,0,:3],data[:,2,:3]-data[:,0,:3])
            assert (normals*data[:,0,3:6]).sum(1).min()>1e-9, n
            if n in LEAVES+STRIPS:
                z=data[:,0,2]
                assert not np.any((normals[:,2]<-1e-7)&(z>=0)), n
                assert not np.any((normals[:,2]>1e-7)&(z<0)), n
    axis_error = 0.
    slot_error = 0.
    for i in range(STEPS+1):
        turn = STROKE*(i/STEPS)**2*(3-2*i/STEPS)
        for j,name in enumerate(LEAVES):
            pivot=polar(SKEW+3*j*STEP,RADIUS)
            desired=CENTER[:2]+pivot+rotate(-pivot,-turn)
            real=transform(np.r_[-pivot,0.],a[i][name])[:2]
            axis_error=max(axis_error,float(np.linalg.norm(desired-real)))
        for j,name in enumerate(LEVERS):
            angle=SKEW+STEP*j
            roller=transform(np.r_[polar(angle-PITCH,-ARM),0.],a[i][name])[:2]-CENTER[:2]
            guide=transform(np.r_[polar(angle+cam(0)),0.],a[i]['IrisRace'])[:2]-CENTER[:2]
            slot_error=max(slot_error,abs(float(roller[0]*guide[1]-roller[1]*guide[0])))
    print('motion error m',axis_error,'slot error m',slot_error)
    assert axis_error<.002 and slot_error<.003
    assert digest(SOURCE)==ORIGINAL
    np.savez_compressed(FOLDER/'motion.npz',poses=poses,names=NAMES)
    return dict(axis_error_m=axis_error,slot_error_m=slot_error,frames=len(poses),
                triangles={n:sum(len(g['corners']) for g in parts[n]['groups']) for n in NAMES})


def main():
    report=construct()
    info=FOLDER/'manifest.json'
    info.write_text(json.dumps(report,indent=2))
    report['verification']=verify()
    info.write_text(json.dumps(report,indent=2))
    print(FILE,report['sha256'])


if __name__=='__main__':
    main()
