"""Estimate extra room at the door edges. Does not edit assets or keys."""
from concurrent.futures import ThreadPoolExecutor
import json
import numpy as np
from capture import sampler, scene, DATA, OUT
from distance import engine
from measure import fleet
from review import table

CLEARANCE = .10
WORK = OUT / 'measurements'
# Displace only the limiting surfaces in the offline test. This does not
# model hinge redesign, structural clearance, or permissible joint travel.
DIRECTIONS = {
    'DOOR2': '+Y', 'DOOR3': '+Y', 'Door-01': '+Y', 'INR-DOOR1': '+Y',
    'INR-DOOR3': '-Z', 'INR-DOOR4': '+Z',
    'door01': '+Y', 'door02': '+Y', 'Prav_DVER 01': '+X', 'Door01': '-X'
}


def trial(minimum, pool, bodies, deck, mode, item, trace):
    raw = np.load(WORK / (deck['deck'] + '_' + mode + '.npz'))
    plan = item['schedule']
    gate = deck['gates'][item['gate']]
    times = raw['times']
    weight = np.clip((times-plan['start_s']) / gate['opening']['duration_s'], 0, 1)
    if plan['close_s'] is not None:
        weight = np.minimum(weight, np.clip(1-(times-plan['close_s']) / gate['closing']['duration_s'], 0, 1))
    poses = raw['poses']
    ship = raw['positions']
    # Also test the complete fully-open interval with native 1 ms ticks.
    # A 10 ms trace alone misses several millimetres on br_freighter.
    fine = trace[:, 0]/1000
    ready = plan['ready_s']
    close = plan['close_s'] or plan['scene_s']
    mask = (fine >= ready) & (fine <= close)
    held = poses[np.argmax(weight)]
    times = np.concatenate([times, fine[mask]])
    weight = np.concatenate([weight, np.ones(mask.sum())])
    ship = np.concatenate([ship, trace[mask, 1:]])
    poses = np.concatenate([poses, np.repeat(held[None], mask.sum(), 0)])
    rotation = ship[:, :9].reshape(-1, 3, 3).transpose(0, 2, 1)
    names = list(map(str, raw['names']))
    panels = [raw['part'+str(j)] for j in range(len(names))]
    relative = np.empty_like(poses)
    for j in range(len(names)):
        relative[:, j, :9] = (rotation @ poses[:, j, :9].reshape(-1, 3, 3)).reshape(-1, 9)
        relative[:, j, 9:] = (rotation @ (poses[:, j, 9:]-ship[:, 9:])[:, :, None])[:, :, 0]
    rows = sorted((r for r in item['results'] if r['state']=='dock'), key=lambda r:r['gap_m'])
    cases = [bodies[r['ship'], 'dock'][0] for r in rows]
    if all(r['gap_m'] >= CLEARANCE for r in rows):
        return []
    order = np.argsort(abs(times-rows[0]['nearest_s']))
    baseline = relative[order].copy()
    output = []
    for j, name in enumerate(names):
        direction = DIRECTIONS.get(name)
        if not direction:
            continue
        axis = 'XYZ'.index(direction[1])
        sign = 1 if direction[0]=='+' else -1
        move = rotation[:, :, axis] * weight[:, None] * sign
        base = baseline[:, j:j+1].copy()

        def test(cm):
            target = base.copy()
            target[:, 0, 9:] += move[order] * (cm / 100)
            for hull in cases:
                if minimum(hull, [panels[j]], target, CLEARANCE)[0] == 0:
                    return False
            return True

        if test(0):
            continue
        low, high = 0, 100
        while not test(high):
            low, high = high, high*2
            assert high <= 1600, (deck['deck'], mode, name)
        while high-low > 1:
            mid = (low+high)//2
            if test(mid):
                high = mid
            else:
                low = mid
        relative[:, j, 9:] += move * (high/100)
        output.append(dict(deck=deck['deck'], mode=mode, surface=name, direction=direction,
                           offset_m=high/100, previous_failed_m=low/100, target_m=CLEARANCE))

    def passes(hull):
        return minimum(hull, panels, relative, CLEARANCE)[0] > 0
    failed = [r['ship'] for r, ok in zip(rows, pool.map(passes, cases)) if not ok]
    assert not failed, (deck['deck'], mode, failed)
    print(deck['deck'], mode, [(r['surface'], r['direction'], r['offset_m']) for r in output], flush=True)
    return output


def main():
    report = json.loads((OUT / 'manifest.json').read_text(encoding='utf8'))
    offsets = []
    traces = {}
    with sampler() as run, engine() as minimum, ThreadPoolExecutor(max_workers=6) as pool:
        bodies = fleet(run)
        for deck in report['decks']:
            for mode, item in deck['scenes'].items():
                if all(r['gap_m'] >= CLEARANCE for r in item['results'] if r['state']=='dock'):
                    continue
                file = DATA / deck['binding'][mode]
                if file not in traces:
                    traces[file] = scene(run, file, 1)
                offsets.extend(trial(minimum, pool, bodies, deck, mode, item, traces[file]))
    table('envelope.csv', offsets)
    (WORK / 'envelope.json').write_text(json.dumps(offsets, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
