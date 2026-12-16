"""Read back the regular Stingray and check both Pythonlancer registries without syncing DATA."""
import argparse
import json
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import rh_freighter_final_pythonlancer as shared

sys.dont_write_bytecode = True
sys.modules['settings'] = ModuleType('settings')
PY = shared.PY
OUT = shared.ROOT / 'out/ship_design/bh_family/freighter/bh_freighter'
CHECK = OUT / 'integration'
STAGE = CHECK / 'pythonlancer'
NAME = 'bh_freighter'
PIRATE = 'bh_freighter_pir'
LIBRARY = r'ships\liberty\li_playerships.mat'
FOLDER = r'ships\bounty_hunter\bh_freighter' + '\\'


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def digest(text):
    return shared.sha(text.strip().encode('utf8'))


def file_hash(path):
    return shared.sha(path.read_bytes())


def check_ship(rendered, goods, manager, assets):
    from world.ship import BountyFreighter, PirateBountyFreighter

    regular = manager.get_ship_by_class(BountyFreighter)
    pirate = manager.get_ship_by_class(PirateBountyFreighter)
    assert regular is manager.get_ship_by_archetype(NAME)
    assert pirate is manager.get_ship_by_archetype(PIRATE)
    assert regular.get_ids_name() != pirate.get_ids_name()
    assert len(manager.ships_db) == len(manager.ships)
    assert regular.RU_NAME.get_ru() == 'Скат' and regular.RU_NAME.get_en() == 'Stingray'
    ship = shared.blocks(rendered)[NAME]
    assert 'DA_archetype = ' + FOLDER + NAME + '.cmp\n' in ship
    assert 'bay_door_anim = Sc_open baydoor' in ship and 'fx\\envmapbasic.mat' in ship
    assert 'pir_' not in ship and 'group_dmg_' not in ship
    assert ship.count('[CollisionGroup]') == 4
    manifest = read(OUT / 'manifest.json')
    sections = re.split(r'(?m)(?=^\[)', rendered)
    used = {NAME + '.cmp', NAME + '.sur'}
    for part, hp in manifest['receivers'].items():
        group, = [g for g in ship.split('[CollisionGroup]') if 'obj = ' + part + '\n' in g]
        assert 'separable = true' in group and 'dmg_hp = ' + hp + '\n' in group
        stem = Path(manifest['caps'][part]['path']).stem
        assert 'dmg_obj = ' + stem + '_cap\n' in group
        simple, = [s for s in sections if 'nickname = ' + stem + '_cap\n' in s]
        assert simple.startswith('[Simple]') and 'pir_' not in simple
        assert 'DA_archetype = ' + FOLDER + stem + '.3db\n' in simple
        for section in (ship, simple):
            assert 'material_library = ' + LIBRARY + '\n' in section
            assert 'LODranges = 0, 250, 750, 10000' in section
        used.update([stem + '.3db', stem + '.sur'])
    assert set(assets) == used
    assert goods.count('nickname = bh_freighter_hull\n') == 1
    assert 'ship = bh_freighter\n' in goods and 'hull = bh_freighter_hull\n' in goods
    assert goods.count('nickname = bh_freighter_package\n') == 1
    assert 'HpContrail06' in goods and 'HpRunningLight07' in goods and 'launch_extend' in goods
    hp_names = {hp['name'].lower() for hp in read(OUT / 'controls.json')['hardpoints']}
    points = re.findall(r'\bHp\w+', goods + regular.get_loadout_template())
    assert len(hp_names) == 63 and not {p for p in points if p.lower() not in hp_names}
    return dict(ids_name=regular.get_ids_name(), pirate_ids_name=pirate.get_ids_name(),
                ship=digest(ship), goods=digest(goods), groups=4)


def blocked(*args, **kwargs):
    raise AssertionError('The registry test cannot write to DATA')


