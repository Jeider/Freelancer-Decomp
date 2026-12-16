"""One approved LF47/09 delivery. No generator, INI output, MAT edits or ongoing sync."""
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
RELEASE = ROOT / 'out/ship_design/li_freighter/prototypes/lf47_09/release'
OUT = RELEASE / 'integration'
GAME = Path('D:/Games/FL_MOD')
PY = GAME / 'Assets/Pythonlancer'
NAME = 'li_pir_freighter'
FOLDER = Path('ships/liberty') / NAME
SHIP = PY / 'world/ship.py'
TEMPLATES = PY / 'templates/hardcoded_inis/shiparch/playerships'
TEMPLATE = TEMPLATES / (NAME + '.ini')
BASE = TEMPLATES / 'li_freighter.ini'
API = PY / 'tools/data_folder.py'
DATA = GAME / 'DATA'
PLAYERS = DATA / 'ships/liberty/li_pir_playerships.mat'
CAPS = DATA / 'ships/liberty/li_pir_capships.mat'
LIVE = DATA / 'ships/shiparch.ini'
PROTECTED = (BASE, API, PY / 'managers/shiparch.py', TEMPLATES.parent / 'simples/pir_nmd.ini',
             LIVE, PLAYERS, CAPS, DATA / 'fx/envmapbasic.mat')
CMP_HASH = '291fa340a41a97f8613b67935f97c803e36d901e237459af179a76b8440f59cc'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, report):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')


def check_path(path, root):
    if not path.is_relative_to(root) or path == root:
        raise ValueError(path)
    for part in (*reversed(path.parents), path):
        if part.exists() and part.lstat().st_file_attributes & 0x400:
            raise ValueError('Reparse point: ' + str(part))
    if path.resolve() != path:
        raise ValueError(path)


def source_changes():
    ship = SHIP.read_bytes()
    marker = b'class PirateRhino(Rhino):'
    newline = b'\r\n' if marker + b'\r\n' in ship else b'\n'
    assert ship.count(marker) == 1 and marker + newline + b'    VISUAL = VIS_PIRATE' in ship
    updated = ship.replace(marker, marker + newline + b"    SHIPARCH_TEMPLATE = 'li_pir_freighter'")
    compile(updated, str(SHIP), 'exec')

    # Specialize the source template once. Pythonlancer reads the resulting static file.
    base = BASE.read_bytes()
    assert base.count(b'li{{ prefix }}_') == 3 and base.count(b'dmg_obj = li_') == 4
    body = base.replace(b'li{{ prefix }}_', b'li_pir_')
    players = b'material_library = ships\\liberty\\li_pir_playerships.mat'
    caps = b'material_library = ships\\liberty\\li_pir_capships.mat'
    newline = b'\r\n' if players + b'\r\n' in body else b'\n'
    assert body.count(players) == 1 and caps not in body
    body = body.replace(players, players + newline + caps)
    body = body.replace(b'dmg_obj = li_', b'dmg_obj = li_pir_')
    return {SHIP: updated, TEMPLATE: body}


def prepare():
    check_path(OUT, ROOT)
    assert not (OUT / 'installation.json').exists()
    for path in (SHIP, TEMPLATE, *PROTECTED):
        check_path(path, GAME)
    assert not TEMPLATE.exists()
    changes = source_changes()
    manifest = read(RELEASE / 'manifest.json')
    hashes = {NAME + '.cmp': manifest['animated']['sha256'], NAME + '.sur': manifest['sur']['sha256']}
    for cap in manifest['caps'].values():
        path = Path(cap['path'])
        hashes[path.name] = cap['sha256']
        hashes[path.with_suffix('.sur').name] = cap['sur_sha256']
    names = {NAME + '.cmp', NAME + '.sur'}
    for part in ('port_sidepanel', 'starboard_sidepanel', 'engine01', 'engine02'):
        names.update(NAME + '_dmg_' + part + ext for ext in ('.3db', '.sur'))
    assert names == set(hashes) == {p.name for p in (RELEASE / 'assets').iterdir()}
    assert hashes[NAME + '.cmp'] == CMP_HASH
    files = {}
    payloads = {}
    for name in sorted(names):
        game = DATA / FOLDER / name
        source = PY / 'assets' / FOLDER / name
        release = RELEASE / 'assets' / name
        check_path(game, DATA)
        check_path(source, PY / 'assets')
        check_path(release, RELEASE)
        assert not source.exists()
        payload = release.read_bytes()
        assert digest(payload) == hashes[name]
        old = digest(game.read_bytes())
        if name in (NAME + '.cmp', NAME + '.sur'):
            assert old == manifest['sources'][str(game)], 'Reconcile current game controls first'
        files[name] = dict(before=old, sha256=hashes[name], size=len(payload))
        changes[source] = payload
        payloads[name] = payload
    protected = {str(path): digest(path.read_bytes()) for path in PROTECTED}
    for path in (PLAYERS, CAPS):
        assert protected[str(path)] == manifest['sources'][str(path)]
    report = dict(revision='LF47/09', nickname='li_freighter_pir', files=files,
                  data=str(DATA / FOLDER), assets=str(PY / 'assets' / FOLDER),
                  protected=protected, previous_ship=digest(SHIP.read_bytes()),
                  sources={str(p): digest(blob) for p, blob in changes.items()})
    return report, changes, payloads


def install():
    plan = read(OUT / 'installation_plan.json')
    report, changes, payloads = prepare()
    assert report == plan, 'Source or target has changed since review'
    review = read(OUT / 'review.json')
    assert review['plan'] == digest((OUT / 'installation_plan.json').read_bytes())
    assert review['wire'] == 216 and review['lod'] == [6010, 3228, 1786]
    assert review['cmp'] == CMP_HASH and review['template'] == digest(changes[TEMPLATE])
    sys.modules['settings'] = types.ModuleType('settings')
    spec = importlib.util.spec_from_file_location('lf47_data_folder', API)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=GAME)
    previous = {}
    updated = []
    try:
        # Publish new sources first, and enable the template only once it exists.
        for path in [p for p in changes if p != SHIP] + [SHIP]:
            path.parent.mkdir(parents=True, exist_ok=True)
            if path == SHIP:
                old = path.read_bytes()
                assert digest(old) == plan['previous_ship']
                previous[path] = old
                path.write_bytes(changes[path])
            else:
                with path.open('xb') as stream:
                    previous[path] = None
                    stream.write(changes[path])
            assert path.read_bytes() == changes[path]
        for name, blob in payloads.items():
            relative = FOLDER / name
            target = folder.data_path(relative)
            assert target == DATA / relative
            before = target.read_bytes()
            assert digest(before) == plan['files'][name]['before']
            updated.append((relative, before))
            folder.sync_data_file(relative, blob)
            assert target.read_bytes() == blob
        for path, expected in plan['protected'].items():
            assert digest(Path(path).read_bytes()) == expected
        report.update(installed=datetime.datetime.now().astimezone().isoformat(),
                      verified_data=len(updated), verified_pythonlancer=len(previous),
                      generated_ini_written=False, data_api='DataFolder.sync_data_file')
        save(OUT / 'installation.json', report)
    except BaseException:
        for relative, old in reversed(updated):
            folder.sync_data_file(relative, old)
            assert folder.data_path(relative).read_bytes() == old
        for path, old in reversed(previous.items()):
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
        raise
    print('Verified', len(updated), 'DATA assets and', len(previous), 'Pythonlancer files')


if __name__ == '__main__':
    if not __debug__ or sys.argv[1:] != ['--install']:
        raise SystemExit('Single approved delivery only. Run the separate offline review first.')
    install()
