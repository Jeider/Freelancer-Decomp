'''Check the equipment room wing controls with the installed animation engine.'''
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
OUT = ROOT / 'out/ship_parking/shipdealer/wing_preview/base_and_scenes'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env
sys.path.insert(0, str(ROOT / 'tools/train_courier'))
from check_transfer_docking import block
sys.path.insert(0, str(ROOT / 'tools/room_materials'))
import import_installed


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = (CLIENT / 'gf_object_ship.cpp').read_text('utf8')
    begin = source.index('bool FObjectShip::ShouldLoadWingScripts()')
    methods = source[begin:source.index('void FObjectShip::RebuildModel()', begin)]
    launch = source[source.index('void FObjectShip::PlayLaunchScript()'):]
    methods += 'void FObjectShip::Launch(){\n'
    methods += block(launch, 'if (WingPlayback != ~0ul)') + '\n}\n'
    methods += block(source, 'void __cdecl FObjectShip::OnScriptStopped(') + '\n'
    spawn = (CLIENT / 'gf_script_spawn.cpp').read_text('utf8')
    compound = (CLIENT / 'gf_thorn_compound.cpp').read_text('utf8')
    scene = block(spawn, 'bool InitialWingsExtended(') + '\n'
    scene += block(spawn, 'bool SceneWingsExtended(') + '\n'
    scene += block(spawn, 'void BindSceneWings(') + '\n'
    for signature in ['GENRESULT DACOM_API FThornCompound::StartMotion(',
                      'GENRESULT DACOM_API FThornCompound::StopMotion(',
                      'void FThornCompound::ResetMotionSlots()', 'void FThornCompound::Stop()']:
        scene += block(compound, signature) + '\n'

    # Share the engine setup and the recursive joint capture with the static preview test.
    preview = Path(__file__).with_name('test_wings.cpp').read_text('utf8')
    helpers = preview[:preview.index('struct WinControl')]
    helpers += preview[preview.index('using Pose ='):preview.index('static void check(')]
    setup = preview[preview.index('    FDUMP = logDump;'):preview.index('    assert(argc >= 4')]
    setup += preview[preview.index('    DALib::Dacom = DACOM_Acquire();'):preview.index('    ShipViewControl view;')]

    compiler, env = compiler_env()
    env['INCLUDE'] += ';C:/DXSDK/Include'
    env['PATH'] = str(GAME / 'bin') + ';' + env['PATH']
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        tmp = Path(work)
        import_installed.OUT = tmp / 'imports'
        import_installed.main()
        (tmp / 'engine_helpers.inc').write_text(helpers, encoding='utf8')
        (tmp / 'wing_motion.inc').write_text(methods, encoding='utf8')
        (tmp / 'scene_motion.inc').write_text(scene, encoding='utf8')
        (tmp / 'engine_setup.inc').write_text(setup, encoding='utf8')
        # Only the hand-written engine section. No game or user preferences are loaded.
        config_text = (ROOT / 'bin/nomad_legacy_engine.ini').read_bytes()
        wings = config_text.split(b'[ThornWings]', 1)[1].split(b'[ModServer]', 1)[0]
        (tmp / 'nomad_legacy_engine.ini').write_bytes(b'[ThornWings]' + wings)
        config = tmp / 'engine.cfg'
        config.write_text('[DACOM]\nIgnoreDACOMEnv = true\nDllPath = ' + str(GAME / 'bin') + '\\\n'
                          '[Libraries]\nReadFile.dll\nx86math.dll\n' + str(GAME / 'bin/EngBase.dll') +
                          '\nThorn.dll\n[Engine]\nAnimation\nHardpoint\n')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/MD', '/utf-8',
                        '/I' + str(ROOT / 'src/include'), '/I' + str(CLIENT), '/I' + work,
                        Path(__file__).with_name('test_equipment_wings.cpp').resolve(),
                        CLIENT / 'anim_script_set.cpp', '/Fecheck.exe',
                        '/link', '/LIBPATH:' + str(ROOT / 'bin'), import_installed.OUT / 'Common.lib',
                        'DALib.lib', 'dacom.lib'],
                       cwd=tmp, env=env, check=True)

        # Keep each nickname even if two ships use the same CMP.
        ini = (GAME / 'DATA/SHIPS/shiparch.ini').read_text('latin1')
        models = {}
        for section in re.split(r'(?im)^\[ship\]\s*$', ini)[1:]:
            fields = dict(re.findall(r'(?m)^(nickname|da_archetype)\s*=\s*([^;\r\n]+)',
                                     section.split('[')[0].lower()))
            if 'da_archetype' not in fields:
                continue
            name = fields['nickname'].strip()
            models[name] = GAME / 'DATA' / fields['da_archetype'].strip()

        command = [tmp / 'check.exe', config, GAME / 'DATA/SCRIPTS/MOD/m07_omega13.thn']
        for name, path in models.items():
            if path.suffix != '.cmp' or not path.is_file():
                continue
            mesh = path.read_bytes().lower()
            motion = b'sc_extend wing\0' in mesh or b'sc_launch extend\0' in mesh
            command.extend([name, path, 'yes' if motion and name != 'rh_elite' else 'no'])

        result = subprocess.run(command, cwd=tmp, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=60)
        (OUT / 'motion.log').write_bytes(result.stdout)
        if result.returncode:
            print(result.stdout[-1000:].decode(errors='replace'))
        result.check_returncode()
        count = result.stdout.count(b'PASS ')
        assert count == (len(command) - 3) // 3
        assert b'PASS rh_elite hidden' in result.stdout and b'PASS br_freighter hidden' in result.stdout
        print(f'PASS {count} archetypes including {command.count("yes")} animated')


if __name__ == '__main__':
    main()
