"""Local cockpit/arch UV repair, preserving the user's UV14 review hardpoints.

UV14 geometry is immutable in this pass. UV-only tessellation may place a
complete louver motif on the existing arch skin. No game or source deployment.
"""
import copy
import json
import shutil
from collections import defaultdict, Counter
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import lsqr
import bw_elite_b04_uv_14 as prev
import uv_mesh_seams
from rh_concept_b_hp_prototype import hardpoint_records

b, f = prev.b, prev.f
P, A, D, W, E, K, WP = prev.P, prev.A, prev.D, prev.W, prev.E, prev.K, prev.WP
OUT = prev.OUT.parent / 'b04_uv_15'
HP_SOURCE = OUT.parent.parent / 'references/user_hardpoints/uv14_review_open_08ab111f3bb3.cmp'
HP_HASH = '08ab111f3bb346bdb54ebc4e57e7ba85daf34636fa229ab3678063e513348e7e'
CHANGES, PROOF = {}, {}
intersections = prev.intersections
rows_to_groups = prev.rows_to_groups
q = prev.prev


def metric_chart(ts, patch, direction=np.array([0., 0., 1.]), transverse=None, rotate=False):
    """One least-squares conformal chart, then a uniform physical scale.

    This does not flatten the geometry, fit each triangle independently, or
    squeeze two UV axes to the rectangle. The unused atlas margin stays unused.
    """
    pts = ts[:, :, :3].reshape(-1, 3)
    _, inverse = np.unique(np.round(pts, 9), axis=0, return_inverse=True)
    n = inverse.max() + 1
    vertices = np.zeros((n, 3))
    vertices[inverse] = pts
    indices = inverse.reshape(-1, 3)
    ii, jj, vv = [], [], []
    areas = []
    for row, ids in enumerate(indices):
        p = vertices[ids]
        e = p[1] - p[0]
        length = np.linalg.norm(e)
        along = np.dot(e, p[2] - p[0]) / length
        height = np.linalg.norm(np.cross(e, p[2] - p[0])) / length
        assert height > 1e-12
        area = .5 * length * height
        areas.append(area)
        gx = np.array([-height, height, 0.]) / (length * height)
        gy = np.array([along-length, -along, length]) / (length * height)
        weight = np.sqrt(area)
        for r, u, v in ((2*row, gx, -gy), (2*row+1, gy, gx)):
            ii.extend([r]*6); jj.extend(list(ids)+list(ids+n))
            vv.extend(list(u*weight)+list(v*weight))
    matrix = coo_matrix((vv, (ii, jj)), shape=(2*len(ts), 2*n)).tocsr()
    # The pin pair runs longitudinally, avoiding a tiny triangle as an anchor.
    longitudinal = vertices @ direction
    i0, i1 = int(np.argmin(longitudinal)), int(np.argmax(longitudinal))
    span = np.linalg.norm(vertices[i1]-vertices[i0])
    pins = np.array([i0, i1, i0+n, i1+n])
    values = np.array([0., span, 0., 0.])
    free = np.setdiff1d(np.arange(2*n), pins)
    result = lsqr(matrix[:, free], -matrix[:, pins] @ values,
                  atol=1e-12, btol=1e-12, iter_lim=10000)
    xy = np.zeros(2*n); xy[pins] = values; xy[free] = result[0]
    xy = xy.reshape(2, n).T
    # Align the longitudinal texture direction to the full chart, not a single
    # arbitrary triangulation edge. Mirror charts share the same surface phase.
    slope = np.linalg.lstsq(np.c_[xy, np.ones(n)], longitudinal, rcond=None)[0][:2]
    axis = slope / np.linalg.norm(slope)
    xy = xy @ np.array([axis, [-axis[1], axis[0]]]).T
    if transverse is not None and np.corrcoef(xy[:, 1], transverse(vertices))[0, 1] < 0:
        xy[:, 1] *= -1
    chart = xy[indices]
    first, second = chart[:, 1]-chart[:, 0], chart[:, 2]-chart[:, 0]
    signed = first[:, 0]*second[:, 1]-first[:, 1]*second[:, 0]
    assert np.all(signed > 1e-14) or np.all(signed < -1e-14), 'Folded conformal chart'
    chart *= np.sqrt(sum(areas) / (abs(signed).sum()*.5))
    if rotate: chart = chart[:, :, ::-1]
    extent = np.ptp(chart.reshape(-1, 2), axis=0)
    scale = min((np.array(patch[2:])-patch[:2])/extent)
    ts[:, :, 6:8] = np.array(patch[:2]) + (chart-chart.min((0, 1))) * scale
    return dict(triangles=len(ts), vertices=n, iterations=result[2],
                chart_metres=extent, uniform_uv_scale=scale, patch=patch)


