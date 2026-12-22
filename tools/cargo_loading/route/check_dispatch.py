"""Validate dispatch against the actual trade definitions, without running a DATA build."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tempfile
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import wave

sys.modules['settings'] = ModuleType('settings')
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route/trader'
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(Path(__file__).parent))

from check_platforms import read_catalog
from check_solar import solar_catalog
from managers.store import StoreManager
from managers.ids import INITIAL_COMMODITY_ID, INITIAL_SPACE_MISC_ID
from text.strings import IDsDatabase
from text.static import CARGO_DISPATCH, STATIC_NAMES
from universe.audio import dispatcher, dispatcher_en
from universe.content import cargo_routes
from universe.content.trade_points import get_terminal_map


def contracts():
    # Use installed terminal positions. Only the base voice comes from a stand-in.
    path = SOURCE.parent.parent / 'DATA/MISSIONS/CargoRoute/terminals.json'
    data = json.loads(path.read_text(encoding='utf-8-sig'))
    bases = []
    for nickname, base in data['bases'].items():
        points = [SimpleNamespace(**point) for point in base['terminals']]
        root = SimpleNamespace(get_space_object_name=lambda b=base: b['object'],
                               get_trade_points=lambda p=points: p)
        bases.append(SimpleNamespace(get_name=lambda n=nickname: n, get_system_object=lambda r=root: r,
                                     get_base_msg_relative=lambda n=nickname: f'gcs_refer_base_{n}-',
                                     system=SimpleNamespace(NAME=base['system'], ALLOW_SYNC=True)))
    terminals = get_terminal_map(SimpleNamespace(bases_list=bases))
    return [
        cargo_routes.BremenDelivery(terminals),
        cargo_routes.RheinlandSupplyRoute(terminals),
        cargo_routes.MatildaDelivery(terminals),
        cargo_routes.EberbachDelivery(terminals),
        cargo_routes.WadernDelivery(terminals),
        cargo_routes.MarpingenDelivery(terminals, read_catalog()),
        cargo_routes.TuebingenDelivery(terminals, solar_catalog()),
    ]


def clip_url(folder, subfolder, code):
    name = Path('PILOTS') / folder / subfolder / (code + '.wav')
    for folder in ('audio/guidance/retakes', 'audio/guidance', 'audio'):
        preview = Path(folder) / name
        if (OUT / preview).exists():
            return preview.as_posix()
    asset = SOURCE.parent / name
    if asset.is_file():
        return asset.as_uri()
    if asset.with_suffix('.mp3').is_file():
        return asset.with_suffix('.mp3').as_uri()
    return preview.as_posix()


def check_language(voice, routes, language):
    texts = {line.ids: getattr(line.ru_name, 'get_' + language)() for line in STATIC_NAMES}
    goods = {item.get_nickname(): item for item in voice.core.store.get_commodities()}
    bank = {line.get_code(): line for line in voice.get_dynamic_lines()}
    scripts = {line.get_code() for line in voice.get_lines()}
    codes = {code for code in bank if code.startswith('cr_')}
    assert len(codes) == 141 and codes <= scripts
    for code in codes:
        line = bank[code]
        assert line.get_text().strip() and '%' not in line.get_text()
        assert line.get_subfolder() == 'default'
    for good in goods.values():
        assert good.get_msg_id_prefix() in bank

    table = (ROOT / 'src/include/cargo_route_dispatch.h').read_text(encoding='utf-8')
    entries = re.findall(r'\{(\d+), "cr_(\w+)"\}', table)
    assert len(entries) == len(CARGO_DISPATCH) == 13
    variants = {}
    for first, cue in entries:
        rows = CARGO_DISPATCH[cue]
        assert [row.ids for row in rows] == list(range(int(first), int(first) + 10))
        variants[cue] = [texts[line.ids] for line in rows]
        assert len(set(variants[cue])) == 10
        for i, template in enumerate(variants[cue], 1):
            code = f'cr_{cue}_{i:02}'
            if cue in ('collect', 'deliver', 'destination'):
                before, after = template.split('%s0')
                assert bank[code + '+'].get_text() == before.rstrip(' «—,')
                assert not after.strip('». ') and code + '_goods+' not in bank
            else:
                assert bank[code + '-'].get_text() == template

    clips = {code: clip_url(voice.FOLDER, bank[code].get_subfolder(), code) for code in codes}
    samples = []
    for route in routes:
        ports = {port.nickname: port for port in route.ports}
        name = int(re.search(r'^title = (\d+)', route.TEMPLATE, re.M)[1])
        stops = []
        audio = []
        for operation, target in re.findall(r'^step = ([01]), (\w+)$', route.TEMPLATE, re.M):
            port = ports[target]
            pickup = operation == '0'
            if port.voice_name:
                assert f'voice_name = {port.voice_name}' in port.get_content()
            else:
                assert bank[f'cr_site_{port.name}-'].get_text() == texts[port.name]
            cargo = Counter()
            for lot in route.LOTS:
                if target == (lot.source if pickup else lot.destination):
                    cargo[lot.commodity] += lot.boxes
            assert 1 <= len(cargo) <= 4
            hint = int(re.search(r'intake_hint = (\d+)', port.intake)[1])
            assert bank[f'cr_intake_{hint}-'].get_text() == texts[hint]
            site = port.voice_name or f'cr_site_{port.name}-'
            if port.voice_name:
                clips[site] = clip_url(voice.FOLDER, 'base', site)
            audio.append(dict(site=site, name=texts[port.name], pickup=pickup))
            samples_for_stop = []
            for i in range(10):
                lead = variants['collect' if pickup else 'deliver'][i].replace('%s0', texts[port.name])
                message = lead
                assert '%' not in message and len(message) < 200
                request = variants['request_pickup' if pickup else 'request_delivery'][i]
                action = variants['magnet' if pickup else 'unload'][i]
                if pickup and not stops:
                    assert bank['cr_magnet_hint-'].get_text() == texts[239469]
                    action = texts[239454].replace('%!0', action).replace('%s0', texts[239469])
                samples_for_stop.append([message, request, action])
            stops.append(samples_for_stop)
        if isinstance(route, cargo_routes.RheinlandSupplyRoute):
            assert [step['pickup'] for step in audio if step['name'] == texts[238465]] == [False, True]
        samples.append(dict(title=texts[name], stops=stops, audio=audio))
    assert [len(route['stops']) for route in samples] == [2, 6, 4, 4, 4, 4, 4]
    return dict(routes=samples, cues=variants, clips=clips, commodities=len(goods))


def check_recording_plan(core):
    # Exercise the normal pilot manager without loading a speech client or writing DATA.
    sys.modules['settings'].VOICE_BACKEND = 'offline'
    sys.modules['tools.voice_api'] = ModuleType('tools.voice_api')
    sys.modules['tools.voice_api'].VoiceApi = None
    from universe.audio.manager import PilotManager
    from tools.audio_pilot import TempPilot
    from universe.audio import cargo_dispatch

    manager = object.__new__(PilotManager)
    manager.core = core
    with patch.object(TempPilot, 'prepare_temp_folders'), patch.object(TempPilot, 'fill_audio') as record, \
            patch.object(TempPilot, 'fill_files_for_xml') as export:
        manager.prepare_cargo_dispatch_audio()
        assert record.call_count == export.call_count == 2
        for request, publication in zip(record.call_args_list, export.call_args_list):
            pilot = request.args[0]
            lines = request.kwargs['lines']
            assert publication.kwargs['lines'] == lines and request.kwargs['skip']
            assert publication.kwargs['russian'] == (pilot.SOURCE_LANG == 'ru')
            assert len(lines) == 141 + len(list(core.store.get_commodities()))
            assert all(line.get_temp_text() and not line.is_static() for line in lines)

    # A missing take must not generate a two-second placeholder in a voice bank.
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / 'Pythonlancer/universe/audio/cargo_dispatch.py'
        with patch.object(cargo_dispatch, '__file__', str(source)):
            line = cargo_dispatch.english_lines()[0]
            assert not line.get_sound_as_file('attenuation = -4', 'dispatcher_en01')
            assert not line.get_sound('attenuation = -4')
            for voice in ('dispatcher01', 'dispatcher_en01'):
                recording = Path(work) / 'PILOTS' / voice / 'default' / (line.code + '.wav')
                recording.parent.mkdir(parents=True)
                with wave.open(str(recording), 'wb') as sound:
                    sound.setparams((1, 2, 8000, 0, 'NONE', ''))
                    sound.writeframes(bytes(4000))
            assert 'msg = ' + line.code in line.get_sound('attenuation = -4')
            assert 'duration = 0.250000' in line.get_sound_as_file('attenuation = -4', 'dispatcher_en01')
            english = dispatcher_en.EngMaleDispatcher(core)
            files = cargo_dispatch.english_recordings(english)
            assert files == {f'AUDIO/MOD_ENG/dispatcher_en01/{line.code}.wav': recording.read_bytes()}


def check_recordings(core, routes):
    """Build the two dispatcher sections in memory, without syncing any game files."""
    from jinja2 import Environment, FileSystemLoader, StrictUndefined
    from text.strings import MultiString as MS
    from tools.data_folder import DataFolder
    from tools.dispatcher_files import plan, duration, value
    from universe.audio import cargo_dispatch

    sites = {port.voice_name for route in routes for port in route.ports if port.voice_name}
    bases = [SimpleNamespace(get_base_msg_relative=lambda s=site: s, get_ru_name=lambda: MS('Test', 'Test'))
             for site in sorted(sites)]
    core.universe.get_bases = lambda: bases
    russian = dispatcher.MaleDispatcher(core)
    english = dispatcher_en.EngMaleDispatcher(core)
    needed = {line.code for line in cargo_dispatch.russian_lines(core.store)} | sites
    folder = DataFolder(root=SOURCE.parent.parent)
    goods = folder.data_path('EQUIPMENT/generated/comm_good.ini').read_text(encoding='latin-1')
    prefixes = {value(row, 'nickname'): value(row, 'msg_id_prefix') for row in goods.split('[Good]')}
    for item in core.store.get_commodities():
        assert prefixes[item.get_nickname()] == item.get_msg_id_prefix(), item.get_nickname()

    template = Environment(loader=FileSystemLoader(SOURCE / 'templates'), undefined=StrictUndefined)
    registry = template.get_template('hardcoded_inis/static_content/voices_space_male.ini').render(
        voices=russian.get_voice_ini(), dispatcher_en01_props=english.get_file_sounds_ini(),
        props='', pilot_en_pir01_props='', pilot_en_pir02_props='', pilot_en_leg01_props='',
        pilot_en_mil01_props='', pilot_en_mil02_props='')
    # Leave unrelated pilots and older dialogue out of this audio build.
    selected = []
    voice = ''
    names = ('atc_leg_m01_new', 'dispatcher01')
    for section in re.split(r'(?m)(?=^\[)', registry):
        if section.startswith('[Voice]'):
            voice = value(section, 'nickname')
            if voice in names:
                selected.append(section)
        elif voice in names and value(section, 'msg') in needed:
            selected.append(section)
    male = 'AUDIO/voices_space_male.ini'
    files = {male: ''.join(selected).encode('utf-8'), 'AUDIO/voices_space_female.ini': b''}
    files.update(cargo_dispatch.english_recordings(english))
    files, report = plan(SOURCE, folder, files)
    assert not report['voices']['dispatcher01']['unrecorded_ids']
    counts = {name: Counter() for name in names}
    for section in re.split(r'(?m)(?=^\[)', files[male].decode('utf-8')):
        if section.startswith('[Voice]'):
            voice = value(section, 'nickname')
        code = value(section, 'msg')
        if not code:
            continue
        counts[voice][code] += 1
        path = value(section, 'file').replace('\\', '/')
        assert Path(path).stem == code and path.lower().startswith('audio/'), (voice, code, path)
        path = 'AUDIO/' + path[6:]
        if path in files:
            assert abs(float(value(section, 'duration')) - duration(files[path])) < 0.00001, path
        else:
            assert voice == 'atc_leg_m01_new' and not code.startswith('cr_')
            assert duration(folder.data_path(path).read_bytes()) > 0, path
    for name in names:
        assert counts[name] == Counter(needed), (name, Counter(needed) - counts[name], counts[name] - Counter(needed))
    print(f'PASS: both dispatcher registries have {len(needed)} unique playable entries each. No DATA changes.')


def main():
    ids = SimpleNamespace(commodity=IDsDatabase('commodity', INITIAL_COMMODITY_ID),
                          space_misc=IDsDatabase('space_misc', INITIAL_SPACE_MISC_ID))
    core = SimpleNamespace(write=False, ids=ids)
    core.store = StoreManager(core)
    core.universe = SimpleNamespace(get_bases=lambda: [])
    core.population = SimpleNamespace(get_world_factions=lambda: [])
    counts = Counter(line.ids for line in STATIC_NAMES)
    assert all(n == 1 for key, n in counts.items() if 239330 <= key <= 239480)
    routes = contracts()
    data = dict(ru=check_language(dispatcher.MaleDispatcher(core), routes, 'ru'),
                en=check_language(dispatcher_en.EngMaleDispatcher(core), routes, 'en'))
    check_recording_plan(core)
    if '--recorded' in sys.argv:
        check_recordings(core, routes)
    template = Path(__file__).with_name('dispatch_preview.html').read_text(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'dispatch.html').write_text(template.replace('/*DATA*/', json.dumps(data, ensure_ascii=False)
                                       .replace('<', '\\u003c')), encoding='utf-8')
    stages = sum(len(route['stops']) for route in data['ru']['routes'])
    print(f"PASS: 13 cues x 10, {stages} stages x 10 x RU/EN, {data['ru']['commodities']} commodity codes per voice.")


if __name__ == '__main__':
    main()
