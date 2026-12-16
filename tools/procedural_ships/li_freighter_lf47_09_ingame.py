"""LF47/09 first game review. Clean the light spill and seat the exhaust at both grilles."""
from collections import Counter
from pathlib import Path
import numpy as np

from li_freighter_lf47_09 import OUT as BASE, DONOR, SHIP, CAP, ORIGINS, TRAVEL, write
from li_freighter_lf47_09_export import (RELEASE, MODEL, build_ship, build_cap, test, read,
    mesh, extract, sha, emit, damage_path)
from li_freighter_lf47_09_wire import decode, authored
from li_freighter_lf47_07_verify import audit, pose, world, verify_hulls
from li_freighter_lf47_07_collision import bc

OUT = BASE/'ingame_01'
ASSETS = OUT/'assets'
WIRE = BASE/'wire_revision'
OLD = 'pir_freighter1W'
PLAIN = 'pir_freighter1'
ENGINES = ('Engine01_lod1','Engine02_lod1')
CHANGED = ('HpEngine01','HpEngine02','HpEngineGlow')


def materials():
    def library(file):
        return {p.lower():n.blob for p,n in mesh.walk(mesh.read_tree(file.read_bytes())[1]) if n.blob}
    players = library(SHIP)
    capitals = library(CAP)
    copied = ['pir_liberty1_256D','pir_liberty2_256','pir_liberty3_256','pir_liberty3_256D']
    for name in copied + ['pir_liberty2_256.tga','pir_liberty3_256.tga']:
        entries = {p:v for p,v in capitals.items() if p.split('/')[-2] == name.lower()}
        assert entries and all(players[p]==v for p,v in entries.items())
    table = audit.material_table([SHIP])
    lit,plain = (table[mesh.crc(m)] for m in (OLD,PLAIN))
    assert lit['kind']=='DcDtEt' and plain['kind']=='DcDt' and lit['texture']==plain['texture']
    return table


def align(points,levels):
    targets = {}
    evidence = {}
    for i,owner in enumerate(ENGINES):
        name = CHANGED[i]
        # LOD simplification displaced the far grille slightly. Keep the emitter
        # clear of the whole grille at all three distances.
        grilles = []
        for level in levels:
            triangles = [t for obj in level if obj['owner']==owner
                         for m,t in obj['triangles'] if m=='engine_grill01']
            grilles.append(np.array(triangles)[:,:,:3])
        near = grilles[0]
        area = np.cross(near[:,1]-near[:,0],near[:,2]-near[:,0])
        assert (area[:,2]>0).all() and np.ptp(near[:,:,2])<1e-6
        center = np.average(near.mean(1),axis=0,weights=area[:,2])
        assert np.allclose(center[:2],ORIGINS[owner][:2],atol=1.e-6)
        maxima = [float(t[:,:,2].max()) for t in grilles]
        hp = next(p for p in points if p['name']==name)
        old = hp['values']['Position'][2]+ORIGINS[owner][2]
        new = max(maxima)+.005
        targets[name] = [0.,ORIGINS[owner][1],new]
        evidence[name] = dict(grille_center=center.tolist(),lod_max_z=maxima,old_z=old,
                              new_z=new,clearance=[new-z for z in maxima])
    targets['HpEngineGlow'] = np.mean([targets[n] for n in CHANGED[:2]],axis=0).tolist()
    for hp in points:
        if hp['name'] not in targets:
            continue
        local = np.array(targets[hp['name']])-ORIGINS[hp['owner']]
        local = local.astype('<f4')
        hp['values']['Position'] = local.tolist()
        pos = next(p for p in hp['tree']['children'] if p['name']=='Position')
        pos['hex'] = local.tobytes().hex()
    return targets,evidence


def unlit_trim(levels):
    counts = []
    for level in levels:
        count = 0
        for obj in level:
            for row in obj['triangles']:
                if row[0]==OLD:
                    row[0] = PLAIN
                    count += 1
        counts.append(count)
    return counts


def compare_meshes(before,after,source,target,levels):
    # A material merge changes group and vertex order. Compare the entire set
    # of oriented triangles, including every normal and both UV coordinates.
    transforms = pose(before,True,False) if 'edges' in source else pose(mesh.read_tree(MODEL.read_bytes())[1],True,False)
    def triangles(nodes,report,index,remap):
        result = Counter()
        for group in world(nodes,report,index,transforms):
            material = group['material']
            if remap and material==mesh.crc(OLD):
                material = mesh.crc(PLAIN)
            for tri in group['corners']:
                result[group['owner'],material,tri.tobytes()] += 1
        return result
    for i in range(len(levels)):
        assert triangles(before,source,i,True) == triangles(after,target,i,False),i


