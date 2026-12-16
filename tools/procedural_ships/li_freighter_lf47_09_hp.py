"""LF47/09. Reconcile the author's in-game nose and roof markers with the working ship."""
from collections import Counter
import copy
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull

from li_freighter_lf47_09_ingame import (
    BASE, OUT as PRIOR, DONOR, MODEL, SHIP, RELEASE, TRAVEL, ORIGINS,
    align, unlit_trim, authored, mesh, sha, read, write, build_ship, extract, emit, test)
from li_freighter_lf47_09_wire import verify_payload, decode
from li_freighter_lf47_07_collision import bc, HEADER, shield, verify_hulls

OUT = BASE/'hp_review_01/roof_fit'
SHIP_FILE = OUT/'assets'/MODEL.name
REVIEW = OUT/'li_pir_freighter_review_open.cmp'
MANUAL = '8a9a570b07f0ad3856baadbc9c3d5f08a4d758ef35b08a2965dbceba35acdda7'
PAIR = ('HpWeapon02','HpWeapon03')
TOP = 'HpTurret01'
SITES = {PAIR[0]:'L Prow guard',PAIR[1]:'R Prow guard',TOP:'Power house'}
ENGINES = ('HpEngine01','HpEngine02','HpEngineGlow')


def field(hp,key,value):
    raw = np.asarray(value,'<f4').ravel()
    hp['values'][key] = raw.tolist()
    entry = next(row for row in hp['tree']['children'] if row['name']==key)
    entry['hex'] = raw.tobytes().hex()


def contact(level,name,point):
    # Intersect the actual mounting face along X (bow) or Y (roof).
    axis = 1 if name==TOP else 0
    side = np.sign(point[axis])
    row = next(obj for obj in level if obj['label']==SITES[name])
    hits = []
    for _,corners in row['triangles']:
        tri = np.array(corners)[:,:3]
        normal = np.cross(tri[1]-tri[0],tri[2]-tri[0])
        normal /= np.linalg.norm(normal)
        if side*normal[axis]<.8:
            continue
        uv = np.delete(tri,axis,axis=1)
        w = np.linalg.solve((uv[1:]-uv[0]).T,np.delete(point,axis)-uv[0])
        if min(w)>=-1.e-6 and sum(w)<=1.000001:
            pt = tri[0]+w@(tri[1:]-tri[0])
            hits.append((side*pt[axis],normal,pt))
    _,normal,pt = max(hits,key=lambda hit:hit[0])
    return dict(face=row['label'],contact=pt.tolist(),normal=normal.tolist(),
                gap=float((point-pt)@normal))


def adjust(points,levels):
    hp = {p['name']:p for p in points}
    # Keep the exact left anchor. Reflect only the lateral coordinate on the right.
    left = np.array(hp[PAIR[0]]['values']['Position'])
    right = left*[-1,1,1]
    field(hp[PAIR[1]],'Position',right)
    up = np.array(contact(levels[0],PAIR[0],left)['normal'])
    x = np.cross(up,[0,0,1.])
    x /= np.linalg.norm(x)
    frame = np.column_stack((x,up,np.cross(x,up)))
    mirror = np.diag([-1.,1.,1.])
    field(hp[PAIR[0]],'Orientation',frame)
    field(hp[PAIR[1]],'Orientation',mirror@frame@mirror)
    roof = hp[TOP]['values']['Position']
    # Halfway across the flat strip between the sloping roof and the recessed hatch.
    deck = next(obj for obj in levels[0] if obj['label']=='Power house')
    stations = sorted({v[2] for _,tri in deck['triangles'] for v in tri if abs(v[1]-roof[1])<.001})
    front = stations[0]
    aft = min(z for z in stations if z>roof[2])
    assert front < roof[2] < aft and .55 < aft-front < .56
    field(hp[TOP],'Position',[0,roof[1],(front+aft)/2])
    positions,grilles = align(points,levels)
    for name in SITES:
        positions[name] = hp[name]['values']['Position']
    return positions,grilles


def check_controls(path,expected):
    result = extract(path)
    assert len(result['hardpoints'])==63
    for p,q in zip(result['hardpoints'],expected,strict=True):
        assert p==dict(q,source_submodel=p['source_submodel'])
    return result


def read_hulls(chunks):
    return bc.read_hulls(dict(chunks)[b'surf'])


