"""Prepare independent player transport assets and static templates. No live DATA writes."""
import copy
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
PYTHONLANCER = GAME / 'Assets/Pythonlancer'
OUT = ROOT / 'out/cargo_loading/transports'
sys.path.insert(0, str(ROOT / 'tools/train_consist'))
import prepare as model

u = model.u
child = model.sur.child
string = model.sur.string
VARIANTS = [('ge_transport', 'transport_small', 2), ('ge_large_transport', 'transport_large', 4)]


def walk(node):
    yield node
    for part in node.children:
        yield from walk(part)


def salt_model(root):
    salt = secrets.token_hex(6)
    mapping = {}
    for index, node in enumerate(child(root, 'VMeshLibrary').children):
        new = f'cargo_transport_{index}_{salt}.vms'
        mapping[node.name] = new
        node.name = new
    crc = {u.crc(old): u.crc(new) for old, new in mapping.items()}
    for node in walk(root):
        if node.name.lower() in ('vmeshref', 'vwiredata'):
            data = bytearray(node.blob)
            old = struct.unpack_from('<I', data, 4)[0]
            struct.pack_into('<I', data, 4, crc[old])
            node.blob = bytes(data)
    for entry in child(root, 'Cmpnd').children:
        file = child(entry, 'File name')
        if file is None:
            continue
        old = string(file)
        semantic = string(child(entry, 'Object name'))
        new = f'ct_{semantic}_{salt}.3db'
        assert len(new) < 64
        child(root, old).name = new
        file.blob = new.encode() + b'\0'
        mapping[old] = new
    return salt, mapping


def original_ship(text, nickname):
    for block in re.split(r'(?m)(?=^\[Ship\])', text):
        if re.search(r'(?m)^nickname = '+re.escape(nickname)+r'\s*$', block):
            return block.strip()
    raise ValueError('Missing source archetype: '+nickname)


