"""Author the static interior launches from the original sound-enabled scenes."""
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
import types

import numpy as np
from assets import digest, read_binary, rooms
from capture import DATA, OUT
from rumble import FOLDER as ORIGINALS, SOUND, audio_events, lua, render

WORK = OUT / 'launch/trim'
PYTHONLANCER = DATA.parent / 'Assets/Pythonlancer'
LANDING = Path('Scripts/LANDING')

# Cut at the scene clock. Keep all motion keys on their original clock so the
# last metres are omitted instead of making the ship reach the same wall faster.
CUT = {
    'ku_battleship_deck': 12.95,
    'li_battleship_deck': 18.4,
    'rh_battleship_deck': 18.15,
}
RUMBLE = {
    'ku_battleship_launch': [(0, -60), (1, -18), (3.4, -10), (6.2, -13), (9, -5),
                             (11.4, -6), (12, -17), (12.82, -60)],
    'li_battleship_launch': [(0, -60), (1, -19), (4, -12), (11, -10), (15, -5),
                             (16.9, -6), (17.45, -16), (18.27, -60)],
    'rh_battleship_launch': [(0, -60), (1, -19), (4, -12), (10, -10), (14, -5),
                             (15.8, -6), (17.2, -16), (18.02, -60)],
}

# Outposts with the same pad and exit can use the same camera and flight.
LAUNCH = {
    'br_battleship_deck': 'br_battleship_launch',
    'ku_battleship_deck': 'ku_battleship_launch',
    'li_battleship_deck': 'li_battleship_launch',
    'rh_battleship_deck': 'rh_battleship_launch',
    'br_barbican_station_deck': 'br_station_launch',
    'ku_harajuku_station_deck': 'ku_station_launch',
    'li_colorado_station_deck': 'station_launch',
    'rh_starke_station_deck': 'rh_station_launch',
    'br_outpost_deck': 'br_outpost_launch',
    'rh_outpost_deck': 'br_outpost_launch',
    'li_outpost_deck': 'outpost_launch',
    'ku_outpost_deck': 'outpost_launch',
}


