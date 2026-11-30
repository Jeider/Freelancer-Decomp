"""Install the accepted B04 release after the user's explicit DATA request.

Every staged/live DATA write and rollback uses Pythonlancer DataFolder.
Only the 16 release assets, bw_elite_pir and its six new damage Simple records
are touched. No generator-wide publication, shared MAT edits or game launch.
"""
import argparse
import datetime
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/bw_family/elite/bw_pir_elite'
GAME = Path('D:/Games/FL_MOD')
PY = GAME / 'Assets/Pythonlancer'
BASE = 'ships/border_world/bw_pir_elite/'
SHIPARCH = 'SHIPS/shiparch.ini'
AUTHORIZATION = 'Explicit user instruction: ставь корабль в DATA'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def read(name):
    return json.loads((OUT / name).read_text(encoding='utf8'))


def save(name, value):
    path = checked(OUT, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def checked(root, relative):
    root = root.absolute()
    raw = root / relative
    for path in (raw, *raw.parents):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Reparse path: ' + str(path))
    path = raw.resolve()
    assert path != root.resolve() and path.is_relative_to(root.resolve()), path
    return path


def data_api():
    spec = importlib.util.spec_from_file_location('bw_release_data_folder', PY / 'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.DataFolder


def field(text, key):
    return re.findall(r'(?im)^[ \t]*' + re.escape(key) + r'[ \t]*=[ \t]*([^\r\n;]+)', text)


def records(text):
    starts = list(re.finditer(r'(?im)^\[(?!CollisionGroup\])([^\]\r\n]+)\]', text))
    result = []
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[m.start():end]
        names = field(body, 'nickname')
        result.append(dict(start=m.start(), end=end, kind=m[1].lower(),
                           name=names[0].strip().lower() if len(names) == 1 else None, text=body))
    return result


def normalized(text, exclude=()):
    result = []
    for line in text.splitlines():
        line = line.split(';', 1)[0].strip()
        if not line:
            continue
        key = line.split('=', 1)[0].strip().lower()
        if key not in exclude:
            result.append(line)
    return result


def set_field(text, key, values):
    pattern = re.compile(r'(?im)^[ \t]*' + re.escape(key) + r'[ \t]*=[^\r\n]*(?:\r*\n|$)')
    hits = list(pattern.finditer(text))
    assert hits, ('Missing field', key)
    nl = re.search(r'\r*\n', hits[0][0])[0]
    for i in range(len(hits) - 1, -1, -1):
        m = hits[i]
        replacement = ''.join(key + ' = ' + v.strip() + nl for v in values) if i == 0 else ''
        text = text[:m.start()] + replacement + text[m.end():]
    return text


def patch_shiparch(raw):
    # Keep the live encoding, unusual CRCRLF endings and all unrelated bytes.
    text = raw.decode('utf8')
    source = (OUT / 'shiparch_review.ini').read_text(encoding='utf8')
    owned = {'bw_elite_pir'} | {z['archetype'].lower() for z in read('build.json')['damage']}
    old = records(text)
    target = [r for r in old if r['kind'] == 'ship' and r['name'] == 'bw_elite_pir']
    assert len(target) == 1
    target = target[0]
    reviewed = next(r['text'] for r in records(source) if r['kind'] == 'ship')
    chunks = re.split(r'(?im)(?=^\[CollisionGroup\])', target['text'])
    reviewed_chunks = re.split(r'(?im)(?=^\[CollisionGroup\])', reviewed)
    for key in ('LODranges', 'DA_archetype', 'material_library'):
        chunks[0] = set_field(chunks[0], key, field(reviewed_chunks[0], key))
    damage_by_part = {z['part'].lower(): z for z in read('build.json')['damage']}
    assert len(chunks) == 7
    for i in range(1, len(chunks)):
        part = field(chunks[i], 'obj')[0].strip().lower()
        z = damage_by_part[part]
        chunks[i] = set_field(chunks[i], 'dmg_hp', [z['hardpoint']])
        chunks[i] = set_field(chunks[i], 'dmg_obj', [z['archetype']])
    new_ship = ''.join(chunks)
    permitted = ('lodranges', 'da_archetype', 'material_library', 'dmg_hp', 'dmg_obj')
    assert normalized(target['text'], permitted) == normalized(new_ship, permitted)
    assert normalized(new_ship) == normalized(reviewed), 'Live ship differs from reviewed configuration'
    edits = [(target['start'], target['end'], new_ship)]
    new_simples = []
    for r in records(source):
        if r['kind'] != 'simple':
            continue
        assert r['name'] in owned
        body = '\r\n'.join(normalized(r['text'])) + '\r\n\r\n'
        existing = [o for o in old if o['name'] == r['name']]
        assert len(existing) <= 1
        if existing:
            o = existing[0]
            assert o['kind'] == 'simple'
            edits.append((o['start'], o['end'], body))
        else:
            new_simples.append(body)
    for start, end, replacement in sorted(edits, reverse=True):
        text = text[:start] + replacement + text[end:]
    # Prepending the new records leaves the old final record's bytes untouched.
    text = ''.join(new_simples) + text
    current = records(text)
    assert [r['text'] for r in old if r['name'] not in owned] == [r['text'] for r in current if r['name'] not in owned]
    for name in owned:
        assert len([r for r in current if r['name'] == name]) == 1
    new = text.encode('utf8')
    diff = ''.join(difflib.unified_diff(raw.decode('utf8').splitlines(True), text.splitlines(True),
                                        fromfile=str(GAME / 'DATA' / SHIPARCH), tofile='reviewed DATA/SHIPS/shiparch.ini'))
    (OUT / 'installation_shiparch.patch').write_text(diff, encoding='utf8', newline='')
    return new, dict(changed_ship='bw_elite_pir', damage_simples=6,
                     other_records_byte_exact=sum(r['name'] not in owned for r in old),
                     balance_and_equipment_classes_unchanged=True)


def validate_materials(asset_root):
    import bw_elite_final as d
    libs = [d.MAT, d.ENV]
    materials = d.f.audit.material_table(libs)
    shared = d.f.audit.material_table([d.MAT])
    used = set()
    for name in read('release_manifest.json')['files']:
        if Path(name).suffix.lower() not in ('.cmp', '.3db'):
            continue
        _, nodes = d.tree(asset_root / name)
        for path, node in d.f.mesh.walk(nodes):
            if path.lower().endswith('/vmeshdata'):
                _, draws, _ = d.f.audit.decode(node.blob)
                for mid, *_ in draws:
                    assert mid in materials, (name, mid)
                    if name.endswith('.3db'):
                        assert mid in shared, ('Damage material absent from shared MAT', name, mid)
                    used.add(mid)
    return dict(materials_resolve=True, material_count=len(used),
                shared_sha256=sha(d.MAT), shared_at_authoring=read('source_manifest.json')['mat']['sha256'])


def plan():
    manifest = read('release_manifest.json')
    assert manifest['model'] == 'bw_pir_elite' and len(manifest['files']) == 14
    assert all(Path(name).suffix.lower() in ('.cmp','.sur','.3db') for name in manifest['files'])
    assert sha(OUT / 'bw_pir_elite_review_open.cmp') == manifest['review_cmp_sha256'], 'Review HP changed after release'
    assert read('validation.json')['cmp_sha256'] == manifest['cmp_sha256']
    assert read('damage_export_check.json')['cmp_sha256'] == manifest['cmp_sha256']
    asset_source = checked(PY, 'assets/ships/border_world/bw_pir_elite')
    payload = {}
    for name, entry in manifest['files'].items():
        assert entry['data_relative'] == BASE + name
        src = checked(asset_source, name)
        assert sha(src) == entry['sha256'] and src.stat().st_size == entry['bytes'], src
        staged = checked(OUT, 'assets/' + name)
        if staged.exists():
            assert sha(staged) == entry['sha256'], staged
        payload[BASE + name] = src.read_bytes()
    for rel, entry in read('source_changes.json').items():
        assert sha(checked(PY, rel)) == entry['after'], ('Integration source changed', rel)
    current = checked(GAME / 'DATA', SHIPARCH).read_bytes()
    merged, config_check = patch_shiparch(current)
    payload[SHIPARCH] = merged
    staged = data_api()(root=checked(OUT, 'installation_preview'))
    staged.sync_data_file(SHIPARCH, merged)
    protected = {str(p): sha(p) for p in (
        GAME / 'DATA/ships/border_world/bw_pir_ships.mat', GAME / 'DATA/fx/envmapbasic.mat',
        PY / 'tools/data_folder.py', OUT / 'bw_pir_elite_review_open.cmp')}
    before = {}
    for name in payload:
        p = checked(GAME / 'DATA', name)
        before[name] = sha(p) if p.exists() else None
    report = dict(authorization=AUTHORIZATION, target=str(GAME / 'DATA' / BASE),
                  payload={k:dict(sha256=digest(v), bytes=len(v)) for k,v in payload.items()},
                  before=before, protected=protected, config_check=config_check,
                  materials=validate_materials(asset_source), game_launched=False)
    save('installation_plan.json', report)
    print('PLAN: 16 release assets + one surgical shiparch update;', config_check, flush=True)
    return manifest, payload, report


def update_documents(report):
    manifest = read('release_manifest.json')
    manifest.update(installed=True, live_DATA_written=True, installation_report='installation.json',
                    installed_asset_root=report['target'], staging_binaries_removed=True)
    save('release_manifest.json', manifest)
    p = OUT / 'README.md'
    text = p.read_text(encoding='utf8')
    text = text.replace('финальная офлайн-сборка', 'установленная финальная сборка')
    text = text.replace((OUT / 'assets').as_posix(), (GAME / 'DATA' / BASE).as_posix().rstrip('/'))
    text = text.replace('Применена в исходники Pythonlancer; игровые DATA не изменялись.',
                        'Применена в исходники Pythonlancer. По последующей прямой просьбе пользователя комплект установлен в DATA.')
    text = text.replace('Синхронизация с DATA автоматически не запускается. Установку выполняет пользователь.',
                        'Эта установка выполнена по отдельному запросу «ставь корабль в DATA»; это не разрешение на будущие установки.')
    text = text.replace('## Карта установки пользователем', '## Установленные файлы')
    text += '\n## Проверка установки\n\n' + report['utc'] + ': установлены 16 файлов модели, обновлены только `bw_elite_pir` и шесть его damage Simple в активном shiparch.ini. Все хэши и ссылки проверены; остальные записи INI побайтно сохранены. Общие MAT не изменялись.\n\n'
    text += '[D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/installation.json](D:/work/Freelancer-Decomp/out/ship_design/bw_family/elite/bw_pir_elite/installation.json).\n\n'
    text += 'Установочные бинарники и временные резервные копии удалены после проверки. Исходники Pythonlancer, закреплённые оригиналы, Blender, review_open и предпросмотры сохранены. Игра не запускалась.\n'
    p.write_text(text, encoding='utf8')
    p = OUT / 'index.html'
    text = p.read_text(encoding='utf8').replace('финальная офлайн-сборка', 'установленная финальная сборка')
    text = text.replace('Сборка подготовлена для установки пользователем.', 'Комплект установлен в DATA по прямому запросу пользователя; хэши проверены. Игра не запускалась.')
    text = text.replace((OUT / 'assets').as_uri(), (GAME / 'DATA' / BASE).as_uri())
    text = text.replace((OUT / 'assets').as_posix(), (GAME / 'DATA' / BASE).as_posix())
    p.write_text(text, encoding='utf8')


def cleanup(manifest, report, transaction, old):
    removed = []
    source = checked(PY, 'assets/ships/border_world/bw_pir_elite')
    for name, entry in manifest['files'].items():
        stage = checked(OUT, 'assets/' + name)
        assert sha(checked(GAME / 'DATA', BASE + name)) == sha(checked(source, name)) == entry['sha256']
        if stage.exists():
            assert sha(stage) == entry['sha256']
            stage.unlink()
            removed.append(str(stage))
    for name in ('authoring_animated.cmp', 'bw_pir_elite_b04_projection_lod.dds'):
        p = checked(OUT, name)
        if p.exists():
            p.unlink()
            removed.append(str(p))
    # Individual files and empty directories only. No recursive delete/junction walk.
    api = data_api()
    for base, names in ((transaction, [k for k,v in old.items() if v is not None]),
                        (checked(OUT, 'installation_preview'), [SHIPARCH])):
        data = api(root=base)
        for name in names:
            checked(base / 'DATA', name)
            data.remove_data_file(name)
        directories = {parent for name in names for parent in (base / 'DATA' / name).parents
                       if parent == base / 'DATA' or parent.is_relative_to(base / 'DATA')}
        for folder in sorted(directories, key=lambda p:len(p.parts), reverse=True):
            checked(OUT, folder.relative_to(OUT))
            if folder.exists():
                folder.rmdir()
        if base == transaction:
            checked(transaction, 'before.json').unlink()
        checked(OUT, base.relative_to(OUT)).rmdir()
    assets = checked(OUT, 'assets')
    if assets.exists() and not any(assets.iterdir()):
        assets.rmdir()
    report.update(staging_binaries_removed=True, transaction_backups_removed=True, removed=removed)


def apply():
    manifest, payload, planned = plan()
    assert shutil.disk_usage(GAME).free > 100 * 1024**2
    transaction = checked(OUT, 'installation_transaction')
    assert not transaction.exists(), 'Inspect unfinished transaction before retrying'
    transaction.mkdir()
    api = data_api()
    live, backup = api(root=GAME), api(root=transaction)
    old = {}
    for name in payload:
        p = checked(GAME / 'DATA', name)
        old[name] = p.read_bytes() if p.exists() else None
        assert (digest(old[name]) if old[name] is not None else None) == planned['before'][name], ('Concurrent edit', name)
        if old[name] is not None:
            backup.sync_data_file(name, old[name])
    save('installation_transaction/before.json', planned['before'])
    touched = []
    try:
        for name, content in payload.items():
            p = checked(GAME / 'DATA', name)
            assert (sha(p) if p.exists() else None) == planned['before'][name], ('Concurrent edit', name)
            touched.append(name)
            live.sync_data_file(name, content)
        for name, content in payload.items():
            assert sha(checked(GAME / 'DATA', name)) == digest(content), name
        for path, expected in planned['protected'].items():
            assert sha(Path(path)) == expected, ('Protected file changed', path)
        installed = (GAME / 'DATA' / SHIPARCH).read_text(encoding='utf8')
        for r in records(installed):
            if r['name'] == 'bw_elite_pir' or (r['name'] or '').startswith('bw_pir_elite_b04_dmg_'):
                for key in ('DA_archetype', 'material_library'):
                    for path in field(r['text'], key):
                        assert checked(GAME / 'DATA', path.strip().replace('\\', '/')).is_file(), path
    except BaseException:
        for name in reversed(touched):
            # Do not overwrite an unrelated edit that arrived during the transaction.
            p = checked(GAME / 'DATA', name)
            assert not p.exists() or sha(p) in (digest(payload[name]), planned['before'][name]), ('Concurrent edit during rollback', name)
            if old[name] is None:
                live.remove_data_file(name)
            else:
                live.sync_data_file(name, old[name])
        raise
    report = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  authorization=AUTHORIZATION, target=planned['target'], files=planned['payload'],
                  hashes_verified=True, references_verified=True, config_check=planned['config_check'],
                  materials=planned['materials'], protected=planned['protected'],
                  active_shiparch_written=True, shared_mat_written=False, game_launched=False,
                  staging_binaries_removed=False, transaction_backups_removed=False)
    save('installation.json', report)
    cleanup(manifest, report, transaction, old)
    save('installation.json', report)
    update_documents(report)
    print('INSTALLED: 16 assets and bw_elite_pir + 6 damage Simple, verified. Staging binaries and transaction backups removed.', flush=True)


if __name__ == '__main__':
    raise SystemExit('Historical combined installer disabled: publish model assets separately; the user builds INI through Pythonlancer. Per-ship MAT files are prohibited.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    apply() if args.apply else plan()