def set_value(text, key, value):
    line = f'{key} = {value}'
    pattern = r'(?m)^'+re.escape(key)+r'\s*=.*$'
    return re.sub(pattern, lambda _: line, text) if re.search(pattern, text) else text+'\n'+line


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = OUT / 'DATA/SHIPS/UTILITY/CARGO_TRANSPORTS'
    assets.mkdir(parents=True, exist_ok=True)
    templates = OUT / 'pythonlancer/templates/hardcoded_inis'
    (templates / 'shiparch/playerships').mkdir(parents=True, exist_ok=True)
    source_ini = PYTHONLANCER / 'templates/hardcoded_inis/shiparch/shiparch2.ini'
    source_text = source_ini.read_text(encoding='utf-8')
    reference = GAME / 'DATA/SHIPS/UTILITY/FREIGHT_TRAIN/train_boarding.cmp'
    reference_root = u.read_tree(reference.read_bytes())[1][0]
    dock = {n.name: n for n in walk(reference_root) if n.name in
            ('HpDockMountA', 'HpDockPointA01', 'HpDockPointA02', 'HpDockCamA')}
    assert len(dock) == 4
    origin = struct.unpack('<3f', child(dock['HpDockMountA'], 'Position').blob)
    ships, solars, loadouts, records = [], [], [], []
    for nickname, folder, count in VARIANTS:
        source = GAME / 'DATA/SHIPS/UTILITY' / folder / (folder+'.cmp')
        sur = source.with_suffix('.sur')
        header, trees = u.read_tree(source.read_bytes())
        root = trees[0]
        original_hps = {n.name: u.write_tree(header, [copy.deepcopy(n)]) for n in walk(root)
                        if child(n, 'Position') is not None and child(n, 'Orientation') is not None}
        part = model.partnode(root, child(child(root, 'Cmpnd'), 'Root'))
        for name, point in dock.items():
            name = name.replace('A', 'D')
            position = struct.unpack('<3f', child(point, 'Position').blob)
            model.hp(part, name, tuple(p-o+d for p,o,d in zip(position,origin,(0,65,0))))
            made = child(child(child(part, 'Hardpoints'), 'Fixed'), name)
            child(made, 'Orientation').blob = child(point, 'Orientation').blob
        # No original geometry, hardpoint, rig or collision ownership changes.
        for node in walk(root):
            if node.name in original_hps:
                assert u.write_tree(header, [copy.deepcopy(node)]) == original_hps[node.name]
        salt, mapping = salt_model(root)
        output = assets / (nickname+'_player.cmp')
        output.write_bytes(u.write_tree(header, trees))
        output.with_suffix('.sur').write_bytes(sur.read_bytes())
        reopened = u.read_tree(output.read_bytes())[1][0]
        names = {n.name for n in walk(reopened)}
        assert all(f'HpCargo{i:02}' in names for i in range(1,count+1))
        assert all(n in names for n in ('HpDockMountD','HpDockPointD01','HpDockPointD02','HpDockCamD'))
        assert child(reopened, 'Material library') is None and child(reopened, 'Texture library') is None
        original = original_ship(source_text, nickname)
        body, *groups = re.split(r'(?m)(?=^\[CollisionGroup\])', original)
        player = nickname+'_player'
        relative = 'ships\\utility\\cargo_transports\\'+player+'.cmp'
        for key,value in [('nickname',player),('DA_archetype',relative),('type','TRANSPORT'),
                          ('extra_maneuvers','false'),('ship_class','2'),('strafe_force','60000'),
                          ('num_exhaust_nozzles','3'),
                          ('cockpit','cockpits\\rheinland\\r_gunboat.ini'),('camera_offset','40, 100'),
                          ('boarding_solar',nickname+'_boarding'),('boarding_loadout',player)]:
            body = set_value(body, key, value)
        # HpConnect sits on the container's top; native HpCargo clamps hold it
        # underneath the transport. Approach from below, along local -Y.
        mounts = '\n'.join(f'cargo_mount = HpCargo{i:02}, 0, -1, 0, 18' for i in range(1,count+1))
        ships.append(body.rstrip()+'\n'+mounts+'\n\n'+''.join(groups))
        def value(key):
            return re.search(r'(?m)^'+key+r'\s*=\s*(.*)$', body).group(1)
        materials = '\n'.join(line for line in body.splitlines() if line.startswith('material_library'))
        solar = f'''[Solar]
nickname = {nickname}_boarding
ids_name = {value('ids_name')}
ids_info = {value('ids_info')}
type = STATION
DA_archetype = {relative}
{materials}
LODranges = {value('LODranges')}
mass = {value('mass')}
hit_pts = {value('hit_pts')}
solar_radius = 180
phantom_physics = false
docking_sphere = berth, HpDockMountD, 5
boarding_ship = {player}
{mounts}

'''+''.join(groups)
        solars.append(solar)
        loadouts.append(f'''[Loadout]
nickname = {player}
archetype = {player}
equip = ge_t_engine_01
equip = infinite_power
equip = scanner01
equip = tractor01
equip = sfx_rumble_ut_large
''')
        records.append(dict(archetype=player, slots=count, source=str(source),
            source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            cmp=str(output), sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
            sur_sha256=hashlib.sha256(sur.read_bytes()).hexdigest(),
            export_salt=salt, resources=mapping, original_hardpoints_preserved=len(original_hps),
            added_hardpoints=['HpDockMountD','HpDockPointD01','HpDockPointD02','HpDockCamD']))
    # The test locomotive keeps the established independent wagon mechanism.
    train_source = PYTHONLANCER / 'templates/hardcoded_inis/shiparch/playerships/ge_train_yard.ini'
    train = original_ship(train_source.read_text(encoding='utf-8'), 'ge_train_loco_player')
    train = set_value(train, 'nickname', 'ge_train_test_player')
    train += '\nboarding_solar = ge_train_test_boarding\nboarding_loadout = ge_train_test_player\nboarding_trailer = ge_train_wagons\n'
    ships.append(train)
    loadouts.append('''[Loadout]
nickname = ge_train_test_player
archetype = ge_train_test_player
equip = ge_t_engine_01
equip = infinite_power
equip = scanner01
equip = tractor01
equip = sfx_rumble_ut_large
''')
    train_solar = (GAME / 'DATA/SOLAR/train_courier.ini').read_text().split('[Solar]')[1]
    train_solar = set_value('[Solar]'+train_solar, 'nickname', 'ge_train_test_boarding')
    train_solar = set_value(train_solar, 'hit_pts', '10500')
    solars.append(train_solar.rstrip()+'\nboarding_ship = ge_train_test_player\n')
    (templates/'shiparch/playerships/ge_cargo_transports.ini').write_text('\n\n'.join(ships)+'\n',encoding='utf-8')
    (templates/'cargo_transport_loadouts.ini').write_text('\n\n'.join(loadouts)+'\n',encoding='utf-8')
    solar_path = OUT / 'DATA/SOLAR/cargo_transports.ini'
    solar_path.parent.mkdir(parents=True,exist_ok=True)
    solar_path.write_text('\n\n'.join(solars)+'\n',encoding='utf-8')
    (OUT/'models.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    print('Prepared separate player transports: 2 and 4 cargo mounts. Live DATA untouched.')


if __name__ == '__main__':
    main()
