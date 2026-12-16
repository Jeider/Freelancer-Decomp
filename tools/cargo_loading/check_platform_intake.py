"""Reopen the clone, check both intake paths and prepare Blender's native inputs."""
from collections import Counter
import json
import struct
import numpy as np
from build_platform_intake import (SOURCE, HASH, SUR_HASH, DATA, OUT, CMP, DRUM, PODS, HIDDEN_X, PREVIOUS,
                                   MAT, panels, mesh, parts, wire, refs, libraries)
from build_miner_cargo import hardpoints

CACHE = OUT / 'review'


def read(path):
    _, nodes = mesh.read_tree(path.read_bytes())
    flat = {p.lower(): n.blob for p,n in mesh.walk(nodes)}
    controls = {p:b for p,b in flat.items() if '/animation/' in p or '/cmpnd/cons/' in p}
    rot, center = panels.audit.matrices(panels.audit.constructs(flat))[DRUM]
    assert np.allclose(rot, np.eye(3), atol=1e-6)
    libs = {k: panels.audit.decode(n.blob) for k,n in libraries(nodes).items()}
    levels, wires, hp = {}, {}, {}
    for name, part in parts(nodes).items():
        levels[name] = [panels.audit.a.extract(ref.blob, libs) for ref in refs(part)]
        hp[name] = hardpoints(part)
        b = wire(part).blob
        header, mid, start, count, size, limit = struct.unpack_from('<II4H', b)
        ids = np.frombuffer(b, '<u2', offset=16)
        assert header == 16 and len(ids) == size and len(np.unique(ids)) == count and ids.max()+1 == limit
        wires[name] = libs[mid][0][start+ids,:3]
        controls[name] = mesh.child(mesh.child(part,'MultiLevel'),'Switch2').blob
    return levels, hp, wires, controls, center


def clearance(points, side):
    # The 12 planes enclose the complete swept circle, including all drum
    # rotations. Reject even a triangle that spans the axis with all vertices outside.
    a = np.arange(12) * np.pi/6
    normals = np.column_stack((np.zeros(12), np.cos(a), np.sin(a)))
    normals = np.vstack(((side,0,0), (-side,0,0), normals))
    bounds = [157, -57.001] + [10.349]*12
    d = points @ normals.T - bounds
    assert not np.any((d.min(1) <= 0).all(1)), 'obstruction in swept cylinder'


def distortion(triangles):
    # Compute the ratio of major/minor texel scale in the actual triangle
    # plane. Square native atlases, so normalized UV is sufficient.
    t = np.asarray(triangles)
    a, b = t[:,1]-t[:,0], t[:,2]-t[:,0]
    axis = a[:,:3]/np.linalg.norm(a[:,:3],axis=1)[:,None]
    local = np.zeros((len(t),2,2))
    local[:,0,0] = np.linalg.norm(a[:,:3],axis=1)
    local[:,1,0] = np.sum(axis*b[:,:3],axis=1)
    local[:,1,1] = np.linalg.norm(np.cross(axis,b[:,:3]),axis=1)
    uv = np.stack((a[:,6:8],b[:,6:8]),axis=1)
    scale = np.linalg.svd(np.linalg.solve(local,uv), compute_uv=False)
    return scale[:,0]/scale[:,1]


def changed_faces(old, new):
    # Subtract unchanged triangles with their exact material, winding, normals and UV.
    remaining = Counter((g['material'], t.tobytes()) for g in old for t in g['corners'])
    added = []
    for group in new:
        for tri in group['corners']:
            key = group['material'], tri.tobytes()
            if remaining[key]:
                remaining[key] -= 1
            else:
                added.append(tri)
    removed = [np.frombuffer(b).reshape(3,8) for _,b in remaining.elements()]
    t = np.array(added)
    assert np.isfinite(t).all()
    a, b = t[:,1]-t[:,0], t[:,2]-t[:,0]
    normal = np.cross(a[:,:3],b[:,:3])
    assert np.all(np.sum(normal*t[:,0,3:6],axis=1) > 1e-4)
    assert np.min(np.abs(a[:,6]*b[:,7]-b[:,6]*a[:,7])) > 1e-8
    for side in (-1,1):
        cap = t[(t[:,:,0]*side <= 57).all(1) & (t[:,:,0]*side > 0).all(1)]
        assert len(cap) >= 12 and np.all(cap[:,:,3]*side > 0)
        # Its whole projected area must cover the bore. Winding plus edge
        # cancellation excludes a hole, a flipped plate or a duplicate face.
        a = cap[:,1,1:3]-cap[:,0,1:3]
        b = cap[:,2,1:3]-cap[:,0,1:3]
        area = .5*side*np.sum(a[:,0]*b[:,1]-a[:,1]*b[:,0])
        assert np.isclose(area,12*10.35**2*np.tan(np.pi/12))
    return removed, added


