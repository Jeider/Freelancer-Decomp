"""LF47/09. Build the two permanent bow plinths on top of the reviewed nose shields."""
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from li_freighter_lf47_09_hp import (
    BASE, OUT as SOURCE, RELEASE, DONOR, SHIP, MODEL, MANUAL, ORIGINS, PAIR, TRAVEL,
    bc, collision, contact, field, check_controls, read, write, sha, mesh, unlit_trim,
    authored, build_ship, test, verify_payload, decode, emit)
from li_freighter_lf47_09_hp_fit import MODELS, ROOT, prop

OUT = BASE/'nose_pylons'
MODEL_OUT = OUT/'assets'/MODEL.name
REVIEW = OUT/'li_pir_freighter_review_open.cmp'
FACE = 2.54
SIZE = .390
CREAM = 'pir_freighter1'
DARK = 'pir_liberty1_256D'
CAST = 'pir_freighter1D'
SIDE = 'pir_liberty1_256B'


def pylon(sign,center,lod):
    # A wedge beds into the inclined guard. The outer frustum has a square face
    # parallel to the ship centreline. Use the same graphic as the LF47 fan.
    _,y,z = center
    def square(x,size):
        return np.array([[x,y+dy*size,z+dz*size] for dy,dz in [(1,-1),(1,1),(-1,1),(-1,-1)]])

    foot = square(2.17,.502)
    foot[:,0] += .235*(foot[:,2]-z)-.026*(foot[:,1]-y)-[.034,.060,.151][lod]
    seat = square(2.324,.502)
    belt = square(2.356,.480)
    lip = square(2.518,.410)
    face = square(FACE,SIZE)
    faces = []

    def panel(xyz,material):
        xyz = xyz.copy()
        xyz[:,0] *= sign
        if sign<0:
            xyz = xyz[::-1]
        axis = xyz[1]-xyz[0]
        axis /= np.linalg.norm(axis)
        n = np.cross(axis,xyz[-1]-xyz[0])
        n /= np.linalg.norm(n)
        assert np.max(np.abs((xyz-xyz[0])@n))<1e-6
        if material=='weaponplate2':
            uv = .5-(xyz[:,[2,1]]-[z,y])*[sign,1]*(.35/SIZE)
        else:
            uv = (xyz-xyz.mean(0))@np.array([axis,np.cross(n,axis)]).T
            uv = uv*.1435 + ([.167,.644] if material in (CREAM,CAST) else [.415,.647])
        data = np.column_stack((xyz,np.tile(n,(4,1)),uv))
        faces.append((material,data.astype('<f4').tolist()))

    def band(a,b,materials):
        for i,material in enumerate(materials):
            j = (i+1)%4
            panel(np.array([a[i],a[j],b[j],b[i]]),material)

    panel(foot[::-1],DARK)
    if lod==0:
        band(foot,seat,[CAST,DARK,DARK,CAST])
        band(seat,belt,[CREAM]*4)
        band(belt,lip,[CREAM,SIDE,DARK,SIDE])
        band(lip,face,[CREAM]*4)
    elif lod==1:
        band(foot,seat,[CAST,DARK,DARK,CAST])
        band(seat,face,[CREAM,SIDE,DARK,SIDE])
    else:
        # Keep a planar side on each edge even at the last distance.
        band(foot,seat,[CAST]*4)
        band(seat,face,[CREAM]*4)
    panel(face,'weaponplate2')
    name = ('L' if sign<0 else 'R')+' Bow pylon'
    return dict(label=name,owner='Root',faces=faces)


def triangulate(row):
    result = []
    edges = set()
    for material,face in row['faces']:
        p = np.array(face)
        for i in range(4):
            edge = (tuple(p[i-1,:3]),tuple(p[i,:3]))
            assert edge not in edges
            edges.add(edge)
        for indices in [[0,1,2],[0,2,3]]:
            tri = p[indices]
            normal = np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3])
            assert normal@tri[0,3:6]>0
            axes = np.linalg.solve(tri[1:,6:]-tri[0,6:],tri[1:,:3]-tri[0,:3])
            assert np.linalg.cond(axes)<1.001
            result.append((material,tri.tolist()))
    assert edges=={(b,a) for a,b in edges}
    return dict(label=row['label'],owner='Root',triangles=result)


