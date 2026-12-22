"""Author the static deck THNs. Only the ship's sound entity and events change."""
import json
import re
from assets import digest, read_binary, rooms
from capture import DATA, OUT

FOLDER = OUT / 'runtime/landing'
SOUND = 'engine_playership_rumble'
# Time in the scene (seconds), attenuation (dB). Leave a short quiet tail.
# Rise at approach, back off on the turn and fade out on touchdown.
BATTLESHIP_LAND = [(0, -50), (.6, -17), (4.5, -6), (8, -9), (12, -14), (13.5, -24), (14.3, -60)]
STATION_LAND = [(0, -50), (.7, -18), (4.8, -6), (8.5, -9), (12, -14), (13.8, -23), (14.7, -60)]
OUTPOST_LAND = [(0, -50), (.8, -16), (7.5, -6), (10, -10), (15, -13), (17.3, -22), (18.4, -60)]

# Launch has a quiet spool-up under the lift and a second swell on acceleration.
LEVELS = {
    'br_battleship_land': BATTLESHIP_LAND,
    'ku_battleship_land': BATTLESHIP_LAND,
    'li_battleship_land': [(0, -50), (1, -17), (10, -6), (14, -10), (19, -14), (21, -22), (22.5, -60)],
    'rh_battleship_land': [(0, -50), (1, -17), (10, -6), (14, -10), (18, -14), (20, -23), (21.5, -60)],
    'ku_station_land': STATION_LAND,
    'station_land': STATION_LAND,
    'outpost_land': OUTPOST_LAND,
    'rh_outpost_land': OUTPOST_LAND,
    'br_battleship_launch': [(0, -60), (1, -18), (3.4, -10), (6.2, -13), (9, -5), (11.4, -6), (13.6, -17), (14.55, -60)],
    'li_battleship_launch': [(0, -60), (1, -19), (4, -12), (11, -10), (15, -5), (17.5, -6), (19, -16), (19.9, -60)],
    'rh_battleship_launch': [(0, -60), (1, -19), (4, -12), (10, -10), (14, -5), (15.8, -6), (18.5, -16), (19.9, -60)],
    'station_launch': [(0, -60), (.9, -18), (3, -12), (7, -11), (11.6, -5), (13.5, -9), (14.3, -18), (14.9, -60)],
    'outpost_launch': [(0, -60), (.8, -18), (3.5, -12), (6, -10), (9.5, -5), (10.4, -7), (11.7, -17), (12.52, -60)],
}


def lua(value, field='', depth=0):
    # The binary reader keeps named Thorn constants as strings. Only these
    # specific fields are expressions in the original landing scripts.
    if isinstance(value, str):
        if field in ('type', 'flags', 'target_type', 'up', 'front', 'event_type'):
            assert re.fullmatch(r'[A-Z0-9_+]+', value), value
            return value.replace('+', ' + ')
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (float, int)):
        return str(value)
    if isinstance(value, list):
        entries = [lua(v, 'event_type' if field == 'event' and i == 1 else '', depth + 1)
                   for i, v in enumerate(value)]
    else:
        entries = [f'{k} = {lua(v, k, depth + 1)}' for k, v in reversed(value.items())]
    short = '{' + ', '.join(entries) + '}'
    if len(short) <= 95:
        return short
    tab = '\t' * depth
    return '{\n' + ',\n'.join(tab + '\t' + s for s in entries) + '\n' + tab + '}'