ARCH_PROFILE = np.array([[-2.94, .44], [-1.35, 1.25], [-1.05, 1.36],
                         [.62, 1.36], [1.02, 1.03], [1.30, .39]])
ARCH_LENGTHS = np.linalg.norm(np.diff(ARCH_PROFILE, axis=0), axis=1)
ARCH_ARC = np.r_[0., np.cumsum(ARCH_LENGTHS)]


def arch_coordinate(p):
    yz = p[[2, 1]]
    delta = np.diff(ARCH_PROFILE, axis=0)
    phase = np.clip(np.sum((yz-ARCH_PROFILE[:-1])*delta, axis=1)/ARCH_LENGTHS**2, 0, 1)
    distances = np.linalg.norm(ARCH_PROFILE[:-1]+phase[:, None]*delta-yz, axis=1)
    i = int(np.argmin(distances))
    assert distances[i] < 3e-6, (yz, distances.min())
    return np.array([abs(p[0])-1.67, ARCH_ARC[i]+phase[i]*ARCH_LENGTHS[i]])


def arch_top(t, material):
    return material in (A, P) and abs(t[0, 3]) < 1e-5 and t[0, 4] > .1


def arch(o):
    source = prev.groups(o)
    rows = defaultdict(list); top_count = 0; inside_count = 0
    for g in o['groups']:
        for t in g['corners']:
            mid = g['material']
            if arch_top(t, mid):
                ws = np.array([arch_coordinate(p) for p in t])
                # Exact developable map: arc length along the YZ profile;
                # actual transverse X distance. Taper is a UV trapezoid.
                t[:, 6:8] = np.c_[.022+ws[:, 1]*.19, .836-ws[:, 0]*.19]
                mid = P; top_count += 1
            elif mid == A and np.all(abs(abs(t[:, 0])-1.67) < 1e-6):
                # Planar inner wall: one common chart over all its triangles.
                t[:, 6:8] = np.c_[.025+(t[:, 2]+2.94)*.205, .720-(t[:, 1]-.27)*.205]
                inside_count += 1
            rows[mid].append(t)
    o['groups'] = rows_to_groups(rows)
    assert top_count and inside_count
    q.uv_window(o, arch_top, arch_coordinate, (.10, .24, .62, 1.05), q.VENT, P)
    q.finish_splits(o)
    o['groups'], seam = uv_mesh_seams.clean(o['groups'], source, True, conform_tolerance=1e-10)
    PROOF[o['name']] = dict(top_triangles=top_count, inner_wall_triangles=inside_count,
                            profile=ARCH_PROFILE, cumulative_metres=ARCH_ARC, seams=seam)
    CHANGES[o['name']] = dict(type='UV only', upper_edge='continuous panel256 in physical profile coordinates',
        vent='one complete louver, UV-only window, native aspect ratio', inner_wall='continuous planar panel128',
        outer_recess_and_side_frame='unchanged')


def fillet(o):
    rows = defaultdict(list); chosen = []
    for g in o['groups']:
        for t in g['corners']:
            if t[0, 4] > .65: chosen.append(t)
            else: rows[g['material']].append(t)
    ts = np.array(chosen)
    assert len(ts) >= 12
    report = metric_chart(ts, (.028, .856, .967, .979), transverse=lambda v: abs(v[:, 0]))
    rows[P].extend(ts); o['groups'] = rows_to_groups(rows)
    PROOF[o['name']] = report
    CHANGES[o['name']] = dict(type='UV only', top='one uniformly scaled pale panel256 chart across the curved fillet',
                              other_faces='unchanged')