def check_bedding(level,row,site):
    # Check the whole foot against each real, simplified guard surface.
    points = np.array(row['faces'][0][1])[:,:3]
    depths = []
    for a,b in zip(points,np.roll(points,1,axis=0)):
        for t in np.linspace(0,1,17):
            p = a+t*(b-a)
            x = abs(contact(level,site,p)['contact'][0])
            depths.append(x-abs(p[0]))
            assert x<2.324
    assert min(depths)>.001
    return min(depths)


def samples(points):
    checks = {}
    objects = {}
    for model in ['li_plasma_blaster','li_heavy_ion_blaster','li_laser_beam','li_thrustgun','li_auto_cannon']:
        path = MODELS/(model+'.cmp')
        pieces = prop(path)
        coords = np.unique(np.concatenate(pieces).reshape(-1,3),axis=0)
        base = coords[coords[:,1]<coords[:,1].min()+.01]
        measurements = {}
        for site in PAIR:
            hp = points[site.lower()]
            pos,rot = hp['position'],hp['orientation']
            pts = base@rot.T+pos
            margin = SIZE-np.abs(pts[:,1:]-pos[1:]).max()
            gap = np.abs(pts[:,0])-FACE
            assert margin>0 and np.abs(gap).max()<.005
            measurements[site] = dict(min_margin=margin,min_gap=gap.min(),max_gap=gap.max())
            if model=='li_plasma_blaster':
                objects[site] = [(group@rot.T+pos).tolist() for group in pieces]
        checks[model] = dict(sha256=sha(path),lod0=measurements)
    return checks,objects


