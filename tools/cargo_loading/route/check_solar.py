"""Check static plant loadouts and generate the Tuebingen route in memory."""
import json
import re
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

sys.modules['settings'] = ModuleType('settings')
sys.path.insert(0, str(Path(__file__).parent))
from check_platforms import DATA, ROOT, ROUTES, read_catalog

from universe import sirius, system
from universe.content.main_objects import SolarPlant
from universe.content.trade_points import get_commodity_map
from universe.content.cargo_routes import TuebingenDelivery
from managers.store import StoreManager
from managers.ids import INITIAL_COMMODITY_ID, INITIAL_SPACE_MISC_ID
from text.strings import IDsDatabase
from tools.system_template import SystemTemplateLoader


def solar_catalog():
    ids = SimpleNamespace(commodity=IDsDatabase('commodity', INITIAL_COMMODITY_ID),
                          space_misc=IDsDatabase('space_misc', INITIAL_SPACE_MISC_ID))
    core = SimpleNamespace(write=False, ids=ids)
    core.store = StoreManager(core)
    systems = []
    ini = (DATA / 'SOLAR/loadouts.ini').read_text(encoding='latin-1')
    loadouts = set(re.findall(r'(?im)^nickname\s*=\s*(solar_plant_\w+)\b', ini))
    references = {}
    for cls in system.SiriusSystem.subclasses:
        if not cls.CONTENT or not cls.ALLOW_SYNC or cls.IS_STORY:
            continue
        plants = []
        for factory in vars(cls.CONTENT).values():
            if not isinstance(factory, type) or not issubclass(factory, SolarPlant) or factory.ABSTRACT:
                continue
            if not plants:
                template = SystemTemplateLoader.get_template(cls.TEMPLATE_NAME, DATA / 'UNIVERSE/GENERATION_DATA/SYSTEMS_TEMPLATES')
                context = SimpleNamespace(NAME=cls.NAME, core=core, template=template, ALLOW_SYNC=True, IS_STORY=False)
                context.get_dockable_objects = lambda p=plants: p
                context.get_mineable_objects = lambda: []
                systems.append(context)
            obj = object.__new__(factory)
            obj.system = context
            obj.key = SimpleNamespace(get_equip_name=lambda: 'test_satellite_key')
            plants.append(obj)
            name = obj.get_space_object_name()
            assert obj.get_loadout() == obj.LOADOUT and obj.LOADOUT in loadouts, name
            # The generated key belongs to a satellite. The plant retains its static cargo.
            satellite, = obj.get_loadouts()
            assert satellite.get_loadout_nickname() == obj.get_ultra_loadout_name() != obj.LOADOUT, name
            references[name] = obj.LOADOUT

    assert references['rh_stut_61'] == 'solar_plant_rh'

    baden = SimpleNamespace(get_name=lambda: 'rh_stut_06_base', is_story=lambda: False, props=None,
                            system=SimpleNamespace(NAME='rh_stut', ALLOW_SYNC=True, IS_STORY=False),
                            calc_store=lambda: True, get_commodities_values=lambda: [],
                            get_system_object=lambda: SimpleNamespace(get_space_object_name=lambda: 'rh_stut_06',
                                                                      get_trade_points=lambda: []))
    universe = SimpleNamespace(core=core, bases_list=[baden], get_universe_root=lambda: SimpleNamespace(get_systems=lambda: systems))
    catalog = get_commodity_map(universe)
    catalog['markets'] = read_catalog()['markets']
    assert len(catalog['sites']) == 5
    assert catalog['goods']['comm_solarplant_parts']['pod_appearance'] == 'cargopod_machines'
    assert catalog['goods']['comm_power_solar']['pod_appearance'] == 'cargopod_hightech'
    print(f'PASS: {len(references)} plants use static loadouts, 5 Stuttgart cargo sites')
    return catalog


def solar_route():
    terminals = json.loads((ROUTES / 'terminals.json').read_text(encoding='utf-8-sig'))
    catalog = solar_catalog()
    route = TuebingenDelivery(terminals, catalog)
    origin, plant, end = route.ports
    assert origin.object == 'rh_biz_01_tr_point1' and end.object == 'rh_stut_06_tr_point1'
    assert plant.position == (25000, 0, -5000) and plant.via == ('om15',)
    assert plant.terminal_slots == (('HpFreight01', 'HpFreight01_inside', 'HpFreight01_hidden'),)
    assert [lot.boxes for lot in route.LOTS] == [3, 3]
    catalog['sites'][plant.object]['exports'] = []
    try:
        TuebingenDelivery(terminals, catalog)
    except ValueError as error:
        assert 'Tuebingen does not supply' in str(error)
    else:
        raise AssertionError('The contract accepted a plant without exports')
    return route.get_content()


if __name__ == '__main__':
    content = solar_route()
    (ROOT / 'out/cargo_loading/route/tuebingen.txt').write_text(content, encoding='utf-8')
    print('PASS: Tuebingen route and missing export rejection')
