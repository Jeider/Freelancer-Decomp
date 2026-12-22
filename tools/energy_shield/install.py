"""Verify the isolated RP9 client and install the single static VisEffect opt-in."""
import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/stations/energy_shield/feeds'
BUILD = OUT / 'build'
GAME = Path('D:/Games/FL_MOD')
CLIENT = 'bin/freelancer.exe'
PDB = 'bin/freelancer.pdb'
SHADER = 'DATA_EXTRA/SHADERS/energy_shield.hlsl'
EFFECTS = 'DATA/FX/MOD/mod_ale.ini'
MANIFEST = OUT / 'verified.json'
spec = importlib.util.spec_from_file_location('abi', ROOT / 'tools/tractor_magnet/build.py')
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)
abi.OUT = OUT
abi.BUILD = abi.base.BUILD = BUILD
safe = abi.base.safe


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def original(name):
    target = safe(GAME / name, GAME)
    return target.read_bytes() if target.exists() else None


def opt_in(data):
    # MOD/mod_ale.ini is hand-authored. The generated registry is FX/GENERATED/gen_ale.ini.
    nl = b'\r\n' if b'\r\n' in data else b'\n'
    anchor = nl.join([b'[VisEffect]', b'nickname = msn3_base_shield',
                      br'alchemy = fx\mod\msn3_base_shield.ale', b'effect_crc = -4088188636', b''])
    assert data.count(anchor) == 1
    fields = nl.join([b'shader = energy_shield', b'shader_radius = 4000',
                      b'shader_color = 0.23, 0.90, 1.00', b''])
    feed = nl.join([b'shader_feed = rh_kgb, kgb_core, kgb_lasergen, gf_msn3_laser01_beam',
                    b'shader_feed_color = 0.32, 0.96, 0.54', b''])
    rest = data.split(anchor)[1]
    if rest.startswith(fields + feed):
        return data
    if rest.startswith(fields):
        assert b'shader_feed' not in rest.split(b'[', 1)[0].lower()
        return data.replace(anchor + fields, anchor + fields + feed)
    assert b'shader' not in rest.split(b'[', 1)[0].lower()
    return data.replace(anchor, anchor + fields + feed)


def updated():
    return {SHADER: (ROOT / SHADER).read_bytes(), EFFECTS: opt_in(original(EFFECTS)),
            PDB: (BUILD / PDB).read_bytes(), CLIENT: (BUILD / CLIENT).read_bytes()}


def client_toolset():
    # Whole-program optimisation requires the same MSVC version as the original link.
    _, env = abi.base.compiler_env()
    inputs = BUILD / 'obj/freelancer/freelancer.tlog/link.read.1.tlog'
    runtime = next(Path(line) for line in inputs.read_text(encoding='utf-16').splitlines()
                   if line.upper().endswith(r'\LIB\X86\MSVCRT.LIB'))
    vc = runtime.parents[2]
    compiler = vc / 'bin/Hostx64/x86'
    env['LIB'] = str(runtime.parent) + ';' + env['LIB']
    env['PATH'] = str(compiler) + ';' + env['PATH']
    return compiler, env


def prepare():
    compiler, env = client_toolset()
    exports = abi.pin_exports('freelancer.exe', 'freelancer', compiler, env)
    dependencies, imports = abi.base.verify_imports(('freelancer.exe',))
    dependencies['Common.dll'] = json.loads((BUILD / 'imports/source.json').read_text())['sha256']
    resource = abi.base.verify_resource(BUILD / CLIENT)
    data = updated()
    binary = data[CLIENT]
    for token in (b'shader_radius', b'shader_color', b'shader_feed\0', b'shader_feed_color',
                  br'SHADERS\energy_shield.hlsl', b'PSHalo'):
        assert token in binary, token
    before = {name: digest(original(name)) for name in data}
    after = {name: digest(value) for name, value in data.items()}
    sources = {}
    for name in ('energy_shield.cpp', 'energy_shield.h', 'particle_effect.cpp', 'vis_effect_arch.cpp',
                 'vis_effect_arch.h', 'cli_projectile_fx.cpp', 'cli_projectile_fx.h'):
        source = 'src/freelancer/Client/' + name
        sha = abi.digest(ROOT / source)
        assert bytes.fromhex(sha) in data[PDB], source
        sources[source] = sha
    report = dict(before=before, after=after, imports=imports, exports=exports,
                  resource_bytes=resource, dependencies=dependencies, sources=sources)
    MANIFEST.write_text(json.dumps(report, indent=2))
    print('Verified', imports, 'local imports,', exports, 'preserved exports,', resource, 'resource bytes')
    print('Before', before)
    print('After', after)


def clean_build():
    # Only files in this shield's private MSBuild directory, after successful verification.
    files = []
    for folder, children, names in os.walk(safe(BUILD, OUT), followlinks=False):
        for child in children:
            safe(Path(folder) / child, BUILD)
        for name in names:
            path = safe(Path(folder) / name, BUILD)
            if path.suffix.lower() not in ('.log', '.json'):
                files.append((path, path.stat()))
    for path, stamp in files:
        assert safe(path, BUILD).stat().st_mtime_ns == stamp.st_mtime_ns
        path.unlink()
    return sum(stamp.st_size for _, stamp in files)


def apply():
    # Load only the standalone DATA writer. Do not initialize Pythonlancer.
    spec = importlib.util.spec_from_file_location('data_folder', GAME / 'Assets/Pythonlancer/tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=GAME)
    report = json.loads(MANIFEST.read_text())
    for name, expected in report['sources'].items():
        assert abi.digest(ROOT / name) == expected, name
    for name, expected in report['dependencies'].items():
        assert abi.digest(GAME / 'bin' / name) == expected, name
    data = updated()
    before = {name: original(name) for name in data}
    assert {name: digest(value) for name, value in before.items()} == report['before']
    assert {name: digest(value) for name, value in data.items()} == report['after']
    abi.base.idle()
    written = []
    try:
        for name, value in data.items():
            path = safe(GAME / name, GAME)
            assert original(name) == before[name]
            if value == before[name]:
                continue
            if name == EFFECTS:
                written.append(name)
                folder.sync_data_file('FX/MOD/mod_ale.ini', value)
                continue
            with path.open('wb') as stream:
                written.append(name)
                stream.write(value)
        for name in data:
            assert digest(original(name)) == report['after'][name], name
        abi.base.verify_resource(GAME / CLIENT)
    except BaseException:
        for name in reversed(written):
            path = safe(GAME / name, GAME)
            if name == EFFECTS:
                folder.sync_data_file('FX/MOD/mod_ale.ini', before[name])
            elif before[name] is None:
                path.unlink()
            else:
                path.write_bytes(before[name])
        raise
    before.clear()
    report['installed'] = written
    receipt = OUT / 'installed.json'
    receipt.write_text(json.dumps(report, indent=2))
    report['cleaned_bytes'] = clean_build()
    receipt.write_text(json.dumps(report, indent=2))
    print('Installed and verified', written, 'cleaned', report['cleaned_bytes'], 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    apply() if args.apply else prepare()
