"""Compare installed player hulls with the actual moving deck panels."""
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.spatial import ConvexHull
from PIL import Image, ImageDraw
from assets import child, digest, geometry, mounted, read_tree, ships, transform, walk
from capture import DATA, model, scene
from clips import keys, target

STEP = .01
MARGIN = .25


def fleet(run):
    result = {}
    for nick, path in ships():
        root = read_tree(path.read_bytes())[1][0]
        parts = geometry(root)
        motion = 'Sc_extend wing' if any(n.name == 'Sc_extend wing' for n in walk(root)) else ''
        duration, poses = model(run, path, motion, int(bool(motion)))
        for name in set(parts) - set(poses[-1]):
            assert name.lower().endswith('none_lod1') and len(parts[name]) == 1, (nick, name)
            del parts[name]
        rest = mounted(parts, poses[-1], root)
        shapes = {'dock': rest}
        if motion:
            folded = mounted(parts, poses[1], root)
            assert np.max(abs(folded - rest)) < .001, nick
            extended = mounted(parts, poses[0], root)
            if np.max(abs(extended - rest)) > .001:
                shapes['extended'] = extended
        for state, mesh in shapes.items():
            vertices = mesh.reshape(-1, 3)
            hull = vertices[ConvexHull(vertices).vertices]
            result[nick, state] = mesh, hull, dict(path=str(path), sha256=digest(path),
                                                  size_m=np.ptp(hull, 0).tolist(), triangles=len(mesh),
                                                  wing_script=motion, wing_s=duration)
    return result


def joint_types(root):
    joints = {}
    for kind in child(child(root, 'Cmpnd'), 'Cons').children:
        if kind.name not in ('Rev', 'Pris'):
            continue
        for start in range(0, len(kind.blob), 208):
            name = kind.blob[start+64:start+128].partition(b'\0')[0].decode('ascii')
            joints[name] = kind.name
    return joints


def sample_clip(run, path, library, clip, offset, joints):
    name = clip.name
    end = max(keys(t)[-1, 0] for t in clip.children)
    count = round(end / STEP)
    duration, poses = model(run, path, name, count, library)
    assert abs(duration - end) < .001
    tracks = []
    for track in clip.children:
        obj = target(track)
        rows = keys(track)
        angular = joints[obj] == 'Rev'
        value = np.unwrap(rows[:, 1]) if angular else rows[:, 1]
        if angular:
            value = np.degrees(value)
        speed = np.diff(value) / np.diff(rows[:, 0])
        tracks.append(dict(name=obj, unit='deg' if angular else 'm', keys=rows.tolist(),
                           stroke=float(np.abs(np.diff(value)).sum()), speed=speed.tolist()))
    names = [t['name'] for t in tracks]
    matrices = np.array([[poses[i][n] for n in names] for i in range(count + 2)])
    matrices[:, :, 9:] += np.array(offset)
    assert np.isfinite(matrices).all()
    return matrices, dict(clip=name, duration_s=duration, tracks=tracks)


def sample_gate(run, path, library, opening, closing, offset, root):
    names = [target(t) for t in opening.children]
    assert names == [target(t) for t in closing.children]
    meshes = geometry(root)
    panels = [meshes[n] for n in names]
    joints = joint_types(root)
    a, forward = sample_clip(run, path, library, opening, offset, joints)
    b, reverse = sample_clip(run, path, library, closing, offset, joints)
    # Compare full vertex positions, including nested transformations.
    hold = 0.
    error = 0.
    peak = 0.
    for j, points in enumerate(panels):
        vertices = np.unique(points.reshape(-1, 3), axis=0)
        for motion in (a, b):
            last = transform(vertices, motion[-2, j])
            after = transform(vertices, motion[-1, j])
            hold = max(hold, float(np.linalg.norm(last-after, axis=1).max()))
            movement = np.diff(motion[:-1, j], axis=0)
            delta = vertices @ movement[:, :9].reshape(-1, 3, 3).transpose(0, 2, 1)
            peak = max(peak, float(np.linalg.norm(delta + movement[:, None, 9:], axis=2).max()))
        for phase in np.linspace(0, 1, 101):
            one = transform(vertices, interpolate(a[:-1], np.array([phase]))[0, j])
            two = transform(vertices, interpolate(b[:-1], np.array([1 - phase]))[0, j])
            error = max(error, float(np.linalg.norm(one-two, axis=1).max()))
    print(path.stem, opening.name, 'reverse/hold/step (m)', *(round(v, 5) for v in (error, hold, peak)), flush=True)
    assert hold < .002 and error < .005, (path, opening.name, error, hold)
    return dict(names=names, panels=panels, a=a[:-1], b=b[:-1], info=dict(
        opening=forward, closing=reverse, reversal_error_m=error, hold_error_m=hold, max_step_m=peak))