def data_folder(root):
    sys.modules['settings'] = types.ModuleType('settings')
    spec = importlib.util.spec_from_file_location('data_folder', PYTHONLANCER / 'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DataFolder(root=root)


def pad(room):
    scene = read_binary((DATA / room['set_script']).read_bytes())
    marker, = [e for e in scene['entities'] if e['entity_name'].lower() == 'x/shipcentre/01']
    return marker['spatialprops']


def flight(deck):
    # Height of HpMount, start of turn, start of acceleration, final heading,
    # destination. Each shot gives start/end, half-FOV and an optional fixed aim.
    if deck == 'br_battleship_deck':
        return 3.2, 1.65, 6.35, 0, [0, 3.2, -64], [
            ([-8, 13, 21], [-17, 10, 15], 32, None),
            ([-17, 7, 5], [-12, 10, -13], 32, None),
        ]
    if deck == 'ku_battleship_deck':
        return 3.6, 1.55, 6.15, 0, [0, -3.53, -56], [
            ([8, 12, 19], [14, 9, 12], 33, None),
            ([-16, 11, -6], [-10, 12, -26], 34, None),
        ]
    if deck == 'li_battleship_deck':
        return 4.9, 2.4, 9.5, -90, [56, 4.9, 0], [
            ([-16, 7, -18], [-10, 11, -22], 29, None),
            ([-13, 21, -11], [10, 8, -16], 30, None),
        ]
    if deck == 'rh_battleship_deck':
        return 4, 1.9, 9.1, 90, [-52, 4, 0], [
            ([11, 12, -17], [9, 14, -18], 30, None),
            ([12, 16, 14], [-9, 17, 14], 30, None),
        ]
    if 'station' in deck:
        return 4, .95, 6, 0, [0, 4, -49], [
            ([18, 9, 12], [13, 14, 15], 34, None),
            ([-7, 14, -43], [-4, 15, -45], 35, [0, 6, -28]),
        ]
    assert 'outpost' in deck
    return 5.8, 1.05, 6.15, 90, [-44, 5.8, 0], [
        ([-12, 12, 17], [-17, 11, 13], 33, None),
        ([-31, 14, 8], [-35, 15, 9], 32, [-18, 7, 0]),
    ]


def facing(position, aim):
    back = np.subtract(position, aim).astype(float)
    back /= np.linalg.norm(back)
    right = np.cross([0, 1, 0], back)
    right /= np.linalg.norm(right)
    return np.round([right, np.cross(back, right), back], 7).tolist()


EASE = dict(points=[[0, 0, 0, 0], [1, 1, 0, 0]], CLSID='FreeFormPCurve')
ACCELERATE = dict(points=[[0, 0, 0, 0], [.55, .375, 1.25, 1.25], [1, 1, 1.5, 0]],
                  CLSID='FreeFormPCurve')


def spatial(name, start, end, props, curve=EASE):
    return [start, 'START_SPATIAL_PROP_ANIM', [name],
            dict(pcurve_period=-1, param_curve=curve, spatialprops=props, duration=round(end - start, 3))]


def motion(deck, ship, pose, end, entities, events):
    height, turn, run, yaw, dest, _ = flight(deck)
    start = [0, height, pose['pos'][2]]
    half = math.radians(yaw) / 2
    rotation = [round(math.cos(half), 8), 0, round(math.sin(half), 8), 0]
    events.append(spatial(ship, 0, round(run - .1, 3), dict(pos=start)))
    events.append(spatial(ship, turn, round(run + .4, 3), dict(q_orient=rotation)))
    if deck != 'ku_battleship_deck':
        events.append(spatial(ship, run, end, dict(pos=dest), ACCELERATE))
        return

    # The last level section is followed by a descending tunnel (dy/dz ~ .31).
    # Arc-length interpolation keeps the acceleration continuous through the bend.
    points = [start, [0, height, -8], [0, height, -16], [0, height, -22]]
    for z in range(-24, -43, -2):
        # Integrate a smooth change of gradient over 14 m around the sill.
        u = min(1, max(0, (-z - 26) / 14))
        drop = .31 * (14 * (u**3 - .5 * u**4) + max(0, -z - 40))
        points.append([0, round(height - drop, 5), z])
    points.extend([[0, -1.05, -48], dest])
    path_data = 'OPEN, ' + ''.join('{%s,%s,%s}, {1,0,0,0}, ' % tuple(point) for point in points)
    path = dict(pathprops=dict(path_data=path_data, path_type='CV_CROrientationSplinePath'),
                spatialprops=dict(orient=np.eye(3).tolist(), pos=[0, 0, 0]),
                template_name='', type='MOTION_PATH', entity_name='Path_Descent')
    entities.append(lua(path, depth=1))
    events.append([run, 'START_PATH_ANIMATION', [ship, 'Path_Descent'],
                   dict(pcurve_period=-1, param_curve=ACCELERATE, flags='POSITION', front='NEG_Z_AXIS',
                        up='Y_AXIS', offset=[0, 0, 0], stop_percent=1, start_percent=0,
                        duration=round(end - run, 3))])
    pitch = -math.atan(.31) / 2
    down = [round(math.cos(pitch), 8), round(math.sin(pitch), 8), 0, 0]
    events.append(spatial(ship, 11.45, 13, dict(q_orient=down)))


def cameras(deck, ship, pose, end, cuts, entities, events):
    shots = flight(deck)[-1]
    assert len(shots) == len(cuts) == 2
    for i, (start, name) in enumerate(cuts):
        finish = cuts[1][0] if i == 0 else end
        a, b, fov, aim = shots[i]
        target = aim if aim else np.add(pose['pos'], [0, 3.5, 0])
        camera = dict(cameraprops=dict(farplane=100000, nearplane=.1, hvaspect=1.85, fovh=fov),
                      spatialprops=dict(orient=facing(a, target), pos=a),
                      template_name='', type='CAMERA', entity_name=name)
        entities.append(lua(camera, depth=1))
        events.append(spatial(name, start, finish, dict(pos=b)))
        if aim:
            marker = dict(spatialprops=dict(orient=np.eye(3).tolist(), pos=aim),
                          template_name='', type='MARKER', entity_name='Marker_Flyby')
            entities.append(lua(marker, depth=1))
            focus = 'Marker_Flyby'
            offset = [0, 0, 0]
        else:
            focus = ship
            offset = [0, 3.5, 0]
        events.append([start, 'ATTACH_ENTITY', [name, focus],
                       dict(front='NEG_Z_AXIS', up='Y_AXIS', flags='LOOK_AT', offset=offset,
                            target_type='ROOT', duration=round(finish - start, 3))])


def source_name(deck):
    if 'station' in deck:
        return 'station_launch'
    if 'outpost' in deck:
        return 'outpost_launch'
    return 'br_battleship_launch' if deck == 'ku_battleship_deck' else LAUNCH[deck]


def rows(block):
    body = block.split('{\n', 1)[1].rstrip()[:-1].rstrip()
    entries = body.lstrip('\t').split(',\n\t{')
    return entries[:1] + ['{' + row for row in entries[1:]]


def author(deck, room):
    original = ORIGINALS / (source_name(deck) + '.thn')
    body = original.read_text('cp1251')
    header, content = re.split(r'\bevents\s*=', body)
    end = float(header.splitlines()[0].split('=')[1])
    pose = pad(room)
    entities = []
    events = []
    cuts = []
    for row in rows(header):
        name = re.search(r'entity_name\s*=\s*"([^"]+)"', row)[1]
        kind = re.search(r'\btype\s*=\s*(\w+)', row)[1]
        if kind == 'SOUND' and SOUND in row:
            engine = name
        if kind == 'COMPOUND':
            assert re.search(r'template_name\s*=\s*"PlayerShip"', row)
            ship = name
            row = lua(dict(userprops=dict(category='Spaceship'), spatialprops=pose,
                           flags='LIT_DYNAMIC', usr_flg=0, srt_grp=0, lt_grp=3,
                           template_name='PlayerShip', type='COMPOUND', entity_name=ship), depth=1)
        elif kind in ('CAMERA', 'MOTION_PATH', 'MARKER'):
            if name not in ('Camera_0', 'X/Shipcentre/01') and not name.startswith('Char_'):
                continue
        entities.append(row)

    for row in rows(content):
        item = re.match(r'\{\s*([\d.]+),\s*([A-Z_0-9]+),\s*\{\s*"([^"]+)"', row)
        time, kind, name = float(item[1]), item[2], item[3]
        if deck in CUT and name == engine:
            continue
        if kind in ('START_PATH_ANIMATION', 'START_SPATIAL_PROP_ANIM'):
            continue
        if kind == 'ATTACH_ENTITY' and name == ship:
            continue
        if kind == 'SET_CAMERA':
            cuts.append((time, re.findall(r'"([^"]+)"', row)[1]))
        events.append((time, row))
    motion(deck, ship, pose, end, entities, events)
    cameras(deck, ship, pose, end, cuts, entities, events)
    if deck in CUT:
        end = CUT[deck]
        events.extend(audio_events(engine, ship, RUMBLE[LAUNCH[deck]]))
    text = f'duration = {end}\n\nentities = {{\n\t' + ',\n\t'.join(entities) + '\n}\n\n'
    return (text + render(events)).replace('\n', '\r\n').encode('cp1251')


def main():
    staging = data_folder(WORK)
    records = {}
    for model, room in rooms():
        deck = model.stem
        path = LANDING / (LAUNCH[deck] + '.thn')
        content = author(deck, room)
        if path.name in records:
            assert staging.data_path(path).read_bytes() == content
            records[path.name]['decks'].append(deck)
            continue
        output = staging.sync_data_file(path, content)
        source = ORIGINALS / (source_name(deck) + '.thn')
        records[path.name] = dict(decks=[deck], original=source.name, original_sha256=digest(source),
                                  output=str(output), sha256=digest(output))
    assert set(LAUNCH) == {deck for item in records.values() for deck in item['decks']}
    (WORK / 'manifest.json').write_text(json.dumps(records, indent=2), 'utf8')
    print(len(records), 'static launch scenes')


if __name__ == '__main__':
    main()