def review(mode):
    staged = mode == 'review'
    sys.path.insert(0, str(PY))
    if staged:
        shared.STAGE = STAGE
        sys.meta_path.insert(0, shared.Overlay())
    from tools.data_folder import DataFolder
    DataFolder.sync_data_file = blocked
    from difficulty import NormalDifficulty
    from managers.ids import IDsManager
    from managers.jinja_manager import JinjaTemplateManager
    from managers.misc_equip import MiscEquipManager
    from managers.shiparch import ShiparchManager, ShiparchManagerV2
    from jinja2 import ChoiceLoader, FileSystemLoader

    core = SimpleNamespace(write=False, build_folder=None, difficulty=NormalDifficulty)
    core.ids = IDsManager(core)
    core.tpl_manager = JinjaTemplateManager()
    paths = ([STAGE / 'templates'] if staged else []) + [PY / 'templates']
    core.tpl_manager.environment.loader = ChoiceLoader([FileSystemLoader(str(p)) for p in paths])
    core.misc_equip = MiscEquipManager(core)
    core.shiparch = ShiparchManager(core)
    core.shiparch_v2 = ShiparchManagerV2(core)
    source = STAGE if staged else PY
    assert Path(sys.modules['world.ship'].__file__).resolve() == (source / 'world/ship.py').resolve()
    baseline = CHECK / 'baseline.json'
    previous = {}
    report = {}
    if mode != 'baseline':
        hashes = read(OUT / 'validation.json')['files']
        hashes.pop('bh_freighter_review_open.cmp')
        directory = OUT / 'assets' if staged else PY / 'assets/ships/bounty_hunter' / NAME
        assert {p.name: file_hash(p) for p in directory.iterdir()} == hashes
        for path, change in read(CHECK / 'changes.json').items():
            assert file_hash(source / path) == change['after']
    for version, manager in [('legacy', core.shiparch), ('v2', core.shiparch_v2)]:
        rendered = manager.get_shiparch_content()
        goods = manager.get_ship_goods()
        assert rendered.count('nickname = ' + PIRATE + '\n') == 1
        sections = re.split(r'(?m)(?=^\[)', rendered)
        if mode == 'baseline':
            assert NAME not in shared.blocks(rendered)
            original = sections
            old_goods = goods
        else:
            assert rendered.count('nickname = ' + NAME + '\n') == 1
            added = [i for i, s in enumerate(sections) if '\nnickname = bh_freighter\n' in s]
            index, = added
            assert sections[index].startswith('[Ship]')
            assert all(s.startswith('[CollisionGroup]') for s in sections[index+1:index+5])
            assert all(s.startswith('[Simple]') for s in sections[index+5:index+9])
            original = sections[:index] + sections[index+9:]
            first = goods.index('[Good]\nnickname = bh_freighter_hull\n')
            old_goods = goods[:first]
            report[version] = check_ship(rendered, goods[first:], manager, hashes)
        previous[version] = dict(sections=[digest(s) for s in original if s.strip()],
                                 goods=digest(old_goods), ships=len(shared.blocks(rendered)) - (mode != 'baseline'))
        print(version, previous[version]['ships'], 'prior ships,', len(previous[version]['sections']), 'sections')
    if mode == 'baseline':
        assert not baseline.exists()
        baseline.write_text(json.dumps(previous, indent=2), encoding='utf8')
        return
    assert previous == read(baseline), 'A previous section, resource ID or goods entry changed'
    ids = core.ids.ship
    assert len({item.id for item in ids.ids}) == len(ids.ids)
    assert 'Скат' in ids.compile_ru() and 'Stingray' in ids.compile_en()
    report['unchanged'] = {v: len(p['sections']) for v, p in previous.items()}
    report['files'] = hashes
    report['source_published'] = not staged
    (CHECK / (mode + '.json')).write_text(json.dumps(report, indent=2), encoding='utf8')
    print(mode, 'OK', report['v2'])


