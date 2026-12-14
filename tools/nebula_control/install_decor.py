"""Install checked indexed asteroid decorations. Never launches the game or edits DATA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys

import check_decor as check

ROOT, OUT = check.ROOT, check.OUT
BUILD = OUT / 'build'
PLAN = OUT / 'installation.json'
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base

base.OUT, base.BUILD = OUT, BUILD
GAME = base.GAME.parent
SHADERS = ('asteroid_simple.hlsl', 'far_rocks.hlsl')


def hashes_match(records, root=Path()):
    for name, expected in records.items():
        assert base.digest(root / name) == expected, name


def prepare():
    if PLAN.exists():
        assert not json.loads(PLAN.read_text())['installed'], 'Already installed; retain the installation record'
    checks = json.loads((OUT / 'checks.json').read_text())
    build = json.loads((OUT / 'build.json').read_text())
    assert checks['passed'] and not checks['game_launched']
    assert checks['sources'] == build['sources'], 'Test/build source mismatch'
    hashes_match(checks['sources'], ROOT)
    hashes_match(checks['assets'])
    hashes_match(build['binaries'], BUILD / 'bin')
    assert base.digest(OUT / 'geometry.json') == checks['geometry']
    geometry = json.loads((OUT / 'geometry.json').read_text())
    assert base.digest(ROOT / 'src/freelancer/Client/asteroid_decor_data.h') == geometry['header_sha256']
    for name, record in build['exports'].items():
        assert base.digest(base.GAME / name) == record['before'], 'Installed build changed: ' + name
    dependencies, count = base.verify_imports()
    resource_bytes = base.verify_resource(BUILD / 'bin/freelancer.exe')
    guards = [base.GAME / name for name in ('Common.dll', 'Server.dll', 'Shading.dll', 'Content.dll', 'nomad_legacy_engine.ini')]
    guards += [GAME / 'DATA_EXTRA/SHADERS' / name for name in
               ('surface_material.hlsl', 'nebula_volume.hlsl', 'nebula_composite.hlsl', 'solar_corona.hlsl', 'solar_rays.hlsl')]
    guards += [GAME / 'DATA_EXTRA/VOLUMETRIC/volumetric.ini', *map(Path, checks['assets'])]
    native = json.loads((OUT.parent / 'native/om15_trial/installation.json').read_text())
    assert native['installed']
    # Preserve the current native assets/configuration, including any user edits since that trial.
    guards += [GAME / 'DATA' / name for name in native['files']]
    files = {}
    for name in base.FILES:
        files[str(base.GAME / name)] = {'source': str(BUILD / 'bin' / name),
                                      'before': base.digest(base.GAME / name), 'after': build['binaries'][name]}
    for name in SHADERS:
        source, target = ROOT / 'DATA_EXTRA/SHADERS' / name, GAME / 'DATA_EXTRA/SHADERS' / name
        files[str(target)] = {'source': str(source), 'before': base.digest(target), 'after': base.digest(source)}
    cache = base.safe(base.cache_path(), base.cache_path())
    for name, expected in checks['cache_files'].items():
        assert re.fullmatch(r'[0-9a-f]{64}\.bin', name)
        source, target = check.PROBE / 'cache' / name, cache / name
        assert base.digest(source) == expected
        if target.exists():
            assert base.digest(target) == expected, 'Different cached bytecode: ' + name
        else:
            files[str(target)] = {'source': str(source), 'before': None, 'after': expected}
    plan = {'installed': False, 'game_launched': False, 'cache_cleared': False,
            'sources': checks['sources'], 'checks': base.digest(OUT / 'checks.json'),
            'build': base.digest(OUT / 'build.json'), 'installer': base.digest(Path(__file__)),
            'helpers': {str(Path(base.__file__)): base.digest(Path(base.__file__))},
            'dependencies': dependencies, 'verified_imports': count, 'embedded_bytes': resource_bytes,
            'guards': {str(p): base.digest(p) for p in guards}, 'cache': str(cache), 'files': files}
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Ready: four binaries/symbols, two shaders, {len(files)-6} additive cache entries; {count} resolved imports; DATA unchanged')


def safe_target(path, cache):
    path = Path(path)
    allowed = {base.GAME / name for name in base.FILES}
    allowed |= {GAME / 'DATA_EXTRA/SHADERS' / name for name in SHADERS}
    if path in allowed:
        return base.safe(path, GAME)
    assert path.parent == cache and re.fullmatch(r'[0-9a-f]{64}\.bin', path.name), path
    return base.safe(path, cache)


def cleanup_probe():
    candidates = []
    for folder, children, files in os.walk(base.safe(check.PROBE, OUT), followlinks=False):
        for child in children:
            base.safe(Path(folder) / child, check.PROBE)
        for name in files:
            path = base.safe(Path(folder) / name, check.PROBE)
            if path.suffix.lower() in ('.exe', '.obj', '.lib', '.exp', '.pdb', '.texture', '.bin'):
                candidates.append((path, path.stat()))
    total = 0
    for path, before in candidates:
        current = path.stat()
        assert (current.st_size, current.st_mtime_ns) == (before.st_size, before.st_mtime_ns), path
        path.unlink()
        total += before.st_size
    return total


def verify(plan):
    assert plan['installed']
    for name, record in plan['files'].items():
        assert base.digest(Path(name)) == record['after'], name
    hashes_match(plan['guards'])
    base.verify_resource(base.GAME / 'freelancer.exe')


def apply():
    base.idle()
    plan = json.loads(PLAN.read_text())
    assert not plan['installed']
    assert base.digest(Path(__file__)) == plan['installer']
    assert base.digest(OUT / 'checks.json') == plan['checks']
    assert base.digest(OUT / 'build.json') == plan['build']
    hashes_match(plan['sources'], ROOT)
    hashes_match(plan['helpers'])
    hashes_match(plan['guards'])
    hashes_match(plan['dependencies'], base.GAME)
    cache = Path(plan['cache'])
    assert base.safe(base.cache_path(), base.cache_path()) == cache.resolve()
    before, after, written = {}, {}, []
    for name, record in plan['files'].items():
        target = safe_target(name, cache)
        source = base.safe(record['source'], ROOT)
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
                if path.exists():
                    safe_target(path, cache).unlink()
            else:
                path.write_bytes(before[path])
        raise
    before.clear()
    after.clear()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    plan['cleaned_bytes'] = base.cleanup() + cleanup_probe()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Installed/hash-verified; cleaned {plan["cleaned_bytes"]/1024**2:.1f} MiB. DATA and existing cache preserved; game not launched.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(json.loads(PLAN.read_text()))
        print('PASS installed hashes, protected native DATA/shaders/dependencies and embedded animation')
    elif args.apply:
        apply()
    else:
        prepare()