def collision(before,after,source,sites=SITES,pads=()):
    # Recover the local shapes in the pose that was exported with the source SUR.
    raw = source.read_bytes()
    parts = bc.sur_parts(raw)
    root,chunks = parts[0]
    assert root==mesh.crc('Root') and b'!fxd' in dict(chunks)
    ids = set(np.frombuffer(dict(chunks)[b'hpid'],'<u4'))
    moved = {mesh.crc(name):name.lower() for name in sites}
    assert ids.issuperset(moved) and ids.isdisjoint(mesh.crc(n) for n in ENGINES)
    envelope = mesh.crc('HpMount')
    hulls = []
    local = {}
    for key,points in read_hulls(chunks):
        if key==envelope:
            continue
        if key in moved:
            name = moved[key]
            old,new = before[name],after[name]
            assert old['owner']==new['owner']=='Root'
            xyz = (points-old['position'])@np.linalg.inv(old['orientation']).T
            local[key] = xyz
            points = xyz@new['orientation'].T+new['position']
        hulls.append(bc.sur.make_hull(points,key))
    assert local.keys()==moved.keys()
    for pad in pads:
        hulls.append(bc.sur.make_hull(pad,root))
    hulls.append(shield(hulls))
    # Other collision parts are stored in their original component-local frames.
    end = len(HEADER)+8+4+28+8+len(dict(chunks)[b'surf'])+8+len(dict(chunks)[b'hpid'])
    updated = HEADER+bc.chunk(root,hulls,ids,True)+raw[end:]
    verify_hulls(updated)
    changed = bc.sur_parts(updated)
    assert changed[1:]==parts[1:]
    assert dict(changed[0][1])[b'hpid']==dict(chunks)[b'hpid']
    def untouched(group):
        return Counter((k,np.unique(p,axis=0).tobytes()) for k,p in read_hulls(group)
                       if k not in moved and k!=envelope)
    remaining = untouched(changed[0][1])
    assert not (untouched(chunks)-remaining)
    assert sum((remaining-untouched(chunks)).values())==len(pads)
    written = read_hulls(changed[0][1])
    for pad in pads:
        assert any(np.max(pad@planes[:,:3].T+planes[:,3])<.0002
                   for planes in (ConvexHull(p).equations for k,p in written if k==root))
    bounds = ConvexHull(next(p for k,p in written if k==envelope)).equations
    errors = {}
    for k,p in written:
        if k==envelope:
            continue
        assert np.max(p@bounds[:,:3].T+bounds[:,3])<.0002
        if k in moved:
            now = after[moved[k]]
            back = (p-now['position'])@np.linalg.inv(now['orientation']).T
            dist = np.linalg.norm(back[:,None]-local[k][None,:],axis=2)
            err = max(dist.min(0).max(),dist.min(1).max())
            assert err<.000005
            errors[now['name']] = float(err)
    assert len(errors)==len(sites)
    return updated,errors


