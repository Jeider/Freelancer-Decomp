"""Compare continuous M12 flight segments. Do not count unreported phases as zero."""
import argparse
from collections import defaultdict
import csv
from math import ceil
from statistics import mean

from asf_frames import LOGS, OUT, read_frames, window

# Only use continuous combat intervals. Loading and long pauses are separate.
BASELINE = '20261222_130330_19264'
SEGMENTS = {
    BASELINE: [('prom',20,30), ('prom',30,35), ('prom',35,40), ('prom',55,69),
               ('hq',90,100), ('hq',100,104), ('hq',105,109), ('hq',126,130)],
    '20261222_132511_26984': [('hq',30,34), ('hq',35,42), ('hq',37,39),
                              ('hq',45,49), ('hq',51,54)],
    '20261222_140249_592': [('hq',23,26), ('hq',28,36), ('hq',30,34)],
}


def read_phases(path):
    phases = defaultdict(lambda: defaultdict(list))
    details = defaultdict(list)
    with path.open(encoding='utf8', errors='replace', newline='') as stream:
        for row in csv.DictReader(stream):
            if row['category'] == 'render_phase' and row['resource']:
                phases[int(row['frame'])][row['resource']].append(
                    (float(row['start_ms']), float(row['end_ms'])))
            elif row['category'] in ('field_hull', 'capital_hull', 'effect_type', 'effect_pass', 'hud_phase'):
                details[int(row['frame'])].append(
                    (row['category'], row['resource'], float(row['duration_ms'])))
    return phases, details


def detail_rows(frames, details, scene, start, end):
    # Never add detail rows to the frame total. The radar includes its scan.
    # Target markers can run during scene submission before Win3DDrawAll.
    selected = [f['n'] for f in frames if start <= f['time'] < end]
    grouped = defaultdict(list)
    for frame in selected:
        for category, resource, ms in details.get(frame, ()):
            grouped[category, resource].append((frame, ms))
    for (category, resource), events in grouped.items():
        total = sum(ms for _, ms in events)
        yield dict(scene=scene, start=start, end=end, category=category, resource=resource,
                   frames=len(selected), frames_seen=len({n for n, _ in events}), events=len(events),
                   reported_ms=round(total, 5), lower_bound_ms_per_frame=round(total/len(selected), 5))


def measure(frames, phases, samples, scene, start, end):
    selected = [f for f in frames if start <= f['time'] < end]
    result = window(frames, samples, start, end)
    times = sorted(f['dt'] for f in selected)
    result['scene'] = scene
    result['p99'] = times[ceil(.99*len(times))-1]
    for fps in (60,120,130):
        budget = 1000/fps
        result[f'over_{fps}_pct'] = 100*mean(t > budget for t in times)
        result[f'excess_{fps}_ms'] = max(0, result['avg_dt']-budget)

    columns = defaultdict(list)
    for f in selected:
        p = phases[f['n']]
        for key, label in [('space draw queue','other_queues'), ('local mesh queue','local_mesh'),
                           ('space visual effects','effects'), ('space HUD','hud')]:
            if p[key]:
                columns[label].append(sum(b-a for a,b in p[key]))
        opaque, fx = p['opaque objects and asteroids'], p['space visual effects']
        if len(opaque)==len(fx)==1:
            stop = opaque[0][1]
            assert stop <= fx[0][0]
            columns['opaque_to_fx'].append(fx[0][0]-stop)
            for key in ('local mesh queue','space draw queue'):
                for left,right in p[key]:
                    assert opaque[0][0] <= left <= right <= stop
    for label in ('other_queues','local_mesh','effects','hud','opaque_to_fx'):
        values = columns[label]
        result[label+'_count'] = len(values)
        result[label+'_ms'] = mean(values) if len(values)==len(times) else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--session', default=BASELINE)
    parser.add_argument('--segment', nargs=3, action='append', metavar=('SCENE','START','END'))
    parser.add_argument('--live', help='Filename of the GPU/thread samples in the timing directory')
    args = parser.parse_args()
    if args.session not in SEGMENTS and not args.segment:
        parser.error('specify --segment SCENE START END for this session')
    path = LOGS/f'hitches_{args.session}_0.csv'
    frames = list(read_frames(path))
    phases, details = read_phases(path)
    samples = []
    if args.live:
        with (OUT/args.live).open(newline='') as stream:
            samples = [r for r in csv.DictReader(stream) if r['last_event_ms']]
    results = []
    breakdown = []
    for scene, a, b in args.segment or SEGMENTS[args.session]:
        row = measure(frames, phases, samples, scene, float(a), float(b))
        results.append(row)
        breakdown.extend(detail_rows(frames, details, scene, float(a), float(b)))
        print(f"{scene} {a}-{b}  {row['fps']:.1f} fps  {row['avg_dt']:.2f} ms  "
              f"p95 {row['p95']:.2f}  p99 {row['p99']:.2f}  over 16.67 ms {row['over_60_pct']:.1f}%")
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT/f'm12_{args.session}.csv').open('w',newline='',encoding='utf8') as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0])
        writer.writeheader()
        for row in results:
            writer.writerow({k:round(v,5) if isinstance(v,float) else v for k,v in row.items()})
    if breakdown:
        with (OUT/f'm12_{args.session}_details.csv').open('w', newline='', encoding='utf8') as stream:
            writer = csv.DictWriter(stream, fieldnames=breakdown[0])
            writer.writeheader()
            writer.writerows(breakdown)


if __name__ == '__main__':
    main()