def build():
    report = read(SOURCE/'manifest.json')
    source = Path(report['animated']['path'])
    previous = read(SOURCE/'blender_check.json')
    assert sha(source)==report['animated']['sha256']==previous['cmp']
    assert sha(Path(previous['path']))==previous['sha256']
    assert sha(source.with_suffix('.sur'))==report['sur']['sha256']
    assert sha(DONOR)==MANUAL==report['source_sha256']
    assert sha(DONOR.with_suffix('.sur'))==report['original_sur']
    assert sha(SHIP)==read(BASE/'ingame_01/manifest.json')['mat_sha256']
    assert sha(RELEASE/'levels.json')==read(RELEASE/'manifest.json')['levels']
    header,old = bc.native.tree(source)
    controls = read(SOURCE/'controls.json')
    points = controls['hardpoints']
    check_controls(source,points)
    levels = read(RELEASE/'levels.json')['ship']
    unlit_trim(levels)
    lines = authored(levels[0])
    rows = [[],[],[]]
    positions = {}
    pads = []
    extra = []
    clearance = {}
    for name,sign in zip(PAIR,[-1,1]):
        hp = next(h for h in points if h['name']==name)
        center = hp['values']['Position']
        assert center[1:]==report['positions'][PAIR[0]][1:]
        field(hp,'Position',[sign*FACE,*center[1:]])
        field(hp,'Orientation',[[0,sign,0],[-sign,0,0],[0,0,1]])
        positions[name] = hp['values']['Position']
        clearance[name] = []
        for i,level in enumerate(levels):
            row = pylon(sign,center,i)
            clearance[name].append(check_bedding(level,row,name))
            rows[i].append(row)
            level.append(triangulate(row))
        pad = rows[0][-1]['faces']
        pads.append(np.unique(np.array([v[:3] for _,face in pad for v in face]),axis=0))
        seat = np.array([face[3 if sign>0 else 0][:3] for _,face in pad[1:5]])
        face = np.array(pad[-1][1])[:,:3]
        for ring in [seat,face]:
            extra.extend(zip(ring,np.roll(ring,1,axis=0)))
        for p in seat:
            extra.append((p,face[np.argmin(np.linalg.norm(face-p,axis=1))]))
    lines['Root'] = np.concatenate((lines['Root'],extra))
    before = bc.native.hardpoints(old)
    old_wire = decode(old,report['animated']['resources'])
    prior = verify_payload(old,report['animated']['resources'])
    products = {}
    result = dict(source=str(source),source_sha256=sha(source),blend_source=previous,live_sha256=MANUAL,
                  source_sur=report['sur']['sha256'],positions=positions,min_foot_depth=clearance,
                  external_engine_damage=report['external_engine_damage'],installed=False)
    for path,mode in [(MODEL_OUT,'animated'),(REVIEW,'review')]:
        root,salt,resources = build_ship(levels,points,mode=='animated',ORIGINS,
                                        contour=lines.get,roof_travel=TRAVEL)
        assert all(salt in k for k in resources)
        nodes = mesh.read_tree(mesh.write_tree(header,[root]))[1]
        info = test(nodes,resources,levels,points,animated=mode=='animated')
        assert info['counts']==[6082,3268,1826] and info['edges']==682
        wire = decode(nodes,resources)
        for key,edges in old_wire.items():
            assert np.array_equal(wire[key][:len(edges)],edges)
        assert np.allclose(wire['Root'][-24:],extra,atol=.00001,rtol=0)
        if mode=='animated':
            new = verify_payload(nodes,resources)
            assert new.keys()==prior.keys()
            diff = [p for p in new if new[p]!=prior[p]]
            for p in diff:
                if '/Hardpoints/' in p:
                    assert p.split('/')[-2] in PAIR and p.split('/')[-1] in ('Position','Orientation')
                else:
                    assert ('Root_' in p and p.endswith('/VMeshData')) or ('Root.3db/' in p and p.endswith('/VMeshRef')),p
            result['updates'] = diff
            after = bc.native.hardpoints(nodes)
        else:
            opened = bc.native.hardpoints(nodes,None)
            for key,point in after.items():
                assert opened[key]['leaves']==point['leaves']
                assert np.allclose(opened[key]['position'],point['position'],atol=.00001,rtol=0)
                assert np.allclose(opened[key]['orientation'],point['orientation'],atol=.00001,rtol=0)
        mapping = {k:k.replace(report['animated']['salt'],salt) for k in report['animated']['resources']}
        assert set(mapping.values())==set(resources)
        products[mode] = (path,root,salt,resources,dict(info,resource_names=mapping))

    surf,result['collision_local_errors'] = collision(before,after,source.with_suffix('.sur'),PAIR,pads)
    result['samples'],objects = samples(after)
    if '--check' in sys.argv:
        print(result['updates'],result['min_foot_depth'])
        return
    if OUT.exists():
        raise FileExistsError(OUT)
    assert sha(DONOR)==MANUAL
    MODEL_OUT.parent.mkdir(parents=True)
    for mode,(path,root,salt,resources,info) in products.items():
        info.update(emit(path,header,root,salt,resources))
        fresh = check_controls(path,points)
        result[mode] = info
        if mode=='animated':
            fresh['flight_placements'] = dict(controls['flight_placements'],**positions)
            write(OUT/'controls.json',fresh,2)
    result['sur'] = bc.verify(MODEL_OUT.with_suffix('.sur'),surf)
    assert len(result['sur']['parts'])==5 and result['sur']['parts'][0]['hulls']==52
    write(OUT/'pylons.json',dict(levels=rows,wire=np.array(extra).tolist()),2)
    write(OUT/'manifest.json',result,2)
    print(result['positions'],result['animated']['sha256'])


def blender():
    report = read(OUT/'manifest.json')
    assert sha(MODEL_OUT)==report['animated']['sha256']
    checks,objects = samples(bc.native.hardpoints(bc.native.tree(MODEL_OUT)[1]))
    assert checks==report['samples']
    with tempfile.TemporaryDirectory(dir=ROOT/'out/ship_design/tool_cache/blender') as temp:
        file = Path(temp)/'fit.json'
        write(file,objects,0)
        script = Path(__file__).resolve().with_name('li_freighter_lf47_09_pylons_blender.py')
        subprocess.run([sys.executable,str(ROOT/'tools/blender_workspace.py'),'--topic','ship_design',
                        '--script',str(script),'--',str(file)],check=True)


if __name__=='__main__':
    if '--blender' in sys.argv:
        blender()
    else:
        build()
