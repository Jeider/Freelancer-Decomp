"""Exercise HUD_Health using the installed Win32 components, without launching the game.

Run without arguments for the full ship list. Use --all-guns followed by ship
nicknames to try every distinct model declared for a forward weapon slot.
"""
import argparse
from pathlib import Path
import collections
import json
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
COMMON = ROOT / 'src/Common'
OUT = ROOT / 'out/targeting_hud/health_wire'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def source(file, start, end):
    text = file.read_text('utf8')
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


def production():
    math = source(CLIENT / 'engine_init.cpp', 'I3DMathEngine* __cdecl Acquire3DMathEngine()', "// freelancer.exe's own port helper")
    attach = source(COMMON / 'common_cattachment.cpp', '    struct FHardpointData', '\n}\n\nCAttachmentObj::~')
    gun = COMMON / 'common_cegun.cpp'
    joints = source(gun, 'static void BindTurretJoints(', 'bool CEGun::Connect(')
    frame = source(gun, 'void CEGun::ComputeTurretFrame()', 'void CEGun::DecomposeJointMotion(')
    health = CLIENT / 'hud_health.cpp'
    helpers = source(health, '    using WireInstances', '\n}\n\nbool HealthIsDamageMessage')
    sample = source(health, '    auto* engine = DALib::Engine;\n    void* const copy = engine->CreateInstance',
                    '\n}\n\nvoid HUD_Health::RestoreSavedState')
    # Stand-ins provide only inventory, channel IDs and archetype handles.
    # All hierarchy, hardpoint, joint, animation and math operations are native.
    pose = (joints + frame + helpers).replace('CEGun', 'TestGun').replace('Archetype::Ship', 'TestArch')
    sample = sample.replace('CEquipTraverser walk(EquipTypeGun);', 'TestWalk walk;').replace('CEGun::cast(equip)', 'equip')
    picker = source(CLIENT / 'hud_target.cpp', 'FHudSpherePick::FHudSpherePick(', '// =====================================')
    # The standalone DACOM host has no RenderManager. Query the same VMeshWire from
    # the loaded part's archetype instead of its render instance.
    cache = source(CLIENT / 'part_cache.cpp', '#include "part_cache.h"', '// FUN_00406230 (thiscall')
    build = source(CLIENT / 'part_cache.cpp', 'namespace\n{\n    // The record search', 'namespace\n{\n    // DAT_005c7608')
    build = build.replace('Engine->QueryInstance(', 'queryPart(')
    return (math + attach + '\n' + pose + '\n' + picker + '\n' + cache + '\n' + build +
            '\nstatic void buildPose(TestShip* ship, TestArch* arch, FPartPose& wirePose)\n{\n' + sample + '\n}\n')


def cases():
    text = (GAME / 'DATA/SHIPS/shiparch.ini').read_text('latin1')
    for section in re.split(r'(?im)^\[ship\]\s*$', text)[1:]:
        block = section.split('[')[0].lower()
        fields = dict(re.findall(r'(?m)^(nickname|da_archetype)\s*=\s*([^;\r\n]+)', block))
        if 'da_archetype' not in fields:
            continue
        path = GAME / 'DATA' / fields['da_archetype'].strip()
        if path.suffix != '.cmp' or not path.is_file():
            continue
        name = fields['nickname'].strip()
        mounts = sorted(set(re.findall(r'\bhpweapon\d+\b', block)))
        data = path.read_bytes().lower()
        if not mounts and b'sc_launch extend\0' not in data:
            continue
        if b'vmeshwire' not in data:
            continue
        yield name, path, mounts


def gun_models():
    text = (GAME / 'DATA/EQUIPMENT/weapon_equip.ini').read_text('latin1')
    paths = set()
    for section in re.split(r'(?im)^\[gun\]\s*$', text)[1:]:
        block = section.split('[')[0].lower()
        if not re.search(r'(?m)^hp_gun_type\s*=\s*hp_gun', block):
            continue
        path = re.search(r'(?m)^da_archetype\s*=\s*([^;\r\n]+)', block)
        if path:
            paths.add(GAME / 'DATA' / path[1].strip())
    return sorted(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all-guns', action='store_true')
    parser.add_argument('ships', nargs='*')
    options = parser.parse_args()
    output = OUT / 'guns' if options.all_guns else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    output.mkdir(exist_ok=True)
    compiler, env = compiler_env()
    env['INCLUDE'] += ';C:/DXSDK/Include'
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        tmp = Path(folder)
        (tmp / 'production.inl').write_text(production(), encoding='utf8')
        cfg = tmp / 'engine.cfg'
        cfg.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') + '\\\n'
                       '[Libraries]\nReadFile.dll\nx86math.dll\n' + str(GAME / 'bin/EngBase.dll') +
                       '\n' + str(GAME / 'bin/RendComp.dll') + '\n[Engine]\nAnimation\nHardpoint\nVMeshWire\n')
        test = Path(__file__).with_name('test_health_wire.cpp')
        args = [compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/utf-8', '/MD', '/O2',
                '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS', '/arch:IA32',
                '/I' + str(ROOT / 'src/include'), '/I' + str(CLIENT), '/I' + str(COMMON), '/I' + str(tmp),
                test, '/Fecheck.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'DALib.lib', 'dacom.lib']
        compile_result = subprocess.run(args, cwd=tmp, env=env, capture_output=True)
        (output / 'compile.log').write_bytes(compile_result.stdout + compile_result.stderr)
        if compile_result.returncode:
            print((compile_result.stdout + compile_result.stderr).decode('mbcs', errors='replace')[:2400])
            compile_result.check_returncode()
        models = [case for case in cases() if not options.ships or case[0] in options.ships]
        assert models and set(options.ships).issubset({name for name, _, _ in models})
        models.sort(key=lambda case: case[0] not in ('co_elite', 'rh_elite'))
        manifest = tmp / 'ships.txt'
        guns = gun_models() if options.all_guns else [GAME / 'DATA/equipment/models/weapons/rh_thrustgun.cmp']
        assert guns
        failures = []
        # Multiple archetypes reuse the same VMeshLibrary names. Load each pair
        # in a fresh host, including identical CMPs with distinct nicknames.
        with (output / 'check.log').open('wb') as log, (output / 'engine.log').open('wb') as diagnostics:
            for gun in guns:
                log.write(f"MODEL {gun.name}\n".encode('ascii'))
                for name, path, mounts in models:
                    manifest.write_text(f"{name} {path} {len(mounts)} {' '.join(mounts)}\n")
                    result = subprocess.run([tmp / 'check.exe', cfg, manifest, gun], cwd=tmp, env=env,
                                            capture_output=True, timeout=15)
                    log.write(result.stdout)
                    diagnostics.write(result.stderr)
                    if result.returncode:
                        failures.append((gun.name, name, result.returncode, result.stderr[-135:]))
        if failures:
            print(len(failures), failures[:5])
        summary = collections.Counter()
        for line in (output / 'check.log').read_text('latin1').splitlines():
            if line.startswith('PASS '):
                summary['ships'] += 1
                for field in line.split()[2:]:
                    key, value = field.split('=')
                    summary[key] += int(value)
        assert not failures and summary['ships'] == len(models) * len(guns)
        if options.all_guns:
            summary['weapon_models'] = len(guns)
        (output / 'checks.json').write_text(json.dumps(summary, indent=2))
        print(dict(summary))


if __name__ == '__main__':
    main()
