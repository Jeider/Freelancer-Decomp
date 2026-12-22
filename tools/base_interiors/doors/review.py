"""Export review tracks, narrow-clearance checks and readable tables."""
import csv
import json
from pathlib import Path
import numpy as np
from assets import digest, read_tree
from capture import DATA, OUT, HERE, sampler, scene
from clips import scripts
from distance import engine
from measure import fleet, sample_gate, interpolate, motions

WORK = OUT / 'measurements'


def table(file, rows):
    with (OUT / file).open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k:round(v, 6) if isinstance(v, float) else v for k,v in row.items()})


def tables(entries):
    schedules, hulls, channels = [], [], []
    for deck in entries:
        for name, pair in deck['gates'].items():
            for kind in ('opening', 'closing'):
                clip = pair[kind]
                for track in clip['tracks']:
                    channels.append(dict(deck=deck['deck'], gate=name, clip=clip['clip'],
                        part=track['name'], duration_s=clip['duration_s'], unit=track['unit'],
                        stroke=track['stroke'], speed_per_s=json.dumps(track['speed']),
                        original_keys_s_rad_or_m=json.dumps(track['keys'])))
        for mode, data in deck['scenes'].items():
            plan = data['schedule']
            rows = [r for r in data['results'] if r['state']=='dock']
            closest = min(rows, key=lambda x:x['gap_m'])
            pair = deck['gates'][data['gate']]
            schedules.append(dict(deck=deck['deck'], mode=mode, script=deck['binding'][mode],
                open_clip=pair['opening']['clip'], close_clip=pair['closing']['clip'],
                open_s=pair['opening']['duration_s'], close_duration_s=pair['closing']['duration_s'],
                **plan, minimum_m=closest['gap_m'], closest=closest['ship'],
                contacts=sum(r['gap_m'] < .0001 for r in rows)))
            for row in data['results']:
                hulls.append(dict(deck=deck['deck'], mode=mode, **row))
    table('schedule.csv', schedules)
    table('clearance.csv', hulls)
    table('channels.csv', channels)


def refine(run, minimum, hulls, deck, mode, gate, data):
    close = [r for r in data['results'] if .0001 <= r['gap_m'] < .1]
    if not close:
        return []
    track = scene(run, DATA / deck['binding'][mode], 1)
    times, actual, _, _, _ = motions(gate, track, mode, data['schedule'])
    result = []
    for row in close:
        key = row['ship'], row['state']
        mask = np.abs(times-row['nearest_s']) <= .2
        order = np.argsort(abs(times[mask]-row['nearest_s']))
        gap, frame, panel = minimum(hulls[key][0], gate['panels'], actual[mask][order])
        result.append(dict(deck=deck['deck'], mode=mode, ship=key[0], state=key[1],
                      gap_10ms=row['gap_m'], center_s=row['nearest_s'], gap_1ms=gap,
                      nearest_s=float(times[mask][order[frame]]), part=gate['names'][panel]))
    return result


def pack(values, decimals=5):
    return np.asarray(values).round(decimals).tolist()


def preview(run, minimum, hulls, deck, mode, gate, item, review):
    stem = deck['deck'] + '_' + mode
    raw = np.load(WORK / (stem + '.npz'))
    times = raw['times']
    poses = raw['poses']
    motion = raw['positions']
    plan = item['schedule']
    if plan['start_s'] < times[0] - .001:
        # In a landing pre-roll the hull has not spawned yet.
        lead = np.arange(round(plan['start_s']*100), 0) / 100
        opening = gate['info']['opening']['duration_s']
        start = interpolate(gate['a'], (lead - plan['start_s']) / opening)
        times = np.concatenate([lead, times])
        poses = np.concatenate([start, poses])
        motion = np.concatenate([np.repeat(motion[:1], len(lead), 0), motion])
    chosen = set(range(0, len(times), 4))
    for row in item['results']:
        chosen.add(int(np.argmin(abs(times-row['nearest_s']))))
    for value in (0., plan['ready_s'], plan['first_s'], plan['last_s'], plan['close_s'], plan['closed_s']):
        if value is not None:
            chosen.add(int(np.argmin(abs(times-value))))
    chosen.update([len(times)-1])
    indices = sorted(chosen)
    frames = np.concatenate([times[:, None], motion, poses.reshape(len(times), -1)], axis=1)
    record = dict(deck=deck['deck'], mode=mode, gate=gate['info'], file=deck['library'],
                  script=deck['binding'][mode], rooms=len(deck['binding']['rooms']),
                  panels=[pack(p.reshape(-1, 3), 4) for p in gate['panels']],
                  frames=pack(frames[indices]), plan=plan, results=item['results'])
    review.append(record)
    np.savez_compressed(WORK / (stem + '_review.npz'), times=times, motion=motion, poses=poses)
    return refine(run, minimum, hulls, deck, mode, gate, item)


def main():
    report = json.loads((OUT / 'manifest.json').read_text(encoding='utf8'))
    entries = report['decks']
    tables(entries)
    review = []
    checks = []
    with sampler() as run, engine() as minimum:
        hulls = fleet(run)
        bodies = {k[0] + '/' + k[1]:pack(v[0].reshape(-1, 3), 4) for k, v in hulls.items()}
        for deck in entries:
            path = Path(deck.get('prototype', {}).get('path', deck['source']))
            library = Path(deck['library'])
            assert digest(path) == deck.get('prototype', deck)['sha256']
            assert digest(library) == deck['library_sha256']
            root = read_tree(path.read_bytes())[1][0]
            actions = scripts(read_tree(library.read_bytes())[1][0]).children
            for opening, closing in zip(actions[::2], actions[1::2]):
                gate = sample_gate(run, path, library, opening, closing, deck['binding']['offset'], root)
                # Keep the complete two clips available for authoring even
                # when the launch THN ends before the door closes.
                forward = gate['info']['opening']['duration_s']
                reverse = gate['info']['closing']['duration_s']
                cycle = deck['deck'] + '_' + opening.name.split('_')[1]
                times = np.concatenate([np.linspace(0, forward, len(gate['a'])),
                                        np.linspace(0, reverse, len(gate['b'])) + forward + 1])
                np.savez_compressed(WORK / (cycle + '_cycle.npz'), times=times, names=gate['names'],
                    poses=np.concatenate([gate['a'], gate['b']]), split=len(gate['a']),
                    **{f'part{i}':p for i,p in enumerate(gate['panels'])})
                for mode in ('launch', 'land'):
                    item = deck['scenes'][mode]
                    if item['gate'] == opening.name.split('_')[1]:
                        checks.extend(preview(run, minimum, hulls, deck, mode, gate, item, review))
    if checks:
        table('near.csv', checks)
    (WORK / 'refined.json').write_text(json.dumps(checks, indent=2), encoding='utf8')
    js = json.dumps(dict(scenes=review, bodies=bodies, checks=checks), separators=(',', ':'), allow_nan=False)
    (WORK / 'viewer.json').write_text(js, encoding='utf8')
    render()


def render():
    js = (WORK / 'viewer.json').read_text(encoding='utf8')
    offsets = (WORK / 'envelope.json').read_text(encoding='utf8')
    page = (HERE / 'viewer.html').read_text(encoding='utf8')
    page = page.replace('/*OFFSETS*/[]', offsets)
    (OUT / 'index.html').write_text(page.replace('/*DATA*/null', js), encoding='utf8')


if __name__ == '__main__':
    main()