def interpolate(track, phase):
    frame = np.clip(phase, 0, 1) * (len(track)-1)
    first = np.minimum(frame.astype(int), len(track)-2)
    return track[first] + (track[first+1] - track[first]) * (frame - first)[:, None, None]


def aperture(panels, opened, closed, axis):
    # Front projection through the open leaves and gears, bounded by the
    # closed leaf envelope. This estimates the mechanical opening only.
    xy = [2-axis, 1]
    lo = closed[:, xy].min(0)
    hi = closed[:, xy].max(0)
    scale = 50
    size = ((hi-lo)*scale).astype(int)
    image = Image.new('L', tuple(size))
    draw = ImageDraw.Draw(image)
    for mesh, pose in zip(panels, opened):
        for tri in (transform(mesh, pose)[:, :, xy] - lo) * scale:
            draw.polygon([tuple(pt) for pt in tri], fill=1)
    pixels = np.asarray(image)
    # Largest centered rectangle. One side may be limited by the closed
    # envelope, for example when a flap rotates completely overhead.
    w, h = size // 2
    distance = np.where(pixels, abs(np.arange(size[0]) - w), w).min(1)
    half = np.minimum.accumulate(np.minimum(distance[h-1::-1], distance[h:h+h]))
    height = np.arange(1, h+1)
    k = (half * height).argmax()
    return [float(2 * half[k] / scale), float(2 * height[k] / scale)]


def interval(hull, plane, rows, axis):
    projection = rows[:, 1:10].reshape(-1, 3, 3)[:, axis] @ hull.T + rows[:, 10+axis, None]
    indices = np.flatnonzero((projection.max(1) >= plane[0]) & (projection.min(1) <= plane[1]))
    if not len(indices):
        return None, None, False, False
    first, last = indices[0], indices[-1]
    return (float(rows[first, 0] / 1000), float(rows[last, 0] / 1000),
            bool(first == 0), bool(last == len(rows)-1))


def schedule(gate, rows, mode, fleet):
    axis = int(np.ptp(rows[:, 10:], axis=0).argmax())
    assert axis in (0, 2)
    panels, a = gate['panels'], gate['a']
    slabs = [j for j, name in enumerate(gate['names']) if not name.lower().startswith('gear')]
    closed = np.concatenate([transform(panels[j], a[0, j]) for j in slabs]).reshape(-1, 3)
    plane = [float(closed[:, axis].min()), float(closed[:, axis].max())]
    sweep = np.concatenate([transform(panels[j], pose[j])[:, :, axis].flatten()
                            for j in slabs for pose in a])
    zone = [float(sweep.min()), float(sweep.max())]
    crossings = {}
    for key, (_, hull, _) in fleet.items():
        first, last, start, end = interval(hull, plane, rows, axis)
        assert first is not None, (mode, key, plane)
        enter, leave, pre, post = interval(hull, zone, rows, axis)
        crossings[key] = dict(first_s=first, last_s=last, starts_inside=start, ends_inside=end,
                              sweep_enter_s=enter, sweep_leave_s=leave, sweep_start=pre, sweep_end=post)
    normal = [v for k, v in crossings.items() if k[1] == 'dock']
    first = min(v['first_s'] for v in normal)
    last = max(v['last_s'] for v in normal)
    duration = float(rows[-1, 0] / 1000)
    opening = gate['info']['opening']['duration_s']
    closing = gate['info']['closing']['duration_s']
    start = min(0., np.floor((first - MARGIN - opening) * 100) / 100)
    ready = start + opening
    close = None if any(v['ends_inside'] for v in normal) else round(last + MARGIN, 3)
    if gate['names'] == ['door01'] and mode == 'land' and close is not None:
        # The outpost hinge swings into the deck. Closing at 12.28 s
        # contacts the Bretonian and Kusari freighters as their tails turn.
        close = max(close, 13.)
    metrics = dict(axis='XYZ'[axis], slab_m=plane, sweep_m=zone,
                   aperture_m=aperture(panels, a[-1], closed, axis), scene_s=duration,
                   starts_inside=sum(v['starts_inside'] for v in normal),
                   ends_inside=sum(v['ends_inside'] for v in normal),
                   sweep_enter_s=min(v['sweep_enter_s'] for v in normal),
                   sweep_leave_s=max(v['sweep_leave_s'] for v in normal),
                   first_s=first, last_s=last, speed=1., start_s=float(start), ready_s=float(ready),
                   lead_s=float(first-ready), hold_s=float((close or duration)-ready), close_s=close,
                   closed_s=close+closing if close is not None else None)
    return crossings, metrics


