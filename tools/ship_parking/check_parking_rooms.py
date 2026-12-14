"""Check parking against Pythonlancer classes without building the world or installing DATA."""
from collections import Counter
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace

from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
sys.dont_write_bytecode = True
sys.modules['settings'] = ModuleType('settings')
sys.path.insert(0, str(PROJECT))

from managers.parking_commandants import assign_registry, check_contacts, one, parse, plan, source_bases
from managers.parking_rooms import parking_rooms
from tools.data_folder import DataFolder
from universe import sirius, system
from universe.content import interior, main_objects


def dockables():
    # Use the actual base properties and interiors without creating missions, markets or systems.
    systems = []
    for cls in system.SiriusSystem.subclasses:
        region = cls.__new__(cls)
        if not region.have_dynamic_content():
            continue
        region.statics_list = []
        for obj in vars(region.CONTENT).values():
            if not isinstance(obj, type) or not issubclass(obj, main_objects.DockableObject):
                continue
            if obj is main_objects.DockableObject or obj.ABSTRACT:
                continue
            base = obj.__new__(obj)
            base.system = region
            base.interior = base.INTERIOR_CLASS(base, base.ROOM_SUBFOLDER or region.ROOM_SUBFOLDER)
            region.statics_list.append(base)
        systems.append(region)
    return systems


def generate_rooms(systems, folder, templates):
    decks = Counter()
    for region in systems:
        for base in region.get_dockable_objects():
            if interior.ROOM_BATTLESHIP_DECK not in base.interior.ROOMS.values():
                continue
            nickname = base.get_base_nickname()
            content = base.get_interior_content()
            folder.sync_data_file('UNIVERSE/GENERATED_INTERIORS/' + base.get_interior_file_name() + '.ini', content)
            deck = next(r for r in base.get_extra_rooms() if r.get_template() == interior.ROOM_BATTLESHIP_DECK)
            template = templates.get_template(f'room/{deck.get_subfolder()}/{deck.get_template()}.ini')
            path = 'UNIVERSE/GENERATED_ROOMS/' + deck.get_name() + '.ini'
            assert path.lower() in content.replace('\\', '/').lower()
            room = template.render(deck.get_context())
            folder.sync_data_file(path, room)
            parking = [row for kind, row in parse(room) if kind == 'hotspot' and one(row, 'behavior') == 'StartShipPark']
            allowed = base.IS_BASE and not base.STORY and not region.IS_STORY and base.have_bar() and base.have_shipdealer()
            assert len(parking) == int(allowed), nickname
            if parking:
                assert one(parking[0], 'virtual_room') == 'ShipDealer', nickname
            decks[allowed] += 1
    assert decks[True] and decks[False]
    print(f'PASS: {decks[True]} decks with parking only in ShipDealer, {decks[False]} decks without parking.')


def check_rooms():
    rooms = parse('[Room]\nnickname = Deck\nfile = UNIVERSE/GENERATED_ROOMS/test.ini')
    hot = '[Hotspot]\nbehavior = StartShipDealer\nvirtual_room = ShipDealer\n[Hotspot]\nbehavior = StartShipPark\n'
    for invalid in (hot, hot + 'virtual_room = Trader', hot + 'virtual_room = ShipDealer\n' + hot):
        try:
            parking_rooms(rooms, lambda _: invalid)
        except ValueError:
            continue
        raise AssertionError('Invalid generated Deck accepted')
    assert not parking_rooms(rooms, lambda _: '[Hotspot]\nbehavior = StartShipPark\n')


def check(folder, templates):
    systems = dockables()
    universe = SimpleNamespace(universe_root=SimpleNamespace(get_all_systems=lambda: systems))
    bases = source_bases(universe)
    names = {row['base'] for row in bases}
    expected = {base.get_base_nickname().lower() for region in systems for base in region.get_dockable_objects()
                if base.IS_BASE and not base.STORY and not region.IS_STORY and base.have_shipdealer() and base.have_bar()}
    assert names == expected and len(bases) == len(names)
    assert not {'sphere_01_base', 'sphere_02_base', 'sphere2_99_base', 'br_avl_99_base', 'om15_02_base'} & names
    assert {'br_avl_01_base', 'rh_biz_01_base', 'rh_biz_03_base'} <= names
    generate_rooms(systems, folder, templates)
    # A previous export must not influence the new list.
    for path in ('RPG/ship_parking.ini', 'RPG/parking_contacts.ini'):
        folder.sync_data_file(path, b'[RpgContact]\nbase = stale_base\nenabled = true\n')
    registry = assign_registry(PROJECT, bases)
    files, _, report = plan(PROJECT, folder, registry)
    active = {entry['base'] for entry in report}
    assert names - active == {'sig42_01_base', 'om11_01_base'}, names - active
    assert not any(path.lower().startswith('universe/') for path in files)
    assert 'Interface/Baseside/navbar.ini' not in files
    sales = parse(files['RPG/ship_parking.ini'])
    assert {one(row, 'base') for kind, row in sales if kind == 'parkingbase'} == active
    contacts = parse(files['RPG/parking_contacts.ini'])
    assert len(contacts) == len(active)
    assert {one(row, 'base') for kind, row in contacts if kind == 'rpgcontact'} == active
    for entry in report:
        name = entry['base']
        assert all((room['virtual_room'] or room['room']).lower() == 'shipdealer' for room in entry['parking_rooms'])
        if entry.get('authored'):
            assert name == 'br_avl_01_base'
        else:
            assert f'Location = {name}, Bar' in files[entry['contact']].decode()
    bad = dict(files)
    bad['RPG/parking_contacts.ini'] += b'[RpgContact]\nbase = sphere_01_base\nenabled = true\n'
    try:
        check_contacts(bad, report, lambda _: None)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted extra registration')
    folder.sync_parking_commandants(files, folder.get_root().parent / 'backup')
    again, _, _ = plan(PROJECT, folder, registry)
    assert again == files
    try:
        folder.sync_parking_commandants({'UNIVERSE/ROOM/test.ini': b'changed'}, folder.get_root().parent / 'backup')
    except ValueError:
        pass
    else:
        raise AssertionError('Commandants cannot write rooms')
    print(f'PASS: {len(active)} registered bar sellers, no story contacts, repeat export matches, fixed rooms unchanged.')
    return active


def verify():
    templates = Environment(loader=FileSystemLoader(PROJECT/'templates'), undefined=StrictUndefined)
    check_rooms()
    with tempfile.TemporaryDirectory() as work:
        return check(DataFolder(root=Path(work)/'game'), templates)


if __name__ == '__main__':
    verify()
