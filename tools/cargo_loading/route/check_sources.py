"""Check only the authored contract and dependencies. No world build or DATA writes."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
SOURCES = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DATA = Path('D:/Games/FL_MOD/DATA')
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from export import sections, one


def main():
    path = SOURCES / 'universe/content/cargo_routes.py'
    spec = importlib.util.spec_from_file_location('checked_cargo_routes', path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    route = module.RheinlandSupplyRoute()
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
    for hp in module.MATILDA.source_hardpoints:
        assert any(value.replace(' ', '') == 'cargopod_rawmats,' + hp for value in loadout['equip'])
        assert any(value.replace(' ', '').endswith(',' + hp) for value in loadout['cargo'])
    for system, ports in (('rh_biz', (module.BISMARCK,)), ('om15', (module.BIELEFELD, module.LEIPZIG)), ('rh_stut', (module.MANNHEIM,))):
        source = (SOURCES / f'universe/systems/{system}.py').read_text(encoding='utf-8')
        ast.parse(source)
        for port in ports:
            assert f'cargo_routes.{port.nickname.upper()}.get_terminal_content()' in source
            terminal = port.get_terminal_content()
            assert 'archetype = depot_terminal' in terminal and 'dock_with' not in terminal
    ids = ast.parse((SOURCES / 'text/static.py').read_text(encoding='utf-8'))
    texts = {node.args[0].value: node.args[1] for node in ast.walk(ids) if isinstance(node, ast.Call) and
             isinstance(node.func, ast.Name) and node.func.id == 'Static' and isinstance(node.args[0], ast.Constant)}
    for number in range(238441, 238469):
        assert number in texts and all(isinstance(s, ast.Constant) and s.value for s in texts[number].args)
    content = route.get_content()
    assert content.count('[Port]') == 5 and content.count('[Lot]') == 7
    assert 'trailer = tc_wagons_04' in content and 'capacity = 8' in content
    assert 'shell =' not in content, 'Container models belong to Commodity.pod_appearance'
    factions = {one(s, 'nickname') for k, s in sections(DATA / 'InitialWorld.ini') if k == 'group'}
    employer = next(line.split('=', 1)[1].strip() for line in content.splitlines() if line.startswith('employer ='))
    assert employer in factions, 'Unknown employer: ' + employer
    (OUT / 'route.ini').write_text(content, encoding='utf-8')
    inputs = [SOURCES / name for name in ('universe/content/cargo_routes.py', 'universe/systems/rh_biz.py',
              'universe/systems/om15.py', 'universe/systems/rh_stut.py', 'managers/universe.py', 'text/static.py',
              'managers/courier_owners.py', 'story/rpg/cargo_route_trader.json')]
    inputs += [loadout_path, DATA / 'EQUIPMENT/GENERATED/comm_equip.ini', DATA / 'InitialWorld.ini', Path(__file__)]
    report = dict(status='passed', scope='Authored manifest, four terminal objects, installed Matilda loadout HPs, goods and RU/EN resources; no generation/deployment',
                  pod_appearances={lot.commodity: goods[lot.commodity] for lot in route.LOTS},
                  inputs={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (OUT / 'sources_checked.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: 4 terminal objects; 8 + 8 real cargo containers; Matilda A01..A08; 28 RU/EN resources.')


if __name__ == '__main__':
    main()
