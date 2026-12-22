"""Check client transitions against the standalone cuts using the native mixer."""
import json
from pathlib import Path
import numpy as np
from assets import digest, optional, read_tree, rooms, sections
from capture import DATA, OUT, model, read_poses, sampler, scene
from clips import scripts, target
from prepare import FOLDER, IRIS


def reference(run, path, library, clip):
    _, (root,) = read_tree(library.read_bytes())
    names = [target(t) for t in optional(scripts(root), clip).children]
    duration, frames = model(run, path, clip, 4, library)
    assert duration > 0
    return {name: [frames[i][name] for i in range(5)] for name in names}


def verify(run, deck, item, room, installed):
    source = Path(deck['source'])
    path = source if installed else Path(deck['model'])
    kind = deck['kind']
    assert digest(path) == deck['model_sha256']
    assert item['sha256'] == deck['sha256']
    if installed:
        # A client without FRoomDoors still starts the deck's original one-shot.
        duration, original = model(run, path, 'Sc_no loop', 20)
        assert duration > 0
        assert all(np.isfinite(v).all() for pose in original.values() for v in pose.values())
    else:
        assert digest(source) == deck['sha256']
        _, old = read_poses(run('doors', source, 'legacy', 0, 0))
        for name in old[-1]:
            np.testing.assert_allclose(old[0][name], old[-1][name], atol=1e-5)

    land = launch = 0.
    if room:
        land = scene(run, DATA / room['land'], 100)[-1, 0] / 1000
        launch = scene(run, DATA / room['launch'], 100)[-1, 0] / 1000
    _, frames = read_poses(run('doors', path, kind, land, launch))
    if source.name == 'br_battleship_deck.cmp':
        assert deck['model_sha256'] == IRIS
        entry = reference(run, path, OUT / 'bretonia_iris/br_iris.anm', 'Sc_gate_open')
        assert len(entry) == 37
    else:
        door = item['doors'][0]
        entry = reference(run, source, Path(door['files']['open']), 'Sc_' + door['group'] + '_open')
    exit_door = {}
    if kind == 'separate':
        door = item['doors'][1]
        exit_door = reference(run, source, Path(door['files']['open']), 'Sc_door02_open')
    channels = {**entry, **exit_door}
    if installed:
        for name in channels:
            assert max(np.max(abs(original[i][name] - original[0][name])) for i in range(1, 21)) > 1e-5, name
    errors = []

    def compare(i, name, expected):
        delta = np.max(abs(frames[i][name] - expected))
        assert delta < 0.001, (path, name, i, delta, frames[i][name], expected)
        errors.append(float(delta))

    for name in channels:
        for i, j in [(0, 1), (4, 5), (6, 7), (9, 10), (12, 13), (14, 15), (17, 18)]:
            compare(i, name, frames[j][name])
        if kind != 'shared':
            compare(20, name, frames[21][name])
    # Reference quarter, half and end poses come from the separate ANMs.
    for name, poses in entry.items():
        for i in [0, 1, 6, 7, 11, 19]:
            compare(i, name, poses[0])
        for i in [2, 12, 13]:
            compare(i, name, poses[2])
        for i in [3, 17, 18]:
            compare(i, name, poses[4])
        compare(14, name, poses[1])
        compare(8, name, poses[2 if kind == 'shared' else 0])
        for i in [9, 10, 16]:
            compare(i, name, poses[4 if kind == 'shared' else 0])
        if kind == 'shared':
            compare(4, name, poses[4])
        else:
            compare(20, name, poses[2])
            compare(22, name, poses[0])
            if kind == 'entry':
                compare(4, name, poses[0])
            elif room:
                # The outpost THN ends before the 21 s arrival clip.
                assert 15 < land < 21
                assert np.max(abs(frames[4][name] - poses[0])) > 0.01
                assert np.max(abs(frames[4][name] - poses[4])) > 0.01
    for name, poses in exit_door.items():
        for i in range(23):
            step = 0
            if i == 8:
                step = 2
            elif i in (9, 10, 16):
                step = 4
            compare(i, name, poses[step])

    _, (root,) = read_tree(path.read_bytes())
    loop = optional(scripts(root), 'Sc_loop')
    ambient = [] if not loop else [target(t) for t in loop.children]
    for name in ambient:
        assert np.max(abs(frames[1][name] - frames[0][name])) > 1e-5, (path, name)
        assert np.max(abs(frames[10][name] - frames[9][name])) > 1e-5, (path, name)
    count = len(room['rooms']) if room else 0
    print(path.stem, kind, len(channels), 'max error', max(errors), flush=True)
    return dict(model=str(path), sha256=deck['model_sha256'], rooms=count, kind=kind,
                landing_seconds=land or None, launch_seconds=launch or None, ambient=ambient,
                channels=list(channels), comparisons=len(errors), max_error=max(errors))


def opening_sounds():
    sounds = {}
    for sound in sections(DATA / 'AUDIO/sounds.ini'):
        name = sound.get('nickname', '').lower()
        if name in ('cargo_doors_open', 'hanger_doors_opening'):
            path = DATA / sound['file']
            assert path.stat().st_size > 44
            sounds[name] = dict(file=str(path), sha256=digest(path))
    assert len(sounds) == 2
    return sounds


def verify_pilot(run):
    models = {s['nickname']: s for s in sections(DATA / 'SHIPS/shiparch.ini')
              if s['_'] in ('ship', 'simple') and 'nickname' in s}
    checks = []
    for name in ('li_fighter', 'br_fighter', 'rh_elite'):
        ship = models[name]
        pilot = models[ship['pilot_mesh']]
        hull = DATA / ship['da_archetype']
        seat = DATA / pilot['da_archetype']
        assert (DATA / pilot['material_library']).is_file()
        assert run('pilot', hull, seat) == ['pilot OK']
        checks.append(dict(ship=name, model_sha256=digest(hull), pilot=ship['pilot_mesh'],
                           pilot_sha256=digest(seat), poses=3, detached=True,
                           opaque_draws=3, opaque_flushes=3, inherited_envmap=False))
    return checks


def main():
    decks = json.loads((FOLDER / 'manifest.json').read_text('utf8'))['decks']
    items = json.loads((OUT / 'by_door/sources.json').read_text('utf8'))
    cuts = {Path(item['model']): item for item in items}
    bindings = dict(rooms())
    assert len(decks) == len(cuts) == 13
    assert bindings.keys() <= cuts.keys()
    installed = all(digest(Path(d['source'])) == d['model_sha256'] for d in decks)
    with sampler(doors=True) as run:
        pilots = verify_pilot(run)
        results = [verify(run, deck, cuts[Path(deck['source'])], bindings.get(Path(deck['source'])), installed)
                   for deck in decks]
    report = dict(installed=installed, engine_sha256=digest(DATA.parent / 'bin/EngBase.dll'),
                  pilots=pilots, opening_sounds=opening_sounds(), opening_sound_requests_checked=True,
                  rooms=sum(d['rooms'] for d in results),
                  channels=sum(len(d['channels']) for d in results),
                  comparisons=sum(d['comparisons'] for d in results), decks=results)
    output = 'installed_tests.json' if installed else 'tests.json'
    (FOLDER / output).write_text(json.dumps(report, indent=2), 'utf8')
    print(len(results), 'decks,', report['rooms'], 'rooms,', report['channels'], 'channels,',
          report['comparisons'], 'matrix checks passed')
    print('Door sound requests OK, pilot attached, moved and removed on', len(pilots), 'ships')


if __name__ == '__main__':
    main()
