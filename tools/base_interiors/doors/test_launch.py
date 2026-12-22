"""Replay static deck launches with Thorn and the installed, moving EngBase decks."""
import argparse
import json
from pathlib import Path
import numpy as np

from assets import digest, geometry, read_tree, rooms, transform, sections
from capture import DATA, OUT, model, sampler
from launch import CUT, LANDING, LAUNCH, ORIGINALS, PYTHONLANCER, WORK, pad, source_name


def intersects(triangles, a, b):
    # Two-sided segment/triangle test. The camera must not cross a wall even
    # when backface culling hides it from the room.
    p = triangles[:, 0]
    u = triangles[:, 1] - p
    v = triangles[:, 2] - p
    n = np.cross(u, v)
    direction = b - a
    det = n @ direction
    side = np.cross(p - a, direction)
    with np.errstate(divide='ignore', invalid='ignore'):
        t = ((p - a) * n).sum(1) / det
        s = (side * v).sum(1) / det
        r = -(side * u).sum(1) / det
        hit = (abs(det) > 1e-8) & (t > 1e-6) & (t <= 1) & (s >= 0) & (r >= 0) & (s + r <= 1)
    return hit.any()


def deck_frames(run, path, room):
    _, (root,) = read_tree(path.read_bytes())
    meshes = geometry(root)
    if 'station' in path.stem:
        # Stations have a permanently open exit and a closed landing gate.
        clip = 'Sc_entry_close'
    elif 'outpost' in path.stem:
        clip = 'Sc_exit_open'
    else:
        clip = 'Sc_gate_open'
    steps = 200
    duration, frames = model(run, path, clip, steps)
    static = []
    moving = {}
    for name, triangles in meshes.items():
        pose = frames[steps][name]
        if clip.endswith('_open') and not np.allclose(pose, frames[0][name]):
            moving[name] = triangles
        else:
            static.append(transform(triangles, pose) + room['offset'])
    fixed = np.concatenate(static)
    lo, hi = fixed.min(1).T, fixed.max(1).T

    def clear(a, b, t, label):
        low, high = np.minimum(a, b), np.maximum(a, b)
        mask = ((lo[0] <= high[0]) & (lo[1] <= high[1]) & (lo[2] <= high[2]) &
                (hi[0] >= low[0]) & (hi[1] >= low[1]) & (hi[2] >= low[2]))
        if mask.any():
            assert not intersects(fixed[mask], a, b), (path.stem, t, label, a, b)

    def check(t, segments):
        for start, finish, label in segments:
            clear(start, finish, t, label)
        if moving:
            frame = frames[min(steps, round(steps * t / duration))]
            panels = np.concatenate([transform(tri, frame[n]) for n, tri in moving.items()]) + room['offset']
            for start, finish, label in segments:
                assert not intersects(panels, start, finish), (path.stem, t, label, clip)

    return check, duration if moving else 0