def body_front(o):
    rows = defaultdict(list); charts = defaultdict(list)
    for g in o['groups']:
        for t in g['corners']:
            # Complete forward structural patches, including their old UV
            # subdivisions. No per-triangle height threshold through the roof.
            if g['material'] == D and t[:, 2].max() < .20001 and t[0, 4] > .1:
                label = ('port_dark' if t[:, 0].mean() < 0 else 'star_dark') if abs(t[:, 0]).min() > .9 else 'hidden_dark_floor'
                charts[label].append(t)
            elif g['material'] in (A, P) and t[:, 2].max() < .20001 and t[0, 4] > -.05:
                if t[0, 5] < -.99: label = 'front_cap'
                elif t[0, 4] > .55: label = 'upper_taper'
                else: label = 'port_cheek' if t[:, 0].mean() < 0 else 'star_cheek'
                charts[label].append(t)
            else: rows[g['material']].append(t)
    reports = {}
    for label, triangles in charts.items():
        ts = np.array(triangles)
        mid = A
        if label.endswith('_dark'):
            reports[label] = metric_chart(ts, (.690, .128, .748, .373),
                transverse=lambda v: abs(v[:, 0]), rotate=True)
            mid = D
        elif label == 'hidden_dark_floor':
            reports[label] = metric_chart(ts, (.041, .392, .80, .668), rotate=True)
            mid = D
        elif label == 'upper_taper':
            reports[label] = metric_chart(ts, (.020, .012, .980, .230),
                transverse=lambda v: v[:, 0], rotate=True)
        elif label == 'front_cap':
            ts[:, :, 6:8] = np.stack([.018+(ts[:, :, 0]+1.17)*.11,
                                       .468-(ts[:, :, 1]+.78)*.11], axis=-1)
            reports[label] = dict(triangles=len(ts), uniform_uv_scale=.11)
        else:
            reports[label] = metric_chart(ts, (.025, .506, .486, .828),
                transverse=lambda v: v[:, 0] if label == 'upper_taper' else v[:, 1])
        rows[mid].extend(ts)
    assert charts
    o['groups'] = rows_to_groups(rows)
    PROOF[o['name']] = reports
    CHANGES[o['name']] = dict(type='UV only', area='forward taper at Z <= 0.20 around cockpit',
        method='whole structural charts; uniform scale; no normal-dependent UV restart', remaining_body='unchanged')


def hp_leaves(nodes):
    names = {k.lower(): v for k, v in f.component_map(nodes).items()}
    return {(names[path.split('/')[2].lower()], path.lower().split('/hardpoints/')[-1]): node.blob
            for path, node in f.mesh.walk(nodes)
            if '/hardpoints/' in path.lower() and not node.children}


def transfer_hardpoints(source, destination):
    src_tr, _ = f.audit.transforms(source, ('Sc_extend wing', 0))
    dst_tr, _ = f.audit.transforms(destination, ('Sc_extend wing', 0))
    src_files = {name: file for file, name in f.component_map(source).items()}
    converted = []
    for dest_file, semantic in f.component_map(destination).items():
        src_file = src_files[semantic]
        source_part = f.mesh.child(source[0], src_file)
        branches = [n for n in source_part.children if n.name.lower() == 'hardpoints']
        dest_part = f.mesh.child(destination[0], dest_file)
        dest_part.children = [n for n in dest_part.children if n.name.lower() != 'hardpoints']
        if not branches: continue
        branch = copy.deepcopy(branches[0])
        rs, ps = src_tr[src_file.lower()]; rd, pd = dst_tr[dest_file.lower()]
        if not (np.array_equal(rs, rd) and np.array_equal(ps, pd)):
            for kind in branch.children:
                for hp in kind.children:
                    p = f.mesh.child(hp, 'Position')
                    original = np.frombuffer(p.blob, '<f4')
                    position = np.linalg.solve(rd, rs@original+ps-pd)
                    p.blob = position.astype('<f4').tobytes()
                    if not np.array_equal(rs, rd):
                        orientation = f.mesh.child(hp, 'Orientation')
                        original_r = np.frombuffer(orientation.blob, '<f4').reshape(3, 3)
                        orientation.blob = np.linalg.solve(rd, rs@original_r).astype('<f4').tobytes()
                    # Axis/Min/Max are HP-local and remain byte-exact.
                    converted.append(dict(owner=semantic, name=hp.name, position=position))
        dest_part.children.append(branch)
    return converted


def validate_hardpoints(source, static_path, animated_path):
    def world(nodes):
        tr, _ = f.audit.transforms(nodes, ('Sc_extend wing', 0))
        result = {}
        for h in hardpoint_records(nodes):
            r, t = tr[h['file'].lower()]
            result[(h['owner'], h['kind'], h['name'])] = (
                r@np.array(h['position'])+t, r@np.array(h['orientation']))
        return result
    sw = world(source); source_leaves = hp_leaves(source)
    reports = []
    for path in (static_path, animated_path):
        _, nodes = f.mesh.read_tree(path.read_bytes()); w = world(nodes)
        assert sw.keys() == w.keys()
        leaves = hp_leaves(nodes); assert leaves.keys() == source_leaves.keys()
        changed = [key for key in leaves if leaves[key] != source_leaves[key]]
        if path == static_path: assert not changed, changed
        else:
            assert all(key[1].endswith(('/position', '/orientation')) for key in changed), changed
        pd = max(float(np.max(abs(sw[k][0]-w[k][0]))) for k in sw)
        od = max(float(np.max(abs(sw[k][1]-w[k][1]))) for k in sw)
        assert pd < 2e-6 and od < 2e-6, (pd, od)
        reports.append(dict(path=str(path), sha256=f.digest(path), count=len(w),
            hp_leaves_byte_exact=not changed, converted_leaves=changed,
            maximum_world_position_error=pd, maximum_world_orientation_error=od,
            names_kinds_owners_axes_limits_exact=True))
    records = hardpoint_records(source)
    for h in records:
        h['world_position'], h['world_orientation'] = sw[(h['owner'], h['kind'], h['name'])]
    b.dump(OUT/'hardpoints.json', records)
    result = dict(source=str(HP_SOURCE), source_sha256=HP_HASH, total=len(sw), exports=reports)
    b.dump(OUT/'hardpoint_validation.json', result)
    return result


