"""Check BHF20 against both Pythonlancer registries without writing game data."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

import rh_freighter_final_pythonlancer as shared

PY = shared.PY
OUT = shared.ROOT / 'out/ship_design/bh_family/freighter/bh_pir_freighter'
CHECK = OUT / 'archetype'
STAGE = CHECK / 'pythonlancer'
NAME = 'bh_pir_freighter'
NICK = 'bh_freighter_pir'
REL = shared.TPL + NAME + '.ini'
HULL = 'ships\\bounty_hunter\\' + NAME + '\\'
LIBRARY = 'ships\\liberty\\li_pir_playerships.mat'


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def hashes(content):
    return {key: shared.sha(block.strip().encode('utf8'))
            for key, block in shared.blocks(content).items()}


def check_assets(content, assets):
    ship = shared.blocks(content)[NICK]
    assert HULL + NAME + '.cmp' in ship and LIBRARY in ship
    assert 'LODranges = 0, 250, 750, 10000' in ship
    assert ship.count('[CollisionGroup]') == 4 and 'group_dmg_' not in ship
    assert 'bay_door_anim = Sc_open baydoor' in ship
    for name in assets:
        if name.endswith(('.cmp', '.3db')):
            assert content.count('DA_archetype = ' + HULL + name + '\n') == 1
    manifest = read(OUT / 'manifest.json')
    for owner, receiver in manifest['receivers'].items():
        collision, = [g for g in ship.split('[CollisionGroup]') if 'obj = ' + owner + '\n' in g]
        assert 'dmg_hp = ' + receiver + '\n' in collision
        stem = Path(manifest['caps'][owner]['path']).stem
        assert 'dmg_obj = ' + stem + '_cap\n' in collision and 'separable = true' in collision
        simple, = [s for s in re.split(r'(?m)(?=^\[)', content) if 'nickname = ' + stem + '_cap\n' in s]
        assert simple.startswith('[Simple]') and 'DA_archetype = ' + HULL + stem + '.3db\n' in simple
        assert LIBRARY in simple and 'LODranges = 0, 250, 750, 10000' in simple


def review(mode):
    staged = mode == 'review'
    sys.path.insert(0, str(PY))
    if staged:
        shared.STAGE = STAGE
        sys.meta_path.insert(0, shared.Overlay())
    from difficulty import NormalDifficulty
    from managers.ids import IDsManager
    from managers.jinja_manager import JinjaTemplateManager
    from managers.misc_equip import MiscEquipManager
    from managers.shiparch import ShiparchManager, ShiparchManagerV2
    from tools.data_folder import DataFolder
    from jinja2 import ChoiceLoader, FileSystemLoader

    def blocked(*args, **kwargs):
        raise AssertionError('No DATA writes in a model review')

    DataFolder.sync_data_file = blocked
    core = SimpleNamespace(write=False, build_folder=None, difficulty=NormalDifficulty)
    core.ids = IDsManager(core)
    core.tpl_manager = JinjaTemplateManager()
    paths = ([STAGE / 'templates'] if staged else []) + [PY / 'templates']
    core.tpl_manager.environment.loader = ChoiceLoader([FileSystemLoader(str(p)) for p in paths])
    core.misc_equip = MiscEquipManager(core)
    with redirect_stdout(StringIO()):
        core.shiparch = ShiparchManager(core)
    legacy = core.shiparch.get_shiparch_content()
    goods = core.shiparch.get_ship_goods()
    baseline = CHECK / 'legacy_hashes.json'
    if mode == 'baseline':
        assert not baseline.exists() and NICK not in legacy
        baseline.write_text(json.dumps(dict(ships=hashes(legacy), goods=shared.sha(goods.strip().encode()))))
        return

    from world.ship import PirateBountyFreighter, PirateRhino, Rhino
    sources = STAGE if staged else PY
    assert Path(sys.modules['world.ship'].__file__).resolve() == (sources / 'world/ship.py').resolve()
    assert Path(sys.modules['managers.shiparch'].__file__).resolve() == (sources / 'managers/shiparch.py').resolve()
    source_hashes = {key: shared.sha((sources / key).read_bytes()) for key in read(CHECK / 'changes.json')}
    core.shiparch_v2 = ShiparchManagerV2(core)
    content = core.shiparch_v2.get_shiparch_content()
    assert PirateRhino.SHIPARCH_TEMPLATE is None and not issubclass(PirateBountyFreighter, Rhino)
    assert PirateBountyFreighter.get_archetype() == NICK
    assert PirateBountyFreighter.SHIPARCH_TEMPLATE == NAME
    assert PirateBountyFreighter.TEMPLATE_CODE == 'bhfr'
    directory = PY / 'assets/ships/BOUNTY_HUNTER' / NAME
    assets = {p.name: shared.sha(p.read_bytes()) for p in directory.iterdir() if p.is_file()}
    assert len(assets) == 10 and assets == read(OUT / 'validation.json')['files']
    old = read(baseline)
    old_goods, bh_goods = goods.split('[Good]\nnickname = ' + NICK + '_hull\n')
    assert shared.sha(old_goods.strip().encode()) == old['goods']
    assert 'ship = ' + NICK + '\n' in bh_goods and 'nickname = ' + NICK + '_package\n' in bh_goods
    assert 'hull = ' + NICK + '_hull\n' in bh_goods
    assert 'HpContrail06' in bh_goods and 'HpRunningLight07' in bh_goods
    assert 'launch_extend' in bh_goods
    hardpoints = {hp['name'].lower() for hp in read(OUT / 'controls.json')['hardpoints']}
    assert len(hardpoints) == 63
    unchanged = {}
    for version, manager, rendered, before in [
        ('legacy', core.shiparch, legacy, old['ships']),
        ('main', core.shiparch_v2, content, read(OUT / 'baseline_hashes.json')),
    ]:
        ship = manager.get_ship_by_class(PirateBountyFreighter)
        assert ship is manager.get_ship_by_archetype(NICK)
        assert len(manager.ships_db) == len(manager.ships)
        assert rendered.count('nickname = ' + NICK + '\n') == 1
        check_assets(rendered, assets)
        after = hashes(rendered)
        after.pop(NICK)
        assert after == before, [key for key in after.keys() | before.keys() if after.get(key) != before.get(key)]
        unchanged[version] = len(after)
        loadout = ship.get_loadout_template()
        assert 'HpContrail06' in loadout and 'HpRunningLight07' in loadout
        points = re.findall(r'\bHp\w+', bh_goods + loadout)
        missing = {p for p in points if p.lower() not in hardpoints}
        assert not missing, missing
    rhino = shared.blocks(content)['li_freighter_pir']
    assert r'ships\liberty\li_pir_freighter\li_pir_freighter.cmp' in rhino and NAME not in rhino
    assert 'li_port_sidepanel_lod1' in rhino
    ids = core.ids.ship
    assert len({item.id for item in ids.ids}) == len(ids.ids)
    assert ship.RU_NAME.get_ru() in ids.compile_ru() and ship.RU_NAME.get_en() in ids.compile_en()
    summary = dict(archetype=NICK, ship_class=type(ship).__name__, template=REL, unchanged=unchanged,
                   hull=ship.get_hull_nickname(), package=ship.get_package_nickname(),
                   ids_name=ship.get_ids_name(), groups=4, contrails=ship.CONTRAILS_COUNT,
                   assets=str(directory), files=assets, source_hashes=source_hashes,
                   installed=False, source_published=not staged)
    report = CHECK / ('review.json' if staged else 'source_check.json')
    report.write_text(json.dumps(summary, indent=2), encoding='utf8')
    print(NICK, 'OK', unchanged, 'unchanged, 10 model files, 4 damage groups, ID', ship.get_ids_name())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['baseline', 'review', 'published'], default='published', nargs='?')
    review(parser.parse_args().mode)