def check_scene(run, path, room, script):
    deck = path.stem
    samples = np.loadtxt(run('camera', script, 10))
    coarse = np.loadtxt(run('camera', script, 33))
    assert np.isfinite(samples).all() and np.isfinite(coarse).all()
    same = coarse[:, 0] % 10 == 0
    np.testing.assert_allclose(coarse[same], samples[coarse[same, 0].astype(int) // 10], atol=.004)
    np.testing.assert_allclose(samples[:, 3:15], samples[:, 15:27], atol=1e-5)
    times = samples[:, 0] / 1000
    camera = samples[:, 3:6]
    basis = samples[:, 6:15].reshape(-1, 3, 3)
    rotation = samples[:, 27:36].reshape(-1, 3, 3)
    ship = samples[:, -3:]
    start = pad(room)
    np.testing.assert_allclose(ship[0], start['pos'], atol=1e-5)
    np.testing.assert_allclose(rotation[0], np.transpose(start['orient']), atol=1e-5)
    for matrix in (basis, rotation):
        np.testing.assert_allclose(np.linalg.det(matrix), 1, atol=1e-4)
    change = np.diff(samples[:, 1]) != 0
    cut, = np.flatnonzero(change) + 1
    old = ORIGINALS / (source_name(deck) + '.thn')
    original = np.loadtxt(run('camera', old, 10))
    if deck in CUT:
        # A shorter duration must trim, not retime, the motion and cameras.
        before = WORK.parent / 'DATA' / LANDING / script.name
        previous = np.loadtxt(run('camera', before, 10))
        assert times[-1] == CUT[deck] and len(samples) < len(previous)
        np.testing.assert_allclose(samples, previous[:len(samples)], atol=1e-5)
    else:
        assert np.array_equal(samples[:, 0], original[:, 0])
    assert np.array_equal(change, np.diff(original[:len(samples), 1]) != 0)

    # Bound jumps inside each take without interpolating across a cut.
    dt = np.diff(times)
    speed = np.linalg.norm(np.diff(ship, axis=0), axis=1) / dt
    assert speed.max() < 13 and speed[0] < .01
    assert np.max(abs(np.diff(speed)) / dt[1:]) < 5
    dolly = np.linalg.norm(np.diff(camera, axis=0), axis=1) / dt
    assert dolly[~change].max() < 7
    for matrix, active, limit in [(basis, ~change, 25), (rotation, dt > 0, 60)]:
        delta = np.diff(matrix, axis=0)
        sine = np.linalg.norm(delta, axis=(1, 2)) / np.sqrt(8)
        degrees = np.rad2deg(2 * np.arcsin(sine[active])) / dt[active]
        assert degrees.max() < limit, (deck, degrees.max())

    # 4:3 is the narrowest horizontal view. The stations and outposts have
    # a deliberate flyby. Its centre may leave the frame once, near the end.
    focus = ship + [0, 3.5, 0]
    delta = np.einsum('ni,nij->nj', focus - camera, basis)
    half = np.tan(np.deg2rad(samples[:, 2, None])) * [1, .75]
    visible = (delta[:, 2] < -.1) & (abs(delta[:, :2]) <= -delta[:, 2, None] * half).all(1)
    if 'battleship' in deck:
        assert visible.all()
    else:
        assert visible[times < times[-1] - 1.5].all()
        assert np.diff(visible).sum() == 1 and not visible[-1]

    check, duration = deck_frames(run, path, room)
    for i, t in enumerate(times):
        segments = []
        if i and i != cut:
            segments.append((camera[i-1], camera[i], 'camera'))
        if i and t > .1:
            segments.append((ship[i-1], ship[i], 'HpMount'))
        if visible[i]:
            segments.append((camera[i], focus[i], 'view'))
        check(t, segments)

    # Cross the actual exit, on its centreline, after it finishes opening.
    if 'outpost' in deck:
        axis, sign, distance = 0, -1, 25
    elif 'station' in deck:
        axis, sign, distance = 2, -1, 34
    else:
        axis, sign, distance = {'br': (2, -1, 28.75), 'ku': (2, -1, 33),
                                'li': (0, 1, 22), 'rh': (0, -1, 26)}[deck[:2]]
    progress = ship[:, axis] * sign
    gate = np.flatnonzero(progress >= distance)[0]
    assert times[gate] > duration and abs(ship[gate, 2 - axis]) < .02
    assert np.all(np.diff(progress[gate:]) > 0)
    assert -rotation[gate, axis, 2] * sign > .97
    result = dict(deck=deck, deck_sha256=digest(path), script=script.name, sha256=digest(script),
                  frames=len(times), cut_s=times[cut], gate_s=times[gate], open_s=duration,
                  last_visible_s=times[visible][-1], end_s=times[-1], speed_max=speed.max(),
                  final_position=ship[-1].tolist())
    if 'battleship' in deck:
        # Room-space end planes measured on the open decks. Project the shared
        # mounted hull envelope along the exit axis, including the KU pitch.
        wall = {'ku': 58.33, 'br': 82.7, 'li': 59.81, 'rh': 55.13}[deck[:2]]
        envelope = np.load(OUT / 'measurements/camera/combined.npz')
        front = progress + (rotation[:, axis] * sign @ envelope['h'].T).max(1)
        assert front.max() < wall, (deck, front.max(), wall)
        result.update(end_wall_m=wall, front_m=front.max(), margin_m=wall-front.max(),
                      envelope_ships=int(envelope['count']))
    if deck == 'ku_battleship_deck':
        slope = np.arctan2(np.gradient(ship[:, 1]), -np.gradient(ship[:, 2]))
        pitch = np.arcsin(-rotation[:, 1, 2])
        error = np.rad2deg(abs(slope - pitch))[progress > 20]
        assert error.max() < .4
        assert np.all(np.diff(ship[gate:, 1]) < 0) and ship[-1, 1] < 1.6
        assert abs(np.tan(pitch[-1]) + .31) < .003
        result.update(end_pitch_deg=np.rad2deg(pitch[-1]), pitch_error_max_deg=error.max())
    print(deck, len(times), 'frames OK', flush=True)
    return result


def active_decks():
    # Individual bases may override the generic ROOM file in GENERATED_ROOMS.
    # Follow the same references as the client instead of inferring usage
    # from the existence of a template or file.
    scenes = {room['set_script'].lower(): path.stem for path, room in rooms()}
    routes = []
    for base in sections(DATA / 'UNIVERSE/universe.ini'):
        if base['_'] != 'base' or 'file' not in base:
            continue
        for room in sections(DATA / base['file']):
            if room.get('nickname', '').lower() != 'deck':
                continue
            info = list(sections(DATA / room['file']))
            for entry in info:
                if 'launching_script' not in entry:
                    continue
                scene, = [s['set_script'] for s in info if s['_'] == 'room_info']
                model = scenes[scene.lower()]
                actual = Path(entry['launching_script'])
                expected = LANDING / (LAUNCH[model] + '.thn')
                assert (DATA / actual).is_file()
                routes.append(dict(base=base['nickname'], room=room['file'], deck=model,
                                   script=actual.name, expected=expected.name, matches=actual == expected))
    return routes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--installed', action='store_true')
    args = parser.parse_args()
    base = DATA if args.installed else WORK / 'DATA'
    manifest = json.loads((WORK / 'manifest.json').read_text('utf8'))
    results = []
    pending = []
    with sampler() as run:
        for path, room in rooms():
            scene = LANDING / (LAUNCH[path.stem] + '.thn')
            script = base / scene
            assert digest(script) == manifest[script.name]['sha256']
            if args.installed:
                for name in room['rooms']:
                    template = PYTHONLANCER / 'templates/room' / Path(name).relative_to('UNIVERSE/ROOM')
                    placement, = [s for s in sections(template) if s['_'] == 'playershipplacement']
                    assert Path(placement['launching_script']) == scene
                    if Path(room['launch']) != scene:
                        pending.append(name)
            results.append(check_scene(run, path, room, script))
    assert {r['deck'] for r in results} == LAUNCH.keys()
    assert {r['script'] for r in results} == manifest.keys()
    routes = active_decks()
    report = dict(scenes=results, mismatched_static_rooms=pending, active_decks=routes)
    filename = 'installed_tests.json' if args.installed else 'tests.json'
    (WORK / filename).write_text(json.dumps(report, indent=2), 'utf8')
    print(len(results), 'decks passed')
    if args.installed:
        assert not pending, pending
        assert routes and all(r['matches'] for r in routes), [r for r in routes if not r['matches']]
        print(len(routes), 'active base references verified')


if __name__ == '__main__':
    main()
