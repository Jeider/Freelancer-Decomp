"""Check the Pythonlancer drum loadouts and the Bismarck foundry contract offline."""
import argparse
import csv
import json
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / 'out/cargo_loading/economy'
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DATA = SOURCE.parent.parent / 'DATA'
ROUTES = DATA / 'MISSIONS/CargoRoute'

sys.modules['settings'] = ModuleType('settings')
sys.path.insert(0, str(SOURCE))
from universe.content.cargo_routes import MarpingenDelivery, WadernDelivery


def read_catalog(generated=False):
    path = OUTPUT / 'commodities.json'
    if generated or not path.exists():
        path = ROUTES / 'commodities.json'
    return json.loads(path.read_text(encoding='utf-8-sig'))


def marpingen(catalog):
    terminals = json.loads((ROUTES / 'terminals.json').read_text(encoding='utf-8-sig'))
    route = MarpingenDelivery(terminals, catalog)
    first, platform, last = route.ports
    assert first.object == 'rh_biz_01_tr_point1' and first.berth_hardpoint == 'HpDockPointA02'
    assert platform.object == 'rh_biz_52' and last.object == 'rh_biz_04_tr_point1'
    assert len(first.terminal_slots) == len(last.terminal_slots) == 12
    wadern = WadernDelivery(terminals).ports[1]
    assert platform.terminal_slots == wadern.terminal_slots and platform.intake == wadern.intake
    assert platform.source_hardpoints == ('HpCargo01', 'HpCargo05')
    assert all(lot.boxes == 1 and lot.units == 1000 for lot in route.LOTS)
    return route.get_content()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--generated', action='store_true', help='Compare with the regenerated DATA catalog and route.')
    args = parser.parse_args()
    catalog = read_catalog(args.generated)
    content = marpingen(catalog)
    if args.generated:
        assert (ROUTES / 'marpingen.ini').read_text(encoding='utf-8-sig').strip() == content.strip()
        generated_loadouts = (DATA / 'SOLAR/loadout_gen.ini').read_text(encoding='utf-8-sig')
        generated_goods = (DATA / 'EQUIPMENT/GENERATED/comm_equip.ini').read_text(encoding='utf-8-sig')

    from universe import sirius, system
    from universe.content.main_objects import DebrisManufactoring
    from managers.store import StoreManager
    from managers.ids import INITIAL_COMMODITY_ID, INITIAL_SPACE_MISC_ID
    from text.strings import IDsDatabase
    from tools.system_template import SystemTemplateLoader

    ids = SimpleNamespace(commodity=IDsDatabase('commodity', INITIAL_COMMODITY_ID),
                          space_misc=IDsDatabase('space_misc', INITIAL_SPACE_MISC_ID))
    core = SimpleNamespace(write=False, ids=ids)
    core.store = StoreManager(core)
    baseline = {}
    text = (DATA / 'SOLAR/loadouts.ini').read_text(encoding='latin-1')
    for section in re.split(r'(?im)^\[Loadout\]', text):
        if re.search('nickname = mplatform_.._debris', section):
            lines = [line.strip() for line in section.splitlines() if line.strip()]
            baseline[lines[0].split()[-1]] = [line for line in lines[1:] if 'HpCargo' not in line]

    goods = catalog['goods']
    sites = catalog['sites']
    rows = []
    loadouts = set()
    products = set()
    for cls in system.SiriusSystem.subclasses:
        if not cls.CONTENT or not cls.ALLOW_SYNC or cls.IS_STORY:
            continue
        template = None
        for factory in vars(cls.CONTENT).values():
            if not isinstance(factory, type) or not issubclass(factory, DebrisManufactoring) or factory.ABSTRACT:
                continue
            obj = object.__new__(factory)
            if template is None:
                template = SystemTemplateLoader.get_template(cls.TEMPLATE_NAME, DATA / 'UNIVERSE/GENERATION_DATA/SYSTEMS_TEMPLATES')
            obj.system = SimpleNamespace(NAME=cls.NAME, core=core, template=template)
            name = obj.get_space_object_name()
            site = sites[name]
            assert site['position'] == list(obj.get_position()) and site['archetype'] == 'mplatform', name
            assert site['market'] == obj.CARGO_MARKET and site['system'] == cls.NAME, name
            assert site['imports'] == [core.store.get_by_name(key).get_nickname() for key in obj.CARGO_IMPORTS]
            assert site['exports'] == [core.store.get_by_name(key).get_nickname() for key in obj.CARGO_EXPORTS]
            assert set(site['exports']) == set(site['pods'].values())
            assert not set(site['imports']) & set(site['exports'])
            loadout, = obj.get_loadouts()
            assert loadout.get_loadout_nickname() == obj.get_loadout() and obj.get_loadout() not in loadouts
            loadouts.add(obj.get_loadout())
            assert [line for line in loadout.items if 'HpCargo' not in line] == baseline[obj.LOADOUT]
            assert len(loadout.items) == len(baseline[obj.LOADOUT]) + 16
            if args.generated:
                assert generated_loadouts.count(loadout.build_loadout()) == 1, name
            for index in range(1, 9):
                hp = f'HpCargo{index:02}'
                item = site['pods'][hp]
                products.add(item)
                assert f"equip = {goods[item]['pod_appearance']}, {hp}" in loadout.items, (name, hp)
                assert f'cargo = {item}, 63, {hp}' in loadout.items, (name, hp)
            rows.append([name, obj.RU_NAME.get_ru(), site['market'],
                         ', '.join(goods[key]['name_ru'] for key in site['imports']),
                         goods[site['pods']['HpCargo01']]['name_ru'], goods[site['pods']['HpCargo05']]['name_ru']])

    assert len(rows) == 38 and len(products) == 19
    assert set(sites['rh_biz_51']['pods'].values()) == {'comm_scrap_metal'}
    shells = {}
    equipment = (DATA / 'EQUIPMENT/comm_equip.ini').read_text(encoding='latin-1')
    for section in re.split(r'(?im)^\[CargoPod\]', equipment)[1:]:
        fields = {}
        for line in section.splitlines():
            if line.startswith('['):
                break
            key, _, value = line.partition('=')
            fields[key.strip().lower()] = value.strip()
        shells[fields['nickname']] = fields
    for product in products | {'comm_smelter_parts', 'comm_basic_consumer'}:
        shell = shells[goods[product]['pod_appearance']]
        assert shell['hp_child'] == 'HpConnect' and shell['reputation_on_destroy'] == 'true', product
        model = DATA / shell['da_archetype']
        assert model.is_file() and model.with_suffix('.sur').is_file(), product
        if args.generated:
            assert f'nickname = {product}\n' in generated_goods, product
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / 'platforms.csv').open('w', encoding='utf-8-sig', newline='') as target:
        writer = csv.writer(target, delimiter=';')
        writer.writerow(['Объект', 'Платформа', 'Рынок', 'Принимает', 'HpCargo01–04', 'HpCargo05–08'])
        writer.writerows(sorted(rows))
    print(f'PASS: {len(rows)} platforms, {len(rows)*8} cargo mounts, {len(products)} goods, Marpingen route.')


if __name__ == '__main__':
    main()
