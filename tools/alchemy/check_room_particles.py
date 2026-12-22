"""Use the RU game libraries to exercise the room particle holder without a game process."""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/crash_diagnostics/rh_biz_cityscape'
GAME = Path('D:/Games/FL_MOD')
CLIENT = ROOT / 'src/freelancer/Client'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
sys.path.insert(0, str(ROOT / 'tools/m02_m08_cutscenes'))
from build_asf_hq import compiler_env
from binary import read_binary


def traffic_cues(path):
    scripts = GAME / 'DATA/SCRIPTS/BASES'
    names = set()
    with path.open('w') as stream:
        for script in sorted(scripts.glob('??_??_cityscape_traffic_01.thn')):
            if script.name[:2].lower() not in ('rh', 'br', 'li', 'ku'):
                continue
            scene = read_binary(script.read_bytes())
            effects = {e['entity_name']: e['template_name'] for e in scene['entities']
                       if e['type'] in (13, 'PSYS')}
            cues = []
            for start, event, targets, props in scene['events']:
                if event in (13, 'START_PSYS'):
                    name = effects[targets[0]]
                    names.add(name)
                    cues.append((round(start * 1000), round((start + props['duration']) * 1000), name))
            print(script.stem, round(scene['duration'] * 1000), len(cues), file=stream)
            for cue in cues:
                print(*cue, file=stream)
    assert 'gf_rh_smallengine01_fire' in names
    return sorted(names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dll', type=Path, default=GAME / 'bin/alchemy.dll')
    parser.add_argument('--legacy', action='store_true', help='Confirm the pre-fix failure without drawing it')
    parser.add_argument('--simulation', action='store_true', help='Replay the same moving emitters on both paths')
    parser.add_argument('--reference', type=Path, help='Previous Alchemy build with the same particle layout')
    args = parser.parse_args()
    dll = args.dll.resolve(strict=True)
    assert dll.name.lower() == 'alchemy.dll'
    compiler, env = compiler_env()
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    output = ROOT / 'out/nomad_legacy_engine/adaptive_effects/simulation' if args.simulation else OUT
    output.mkdir(parents=True, exist_ok=True)
    if output.resolve() != output:
        raise ValueError(output)
    with tempfile.TemporaryDirectory(dir=output) as work:
        tmp = Path(work)
        config = tmp / 'engine.cfg'
        config.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') +
                          '\\\n[Libraries]\nReadFile.dll\nx86math.dll\nsystem.dll\nRP9.dll\n'
                          'Shading.dll\nRendComp.dll\n' + str(dll) + '\n'
                          '[System]\nDirectX9\nTextureLibrary\nAlchemy\nFxRuntime\n')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
                        '/D_ITERATOR_DEBUG_LEVEL=1', '/arch:IA32', '/O2',
                        *(['/DCHECK_SIMULATION', '/I' + str(ROOT / 'src/alchemy')] if args.simulation else []),
                        '/I' + str(ROOT / 'src/include'), '/I' + str(CLIENT),
                        Path(__file__).with_suffix('.cpp').resolve(), CLIENT / 'lights_camera.cpp',
                        '/Fecheck.exe', '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'DALib.lib', 'dacom.lib'],
                       cwd=tmp, env=env, check=True)
        if args.simulation:
            modes = ['serial', 'worker', 'disabled']
            if args.reference:
                modes.append('reference')
            for mode in modes:
                library = args.reference.resolve(strict=True) if mode == 'reference' else dll
                assert library.name.lower() == 'alchemy.dll'
                if mode == 'reference':
                    config.write_text(config.read_text().replace(str(dll), str(library)))
                enabled = int(mode != 'disabled')
                (tmp / 'nomad_legacy_engine.ini').write_text(f'[Render]\nparallel_effects = {enabled}\n')
                subprocess.run([tmp / 'check.exe', config, GAME / 'DATA', library, mode, tmp / mode],
                               cwd=tmp, env=env, check=True, timeout=60)
            serial = (tmp / 'serial').read_bytes()
            for mode in modes[1:]:
                assert serial and serial == (tmp / mode).read_bytes(), mode
            print('PASS: identical transforms, lifetime and particle data', len(serial), 'bytes')
            return
        engines = ['gf_rh_smallengine01_fire'] if args.legacy else traffic_cues(tmp / 'traffic.txt')
        subprocess.run([tmp / 'check.exe', config, GAME / 'DATA', dll,
                        'legacy' if args.legacy else 'fixed', *engines],
                       cwd=tmp, env=env, check=True, timeout=60)


if __name__ == '__main__':
    main()
