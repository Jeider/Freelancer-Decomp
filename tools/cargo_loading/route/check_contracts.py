"""Offline contract generation. Read only the published economy and selected pure source files."""
import ast
import json
from collections import Counter
from pathlib import Path
import re
import sys
import types
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/economy/contracts'
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DATA = SOURCE.parents[1] / 'DATA'
SNAPSHOT = DATA / 'MISSIONS/CargoRoute'
sys.modules['settings'] = types.ModuleType('settings')


def module(name, filename=None, names=()):
    obj = types.ModuleType(name)
    sys.modules[name] = obj
    if '.' in name:
        parent, attr = name.rsplit('.', 1)
        setattr(sys.modules[parent], attr, obj)
    if filename:
        tree = ast.parse(filename.read_text(encoding='utf-8-sig'))
        if names:
            tree.body = [node for node in tree.body if getattr(node, 'name', None) in names or
                         (isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') in names)]
        exec(compile(tree, str(filename), 'exec'), vars(obj))
    return obj


def modules(published):
    stage = SOURCE if published else OUT / 'source'
    new = SOURCE if published else Path(__file__).parent / 'pythonlancer'
    for name in ['managers', 'universe', 'universe.content', 'universe.content.main_objects', 'text']:
        module(name)
    strings = module('text.strings', SOURCE / 'text/strings.py')
    module('managers.courier_owners', SOURCE / 'managers/courier_owners.py', ['COURIER_EMPLOYERS', 'courier_employer'])
    util = module('managers.parking_commandants', SOURCE / 'managers/parking_commandants.py', ['parse', 'one'])
    module('universe.content.cargo_routes', stage / 'universe/content/cargo_routes.py')
    for name in ['text.cargo_briefs', 'text.cargo_stories', 'universe.content.cargo_operators',
                 'universe.content.cargo_markets', 'universe.content.cargo_contracts']:
        module(name, new / (name.replace('.', '/') + '.py'))
    return util, strings


def names(system):
    assert re.fullmatch('[a-z0-9_]+', system) and 'settings' not in system
    path = SOURCE / 'universe/systems' / (system + '.py')
    result = {}
    for cls in ast.parse(path.read_text(encoding='utf-8-sig')).body:
        if not isinstance(cls, ast.ClassDef):
            continue
        attrs = {item.targets[0].id: item.value for item in cls.body if isinstance(item, ast.Assign)
                 and isinstance(item.targets[0], ast.Name)}
        index = getattr(attrs.get('BASE_INDEX'), 'value', None)
        value = attrs.get('RU_NAME')
        if index and isinstance(value, ast.Call) and len(value.args) == 2:
            result[f'{system}_{index:02}'] = [ast.literal_eval(arg) for arg in value.args]
    return result


def snapshot(util, strings):
    from universe.content import main_objects
    from universe.content.cargo_markets import init_contract_markets
    terminals = json.loads((SNAPSHOT / 'terminals.json').read_text(encoding='utf-8-sig'))
    economy = json.loads((SNAPSHOT / 'commodities.json').read_text(encoding='utf-8-sig'))
    markets, sites = economy['markets'], economy['sites']
    systems = {}
    nodes = {}
    for kind, row in util.parse((DATA / 'UNIVERSE/universe.ini').read_bytes()):
        if kind != 'system':
            continue
        key = util.one(row, 'nickname').lower()
        system = types.SimpleNamespace(NAME=key, ALLOW_SYNC=True, IS_STORY=False, lawful_connections=[], objects=[])
        system.get_dockable_objects = lambda s=system: s.objects
        systems[key] = system
        for kind, node in util.parse((DATA / 'UNIVERSE' / util.one(row, 'file')).read_bytes()):
            if kind == 'object':
                nodes[util.one(node, 'nickname').lower()] = node

    for line in (DATA / 'UNIVERSE/shortest_legal_path.ini').read_text(encoding='latin1').splitlines():
        if line.startswith('Path = '):
            a, b, *path = [part.strip().lower() for part in line.split('=', 1)[1].split(',')]
            if len(path) == 2 and a in systems and b in systems and a != b:
                systems[a].lawful_connections.append(systems[b])

    profiles = {'Roid_Miner2': 'RoidMiner', 'gas_miner_old': 'GasMinerOld',
                'mplatform_cargo': 'DebrisManufactoring', 'solar_plant_old': 'SolarPlant'}
    for profile in profiles.values():
        setattr(main_objects, profile, type(profile, (), {}))
    labels = {}
    for system in {m['system'] for m in markets.values()}:
        labels.update(names(system))
    bases = []
    for key, info in [*markets.items(), *sites.items()]:
        name = info.get('object', key)
        raw = nodes[name]
        obj = types.SimpleNamespace()
        if key in sites:
            obj = getattr(main_objects, profiles[info['archetype']])()
            obj.CARGO_MARKET = info['market']
            obj.get_space_object_name = lambda n=name: n
            obj.is_story = lambda: False
            obj.get_loadout = lambda raw=raw: util.one(raw, 'loadout')
            systems[info['system']].objects.append(obj)
        else:
            bases.append(types.SimpleNamespace(get_name=lambda k=key: k, get_system_object=lambda o=obj: o))

        obj.get_ru_name = lambda n=key.removesuffix('_base'): strings.MultiString(*labels[n])
        obj.get_space_faction_code = lambda raw=raw: util.one(raw, 'reputation').lower()
        obj.get_base_string_id = lambda raw=raw: int(util.one(raw, 'ids_name'))
    root = types.SimpleNamespace(get_systems=systems.values)
    universe = types.SimpleNamespace(bases_list=bases, get_universe_root=lambda: root)
    graph = init_contract_markets(universe, economy, (DATA / 'SOLAR/loadouts.ini').read_bytes())
    return terminals, economy, graph


def check_loads(name, start, steps, lots, capacity):
    assert steps[0] == (0, start), name
    aboard = 0
    loads = []
    for index, (action, stop) in enumerate(steps):
        if action == 0:
            aboard += sum(lot['boxes'] for lot in lots if lot['source'] == stop)
        else:
            aboard -= sum(lot['boxes'] for lot in lots if lot['destination'] == stop)
        assert 0 <= aboard <= capacity, (name, stop, aboard)
        if index + 1 < len(steps) and steps[index + 1][1] != stop:
            assert aboard, (name, stop, 'empty departure')
            loads.append(aboard)
    assert aboard == 0 and loads, name
    return loads


def check_authored(terminals, economy):
    from universe.content import cargo_routes as routes
    for route in [routes.BremenDelivery(terminals), routes.RheinlandSupplyRoute(terminals),
                  routes.MatildaDelivery(terminals), routes.EberbachDelivery(terminals),
                  routes.WadernDelivery(terminals), routes.MarpingenDelivery(terminals, economy),
                  routes.TuebingenDelivery(terminals, economy)]:
        steps = [(int(op), name) for op, name in re.findall(r'^step = (\d), (\w+)', route.TEMPLATE, re.M)]
        capacity = int(re.search(r'^capacity = (\d+)', route.TEMPLATE, re.M)[1])
        check_loads(type(route).__name__, route.ports[0].nickname, steps,
                    [vars(lot) for lot in route.LOTS], capacity)


def main():
    util, strings = modules('--staged' not in sys.argv)
    from universe.content.cargo_contracts import ContractBoard, CARGO, WORK
    terminals, economy, graph = snapshot(util, strings)
    check_authored(terminals, economy)
    ids = strings.IDsDatabase('generic_misc', 170000)
    board = ContractBoard(terminals, economy, graph, ids)
    board.generate()
    offers = board.offers
    report = board.get_report()
    stage = OUT / 'source' if '--staged' in sys.argv else SOURCE
    resources = (stage / 'text/static.py').read_text(encoding='utf-8-sig')
    for number in range(239500, 239533):
        assert resources.count(f'Static({number}, MS(') == 1, number
    assert set(report['themes']) == set(CARGO)
    assert set(report['work']) == set(WORK)
    seen = {key: set() for key in board.depots}
    rounds = 0
    legs = 0
    stuttgart = []
    for r in offers:
        loads = check_loads(r['nickname'], r['terminal'], r['steps'], r['lots'], r['peak'])
        legs += len(loads)
        assert max(loads) == r['peak']
        assert len(loads) + 1 == r['stops']
        for action, stop in r['steps']:
            if not action and stop in board.sites:
                assert (1, stop) in r['steps'], (r['nickname'], stop)
        if r['story'] == 'baden_reserve' and r['peak'] == 12:
            stuttgart = loads
        seen[r['base']].add(r['peak'])
        assert 1 <= r['peak'] <= 40
        assert r['boxes'] <= 128 and len(r['steps']) <= 32
        assert r['client'] in report['operators'] and r['work'] in WORK
        system = board.markets[r['base']]['system']
        jumps = 0
        at = {}
        for action, stop in r['steps']:
            destination = board.point(stop)['system']
            jumps += len(board.paths[system, destination]) - 1
            at[action, stop] = jumps
            system = destination
        assert jumps == r['jumps']
        for lot in r['lots']:
            assert 'supplier' not in lot and 'recipient' not in lot
            good = board.goods[lot['commodity']]
            distance = at[1, lot['destination']] - at[0, lot['source']]
            if good['category'] in ('basic', 'water_extra'):
                assert distance <= 1, (r, lot)
            if distance > 2:
                assert good['base_price'] >= 75, (r, lot)
            if distance > 3:
                assert good['base_price'] >= 175, (r, lot)
        if r['theme'] == 'supply' and r['peak'] == 40:
            assert r['work'] == 'distribution'
            assert len({board.roots[lot['destination']] for lot in r['lots']}) >= 5
            rounds += 1
    assert stuttgart == [4, 6, 8, 10, 12], stuttgart
    print('Loaded legs:', legs, 'plus seven authored routes checked')
    assert rounds
    print('full supply routes with at least five recipients:', rounds)
    required = {2, *range(4, 41, 4)}
    for base, peaks in seen.items():
        assert required <= peaks, (base, required - peaks)
    assert {'kiln', 'medical', 'sensors', 'matilda', 'eberbach', 'baden_reserve'} <= {r['story'] for r in offers if r['peak'] == 2}
    assert any(r['boxes'] == 4 and r['peak'] == 2 and r['story'] == 'sensors' and r['reward'] == 22500 for r in offers)
    assert any(r['base'] == 'li_cal_01_base' and r['peak'] == 40 and r['theme'] == 'ore' for r in offers)
    assert len(board.names) == len(offers)
    i18n = module('text.i18n', SOURCE / 'text/i18n.py', ['get_ids_xml'])
    i18n.ET = ET
    for language in ('ru', 'en'):
        content = i18n.get_ids_xml([ids], language, 'Strings', {})
        values = {int(row.get('id')): row.text for row in ET.fromstring(content)}
        assert len(values) == len(ids.ids)
        for r in offers:
            assert values[r['title']].startswith(f"[{r['peak']}] ")
            assert report['operators'][r['client']][language] in values[r['description']].splitlines()[0]
            if r['story'] == 'exchange':
                assert 'Baden-Baden' not in values[r['description']].splitlines()[1]
                assert 'Баден-Баден' not in values[r['description']].splitlines()[1]
    for row in ids.ids:
        for value in [row.text.get_ru(), row.text.get_en()]:
            assert value and '%' not in value and '{' not in value and '}' not in value
            assert len(value.replace('\n', '\r\n').encode('utf-16-le')) < 2048
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'catalog.txt').write_text(board.get_content(), encoding='ascii')
    (OUT / 'offers.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for lang in ['ru', 'en']:
        (OUT / (lang + '.txt')).write_text(getattr(ids, 'compile_' + lang)(), encoding='utf-8')
    print(len(offers), 'offers;', len(ids.ids), 'localized strings;', len(seen), 'boards;', Counter(r['theme'] for r in offers))
    print('full 40 slots:', sum(40 in sizes for sizes in seen.values()), 'boards')
    print('issues:', len(board.issues), board.issues[:10])


if __name__ == '__main__':
    main()