def main():
    assert shutil.disk_usage(b.ROOT).free > 4*1024**3
    assert f.digest(HP_SOURCE) == HP_HASH
    # A review CMP may become the user's next editing source. Never silently
    # replace manual changes with this generator's previous pinned snapshot.
    if (OUT/'manifest.json').exists():
        previous_manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
        for key in ('export', 'animated_export'):
            exported = previous_manifest[key]
            path = Path(exported['path'])
            if path.exists() and f.digest(path) != exported['sha256']:
                raise RuntimeError(f'Manual CMP edits detected; pin and adopt them before rebuilding: {path}')
    OUT.mkdir(exist_ok=True); (OUT/'references').mkdir(exist_ok=True)
    refs = []
    for i, key in enumerate(('Z2fosK', 'Awf9Ww'), 1):
        path = OUT/'references'/f'review_{i:02d}.png'
        if not path.exists(): shutil.copyfile(Path('C:/Users/Freel/AppData/Local/Temp')/f'codex-clipboard-{key}.png', path)
        refs.append(dict(number=i, path=str(path), sha256=f.digest(path)))
    b.dump(OUT/'references/manifest.json', refs)
    q.RECIPES.clear(); CHANGES.clear(); PROOF.clear()
    data = json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    manifest = json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    for o in data['objects']:
        function = next((fn for key, fn in [('Short_B04_arch', arch), ('Lower_arch_to_core_blend', fillet),
                    ('Octagonal_upper', body_front)] if key in o['name']), None)
        if function is None: continue
        o['groups'] = prev.groups(o); function(o)
    data['sources'][str(prev.OUT/'geometry.json')] = f.digest(prev.OUT/'geometry.json')
    data['sources'][str(HP_SOURCE)] = HP_HASH
    b.dump(OUT/'geometry.json', data)
    world = {}
    for o in data['objects']:
        for g in o['groups']: world.setdefault(o['owner'], []).append(dict(g, corners=np.array(g['corners'])))
    world = {k: f.merge(v) for k, v in world.items()}
    header, nodes = f.mesh.read_tree(HP_SOURCE.read_bytes())
    anim_source = prev.OUT/'bw_pir_elite_b04_animated.cmp'
    ah, an = f.mesh.read_tree(anim_source.read_bytes())
    conversions = transfer_hardpoints(nodes, an)
    static_path = OUT/'bw_pir_elite_b04_review_open.cmp'
    animated_path = OUT/'bw_pir_elite_b04_animated.cmp'
    static = b.export(header, nodes, world, ('Sc_extend wing', 0), static_path)
    animated = b.export(ah, an, world, ('Sc_extend wing', 0), animated_path, animated=True)
    hp = validate_hardpoints(nodes, static_path, animated_path)
    manifest.update(revision='B04 UV/15 — local arch/cockpit charts, user hardpoints',
        sources=data['sources'], baseline=str(prev.OUT/'geometry.json'),
        reference_priority=['Two user UV screenshots', 'UV14 original geometry and all unselected UVs'],
        authored_changes=CHANGES, uv_recipes=q.RECIPES,
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=static, animated_export=animated, hardpoint_source=hp,
        animated_hp_component_frame_conversions=conversions,
        animation_source=dict(path=str(anim_source), sha256=f.digest(anim_source)))
    palette = prev.OUT/'b04_review_palette.mat'
    if not palette.exists(): palette = q.OUT/'b04_review_palette.mat'
    assert f.digest(palette) == manifest['external_prototype_palette']['sha256']
    shutil.copyfile(palette, OUT/'b04_review_palette.mat')
    shutil.copyfile(prev.OUT/'pylon_fit.json', OUT/'pylon_fit.json')
    manifest['external_prototype_palette']['path'] = str(OUT/'b04_review_palette.mat')
    b.dump(OUT/'manifest.json', manifest); b.dump(OUT/'authoring_checks.json', PROOF)
    print('UV15:', manifest['total_triangles'], 'triangles;', hp['total'], 'user hardpoints; changed objects:', len(CHANGES))


if __name__ == '__main__': main()