def motions(gate, rows, mode, plan):
    # Launch pre-roll holds the parked hull. Landing pre-roll happens before
    # PlayerShip appears. Keep the parked ship through the end of closing.
    start = plan['start_s'] if mode == 'launch' else 0.
    end = plan['scene_s']
    if mode == 'land' and plan['closed_s']:
        end = max(end, plan['closed_s'])
    before = np.arange(round(start/STEP), 0)*STEP
    after = np.arange(plan['scene_s']+STEP, end+STEP/2, STEP)
    times = np.concatenate([before, rows[:, 0]/1000, after])
    positions = np.concatenate([np.repeat(rows[:1], len(before), 0), rows, np.repeat(rows[-1:], len(after), 0)])
    opening = gate['info']['opening']['duration_s']
    closing = gate['info']['closing']['duration_s']
    poses = interpolate(gate['a'], (times - plan['start_s']) / opening)
    if plan['close_s'] is not None:
        mask = times >= plan['close_s']
        poses[mask] = interpolate(gate['b'], (times[mask] - plan['close_s']) / closing)
    # Convert the gate's room-space poses to the moving HpMount frame.
    rotation = positions[:, 1:10].reshape(-1, 3, 3).transpose(0, 2, 1)[:, None]
    def relative(track):
        orient = rotation @ track[:, :, :9].reshape(len(track), -1, 3, 3)
        delta = track[:, :, 9:] - positions[:, None, 10:]
        origin = (rotation @ delta[:, :, :, None])[:, :, :, 0]
        return np.concatenate([orient.reshape(len(times), -1, 9), origin], axis=2)
    return times, relative(poses), relative(gate['a'][-1:]), positions, poses


def evaluate(minimum, gate, rows, mode, fleet):
    crossings, plan = schedule(gate, rows, mode, fleet)
    times, actual, full, positions, poses = motions(gate, rows, mode, plan)
    # Find a tight upper bound near the crossing before testing distant
    # frames. The BVH can then discard far poses at its root.
    center = (plan['first_s'] + plan['last_s']) * .5
    order = np.argsort(abs(times-center))
    actual = actual[order]
    full = full[order]

    def test(key):
        mesh, hull, meta = fleet[key]
        gap, frame, panel = minimum(mesh, gate['panels'], actual)
        open_gap = None
        if gap < .05:
            open_gap = minimum(mesh, gate['panels'], full)[0]
        return dict(ship=key[0], state=key[1], **crossings[key], gap_m=gap,
                    nearest_s=float(times[order[frame]]), part=gate['names'][panel], open_gap_m=open_gap)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(test, fleet))
    for row in results:
        if row['state'] == 'dock' and row['gap_m'] < .0001:
            assert row['open_gap_m'] < .0001, ('timing contact', mode, row)
    return plan, results, (times, positions, poses)