def damage(directory):
    import os
    import subprocess
    import numpy as np
    from bh_freighter_regular import REFIT, MAT, mesh, extract, native
    from bh_freighter_release import proto
    from bh_freighter_collision import sur_parts, read_hulls

    env = os.environ.copy()
    env['PATH'] = str(native.GAME / 'bin') + ';' + env['PATH']

    def run(*args):
        process = subprocess.run(args, cwd=native.CACHE, env=env, capture_output=True, timeout=30)
        assert process.returncode == 0, (args, process.stdout[-400:], process.stderr[-200:])
        return process.stdout.decode(errors='replace')

    report = read(OUT / 'manifest.json')
    validation = read(OUT / 'validation.json')
    assert validation['all_caps_closed'] and file_hash(MAT) == report['library_sha256']
    expected = validation['files']
    expected.pop('bh_freighter_review_open.cmp')
    assert {p.name: file_hash(p) for p in directory.iterdir()} == expected
    cmp = directory / 'bh_freighter.cmp'
    hardpoints = extract(cmp)['hardpoints']
    assert len(hardpoints) == 63
    nodes = mesh.read_tree(cmp.read_bytes())[1]
    flat = {key.lower(): node.blob for key, node in mesh.walk(nodes)}
    parents = {j['name']: j['parent'] for j in proto.full.constructs(flat)}
    for wing, panel in report['parents'].items():
        assert parents[wing] == panel
    surfaces = {}
    for path in directory.glob('*.sur'):
        native_check = run(native.ROOT / 'src/obj/train_sur_check/check.exe', path)
        assert 'PASS' in native_check
        hulls = {}
        for pid, chunks in sur_parts(path.read_bytes()):
            hulls[pid] = len(read_hulls(dict(chunks)[b'surf']))
            assert hulls[pid] > 0
        surfaces[path.name] = hulls
    assert surfaces['bh_freighter.sur'] == {p['crc']: p['hulls'] for p in report['sur']['parts']}
    assert set(surfaces['bh_freighter.sur']) == {mesh.crc(k) for k in ['Root', *report['receivers']]}
    original = read(REFIT / 'caps.json')
    receivers = {}
    for part, hp in report['receivers'].items():
        assert parents[part] == 'Root'
        point, = [p for p in hardpoints if p['name'] == hp]
        assert point['owner'] == 'Root' and point['kind'] == 'Fixed'
        frame = original[part]
        assert frame['dp'] == hp
        assert np.array_equal(point['values']['Position'], frame['origin'])
        assert np.array_equal(np.reshape(point['values']['Orientation'], (3, 3)), frame['rotation'])
        cap = report['caps'][part]
        path = directory / Path(cap['path']).name
        assert file_hash(path) == cap['sha256']
        assert file_hash(path.with_suffix('.sur')) == cap['sur_sha256']
        assert list(surfaces[path.with_suffix('.sur').name]) == [0]
        assert cap['material_groups']['Li_dmg'] == 3
        assert not any('pir_' in name for name in cap['material_groups'])
        tree = mesh.read_tree(path.read_bytes())[1]
        fixed = {k.split('/')[-1]: np.frombuffer(n.blob, '<f4') for k, n in mesh.walk(tree)
                 if '/Hardpoints/Fixed/DpConnect/' in k}
        assert np.array_equal(fixed['Position'], np.zeros(3))
        assert np.array_equal(fixed['Orientation'], np.eye(3).flatten())
        native_check = run(native.CACHE / 'check.exe', native.INI, path, 'review')
        assert 'HP Root dpconnect' in native_check
        receivers[part] = dict(receiver=hp, file=path.name, native_dpconnect=True,
                               frame_matches=True, lods=cap['counts'], materials=cap['material_groups'])
        print(part, hp, 'OK')
    assert len(receivers) == 4
    result = dict(directory=str(directory), parents=parents, surfaces=surfaces, receivers=receivers)
    name = 'damage.json' if directory == OUT / 'assets' else 'damage_data.json'
    (CHECK / name).write_text(json.dumps(result, indent=2), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['baseline', 'review', 'published', 'damage', 'damage-data'])
    mode = parser.parse_args().mode
    if mode == 'damage':
        damage(OUT / 'assets')
    elif mode == 'damage-data':
        damage(PY.parents[1] / 'DATA/SHIPS/BOUNTY_HUNTER/BH_FREIGHTER')
    else:
        review(mode)