def main():
    source = read(PRIOR/'manifest.json')
    working = read(PRIOR/'blender_check.json')
    donor = source['animated']
    assert sha(DONOR)==MANUAL
    assert sha(MODEL)==source['source_sha256']
    assert sha(SHIP)==source['mat_sha256']
    assert sha(Path(working['path']))==working['sha256']
    assert sha(Path(donor['path']))==donor['sha256']==working['cmp']
    assert sha(RELEASE/'levels.json')==read(RELEASE/'manifest.json')['levels']
    sur = DONOR.with_suffix('.sur')
    assert sha(sur)==source['sur_sha256']==sha(MODEL.with_suffix('.sur'))
    if SHIP_FILE.exists() or REVIEW.exists() or SHIP_FILE.with_suffix('.sur').exists():
        raise FileExistsError('Keep issued HP review files')
    header,installed = bc.native.tree(DONOR)
    original = bc.native.tree(MODEL)[1]
    prior_nodes = bc.native.tree(Path(donor['path']))[1]
    def leaves(nodes):
        return {p:n.blob for p,n in mesh.walk(nodes) if n.blob}
    initial,live = leaves(original),leaves(installed)
    assert initial.keys()==live.keys()
    diff = {p:live[p].hex() for p in live if initial[p]!=live[p]}
    assert len(diff)==2 and {p.split('/')[-2] for p in diff}=={PAIR[0],TOP}
    assert all(p.endswith('/Position') for p in diff)

    manual = extract(DONOR)
    points = copy.deepcopy(manual['hardpoints'])
    levels = read(RELEASE/'levels.json')['ship']
    assert unlit_trim(levels)==source['trim_counts']
    positions,grilles = adjust(points,levels)
    lines = authored(levels[0])
    previous = read(PRIOR/'controls.json')
    for p,q in zip(points,previous['hardpoints'],strict=True):
        if p['name'] not in SITES:
            assert p['tree']==q['tree']
    report = dict(source=str(DONOR),source_sha256=MANUAL,source_positions=diff,prior=donor['sha256'],
                  original_sur=sha(sur),blend_source=working,positions=positions,grilles=grilles,
                  external_engine_damage=source['damage'],installed=False)
    products = {}
    for path,mode in [(SHIP_FILE,'animated'),(REVIEW,'review')]:
        root,salt,resources = build_ship(levels,points,mode=='animated',ORIGINS,
                                        contour=lines.get,roof_travel=TRAVEL)
        assert all(salt in k for k in resources)
        nodes = mesh.read_tree(mesh.write_tree(header,[root]))[1]
        info = test(nodes,resources,levels,points,animated=mode=='animated')
        assert info['counts']==donor['counts'] and info['edges']==658
        wire = decode(nodes,resources)
        assert all(np.array_equal(wire[k],v) for k,v in decode(prior_nodes,donor['resources']).items())
        names = {k:k.replace(donor['salt'],salt) for k in donor['resources']}
        assert set(names.values())==set(resources)
        if mode=='animated':
            old = verify_payload(prior_nodes,donor['resources'])
            new = verify_payload(nodes,resources)
            assert old.keys()==new.keys()
            updates = [p for p in old if old[p]!=new[p]]
            assert {tuple(k.split('/')[-2:]) for k in updates}=={
                (TOP,'Position'),(PAIR[0],'Position'),(PAIR[0],'Orientation'),
                (PAIR[1],'Position'),(PAIR[1],'Orientation')}
            report['changes_from_prior'] = updates
        products[mode] = (path,root,salt,resources,nodes,dict(info,resource_names=names))
    new_hp = bc.native.hardpoints(products['animated'][4])
    static_hp = bc.native.hardpoints(products['review'][4],None)
    for name,h in new_hp.items():
        assert h['leaves']==static_hp[name]['leaves']
        assert np.allclose(h['position'],static_hp[name]['position'],atol=.00001,rtol=0)
        assert np.allclose(h['orientation'],static_hp[name]['orientation'],atol=.00001,rtol=0)
    report['contact'] = {}
    report['rim_check'] = {}
    for name in SITES:
        hp = new_hp[name.lower()]
        checks = [contact(level,name,hp['position']) for level in levels]
        assert abs(checks[0]['gap'])<.0002
        rot = hp['orientation']
        assert rot[:,1]@checks[0]['normal']>.999999 and np.linalg.det(rot)>.999999
        report['contact'][name] = checks
        # A small planar witness circle tests contact away from the single pivot.
        rim = [hp['position']+rot@[.25*np.cos(t),0,.25*np.sin(t)] for t in np.arange(64)*np.pi/32]
        gaps = [contact(levels[0],name,pt)['gap'] for pt in rim]
        assert max(map(abs,gaps))<.0002
        report['rim_check'][name] = dict(radius=.25,samples=len(rim),min_gap=min(gaps),max_gap=max(gaps))
    updated,errors = collision(bc.native.hardpoints(original),new_hp,sur)
    report['collision_local_errors'] = errors
    assert sha(DONOR)==MANUAL and sha(sur)==source['sur_sha256']
    SHIP_FILE.parent.mkdir(parents=True,exist_ok=True)
    for mode,(path,root,salt,resources,nodes,info) in products.items():
        info.update(emit(path,header,root,salt,resources))
        controls = check_controls(path,points)
        controls['flight_placements'] = dict(previous['flight_placements'],**positions)
        report[mode] = info
        if mode=='animated':
            write(OUT/'controls.json',controls,2)
    report['sur'] = bc.verify(SHIP_FILE.with_suffix('.sur'),updated)
    assert SHIP_FILE.with_suffix('.sur').read_bytes()==updated
    write(OUT/'manual_edits.json',manual,2)
    write(OUT/'manifest.json',report,2)
    print('Checked:',report['positions'],report['collision_local_errors'],report['animated']['sha256'])


if __name__=='__main__':
    main()
