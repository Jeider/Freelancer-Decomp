"""Prepare/check/install only cargo-route RU/EN texts. No world build or INI writes."""
import argparse
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType

sys.modules['settings'] = ModuleType('settings')

ROOT = Path(__file__).resolve().parents[3]
GAME = Path('D:/Games/FL_MOD')
SOURCE = GAME / 'Assets/Pythonlancer'
OUT = ROOT / 'out/cargo_loading/route/resources'
FILTER_IDS = list(range(239500, 239533))
IDS = [*range(238441, 238488), *range(239330, 239455), *range(239464, 239489), *FILTER_IDS]
sys.path.insert(0, str(ROOT / 'tools/targeting_hud'))
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
sys.path.insert(0, str(SOURCE))
import stage_interface_strings as resource
from export import sections, one
from install_animation import digest, idle, safe
from managers.ids import IDsManager


def translations():
    # Construct only the text database, without LancerCore or DATA generation.
    rows = [row for row in IDsManager(None).static.ids if row.id in IDS]
    assert len(rows) == len(IDS) and {row.id for row in rows} == set(IDS)
    result = {language: {row.id: getattr(row.text, 'get_' + language)() for row in rows}
              for language in ('ru', 'en')}
    for texts in result.values():
        assert all('??' not in text for text in texts.values()), 'Broken translation in Pythonlancer source'
    return result


def targets():
    config = dict(sections(GAME / 'bin/nomad_legacy_engine.ini'))
    result = {}
    for language in ('ru', 'en'):
        ini = safe(GAME / 'bin' / one(config['language.' + language], 'freelancer_ini'), GAME / 'bin')
        dlls = next(values['dll'] for kind, values in sections(ini) if kind == 'resources')
        path = safe(GAME / 'bin' / dlls[2].replace('\\', '/'), GAME)
        assert path.name.lower() == 'nameresources.dll' and all(number >> 16 == 3 for number in IDS)
        result[language] = (ini, path)
    assert result['ru'][1] != result['en'][1], 'RU and EN must use separate text DLLs'
    return result


def verify(path, texts):
    data = resource.resources(path)
    for number, text in texts.items():
        block = (number & 65535) // 16 + 1
        values = [resource.decode_block(raw)[number % 16] for key, raw in data.items()
                  if key[:2] == (6, block)]
        assert text and values and all(value == text for value in values), f'Missing/stale IDS {number}: {path}'


def verify_installed():
    texts = translations()
    for language, (_, path) in targets().items():
        verify(path, texts[language])
    print(f'PASS: all {len(IDS)} cargo-route/transport texts in both configured game resource DLLs')


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    texts = translations()
    inputs = [SOURCE / name for name in ('text/static.py', 'text/strings.py', 'managers/ids.py')]
    inputs += [GAME / 'bin/nomad_legacy_engine.ini', ROOT / 'src/include/cargo_route_ids.h',
               ROOT / 'src/include/cargo_loading_ids.h', Path(__file__)]
    files = {}
    for language, (ini, path) in targets().items():
        inputs.append(ini)
        before_hash = digest(path)
        before = resource.resources(path)
        blocks = {}
        for number, text in texts[language].items():
            block, slot = (number & 65535) // 16 + 1, number % 16
            keys = [key for key in before if key[:2] == (6, block)] or [(6, block, 1033)]
            for key in keys:
                strings = blocks.setdefault(key, resource.decode_block(before.get(key, b'\0' * 32)))
                # Only change the contract strings selected above.
                # Preserve all other slots; verify the installed baseline before applying.
                strings[slot] = text
        staged = safe(OUT / (language + '_NameResources.dll'), OUT)
        shutil.copy2(path, staged)
        expected = dict(before)
        handle = resource.check(resource.begin(str(staged), False))
        try:
            for (kind, block, lang), strings in blocks.items():
                raw = resource.encode_block(strings)
                buffer = resource.c.create_string_buffer(raw)
                resource.check(resource.update(handle, kind, block, lang, buffer, len(raw)))
                expected[kind, block, lang] = raw
        except BaseException:
            resource.end(handle, True)
            raise
        resource.check(resource.end(handle, False))
        assert resource.resources(staged) == expected, 'Unrelated resource changed'
        verify(staged, texts[language])
        assert digest(path) == before_hash, 'Installed DLL changed during preparation'
        files[str(path)] = dict(staged=str(staged), before=before_hash, after=digest(staged))
    manifest = dict(files=files, inputs={str(path): digest(path) for path in inputs},
                    ids=list(IDS), installed=False, data_written=False)
    (OUT / 'prepared.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'Prepared {len(IDS)} RU + {len(IDS)} EN texts; unrelated resources preserved; nothing installed')


def apply():
    idle()
    manifest = json.loads((OUT / 'prepared.json').read_text())
    for name, value in manifest['inputs'].items():
        assert digest(Path(name)) == value, 'Changed input: ' + name
    old, new = {}, {}
    for name, values in manifest['files'].items():
        path = safe(name, GAME)
        staged = safe(values['staged'], OUT)
        assert digest(path) == values['before'], 'Installed DLL changed: ' + name
        assert digest(staged) == values['after'], 'Prepared DLL changed: ' + str(staged)
        old[path], new[path] = path.read_bytes(), staged.read_bytes()
    written = []
    idle()
    try:
        for path, data in new.items():
            written.append(path)
            path.write_bytes(data)
        for name, values in manifest['files'].items():
            assert digest(Path(name)) == values['after'], name
        verify_installed()
    except BaseException:
        for path in reversed(written):
            path.write_bytes(old[path])
        raise
    old.clear()
    manifest.update(installed=True, cleaned_bytes=0)
    (OUT / 'installed.json').write_text(json.dumps(manifest, indent=2) + '\n')
    for values in manifest['files'].values():
        staged = safe(values['staged'], OUT)
        manifest['cleaned_bytes'] += staged.stat().st_size
        staged.unlink()
    (OUT / 'installed.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Installed and verified RU/EN texts; staging DLLs removed; game not launched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.apply:
        apply()
    elif args.check:
        verify_installed()
    else:
        prepare()
