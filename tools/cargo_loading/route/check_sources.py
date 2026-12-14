"""Check only the authored contract and dependencies. No world build or DATA writes."""
import ast
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

sys.modules['settings'] = ModuleType('settings')

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
SOURCES = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DATA = Path('D:/Games/FL_MOD/DATA')
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from export import sections, one


sys.path.insert(0, str(SOURCES))
from universe.content import cargo_routes as module
from universe.content.trade_points import get_terminal_map
from universe.systems.om15 import Om15MiningStation


def leipzig_points(position):
    # Exercise the actual station generator in memory, without building the world.
    station = object.__new__(Om15MiningStation)
    station.trade_points = []
    station.get_space_object_name = lambda: 'om15_01'
    station.get_position = lambda: position
    station.get_space_faction_code = lambda: 'tr_grp_rh'
    station.get_base_nickname = lambda: 'om15_01_base'
    store = SimpleNamespace(get_depot_fixture_name_id=lambda: 1, get_depot_fixture_info_id=lambda: 2)
    station.system = SimpleNamespace(core=SimpleNamespace(store=store))
    content = station.get_sattelites()
    assert len(content) == 1 and 'dock_with = om15_01_base' in content[0]
    return station.get_trade_points()


def main():
    points_path = SOURCES / 'universe/content/trade_points.py'
    bases = []
    for system, folder, index in [('rh_biz', 'RH_BIZMARK', 1), ('rh_biz', 'RH_BIZMARK', 2),
                                  ('om15', 'OMEGA15', 2), ('om15', 'OMEGA15', 1), ('rh_stut', 'RH_STUTTGART', 4),
                                  ('sig13', 'SIGMA13', 5)]:
        name = f'{system}_{index:02}'
        path = DATA / f'UNIVERSE/SYSTEMS_MOD/{folder}/{system}.ini'
        points = []
        root_pos = None
        for kind, row in sections(path):
            if kind == 'object' and one(row, 'nickname') == name:
                root_pos = [float(v) for v in one(row, 'pos').split(',')]
            if kind == 'object' and one(row, 'nickname').startswith(name + '_tr_point'):
                pos = [float(v) for v in one(row, 'pos').split(',')]
                points.append(SimpleNamespace(nickname=one(row, 'nickname'), archetype=one(row, 'archetype'), position=pos))
        if name == 'om15_01':
            generated = leipzig_points(root_pos)
            if points:
                assert points[0].nickname == generated[0].nickname
                assert all(abs(a - b) < 0.01 for a, b in zip(points[0].position, generated[0].position))
            else:
                print('Leipzig pending DATA generation. Testing the station output in memory.')
            points = generated
        assert points and points[0].archetype.lower() == 'depot_terminal_a'
        root = SimpleNamespace(get_space_object_name=lambda n=name: n, get_trade_points=lambda p=points: p)
        bases.append(SimpleNamespace(get_name=lambda n=name: n + '_base', get_system_object=lambda r=root: r,
                                     system=SimpleNamespace(NAME=system, ALLOW_SYNC=True)))
    terminals = get_terminal_map(SimpleNamespace(bases_list=bases))
    points = bases[0].get_system_object().get_trade_points()
    matilda = module.MatildaDelivery(terminals)
    assert [port.object for port in matilda.ports] == ['rh_biz_01_tr_point1', 'om15_66', 'om15_02_tr_point1']
    assert 'base = rh_biz_01_base' in matilda.get_content()
    assert 'preload =' not in matilda.get_content()
    assert matilda.ports[1].source_hardpoints == module.MATILDA.source_hardpoints
    assert matilda.ports[1].intake == module.MINER_INTAKE
    assert matilda.LOTS == (
        module.Lot('comm_basic_consumer', 'bismarck', 'matilda', 1),
        module.Lot('comm_roid_niobium', 'matilda', 'bielefeld', 2),
    )
    assert 'matilda.ini' in (SOURCES / 'managers/universe.py').read_text(encoding='utf-8')
    (OUT / 'matilda.ini').write_text(matilda.get_content(), encoding='utf-8')
    route = module.RheinlandSupplyRoute(terminals)
    assert route.ports[0].object == points[0].nickname and len(route.ports[0].terminal_slots) == 12
    terminals['bases']['rh_biz_01_base']['terminals'].reverse()
    assert module.RheinlandSupplyRoute(terminals).ports[0].object == points[-1].nickname
    terminals['bases']['rh_biz_01_base']['terminals'].reverse()
    assert [port.object for port in route.ports] == ['rh_biz_01_tr_point1', 'om15_02_tr_point1',
                                                    'om15_01_tr_point1', 'om15_66', 'rh_stut_04_tr_point1']
    assert all(len(port.terminal_slots) == 12 for port in route.ports if port != module.MATILDA)
    assert sum(lot.boxes for lot in route.LOTS if lot.source == 'bismarck') == 8
    assert sum(lot.boxes for lot in route.LOTS if lot.source == 'matilda') == 8
    assert sum(lot.boxes for lot in route.LOTS if lot.destination == 'bielefeld') == 3
    assert sum(lot.boxes for lot in route.LOTS if lot.destination == 'leipzig') == 5
    goods = {one(s, 'nickname'): one(s, 'pod_appearance') for k, s in
             sections(DATA / 'EQUIPMENT/GENERATED/comm_equip.ini') if k == 'commodity'}
    assert all(lot.commodity in goods and lot.units == 1000 for lot in route.LOTS)
    assert all(goods[lot.commodity] for lot in route.LOTS)
    loadout_path = DATA / 'SOLAR/loadouts.ini'
    loadout = next(s for k, s in sections(loadout_path) if k == 'loadout' and one(s, 'nickname') == 'roid_miner_om15')
    assert len(module.MATILDA.source_hardpoints) == 8
    for hp in module.MATILDA.source_hardpoints:
        assert any(value.replace(' ', '') == 'cargopod_rawmats,' + hp for value in loadout['equip'])
        assert any(value.replace(' ', '') == 'comm_roid_niobium,63,' + hp for value in loadout['cargo'])
    gas = module.EberbachDelivery(terminals)
    assert [port.object for port in gas.ports] == ['rh_biz_01_tr_point1', 'sig13_52', 'sig13_05_tr_point1']
    assert gas.LOTS == (module.Lot('comm_basic_consumer', 'bismarck', 'eberbach', 1),
                        module.Lot('comm_gas_balloons', 'eberbach', 'freeport', 2))
    assert 'vehicle = ge_transport_player' in gas.get_content() and 'trailer =' not in gas.get_content()
    assert 'eberbach.ini' in (SOURCES / 'managers/universe.py').read_text(encoding='utf-8')
    sigma = DATA / 'UNIVERSE/SYSTEMS_MOD/SIGMA13/sig13.ini'
    objects = {one(s, 'nickname'): s for k, s in sections(sigma) if k == 'object'}
    def position(name):
        return tuple(map(float, one(objects[name], 'pos').split(',')))
    gate = position('sig13_jg_to_rh_ber')
    miners = [n for n, s in objects.items() if one(s, 'archetype') == 'gas_miner_old']
    nearest = min(miners, key=lambda n: sum((a-b)**2 for a, b in zip(position(n), gate)))
    assert nearest == gas.ports[1].object and position(nearest) == gas.ports[1].position
    assert one(objects[nearest], 'loadout') == 'gas_miner_old_rh'
    assert not any(name.startswith(nearest + '_cargo') for name in objects)
    shells = DATA / 'EQUIPMENT/comm_equip.ini'
    reputation = DATA / 'MISSIONS/empathy.ini'
    pods = {one(s, 'nickname'): s for k, s in sections(shells) if k == 'cargopod'}
    for shell in ('cargopod_rawmats', goods['comm_gas_balloons']):
        assert one(pods[shell], 'reputation_on_destroy') == 'true'
    faction = one(objects[nearest], 'reputation')
    empathy = next(s for k, s in sections(reputation) if one(s, 'group') == faction)
    assert any(e.startswith('cargo_pod_destruction,') and float(e.split(',')[1]) < 0 for e in empathy['event'])
    for name in ('gas_miner_old_rh', 'gas_miner_old_li'):
        gas_loadout = next(s for k, s in sections(loadout_path) if k == 'loadout' and one(s, 'nickname') == name)
        for i in range(1, 16):
            hp = f'HpCargo{i:02}'
            assert sum(v.replace(' ', '') == 'cargopod_rawmats,' + hp for v in gas_loadout['equip']) == 1
            assert sum(v.replace(' ', '') == 'comm_gas_balloons,63,' + hp for v in gas_loadout['cargo']) == 1
    (OUT / 'eberbach.ini').write_text(gas.get_content(), encoding='utf-8')
    for system in ('rh_biz', 'om15', 'rh_stut', 'sig13'):
        source = (SOURCES / f'universe/systems/{system}.py').read_text(encoding='utf-8')
        ast.parse(source)
        assert 'cargo_routes.BISMARCK.get_terminal_content()' not in source
    ids = ast.parse((SOURCES / 'text/static.py').read_text(encoding='utf-8'))
    texts = {node.args[0].value: node.args[1] for node in ast.walk(ids) if isinstance(node, ast.Call) and
             isinstance(node.func, ast.Name) and node.func.id == 'Static' and isinstance(node.args[0], ast.Constant)}
    for number in range(238441, 238481):
        assert number in texts and all(isinstance(s, ast.Constant) and s.value and '??' not in s.value
                                      for s in texts[number].args)
    ru, en = (s.value for s in texts[238476].args)
    assert 'ширпотреба' in ru and 'два отмеченных контейнера ниобия' in ru
    assert 'consumer goods' in en and 'two marked containers of niobium' in en
    assert 'погрузите на поезд' in ru and 'load one container' in en
    ru, en = (s.value for s in texts[238478].args)
    assert 'сжиженного газа' in ru and 'Фрипорта 3' in ru and 'liquefied gas' in en and 'Freeport 3' in en
    assert 'под потолок' in ru and 'нижних креплений' in ru and 'крыши' not in ru
    assert 'to the ceiling' in en and 'tunnel floor' in en and 'roof' not in en
    content = route.get_content()
    assert content.count('[Port]') == 5 and content.count('[Lot]') == 7
    assert 'trailer = tc_wagons_04' in content and 'capacity = 8' in content
    assert 'shell =' not in content, 'Container models belong to Commodity.pod_appearance'
    factions = {one(s, 'nickname') for k, s in sections(DATA / 'InitialWorld.ini') if k == 'group'}
    employer = next(line.split('=', 1)[1].strip() for line in content.splitlines() if line.startswith('employer ='))
    assert employer in factions, 'Unknown employer: ' + employer
    (OUT / 'route.ini').write_text(content, encoding='utf-8')
    catalog = DATA / 'MISSIONS/CargoRoute/terminals.json'
    local = module.BremenDelivery(terminals)
    for contract in (local, route, matilda):
        assert contract.ports[0].berth_hardpoint == 'HpDockPointA02'
        assert all(not port.berth_hardpoint for port in contract.ports[1:])
        assert contract.get_content().count('berth_hardpoint = HpDockPointA02') == 1
    system_path = DATA / 'UNIVERSE/SYSTEMS_MOD/RH_BIZMARK/rh_biz.ini'
    solar = {one(row, 'nickname'): one(row, 'archetype') for kind, row in sections(system_path) if kind == 'object'}
    for index, port in enumerate(local.ports, 1):
        assert port.system == 'rh_biz' and port.object == f'rh_biz_{index:02}_tr_point1'
        assert solar[port.object].lower() == 'depot_terminal_a' and len(port.terminal_slots) == 12
    assert sum(lot.boxes for lot in local.LOTS) == 2
    assert all(lot.units == 1000 and goods[lot.commodity] for lot in local.LOTS)
    assert 'vehicle = ge_transport_player' in local.get_content()
    assert 'trailer =' not in local.get_content()
    assert 'legacy.ini' in (SOURCES / 'managers/universe.py').read_text(encoding='utf-8')
    (OUT / 'bremen.ini').write_text(local.get_content(), encoding='utf-8')
    inputs = [catalog, system_path, DATA / 'MISSIONS/CargoRoute/route.ini',
              DATA / 'SOLAR/DOCKABLE/depot_terminal_a.cmp']
    inputs += [SOURCES / name for name in ('universe/content/cargo_routes.py', 'universe/systems/rh_biz.py',
              'universe/systems/om15.py', 'universe/systems/rh_stut.py', 'managers/universe.py', 'text/static.py',
              'managers/courier_owners.py', 'story/rpg/cargo_route_trader.json')]
    inputs += [loadout_path, DATA / 'EQUIPMENT/GENERATED/comm_equip.ini', DATA / 'InitialWorld.ini', Path(__file__)]
    inputs.extend([points_path, SOURCES / 'universe/content/main_objects.py', SOURCES / 'universe/systems/sig13.py',
                   sigma, shells, reputation])
    report = dict(status='passed', scope='Root terminal API dump and first-terminal binding; 12 slots; installed Matilda loadout HPs, goods and RU/EN resources; no world generation/deployment',
                  pod_appearances={lot.commodity: goods[lot.commodity] for lot in route.LOTS},
                  inputs={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (OUT / 'sources_checked.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: terminal API, Matilda, Bremen, nearest gas miner Eberbach, two native loadouts, reputation, 40 RU/EN resources.')


if __name__ == '__main__':
    main()