def export():
    assert not ASSETS.exists(), 'Preserve the previous working revision'
    original = read(RELEASE/'manifest.json')
    wire = read(WIRE/'manifest.json')
    blender = read(WIRE/'blender_check.json')
    assert sha(DONOR) == sha(MODEL) == original['animated']['sha256'] == wire['source_sha256']
    assert sha(Path(wire['path'])) == wire['sha256'] == blender['cmp']
    assert sha(Path(blender['path'])) == blender['sha256']
    assert sha(RELEASE/'levels.json')==original['levels']
    old_controls = read(RELEASE/'controls.json')
    assert old_controls['hardpoints'] == extract(DONOR)['hardpoints']
    levels = read(RELEASE/'levels.json')
    table = materials()
    # SUR is shared with the last release. No effect HP is a collision hull.
    sur = DONOR.with_suffix('.sur')
    assert sha(sur)==original['sur']['sha256']
    verify_hulls(sur.read_bytes())
    for _,chunks in bc.sur_parts(sur.read_bytes()):
        for tag,blob in chunks:
            if tag==b'hpid':
                assert not set(np.frombuffer(blob,'<u4')).intersection(mesh.crc(n) for n in CHANGED)
            if tag==b'surf':
                assert not {h['client'] for h in bc.surface(blob)['hulls']}.intersection(mesh.crc(n) for n in CHANGED)

    points = extract(DONOR)['hardpoints']
    targets,grilles = align(points,levels['ship'])
    counts = unlit_trim(levels['ship'])
    assert counts==[552,234,91]
    assets = [(MODEL,None,levels['ship'],wire)]
    damage_counts = {}
    for owner,lods in levels['caps'].items():
        cap = damage_path(owner)
        assert sha(cap)==sha(DONOR.parent/cap.name)==original['caps'][owner]['sha256']
        assert sha((DONOR.parent/cap.name).with_suffix('.sur'))==original['caps'][owner]['sur_sha256']
        damage_counts[owner] = unlit_trim(lods)
        if any(damage_counts[owner]):
            assert owner in ENGINES
            assets.append((cap,owner,lods,original['caps'][owner]))
    assert len(assets)==3
    lines = authored(levels['ship'][0])
    report = dict(source=str(DONOR),source_sha256=sha(DONOR),source_blend=blender,
                  material_library=str(SHIP),mat_sha256=sha(SHIP),sur_sha256=sha(sur),
                  grilles=grilles,positions=targets,trim_counts=counts,damage_trim=damage_counts,
                  damage={},installed=False)
    ASSETS.mkdir(parents=True)
    for path,owner,lods,previous in assets:
        header,before = mesh.read_tree(Path(previous['path']).read_bytes())
        if owner:
            root,salt,resources = build_cap(owner,lods,points)
        else:
            root,salt,resources = build_ship(lods,points,True,ORIGINS,contour=lines.get,roof_travel=TRAVEL)
        output = ASSETS/path.name
        info = emit(output,header,root,salt,resources)
        nodes = mesh.read_tree(output.read_bytes())[1]
        info.update(test(nodes,resources,lods,points,owner,owner is None))
        info['resource_names'] = {k:k.replace(previous['salt'],salt) for k in previous['resources']}
        assert set(info['resource_names'].values())==set(resources)
        assert OLD not in info['materials']
        assert all(mesh.crc(m) in table for m in info['materials'])
        assert all(table[mesh.crc(m)]['kind']!='DcDtEt' for m in info['materials'])
        compare_meshes(before,nodes,previous,info,lods)
        if owner:
            report['damage'][owner] = info
            continue
        old_wire = decode(before,wire['resources'])
        current = decode(nodes,resources)
        for k,v in current.items():
            assert np.array_equal(old_wire[k],v)
        assert info['edges']==658
        for branch in ('Animation','Cmpnd/Cons'):
            def leaves(roots):
                return {p:n.blob for p,n in mesh.walk(roots) if '/'+branch+'/' in p and n.blob}
            assert leaves(before) and leaves(before)==leaves(nodes)
        controls = extract(output)
        assert len(controls['hardpoints'])==63
        for hp,src in zip(controls['hardpoints'],points,strict=True):
            assert hp == dict(src,source_submodel=src['source_submodel'].replace(original['animated']['salt'],salt))
        controls['flight_placements'] = dict(old_controls['flight_placements'],**targets)
        write(OUT/'controls.json',controls,2)
        report['animated'] = info
    write(OUT/'manifest.json',report,2)
    print('grilles',grilles,'trim',counts,damage_counts,'cmp',report['animated']['sha256'])


if __name__=='__main__':
    export()
