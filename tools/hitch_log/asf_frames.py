"""Reproduce the two ASF session comparisons from existing hitch logs and the optional GPU sample."""
from collections import defaultdict
import csv
from math import ceil
import os
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/global_exclusion/shell/asf_hq/timing'
LOGS = Path(os.environ['LOCALAPPDATA']) / 'Freelancer-Decomp/Diagnostics'
RUNS = {
    '20261222_034445_23808': [(186,190.8), (310,360), (340,345), (345,350), (360,400),
                             (442,466), (482,489), (482,491), (537,554), (570.5,573.9), (642.5,649)],
    '20261222_035618_25948': [(12,14), (24,30), (32,38), (39,41), (42,44), (46,50)]
}


def read_frames(path):
    scenes = defaultdict(list)
    opaque = defaultdict(list)
    threads = set()
    dropped = 0
    with path.open(encoding='utf8', errors='replace', newline='') as f:
        for row in csv.DictReader(f):
            key = row['category'], row['resource']
            frame = int(row['frame'])
            interval = float(row['start_ms']), float(row['end_ms'])
            if key == ('render', 'scene submission'):
                threads.add(row['thread'])
                scenes[frame].append(interval)
            elif key == ('render_phase', 'opaque objects and asteroids'):
                threads.add(row['thread'])
                opaque[frame].append(interval)
            elif key[0] == 'diagnostic' and key[1].startswith('dropped_events='):
                dropped += int(key[1].split('=')[1])
    assert len(threads) == 1
    print(path.name, 'render TID', next(iter(threads)), 'dropped events', dropped)
    for n in sorted(scenes):
        # Nested loading scenes can share a frame number. Never bridge a missing frame.
        if len(scenes[n]) != 1 or len(scenes.get(n+1, [])) != 1:
            continue
        start, end = scenes[n][0]
        following = scenes[n+1][0][0]
        if not start < end <= following:
            continue
        row = dict(n=n, time=start/1000, dt=following-start, render=end-start, gap=following-end)
        if len(opaque[n]) == 1:
            left, right = opaque[n][0]
            assert start <= left < right <= end
            row.update(before=left-start, objects=right-left, after=end-right, remainder=row['dt']-(right-left))
        yield row


def window(frames, samples, a, b):
    selected = [r for r in frames if a <= r['time'] < b]
    assert selected and selected[-1]['n'] - selected[0]['n'] + 1 == len(selected), (a,b)
    complete = [r for r in selected if 'objects' in r]
    times = sorted(r['dt'] for r in selected)
    result = dict(start=a, end=b, frames=len(times), paired=len(complete),
                  fps=1000/mean(times), p95=times[ceil(.95*len(times))-1], maximum=times[-1])
    for key in ('dt','render','gap','before','objects','after','remainder'):
        values = [r[key] for r in selected if key in r]
        # Omitted events have a reporting threshold. Leave the entire split blank
        # on incomplete windows so denominators always match.
        result['avg_'+key] = mean(values) if len(values)==len(times) else None
        result['med_'+key] = median(values) if len(values)==len(times) else None
    local = [r for r in samples if a*1000 <= float(r['last_event_ms']) < b*1000]
    result['samples'] = len(local)
    result['thread'] = median(float(r['main_thread_percent']) for r in local) if local else None
    result['gpu'] = median(float(r['gpu_percent']) for r in local) if local else None
    return result


def chart(rows):
    # All columns are means over the same intervals. Hover or tab to inspect raw counts.
    bars = []
    for i, row in enumerate(rows):
        if row['paired'] == row['frames']:
            sections = [('before','#f8ca77'),('objects','#48c6c5'),('after','#9998fa'),('gap','#627995')]
        else:
            sections = [('render','#c8cfdb'),('gap','#627995')]
        x = 56 + 22*i
        y = 316
        rects = []
        for field,color in sections:
            height = row['avg_'+field] * 13
            y -= height
            rects.append(f'<rect x="{x}" y="{y:.2f}" width="19" height="{height:.2f}" fill="{color}"/>')
        bars.append(f'<g tabindex="0" role="button" aria-label="{row["start"]} с, {row["fps"]:.1f} FPS" data-index="{i}">'
                    f'<rect class="hit" x="{x-1}" y="12" width="22" height="304" fill="transparent"/>'
                    + ''.join(rects) + '</g>')
    grid = ''.join(f'<path d="M50 {316-v*13}h978"/><text x="39" y="{320-v*13}" text-anchor="end">{v}</text>'
                   for v in range(0,21,5))
    ticks = ''.join(f'<text x="{64+22*i}" y="341" text-anchor="middle">{r["start"]}</text>'
                    for i,r in enumerate(rows) if i%4==0)
    import json
    html = (Path(__file__).with_name('asf_frames.html')).read_text(encoding='utf8')
    return html.replace('@GRID@', grid+ticks).replace('@BARS@',''.join(bars)).replace('@DATA@',json.dumps(rows))


def main():
    with (OUT / 'live_23808_034954.csv').open(newline='') as f:
        live = [r for r in csv.DictReader(f) if r['last_event_ms']]
    results = []
    for session, windows in RUNS.items():
        pid = session.split('_')[-1]
        frames = list(read_frames(LOGS / f'hitches_{session}_0.csv'))
        samples = live if pid == '23808' else []
        for a,b in windows:
            result = window(frames, samples, a, b)
            results.append(dict(pid=pid, **result))
        if pid == '25948':
            timeline = [window(frames, [], t, t+1) for t in range(12,56)]
            (OUT / 'frames.html').write_text(chart(timeline), encoding='utf8')
    with (OUT / 'frames.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=results[0])
        writer.writeheader()
        for row in results:
            writer.writerow({k:round(v,5) if isinstance(v,float) else v for k,v in row.items()})


if __name__ == '__main__':
    main()
