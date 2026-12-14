"""Check, build and install the second model LOD for the distant [Band] layer."""
from pathlib import Path
import argparse
import json
import shutil
import sys

import band_lod as band
import install_band_fade as previous

ROOT = band.ROOT
FADE_INSTALL = band.OUT / 'installation.json'
base = band.client.base
FILES = ('freelancer.exe', 'freelancer.pdb')
band.SOURCES += ('tools/nebula_control/band_lod2.py',)


def configure(out):
    global OUT, BUILD, PROBE, PLAN
    OUT = out
    BUILD, PROBE = OUT / 'build', OUT / 'probe'
    PLAN = OUT / 'installation.json'
    band.OUT, band.BUILD, band.PROBE = OUT, BUILD, PROBE
    band.hidden.OUT = OUT
    base.OUT, base.BUILD = OUT, BUILD


configure(band.OUT / 'lod2')


def match(records, root=Path()):
    for name, expected in records.items():
        assert base.digest(root / name) == expected, 'Changed file: ' + name


def source_hashes():
    # Freeze the complete shared source tree while compiling this client.
    return {str(path.relative_to(ROOT)): base.digest(path)
            for path in sorted((ROOT / 'src').rglob('*'))
            if path.is_file() and path.suffix in ('.cpp', '.h', '.inl', '.vcxproj', '.props', '.rc')
            and not path.is_relative_to(ROOT / 'src/obj')}


def build():
    free = shutil.disk_usage(ROOT).free
    print('Free GiB:', round(free / 1024**3, 2), flush=True)
    assert free > 4 * 1024**3
    checked = json.loads((OUT / 'checks.json').read_text())
    assert checked['passed'] and checked['sources'] == band.hashes()
    sources = source_hashes()
    band.client.OUT, band.client.BUILD = OUT, BUILD
    arguments = sys.argv
    sys.argv = [str(band.client.__file__)]
    try:
        band.client.main()
    finally:
        sys.argv = arguments
    assert sources == source_hashes(), 'Source tree changed during compilation'
    assert checked['sources'] == band.hashes()
    dependencies, count = base.verify_imports(('freelancer.exe',))
    animation = base.verify_resource(BUILD / 'bin/freelancer.exe')
    manifest = dict(sources=sources, checks=base.digest(OUT / 'checks.json'),
                    binaries={name: base.digest(BUILD / 'bin' / name) for name in FILES},
                    dependencies=dependencies, verified_imports=count,
                    embedded_animation_bytes=animation, game_launched=False)
    (OUT / 'build.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('PASS client built against installed dependencies; exports/imports and animation verified', flush=True)


def prepare():
    if PLAN.exists():
        assert not json.loads(PLAN.read_text())['installed'], 'Retain the completed installation report'
    built = json.loads((OUT / 'build.json').read_text())
    checked = json.loads((OUT / 'checks.json').read_text())
    assert built['checks'] == base.digest(OUT / 'checks.json') and checked['passed']
    assert checked['sources'] == band.hashes()
    match(built['sources'], ROOT)
    match(built['binaries'], BUILD / 'bin')
    match(built['dependencies'], base.GAME)
    match(checked['assets'])
    # The neighbouring task may have installed a newer client/Common since
    # the fade package. Preserve its current build, checked at link time above;
    # only the renderer and two shaders must still match that earlier package.
    fade = json.loads(FADE_INSTALL.read_text())
    assert fade['installed']
    for name, record in fade['files'].items():
        assert base.digest(Path(name)) == record['after'], name
    exports = json.loads((BUILD / 'client_exports.json').read_text())
    assert base.digest(base.GAME / 'freelancer.exe') == exports['installed_client_sha256']
    guards = [base.GAME / name for name in
              ('Common.dll', 'Common.pdb', 'Server.dll', 'Server.pdb', 'Content.dll',
               'RP9.dll', 'RP9.pdb', 'Shading.dll', 'nomad_legacy_engine.ini')]
    guards += list((base.GAME.parent / 'DATA_EXTRA/SHADERS').glob('*.hlsl'))
    plan = dict(installed=False, game_launched=False, cache_cleared=False,
                sources=built['sources'], dependencies=built['dependencies'],
                reports={name: base.digest(OUT / name) for name in ('build.json', 'checks.json')},
                installer=base.digest(Path(__file__)),
                guards={str(path): base.digest(path) for path in guards},
                files={str(base.GAME / name): dict(before=base.digest(base.GAME / name),
                       after=built['binaries'][name]) for name in FILES})
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('Ready: client and symbols only; renderer, shaders and configuration preserved')


def verify(plan):
    assert plan['installed']
    for name, record in plan['files'].items():
        assert base.digest(Path(name)) == record['after'], name
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)


def apply():
    base.idle()
    plan = json.loads(PLAN.read_text())
    assert not plan['installed'] and plan['installer'] == base.digest(Path(__file__))
    match(plan['reports'], OUT)
    match(plan['sources'], ROOT)
    match(plan['guards'])
    match(plan['dependencies'], base.GAME)
    before, after, written = {}, {}, []
    assert set(plan['files']) == {str(base.GAME / name) for name in FILES}
    for name in FILES:
        target = base.safe(base.GAME / name, base.GAME)
        source = base.safe(BUILD / 'bin' / name, BUILD)
        record = plan['files'][str(base.GAME / name)]
        assert base.digest(target) == record['before'] and base.digest(source) == record['after'], name
        before[target], after[target] = target.read_bytes(), source.read_bytes()
    base.idle()
    try:
        for path, data in after.items():
            written.append(path)
            path.write_bytes(data)
        plan['installed'] = True
        verify(plan)
        base.verify_resource(base.GAME / 'freelancer.exe')
    except BaseException:
        for path in reversed(written):
            path.write_bytes(before[path])
        raise
    before.clear()
    after.clear()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    previous.OUT = OUT
    plan['cleaned_bytes'] = base.cleanup() + previous.cleanup_probe()
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Installed and hash-verified; cleaned {plan["cleaned_bytes"] / 1024**2:.1f} MiB; game not launched')


def main(entry=__file__):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'build', 'prepare', 'apply', 'verify'))
    action = parser.parse_args().action
    band.hidden.run_hidden(action, entry)
    if action == 'check':
        band.check()
    elif action == 'verify':
        verify(json.loads(PLAN.read_text()))
        print('PASS installed client and preserved renderer/shaders/dependencies')
    else:
        globals()[action]()


if __name__ == '__main__':
    main()
