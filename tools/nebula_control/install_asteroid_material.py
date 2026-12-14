"""Install checked procedural asteroid relief transition; no DATA writes or game launch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import check_asteroid_material as check

ROOT, OUT, BUILD = check.ROOT, check.OUT, check.BUILD
PLAN = OUT / 'installation.json'
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, BUILD
GAME = base.GAME.parent
SHADER = 'surface_material.hlsl'


def matches(records, root=Path()):
    for name, expected in records.items():
        assert base.digest(root / name) == expected, name


def prepare():
    if PLAN.exists():
        assert not json.loads(PLAN.read_text())['installed'], 'Already installed'
    checks = json.loads((OUT / 'checks.json').read_text())
    build = json.loads((OUT / 'build.json').read_text())
    assert checks['passed'] and not checks['game_launched']
    assert checks['sources'] == build['sources']
    assert checks['binaries'] == build['binaries']
    matches(checks['sources'], ROOT)
    matches(checks['assets'])
    matches(build['binaries'], BUILD / 'bin')
    for name, record in build['exports'].items():
        assert base.digest(base.GAME / name) == record['before'], name
    dependencies, count = base.verify_imports()
    resource = base.verify_resource(BUILD / 'bin/freelancer.exe')
    guards = [base.GAME / name for name in ('Server.dll', 'Server.pdb', 'Common.dll', 'Shading.dll', 'Content.dll', 'nomad_legacy_engine.ini')]
    guards += [p for p in (GAME / 'DATA_EXTRA/SHADERS').glob('*.hlsl') if p.name != SHADER]
    guards += [GAME / 'DATA_EXTRA/VOLUMETRIC/volumetric.ini']
    native = json.loads((OUT.parents[1] / 'lod/native/om15_trial/installation.json').read_text())
    guards += [GAME / 'DATA' / name for name in native['files']]
    ku = json.loads((OUT.parent / 'ku_tgk/data.json').read_text())
    # Guard the current files, including user edits since the Ku audit.
    guards += list(map(Path, ku['assets'])) + list(map(Path, checks['assets']))
    files = {}
    for name in base.FILES:
        files[str(base.GAME / name)] = {'source': str(BUILD / 'bin' / name),
            'before': base.digest(base.GAME / name), 'after': build['binaries'][name]}
    target, source = GAME / 'DATA_EXTRA/SHADERS' / SHADER, ROOT / 'DATA_EXTRA/SHADERS' / SHADER
    files[str(target)] = {'source': str(source), 'before': base.digest(target), 'after': base.digest(source)}
    cache = base.safe(base.cache_path(), base.cache_path())
    for name, expected in checks['cache'].items():
        assert re.fullmatch(r'[0-9a-f]{64}\.bin', name)
        source, target = check.PROBE / 'cache' / name, cache / name
        assert base.digest(source) == expected
        if target.exists():
            assert base.digest(target) == expected, name
        else:
            files[str(target)] = {'source': str(source), 'before': None, 'after': expected}
    plan = {'installed': False, 'game_launched': False, 'data_changed': False, 'cache_cleared': False,
        'sources': checks['sources'], 'checks': {n: base.digest(OUT / n) for n in ('checks.json', 'build.json')},
        'installer': base.digest(Path(__file__)), 'helpers': {str(Path(base.__file__)): base.digest(Path(base.__file__))},
        'dependencies': dependencies, 'verified_imports': count, 'embedded_bytes': resource,
        'guards': {str(p): base.digest(p) for p in guards}, 'cache': str(cache), 'files': files}
    PLAN.write_text(json.dumps(plan, indent=2))
    print(f'Ready: four binaries/symbols, one shader, {len(files)-5} additive cache entries; {count} resolved imports')


def safe_target(path, cache):
    path = Path(path)
    allowed = {base.GAME / name for name in base.FILES} | {GAME / 'DATA_EXTRA/SHADERS' / SHADER}
    if path in allowed:
        return base.safe(path, GAME)
    assert path.parent == cache and re.fullmatch(r'[0-9a-f]{64}\.bin', path.name), path
    return base.safe(path, cache)


def cleanup_probe():
    pending = []
    for folder, children, files in os.walk(base.safe(check.PROBE, OUT), followlinks=False):
        for child in children:
            base.safe(Path(folder) / child, check.PROBE)
        for name in files:
            path = base.safe(Path(folder) / name, check.PROBE)
            if path.suffix.lower() in ('.exe', '.obj', '.lib', '.exp', '.pdb', '.texture', '.bin', '.cpp'):
                pending.append((path, path.stat()))
    total = 0
    for path, before in pending:
        now = path.stat()
        assert (now.st_size, now.st_mtime_ns) == (before.st_size, before.st_mtime_ns), path
        path.unlink()
        total += before.st_size
    return total


def verify(plan):
    assert plan['installed']
    for name, record in plan['files'].items():
        assert base.digest(Path(name)) == record['after'], name
    matches(plan['guards'])
    base.verify_resource(base.GAME / 'freelancer.exe')


def apply():
    base.idle()
    plan = json.loads(PLAN.read_text())
    assert not plan['installed'] and base.digest(Path(__file__)) == plan['installer']
    matches(plan['checks'], OUT)
    matches(plan['sources'], ROOT)
    matches(plan['helpers'])
    matches(plan['guards'])
    matches(plan['dependencies'], base.GAME)
    cache = Path(plan['cache'])
    assert base.safe(base.cache_path(), base.cache_path()) == cache.resolve()
    before, after, written = {}, {}, []
    for name, record in plan['files'].items():
        target, source = safe_target(name, cache), base.safe(record['source'], ROOT)
        assert base.digest(source) == record['after'], source
        old = target.read_bytes() if target.exists() else None
        assert (hashlib.sha256(old).hexdigest() if old is not None else None) == record['before'], target
        before[target], after[target] = old, source.read_bytes()
    base.idle()
    try:
        for path, data in after.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            if before[path] is None:
                with path.open('xb') as stream:
                    written.append(path)
                    stream.write(data)
            else:
                written.append(path)
                path.write_bytes(data)
        plan['installed'] = True
        verify(plan)
    except BaseException:
        for path in reversed(written):
            if before[path] is None:
                if path.exists(): safe_target(path, cache).unlink()
            else:
                path.write_bytes(before[path])
        raise
    before.clear()
    after.clear()
    PLAN.write_text(json.dumps(plan, indent=2))
    plan['cleaned_bytes'] = base.cleanup() + cleanup_probe()
    PLAN.write_text(json.dumps(plan, indent=2))
    print(f'Installed/hash-verified; cleaned {plan["cleaned_bytes"]/1024**2:.1f} MiB; DATA and existing cache preserved; no game launch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(json.loads(PLAN.read_text()))
        print('PASS installed hashes, preserved DATA/dependencies/shaders and embedded animation')
    elif args.apply:
        apply()
    else:
        prepare()