def boundary(tris):
    edges = Counter()
    for tri in tris:
        p = list(map(tuple,tri[:,:3]))
        for a,b in zip(p,p[1:]+p[:1]):
            edges[a,b] += 1
    assert max(edges.values()) == 1
    return {(a,b) for a,b in edges if (b,a) not in edges}


def pods():
    records = {}
    fixtures = {}
    for path in sorted(PODS.glob('pod_*.3db')):
        _, scene = panels.audit.read_model(path,{'aliases':{}},{})
        p = np.vstack([g['corners'].reshape(-1,8) for g in scene])
        # dispatchPose tracks the native collision bounds centre.
        surface, = panels.read_sur(path.with_suffix('.sur').read_bytes())
        bounds = np.frombuffer(dict(surface[1])[b'exts'],'<f4').reshape(2,3)
        local = p[:,:3]-bounds.mean(0)
        radius = float(np.linalg.norm(local[:,:2],axis=1).max())
        length = float(abs(local[:,2]).max())
        gap = 55.9-HIDDEN_X-length
        assert radius < 10.349 and gap > 0 and HIDDEN_X > length and 75+length < 95
        records[path.name] = dict(radius=radius, half_extent=length, behind_plate_m=gap)
        if path.stem in ('pod_rawmats', 'pod_refinedmats'):
            _, tree = mesh.read_tree(path.read_bytes())
            contact, = [n.blob for p,n in mesh.walk(tree) if p.lower().endswith('/hpconnect/position')]
            fixtures[path.stem] = dict(connect=struct.unpack('<3f',contact), groups=scene)
    return records, fixtures


