"""Resolve engine sound cues using active DATA, estimate PCM cost and join measured loads."""
from collections import defaultdict
import csv
import json
import struct
from asf_preload import DATA, OUT, LOGS, sections, val

CUES = ('rumble_sound','character_start_sound','character_loop_sound','engine_kill_sound',
        'cruise_start_sound','cruise_loop_sound','cruise_stop_sound','cruise_disrupt_sound','cruise_backfire_sound')


def data_path(relative, ext):
    path = (DATA / relative).resolve()
    assert path.is_relative_to(DATA.resolve()) and path.suffix.lower() == ext
    return path


def wav_size(relative):
    path = data_path(relative, '.wav')
    if not path.is_file():
        return 0, None
    size = path.stat().st_size
    samples = channels = pcm = None
    with path.open('rb') as f:
        head = f.read(12)
        if head[:4] != b'RIFF' or head[8:] != b'WAVE':
            return size, None
        while f.tell()+8 <= size:
            tag, length = struct.unpack('<4sI',f.read(8))
            end = f.tell()+length
            if tag == b'fmt ' and length >= 16:
                codec, channels = struct.unpack('<HH',f.read(4))
                pcm = codec == 1
            if tag == b'fact' and length >= 4:
                samples = struct.unpack('<I',f.read(4))[0]
            if tag == b'data' and pcm:
                return size, length
            f.seek(end + (length & 1))
    return size, samples*channels*2 if samples and channels else None


def main():
    config = sections(DATA.parent / 'bin/Freelancer.ini')

    def entries(kind):
        for block in config:
            if block['section'] == 'data':
                for source in block['values'][kind]:
                    yield from sections(data_path(source, '.ini'))

    engines = {}
    soundfiles = defaultdict(set)
    loadouts = {}
    for item in entries('equipment'):
        if item['section'] == 'engine':
            cues = {k:val(item,k).lower() for k in CUES if val(item,k)}
            engines[val(item,'nickname').lower()] = cues
    for item in entries('sounds'):
        if item['section'] == 'sound' and val(item,'file'):
            soundfiles[val(item,'nickname').lower()].add(val(item,'file').lower())
    for item in entries('loadouts'):
        parts = [line.split(',')[0].strip().lower() for line in item['values'].get('equip',[])]
        loadouts[val(item,'nickname').lower()] = sorted(set(parts) & engines.keys())
    data = json.loads((OUT/'m12_preload_hints.json').read_text(encoding='utf8'))
    assets = json.loads((OUT/'asset_stalls.json').read_text(encoding='utf8'))

    def describe(names):
        cues = sorted({sound for name in names for sound in engines[name].values()})
        files = sorted({path for cue in cues for path in soundfiles[cue]})
        sizes = {path:wav_size(path) for path in files}
        report = dict(engines=len(names), cues=len(cues), files=len(files),
                      bytes=sum(s[0] for s in sizes.values()), estimated_pcm_bytes=sum(s[1] or 0 for s in sizes.values()),
                      unresolved=[c for c in cues if not soundfiles[c]],
                      ambiguous=[c for c in cues if len(soundfiles[c]) > 1],
                      unknown_size=[f for f,s in sizes.items() if not s[1]],
                      nicknames=cues, paths=files, logs={})
        for log, observed in assets.items():
            found = [s for s in observed['sounds'] if s['path'] in sizes]
            per_frame = defaultdict(list)
            decode = defaultdict(list)
            with (LOGS/log).open(encoding='utf8', errors='replace', newline='') as stream:
                for r in csv.DictReader(stream):
                    if r['category']=='sound_load' and r['resource'].lower() in sizes:
                        per_frame[r['frame']].append(r)
                    if r['category']=='sound_decode':
                        decode[r['thread'],r['frame']].append(r)
            frames = []
            for frame, rows in per_frame.items():
                cpu = sum(float(d['duration_ms']) for r in rows for d in decode[r['thread'],frame]
                          if float(r['start_ms']) <= float(d['start_ms']) and float(d['end_ms']) <= float(r['end_ms']))
                frames.append(dict(frame=frame, loads=len(rows), decode_ms=round(cpu,3),
                                   load_ms=round(sum(float(r['duration_ms']) for r in rows),3)))
            frames.sort(key=lambda f:-f['load_ms'])
            report['logs'][log] = dict(events=sum(s['events'] for s in found),
                frames=frames,
                slowest=max(found,key=lambda s:s['peak_ms'],default=None))
        return report

    report = {'all':describe(engines)}
    for system, scene in data['systems'].items():
        sets = {ship['loadout'].lower() for n in scene['possible_triggers'] for ship in data['triggers'][n].get('ships',[])}
        names = {engine for key in sets for engine in loadouts.get(key,[])}
        report[system] = describe(names)
        report[system]['by_loadout'] = {key:loadouts.get(key) for key in sorted(sets)}
    for group, row in report.items():
        print(group, row['engines'], row['cues'], row['files'], row['bytes'], row['estimated_pcm_bytes'],
              'unresolved', row['unresolved'][:6], 'ambiguous',len(row['ambiguous']),'no size',len(row['unknown_size']))
        print('without engine', [k for k,v in row.get('by_loadout',{}).items() if not v])
        for log,s in row['logs'].items():
            print(log, s['events'], s['frames'][:2])
    report['definitions'] = engines
    (OUT/'engine_sounds.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