def audio_events(name, ship, levels):
    duration = round(levels[-1][0] + .04, 3)
    # Thorn captures the bound control's initial 0 dB. Prime the control
    # before START_SOUND so the first audible frame is already quiet.
    start = .06
    prime = dict(duration=.04, audioprops=dict(attenuation=levels[0][1]))
    attach = dict(duration=duration, target_type='HARDPOINT', target_part='HpEngine01',
                  flags='POSITION+ORIENTATION', offset=[0, 0, 0], up='Y_AXIS', front='NEG_Z_AXIS')
    events = [[0, 'ATTACH_ENTITY', [name, ship], attach],
              [0, 'START_AUDIO_PROP_ANIM', [name], prime],
              [start, 'START_SOUND', [name], dict(duration=round(duration - start, 3), flags='LOOP')]]
    for (time, _), (end, level) in zip(levels, levels[1:]):
        time = max(time, start)
        props = dict(duration=round(end - time, 3), audioprops=dict(attenuation=level))
        events.append([time, 'START_AUDIO_PROP_ANIM', [name], props])
    return events


def render(events):
    events.sort(key=lambda e: e[0])
    rows = [e[1] if isinstance(e[1], str) and e[1].startswith('{') else lua(e, 'event', 1)
            for e in events]
    return 'events = {\n\t' + ',\n\t'.join(rows) + '\n}\n'


def binary_scene(raw, levels):
    doc = read_binary(raw)
    entities = doc['entities']
    ship, = [e['entity_name'] for e in entities if e.get('template_name') == 'PlayerShip']
    sound, = [e for e in entities if e.get('template_name') == 'engine_playership']
    name = sound['entity_name']
    sound['template_name'] = SOUND
    sound['flags'] = 'SPATIAL'
    sound['audioprops']['attenuation'] = levels[0][1]
    events = []
    for event in doc['events']:
        if event[2][0] == name:
            assert event[1] in (3, 8, 15, 'START_SOUND', 'ATTACH_ENTITY', 'START_AUDIO_PROP_ANIM')
        else:
            events.append(event)
    events.extend(audio_events(name, ship, levels))
    props = ',\n\t'.join(lua(e, depth=1) for e in entities)
    return f'duration = {doc["duration"]}\n\nentities = {{\n\t{props}\n}}\n\n' + render(events)


def text_scene(raw, levels):
    # Both hand-edited outpost scripts use the same event indentation.
    header, body = raw.decode('cp1251').replace('\r\n', '\n').split('events={\n')
    assert header.count('template_name="engine_playership"') == 1
    assert header.count('attenuation=0,') == 1
    name = header.split('template_name="engine_playership"')[0].rsplit('entity_name="', 1)[1].split('"')[0]
    header = header.replace('template_name="engine_playership"', f'template_name="{SOUND}"')
    header = header.replace('attenuation=0,', f'attenuation={levels[0][1]},')
    rows = re.findall(r'^\t(\{\n.*?^\t\})', body, re.M | re.S)
    assert (',\n'.join('\t' + row for row in rows) + '\n}') == body.rstrip()
    events = []
    for row in rows:
        if f'"{name}"' in row:
            assert 'ATTACH_ENTITY' in row or 'START_SOUND' in row
        else:
            events.append((float(row.splitlines()[1].strip().rstrip(',')), row))
    assert len(rows) - len(events) == 2
    events.extend(audio_events(name, 'PlayerShip', levels))
    return header + render(events)


def main():
    paths = sorted({DATA / room[key] for _, room in rooms() for key in ('land', 'launch')})
    assert {p.stem for p in paths} == LEVELS.keys()
    FOLDER.mkdir(parents=True, exist_ok=True)
    records = []
    for path in paths:
        raw = path.read_bytes()
        levels = LEVELS[path.stem]
        convert = binary_scene if raw.startswith(b'\x1bLua2') else text_scene
        source = convert(raw, levels)
        output = FOLDER / path.name
        output.write_bytes(source.replace('\n', '\r\n').encode('cp1251'))
        records.append(dict(path=str(path), source_sha256=digest(path), output=str(output),
                            sha256=digest(output), levels=levels))
    (FOLDER / 'manifest.json').write_text(json.dumps(records, indent=2), 'utf8')
    print(len(records), 'scenes prepared')


if __name__ == '__main__':
    main()