def verify(cmp=CMP):
    model = json.loads((OUT/'model.json').read_text())
    assert panels.digest(SOURCE) == HASH and panels.digest(SOURCE.with_suffix('.sur')) == SUR_HASH
    assert panels.digest(cmp) == model['sha256'] and panels.digest(cmp.with_suffix('.sur')) == SUR_HASH
    before, hp, oldwire, controls, center = read(SOURCE)
    levels, after, wires, new_controls, origin = read(cmp)
    assert controls == new_controls and np.array_equal(origin, center)
    assert set(levels) == {'Root',DRUM} and all(len(l) == 3 for l in levels.values())
    for name in wires:
        assert np.array_equal(wires[name], oldwire[name])
    for name, change in model['moved'].items():
        owner = 'Root' if name.endswith('_hidden') else DRUM
        key = 'Fixed/'+name+'/Position'
        assert hp[owner][key] == struct.pack('<3f',*change['before'])
        hp[owner][key] = struct.pack('<3f',*change['after'])
    assert hp == after
    points = {}
    for owner, nodes in hp.items():
        for key in nodes:
            kind, name, field = key.split('/')
            if field == 'Position':
                assert name not in points
                pos = list(struct.unpack('<3f',nodes[key]))
                rot = np.frombuffer(nodes[kind+'/'+name+'/Orientation'],'<f4').reshape(3,3)
                points[name] = dict(owner=owner, kind=kind, position=pos, rotation=rot.tolist())
    assert len(points) == 64
    for i,side in enumerate((-1,1),1):
        for suffix, x in [('',140), ('_inside',95), ('_hidden',HIDDEN_X)]:
            p = points[f'HpFoundry{i:02}'+suffix]
            assert p['owner'] == 'Root' and np.allclose(p['position']-center,[side*x,0,0],atol=.00002)
            assert np.array_equal(np.array(p['rotation'])[:,2], [side,0,0])
    for i in range(1,9):
        assert points[f'HpCargo{i:02}']['owner'] == DRUM
    old = json.loads((PREVIOUS/'review/scene.json').read_text())
    assert old['model']['sha256'] == model['previous_sha256']
    for name,p in points.items():
        prev = old['points'][name]
        if name in ('HpFoundry01_hidden','HpFoundry02_hidden'):
            assert prev['position'] == model['moved'][name]['before']
            assert p['rotation'] == prev['rotation'] and p['owner'] == prev['owner']
        else:
            assert p == prev
    status = []
    for i in range(3):
        for a,b in zip(before['Root'][i],levels['Root'][i],strict=True):
            assert a['material'] == b['material'] and np.array_equal(a['corners'],b['corners'])
        removed, added = changed_faces(before[DRUM][i],levels[DRUM][i])
        assert len(removed) == (132 if i == 0 else 24)
        assert len(boundary(added)) == 24 and boundary(added) == boundary(removed)
        old_groups = [dict(material=g['material'],corners=np.array(g['corners']))
                      for g in old['levels'][DRUM][i]]
        old_faces = {t.tobytes() for g in before[DRUM][i] for t in g['corners']}
        original_uv = distortion([t for g in old_groups for t in g['corners'] if t.tobytes() not in old_faces])
        ratio = distortion(added)
        assert ratio.max() < (1.002 if i == 0 else 1.04)
        drum = np.concatenate([g['corners'][:,:,:3] for g in levels[DRUM][i]])
        root = np.concatenate([g['corners'][:,:,:3] for g in levels['Root'][i]])-center
        for side in (-1,1):
            clearance(drum,side)
            clearance(root,side)
        status.append(dict(level=i, root=len(root), drum=len(drum), removed=len(removed),
                           added=len(added), matched_rim_edges=24, verified_radius=10.349,
                           old_max_uv_ratio=original_uv.max(), max_uv_ratio=ratio.max()))
    records, fixtures = pods()
    assert 'pod_rawmats.3db' in records and 'pod_refinedmats.3db' in records
    palette = panels.audit.a.material_table([MAT, DATA/'FX/envmapbasic.mat',
                                             PODS/'pod_refinedmats.3db',PODS/'pod_rawmats.3db'])
    used = {g['material'] for part in levels.values() for level in part for g in level}
    original_materials = {g['material'] for part in before.values() for level in part for g in level}
    assert used <= original_materials
    assert used <= panels.audit.a.material_table([MAT, DATA/'FX/envmapbasic.mat']).keys()
    assert mesh.crc('K_panel_trimMB') not in used
    used.update(g['material'] for g in old['levels'][DRUM][0])
    used.update(g['material'] for obj in fixtures.values() for g in obj['groups'])
    materials = {}
    CACHE.mkdir(exist_ok=True)
    for mid in sorted(used):
        row = palette[mid]
        assert 'metal' not in row['texture'].lower() and 'metal' not in row['name'].lower()
        materials[mid] = dict(name=row['name'], kind=row['kind'], texture=row['texture'], colour=row['colour'])
        if row['image'] is not None:
            row['image'].save(CACHE/f'{mid}.png')
        else:
            assert not row['texture']
    report = dict(sha256=panels.digest(cmp), sur=panels.digest(cmp.with_suffix('.sur')),
                  shared_mat=panels.digest(MAT), hp=len(points), levels=status, pods=records,
                  wire={name: len(coords)//2 for name,coords in wires.items()})
    (OUT/'checks.json').write_text(json.dumps(report,indent=2))
    review = dict(model=model, levels=levels, original=old['levels'][DRUM][0], points=points, center=center,
                  materials=materials, pods=fixtures, controls={p:b.hex() for p,b in controls.items() if b})
    (CACHE/'scene.json').write_text(json.dumps(review,default=lambda a:a.tolist()))
    print(status,report['wire'],len(points),'HP,',len(records),'pod meshes, original rig and animation OK')


if __name__ == '__main__':
    verify(CMP if CMP.exists() else SOURCE.with_name(CMP.name))
