"""Compare TLR geometry and named poses directly from the models, offline."""
from pathlib import Path
import hashlib
import json
import shutil

import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree

import full_ship_audit as audit
import ship_motion_preview as motion
import style_audit as src
from ship_collision_audit import sur_parts, surface

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/tradelane/analysis'
RETAIL = Path('D:/Games/FL_ND/FL_ND/DATA')
ORIGINAL = RETAIL / 'SOLAR/DOCKABLE/tlr_lod.3db'
CURRENT = src.DATA / 'SOLAR/DOCKABLE/tlr_legal_lod5.cmp'


def read(path):
    data = path.parents[2]
    libs = [data/'solar/solar_mat_tlr.mat', data/'fx/envmapbasic.mat']
    if path == CURRENT:
        libs.extend([data/'solar/solar_mat_misc01.mat', data/'solar/solar_mat_tink.mat'])
    mats = src.material_table(libs + [path])
    defs = {key: [dict(name=mat['name'], texture=mat['texture'])] for key, mat in mats.items()}
    previous = audit.DATA
    try:
        audit.DATA = data
        row, scene = audit.read_model(path, {'aliases': {}}, defs)
    finally:
        audit.DATA = previous
    row['source'] = path.as_posix()
    row['render_fallback'] = []
    if path == CURRENT and 0xe4a06e61 not in mats:
        # Eight LOD0 triangles use STADTL3_256. Only supply it for this preview.
        other = data/'solar/solar_mat_dockable02.mat'
        mats[0xe4a06e61] = src.material_table([other])[0xe4a06e61]
        libs.append(other)
        row['render_fallback'].append('STADTL3_256 from solar_mat_dockable02.mat')
    row['source_hashes'] = {p.as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                            for p in [path, path.with_suffix('.sur'), *libs] if p.exists()}
    row['lod0_groups'] = []
    for group in scene:
        mat = mats[group['material']]
        row['lod0_groups'].append(dict(part=group['part'], triangles=len(group['corners']),
            material=mat['name'], texture=mat['texture'], size=mat['image'].size))
    row['collision'] = []
    for part, chunks in sur_parts(path.with_suffix('.sur').read_bytes()):
        for tag, blob in chunks:
            if tag == b'surf':
                row['collision'].append(dict(id=part, hulls=len(surface(blob)['hulls'])))
    return row, scene, mats


def sectors(scene, retail):
    groups = [[] for _ in range(8)]
    for g in scene:
        if g['part'].startswith('platform'):
            continue
        centers = g['corners'][:, :, :2].mean(1)
        if retail:
            upper = centers[:, 1] > 0
            offset = np.where(upper, 252.23, -252.12)
            ids = 4 * (~upper).astype(int) + 2 * (centers[:, 1] < offset) + (centers[:, 0] < 0)
        else:
            lane = 0 if g['part'].startswith('tlr1') else 1
            q = centers - np.array([225., 125.]) * (1 - 2*lane)
            ids = 4 * lane + np.round(np.arctan2(q[:, 1],q[:, 0]) / (np.pi/2)).astype(int) % 4
        for i in np.unique(ids):
            groups[i].append(dict(g, corners=g['corners'][ids==i]))
    return groups

def points(groups):
    return np.concatenate([g['corners'][..., :3].reshape(-1, 3) for g in groups])

def straight(group):
    # Point each module outwards along +Y by using the radial cylinder and antenna.
    core, tip = sorted(group, key=lambda g: -len(g['corners']))
    center = points([core]).mean(0)
    radial = points([tip]).mean(0) - center
    angle = np.arctan2(radial[0], radial[1])
    c, s = np.cos(angle), np.sin(angle)
    rot = np.array([[c,-s,0],[s,c,0],[0,0,1]])
    result = []
    for g in [core,tip]:
        t = g['corners'].copy()
        t[:,:,:3] = (t[:,:,:3] - center) @ rot.T
        t[:,:,3:6] = t[:,:,3:6] @ rot.T
        result.append(dict(g,corners=t))
    return result


def match(retail, current):
    # Compare complete triangle corners including UVs, with both windings allowed.
    def triangles(group):
        data = np.concatenate([g['corners'] for g in straight(group)])
        return data[:, :, [0, 1, 2, 6, 7]]
    old = [triangles(g) for g in retail]
    new = [triangles(g) for g in current]
    costs = np.zeros((len(old), len(new)))
    for i, a in enumerate(old):
        # The two material batches have different sizes and a fixed order.
        for j, b in enumerate(new):
            for start, stop in [(0, 140), (140, 264)]:
                t = a[start:stop]
                ref = np.concatenate([t[:, order] for order in
                    [(0,1,2), (1,2,0), (2,0,1), (2,1,0), (0,2,1), (1,0,2)]])
                tree = cKDTree(ref.reshape(-1,15))
                d, idx = tree.query(b[start:stop].reshape(-1,15), p=np.inf)
                if len(set(idx % len(t))) != len(t):
                    costs[i,j] = np.inf
                    break
                costs[i,j] = max(costs[i,j], d.max())
    left, right = linear_sum_assignment(costs)
    return [dict(retail=int(i), current=int(j), max_xyz_uv_error=float(costs[i,j]))
            for i,j in zip(left,right)]


