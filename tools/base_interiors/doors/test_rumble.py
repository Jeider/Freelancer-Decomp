"""Check the real Thorn event stream, recording audio calls instead of playing sound."""
import json
from pathlib import Path
import subprocess
import numpy as np
from assets import digest, rooms, sections
from capture import DATA, sampler
from launch import LANDING, RUMBLE, WORK
from rumble import FOLDER, LEVELS, SOUND


def replay(run, path, mode):
    rows = run('sound', path, mode)
    if mode != 'original':
        assert rows[-1] == 'stop 1 1 0', (path, mode, rows[-1])
    events = sorted(row for row in rows if row.startswith('event '))
    samples = np.loadtxt([row for row in rows if row[0].isdigit()])
    assert np.isfinite(samples).all()
    return events, samples


def verify(run, item):
    original = Path(item['path'])
    staged = Path(item['output'])
    assert staged == FOLDER / original.name and digest(staged) == item['sha256']
    installed = digest(original) == item['sha256']
    if installed:
        path = original
    else:
        assert digest(original) == item['source_sha256'], original
        path = staged
    return check_sound(run, path, item['levels'], installed, None if installed else original)


def check_sound(run, path, envelope, installed, original=None):
    events, samples = replay(run, path, 'full')
    _, skipped = replay(run, path, 'skip')
    assert skipped[-1, 3] == 1
    assert samples[-1, 1:4].tolist() == [1, 1, 0]
    active = samples[samples[:, 3] == 1]
    times, levels = np.array(envelope).T
    times[0] = .06
    assert active[0, 0] == 60 and active[0, 4] == levels[0]
    assert active[-1, 4] == -60 and active[-1, 0] < samples[-1, 0]
    expected = np.interp(active[:, 0] / 1000, times, levels)
    error = float(np.max(abs(expected - active[:, 4])))
    assert error < .1, (path, error)
    pose_error = None
    if original is not None:
        old_events, before = replay(run, original, 'original')
        # Thorn can enumerate events sharing a timestamp in a different order.
        assert events == old_events
        assert np.array_equal(before[:, 0], samples[:, 0])
        pose_error = float(np.max(abs(before[:, 5:] - samples[:, 5:])))
        assert pose_error < .001, (path, pose_error)
    print(path.stem, 'live' if installed else 'staged', len(active), 'audible ticks', flush=True)
    return dict(name=path.name, sha256=digest(path), installed=installed,
                duration_ms=int(samples[-1, 0]), start_ms=int(active[0, 0]),
                last_ms=int(active[-1, 0]), peak_db=float(active[:, 4].max()),
                envelope_error_db=error, stopped_on_skip=True, stopped_on_end=True,
                other_events=len(events), ship_and_camera_max_error=pose_error)


def main():
    sounds = DATA / 'AUDIO/engine_sounds.ini'
    entry, = [s for s in sections(sounds) if s.get('nickname') == SOUND]
    file = DATA / entry['file']
    data = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', file, '-f', 'f32le', '-'])
    audio = np.frombuffer(data, np.float32)
    assert np.isfinite(audio).all() and np.max(abs(audio)) > .1
    records = json.loads((FOLDER / 'manifest.json').read_text('utf8'))
    active = {DATA / r[key] for _, r in rooms() for key in ('land', 'launch')}
    assert len(records) == len(LEVELS)
    launches = WORK / 'manifest.json'
    if launches.exists():
        # A trimmed launch also fades the sound before the shorter end time.
        versions = json.loads(launches.read_text('utf8'))
        records = [item for item in records if item['path'].endswith('_land.thn')]
        covered = {Path(item['path']) for item in records} | {DATA / LANDING / name for name in versions}
        assert active <= covered
    else:
        assert {Path(item['path']) for item in records} == active
    with sampler(sound=True) as run:
        results = [verify(run, item) for item in records]
        if launches.exists():
            for name, item in versions.items():
                live = DATA / LANDING / name
                installed = live.exists() and digest(live) == item['sha256']
                path = live if installed else Path(item['output'])
                assert digest(path) == item['sha256']
                levels = RUMBLE.get(Path(name).stem, LEVELS[Path(item['original']).stem])
                results.append(check_sound(run, path, levels, installed))
    report = dict(sound=SOUND, file=str(file), file_sha256=digest(file), scenes=results)
    output = 'installed_tests.json' if all(r['installed'] for r in results) else 'tests.json'
    target = WORK / ('sound_' + output) if launches.exists() else FOLDER / output
    target.write_text(json.dumps(report, indent=2), 'utf8')
    print(len(results), 'scenes passed')


if __name__ == '__main__':
    main()
