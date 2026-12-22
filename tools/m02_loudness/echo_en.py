"""Measure the mission radio recordings in king.utf and the English echo WAV files."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import re
import statistics
import struct
import subprocess
import math

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
RETAIL = Path('D:/Games/Freelancer_original/DATA/AUDIO')
AUDIO = GAME / 'DATA/AUDIO'
ENGLISH = AUDIO / 'MOD_ENG'
RUSSIAN = AUDIO / 'MOD'
TOPIC = ROOT / 'out/localization/npc_voices'
OUT = TOPIC / 'echo_en'
FFMPEG = 'C:/ffmpeg/bin/ffmpeg.exe'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_king():
    data = (RETAIL / 'king.utf').read_bytes()
    nodes, size, _, width, names, _, _, offset = struct.unpack_from('<8I', data, 8)
    assert data[:4] == b'UTF ' and width == 44
    bank = {}
    for pos in range(nodes, nodes + size, width):
        _, name, flags, _, start, _, used = struct.unpack_from('<7I', data, pos)
        if flags & 128:
            key = data[names + name:data.index(0, names + name)].decode().lower()
            bank[key] = data[offset + start:offset + start + used]

    levels = {}
    for path in sorted(AUDIO.glob('voices_mission*.ini')):
        ini = path.read_text('utf-8-sig')
        for msg, level in re.findall(r'msg\s*=\s*(dx_\S+_king)\s+attenuation\s*=\s*(-?\d+)', ini, re.I):
            levels[msg.lower()] = int(level)
    with (TOPIC / 'vanilla_campaign.csv').open(encoding='utf-8-sig') as handle:
        for row in csv.DictReader(handle, delimiter=';'):
            if row['voice'] != 'king' or not row['call'] or row['group'] != 'mission':
                continue
            name = row['msg']
            wav = bank[row['UTF_id'].lower()]
            pos = wav.index(b'data') + 8
            payload = wav[pos:pos + struct.unpack_from('<I', wav, pos - 4)[0]]
            assert digest(payload) == row['audio_sha256']
            yield name, levels[name], wav


def list_echo(russian=False):
    language = 'ru' if russian else 'en'
    base = RUSSIAN if russian else ENGLISH
    ini = (AUDIO / f'voices_echo_{language}.ini').read_text('utf-8-sig')
    entries = {}
    pattern = rf'msg\s*=\s*(\S+)\s+attenuation\s*=\s*(-?\d+)\s+file\s*=\s*Audio\\{base.name}\\(\S+)'
    for msg, level, relative in re.findall(pattern, ini, re.I):
        path = Path(relative)
        name = path.as_posix().lower()
        if not re.fullmatch(r'echo_m\d\d(?:_female|_player)?/dx_m\d\d_\w+\.wav', name):
            raise ValueError(name)
        assert path.stem.lower() == msg.lower() and name not in entries
        assert int(level) == (0 if msg.lower().endswith('_nn') else -8)
        entries[name] = int(level)
    if len(entries) != len(re.findall(r'^\s*\[Sound\]', ini, re.I | re.M)):
        raise ValueError('Unrecognized echo sound entry')
    on_disk = set()
    for folder in base.glob('echo_*'):
        if folder.is_symlink() or folder.is_junction() or folder.resolve() != folder:
            raise ValueError(folder)
        for file in folder.glob('*.wav'):
            if file.is_symlink() or file.resolve() != file or file.stat().st_nlink != 1:
                raise ValueError(file)
            on_disk.add(file.relative_to(base).as_posix())
    if not set(entries).issubset({n.lower() for n in on_disk}):
        raise ValueError('Missing echo WAV')
    if not russian and len(on_disk) != len(entries):
        raise ValueError('Unregistered English echo WAV')
    # Older Russian takes without a voice entry are verified but never processed.
    return {n: entries.get(n.lower()) for n in sorted(on_disk)}


def measure(data):
    proc = subprocess.run([FFMPEG, '-nostdin', '-nostats', '-hide_banner', '-threads', '1',
                           '-i', 'pipe:0', '-af', 'loudnorm=I=-20:TP=-1.5:LRA=50:print_format=json',
                           '-f', 'null', '-'], input=data, capture_output=True, check=True)
    stats = json.loads(re.findall(rb'\{[^{}]*\}', proc.stderr)[-1])
    return [float(stats[key]) for key in ('input_i', 'input_tp', 'input_lra')]


def analyze(item):
    name, level, raw = item
    if raw is None:
        raw = (ENGLISH / name).read_bytes()
        assert raw[50:54] == b'data' and raw[-12:-8] == b'fact'
        assert struct.unpack_from('<I', raw, 54)[0] == len(raw) - 70
    result = dict(name=name, attenuation=level, sha256=digest(raw))
    if not name.endswith('_nn.wav'):
        values = measure(raw)
        result['lufs'], result['peak'], result['lra'] = [v if math.isfinite(v) else None for v in values]
    return result


def survey():
    OUT.mkdir(exist_ok=True)
    refs = list(read_king())
    tasks = refs + [(name, level, None) for name, level in list_echo().items()]
    print('Reference and echo files', len(refs), len(tasks) - len(refs), flush=True)
    rows = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(analyze, tasks):
            rows.append(result)
            if len(rows) % 200 == 0:
                print(len(rows), flush=True)
    data = dict(king=rows[:len(refs)], echo=rows[len(refs):])
    (OUT / 'before.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    for key, group in data.items():
        valid = [r for r in group if r.get('lufs') is not None]
        print(key, len(valid), 'median LUFS', statistics.median(r['lufs'] for r in valid),
              'after attenuation', statistics.median(r['lufs'] + r['attenuation'] for r in valid),
              'dBTP', statistics.median(r['peak'] for r in valid))


if __name__ == '__main__':
    survey()