def view(name, groups, mats, radius, camera, size, center=None):
    if center is None:
        center = np.zeros(3)
    img = src.render(groups, mats, center, radius, camera, 2 * size, 'texture')
    img.resize((size,size), Image.Resampling.LANCZOS).save(OUT / (name + '.png'))


def intersections(a,b):
    # Test triangle edges in both directions. Exclude tangencies and coplanar faces.
    ab = np.all((a.min(1)[:,None,:] < b.max(1)) & (a.max(1)[:,None,:] > b.min(1)), axis=2)
    i,j = np.nonzero(ab)
    if not len(i):
        return []
    hits = []
    for src,dst in [(a[i],b[j]),(b[j],a[i])]:
        u = dst[:,1]-dst[:,0]
        v = dst[:,2]-dst[:,0]
        normal = np.cross(u,v)
        for k in range(3):
            start = src[:,k]
            d = src[:,(k+1)%3]-start
            denom = (normal*d).sum(1)
            t = ((normal*(dst[:,0]-start)).sum(1))/np.where(abs(denom)>1e-8,denom,1.)
            points = start+t[:,None]*d
            keep = (abs(denom)>1e-8) & (t>1e-6) & (t<1-1e-6)
            for edge in range(3):
                delta = dst[:,(edge+1)%3]-dst[:,edge]
                keep &= (np.cross(delta,points-dst[:,edge])*normal).sum(1)>1e-8
            hits.extend(points[keep])
    return hits

def crossings(row, scene, side):
    core = np.concatenate([g['corners'][:,:,:3] for g in scene if g['part'].startswith('platform')])
    track = next(t for t in row['channels'] if t['script'] == 'sc_activate ' + side)
    joint = track['child']
    origin = np.array(next(j['origin'] for j in row['constructs'] if j['name'] == joint))
    lo, hi = core.min((0,1)), core.max((0,1))
    records = []
    for frame, value in enumerate(track['values']):
        rotation, offset = audit.matrices(row['constructs'], {joint:value})[joint]
        for group in scene:
            if group['part'] != joint + '.3db':
                continue
            moving = (group['corners'][:,:,:3] - origin) @ rotation.T + offset
            keep = ((moving.max(1) > lo) & (moving.min(1) < hi)).all(axis=1)
            if not keep.any():
                continue
            hits = intersections(moving[keep], core)
            if hits:
                radii = np.linalg.norm(np.array(hits)[:,:2] - origin[:2],axis=1)
                records.append(dict(frame=frame, time=track['times'][frame], material=group['material'],
                    samples=len(hits), first=hits[0].tolist(), radius=[float(radii.min()), float(radii.max())]))
    return records


def inspect_motion(row, scene, mats):
    for side in ['left', 'right']:
        records = crossings(row, scene, side)
        (OUT / ('crossings_' + side + '.json')).write_text(json.dumps(records,indent=2) + '\n', encoding='utf8')
        print(side, 'sampled keys with mesh intersections', len({r['frame'] for r in records}))
        if not records:
            continue
        peak = max(records, key=lambda r:r['samples'])
        posed = motion.scene_at(row, scene, peak['time'], 'sc_activate ' + side)
        # Reverse view exposes the outer stem as it enters the stationary shoulder.
        sign = 1 if side == 'left' else -1
        view('contact_' + side, posed, mats, 76, (-.25*sign,.20*sign,1), 900, np.array(peak['first']))


def run():
    assert shutil.disk_usage(ROOT).free > 2 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    old, retail, old_mats = read(ORIGINAL)
    main, current, mats = read(CURRENT)
    old_sectors = sectors(retail, True)
    new_sectors = sectors(current, False)
    pairs = match(old_sectors, new_sectors)
    assert len(pairs) == 8 and max(x['max_xyz_uv_error'] for x in pairs) < .001
    print(pairs, flush=True)
    for name, row in [('retail',old), ('main',main), ('sector_pairs',pairs)]:
        (OUT / (name + '.json')).write_text(json.dumps(row, indent=2) + '\n', encoding='utf8')
    for key, scene, materials, module in [
            ('retail', retail, old_mats, old_sectors[0]),
            ('main', current, mats, new_sectors[pairs[0]['current']])]:
        view(key+'_front', scene, materials, 500, (0,0,1), 1280)
        view(key+'_angle', scene, materials, 500, (.74,.45,1), 1280)
        view(key+'_sector', straight(module), materials, 85, (.4,.35,1), 880, np.array([0,17,0]))
        print(key, flush=True)
    hub = [g for g in current if g['part'] == 'platform_lod1.3db']
    view('core', hub, mats, 115, (.38,.42,1), 920)
    inspect_motion(main, current, mats)
    for side in ['left', 'right']:
        posed = motion.scene_at(main, current, 1.5, 'sc_activate ' + side)
        view('main_' + side, posed, mats, 500, (0,0,1), 1280)
        print(side, flush=True)


if __name__ == '__main__':
    run()
