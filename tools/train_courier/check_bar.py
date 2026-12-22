"""Execute current bar decisions and courier configuration against selected DATA.

Compile the bar and server issue paths against the installed Common.dll.
The player, scene, controller registry and world are simulated. For installed
dialogs also query the installed Server.dll unless preparing a replacement.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from check_orders import function, compiler_env
from export import sections, one

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = Path('D:/Games/FL_MOD/DATA')


def bindings(data):
    """Follow the same catalogs/RTC links as RpgContactsEnter, not a stale export."""
    inputs, owners, errors = set(), [], []
    for catalog in ('contacts.ini', 'parking_contacts.ini', 'courier_contacts.ini'):
        path = data / 'RPG' / catalog
        inputs.add(path)
        for kind, row in sections(path):
            if kind != 'rpgcontact' or one(row, 'enabled').lower() not in ('true', '1'):
                continue
            rtc = data / one(row, 'rtc').replace('\\', '/')
            inputs.add(rtc)
            if not rtc.is_file():
                errors.append(f'{path}: missing RTC {rtc}')
                continue
            for header, values in sections(rtc):
                if header != 'characterencounter' or not one(values, 'dialog'):
                    continue
                dialog = data / one(values, 'dialog').replace('\\', '/')
                inputs.add(dialog)
                if not dialog.is_file():
                    errors.append(f'{rtc}: missing dialog {dialog}')
                    continue
                rows = list(sections(dialog))
                if not any(k == 'dialogchoice' and one(v, 'action') == 'start_train_courier' for k, v in rows):
                    continue
                base = one(row, 'base')
                location = [part.strip().lower() for part in one(values, 'location').split(',')]
                if location != [base.lower(), 'bar'] or one(values, 'choices').lower() not in ('true', '1'):
                    errors.append(f'{rtc}: courier conversation is not enabled in the matching base bar')
                for k, v in rows:
                    if k == 'dialog':
                        if one(v, 'courier_base') != base:
                            errors.append(f'{dialog}: courier_base differs from contact {base}')
                        group = one(v, 'session_group') or one(v, 'scene_group')
                        scene = data / f'SCRIPTS/RPG/{group}/conversation.thn'
                        inputs.add(scene)
                        if not scene.is_file():
                            errors.append(f'{dialog}: missing conversation {scene}')
                owners.append((base, dialog))
    # Explicit supported feature requirements; do not infer coverage from an
    # incomplete catalog and silently pass after an owner disappears.
    expected = {'br_avl_01', 'br_cam_01', 'br_wrw_01', 'br_wrw_02',
                'ku_hkd_01', 'ku_hns_01', 'ku_ksu_01', 'ku_ksu_03', 'ku_tgk_01',
                'li_cal_01', 'li_col_01', 'li_for_01', 'li_mnh_01', 'li_mnh_03',
                'rh_ber_01', 'rh_ber_04', 'rh_biz_01', 'rh_stut_01', 'rh_stut_04'}
    actual = {base for base, _ in owners}
    missing = {name + '_base' for name in expected} - actual
    if missing:
        errors.append('Missing courier owners: ' + ', '.join(sorted(missing)))
    if len(actual) != len(owners):
        errors.append('Duplicate courier owners at a base')
    return owners, inputs, errors


def bismarck_speech(data, dialog):
    """Verify the localized files required by FDialog::StartLine in a live installation."""
    rows = sections(dialog)
    group = one(rows[0][1], 'scene_group')
    if group != 'rm0216':
        raise RuntimeError(f'{dialog}: expected Bismarck scene group rm0216')
    files = {data / f'AUDIO/RPG/{group}_sounds.ini'}
    for kind, row in rows:
        if kind not in ('dialognode', 'dialogchoice'):
            continue
        role = 'vendor' if kind == 'dialognode' else 'player'
        if not one(row, 'fragment'):
            raise RuntimeError(f'{dialog}: missing {role} speech. Regenerate rm0216 with Pythonlancer.')
        for fragment in row['fragment']:
            for language, bank in [('ru', 'MOD'), ('en', 'MOD_ENG')]:
                files.add(data / f'SCRIPTS/RPG/{group}/{language}/{fragment}.thn')
                files.add(data / f'AUDIO/{bank}/RPG/{group}/{fragment}_l001_{role}.wav')
    for path in sorted(files):
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError(f'Missing Bismarck speech file: {path}')
    return files


def main(data=DEFAULT_DATA, report=None, bismarck_dialog=None, planned_dialogs=None, source_only=False):
    data = Path(data).resolve()
    report = Path(report or ROOT / 'out/train_courier/checks/vendor.json')
    report.parent.mkdir(parents=True, exist_ok=True)
    evidence = {'status': 'running', 'data': str(data), 'scope': 'bar functions; engine boundary simulated'}
    report.write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    try:
        owners, inputs, errors = bindings(data)
        if errors:
            raise RuntimeError('\n'.join(errors))
        if planned_dialogs is not None:
            assert set(planned_dialogs) == {base for base, path in owners}
            evidence['planned_dialogs'] = {key: hashlib.sha256(value).hexdigest()
                                           for key, value in planned_dialogs.items()}
        elif bismarck_dialog is None:
            inputs.update(bismarck_speech(data, dict(owners)['rh_biz_01_base']))
            for base, path in owners:
                dialog = sections(path)
                header = dialog[0][1]
                choices = [row for kind, row in dialog if kind == 'dialogchoice'
                           and one(row, 'node') == one(header, 'start')]
                if (one(header, 'scene_group') != 'rm0216' or not choices
                        or one(choices[0], 'action') != 'start_train_courier'
                        or one(choices[0], 'first_wagons') != '0'):
                    raise RuntimeError(f'{base}: expected a cargo license as the first choice in {path}')
            if not source_only:
                probe = ROOT / 'tools/cargo_loading/route/check_runtime.py'
                detail = report.with_name(report.stem + '_runtime.json')
                evidence['runtime'] = str(detail)
                subprocess.run([sys.executable, '-B', str(probe), '--data', str(data),
                                '--report', str(detail)], check=True)
                evidence['scope'] = 'Installed Server.dll availability and simulated bar mission start'
                inputs.add(data.parent / 'bin/Server.dll')
        inputs.update(data / p for p in ('UNIVERSE/universe.ini', 'InitialWorld.ini',
                      'MISSIONS/CargoRoute/contracts.ini',
                      'MISSIONS/CargoRoute/route.ini', 'EQUIPMENT/comm_equip.ini',
                      'EQUIPMENT/GENERATED/comm_equip.ini',
                      'MISSIONS/TrainCourier/courier.ini', 'MISSIONS/TrainCourier/catalog.ini',
                      'MISSIONS/TrainCourier/descriptions.ini'))
        sources = [ROOT / 'src/Content/RpgDialog.cpp', ROOT / 'src/Content/TrainCourier.cpp',
                   ROOT / 'src/include/train_courier_state.h', ROOT / 'src/include/ship_parking.h',
                   Path(__file__), ROOT / 'tools/train_courier/vendor_fixture.h',
                   ROOT / 'tools/train_courier/test_vendor.cpp']
        inputs.update(sources)
        runtime = ROOT / 'src/Server/cargo_route_runtime.inl'
        route = ROOT / 'src/Content/CargoRoute.cpp'
        actions = ROOT / 'src/Content/MissionAct.cpp'
        inputs.update((runtime, route, actions, data.parent / 'bin/Common.dll'))
        inputs.update(ROOT / 'src/include' / name for name in
                      ('cargo_route_config.h', 'cargo_route_bridge.h', 'cargo_route_state.h',
                       'cargo_route_catalog.h', 'cargo_route_save.h', 'cargo_route_history.h', 'rpg_fragment_rotation.h'))
        inputs.update(ROOT / p for p in ('tools/train_courier/check_orders.py',
                      'tools/train_courier/export.py', 'tools/nebula_control/build_asf_hq.py'))
        before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs)}
        dialog, courier = (p.read_text(encoding='utf-8') for p in sources[:2])
        server = runtime.read_text(encoding='utf-8')
        content = route.read_text(encoding='utf-8')
        # Stop at the next command. No world tick, save or UI operations run in the bar.
        dispatch = function(server, 'int routeDispatch(')
        issue = dispatch[:dispatch.index('    if(p.command==Command::Load)')] + '    return 0;\n}'
        route_code = server[server.index('constexpr char LicenseRoute'):server.index('std::vector<std::string> routeFiles()')]
        route_code += '\n'.join(function(server, marker) for marker in
                                ('bool routeValidGoods(', 'bool readRoute(', 'CargoRoute::Catalog const& routeCatalog(',
                                 'bool routeLicense(', 'void routeDescribeOffer(', 'void routeDescribe('))
        route_code += '\n' + issue + '\n' + function(content, 'CargoRoute::Result CargoRouteOffer(')
        native = '\n'.join(function(courier, name) + suffix for name, suffix in (
            ('struct Point ', ';'), ('Matrix pointOrientation(', ''), ('struct Config ', ';'),
            ('Point const* boardingPoint(', ''), ('bool TrainCourierCanStart(', '')))
        native += '\n' + '\n'.join(function(dialog, 'struct ' + name) + ';'
                    for name in ('Choice', 'Node', 'Dialog', 'SpokenConversation', 'ParkingConversation'))
        native += '\n#include "vendor_boundaries.inc"\n'
        native += '\n'.join(function(dialog, name) for name in (
            'bool ValidGroup(', 'bool ValidFragment(', 'std::wstring Widen(',
            'Dialog* FindDialog(', 'Node* FindNode(', 'void ReadNode(', 'void ReadChoice(',
            'void ReadDialogHeader(', 'bool StartScript(', 'unsigned RpgDialogLoadFile(',
            'extern "C" unsigned __cdecl RpgDialogStart(',
            'extern "C" unsigned __cdecl RpgDialogBeginSession(',
            'extern "C" char const* __cdecl RpgDialogFragment(',
            'extern "C" unsigned __cdecl RpgDialogEscape(',
            'extern "C" unsigned __cdecl RpgDialogChoose('))
        out = ROOT / 'src/obj/train_courier/vendor'
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='run_', dir=out) as temp:
            temp = Path(temp)
            (temp / 'vendor_runtime.inc').write_text(native, encoding='utf-8')
            (temp / 'vendor_route.inc').write_text(route_code, encoding='utf-8')
            execute = function(actions.read_text(encoding='utf-8'), 'bool ActNnPath::Execute(')
            (temp / 'vendor_nnpath.inc').write_text(execute, encoding='utf-8')
            # Run the real MissionStart branch. No heartbeat or in-flight events occur in the bar.
            message = function(content, 'void HandleMissionMessage(')
            start = message[:message.index('        unsigned ship=0;')] + '\n}'
            constructor = '\n'.join([function(content, 'void updateBriefing('),
                                     function(content, 'void launchObjective('),
                                     function(content, 'void updatePath('),
                                     function(content, 'void updateObjective('),
                                     function(content, 'RouteMission(unsigned const*'), start])
            (temp / 'vendor_constructor.inc').write_text(constructor, encoding='utf-8')
            (temp / 'vendor_cancel.inc').write_text(function(content, 'void CancelCargoRouteIssue('),
                                                     encoding='utf-8')
            fixture = sources[-2].read_text(encoding='utf-8')
            prefix, boundaries = fixture.split('// BEGIN DIALOG BOUNDARIES\n')
            (temp / 'vendor_fixture.inc').write_text(prefix, encoding='utf-8')
            (temp / 'vendor_boundaries.inc').write_text(boundaries, encoding='utf-8')
            lines = '\n'.join('checkOwner(' + json.dumps(base) + ',' +
                    json.dumps(str(path.relative_to(data)).replace('\\', '/')) + ');' for base, path in owners)
            if planned_dialogs is not None:
                # Keep the exact dry-run bytes outside MSVC's string literals.
                lines = ''
                for index, (base, content) in enumerate(planned_dialogs.items()):
                    path = temp / f'dialog_{index}.bin'
                    path.write_bytes(content)
                    lines += f'checkPlannedOwner({json.dumps(base)}, "{path.name}");\n'
            (temp / 'vendor_owners.inc').write_text(lines, encoding='utf-8')
            compiler, env = compiler_env()
            env['PATH'] = str(data.parent / 'bin') + os.pathsep + env['PATH']
            evidence['compiler'] = str(compiler / 'cl.exe')
            exe = temp / 'check.exe'
            subprocess.run([str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/O2', '/utf-8',
                            '/MD', '/D_ITERATOR_DEBUG_LEVEL=1', '/D_CRT_SECURE_NO_WARNINGS',
                            '/I' + str(ROOT / 'src/include'), '/I' + str(temp),
                            str(sources[-1]), '/Fo' + str(temp / 'check.obj'), '/Fe' + str(exe),
                            '/link', '/LIBPATH:' + str(ROOT / 'bin'), 'Common.lib', 'dacom.lib'],
                           env=env, cwd=temp, check=True)
            command = [str(exe), str(data)]
            if bismarck_dialog is not None:
                command.append('--planned-bismarck')
                evidence['planned_bismarck_sha256'] = hashlib.sha256(bismarck_dialog).hexdigest()
            subprocess.run(command, input=bismarck_dialog, cwd=temp, env=env, check=True)
        after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs)}
        if before != after:
            raise RuntimeError('Inputs changed during checks; rerun against a stable DATA/source set')
        evidence.update(status='passed', owners=1 if bismarck_dialog is not None else len(owners),
                        wagon_options=[],
                        bismarck=dict(controller='CargoRoute', route='rh_bremen_delivery',
                                      vehicle='ge_transport_player', containers=2), inputs=before)
    except Exception as exc:
        evidence.update(status='failed', error=str(exc))
        raise
    finally:
        report.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Report:', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=DEFAULT_DATA)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--source-only', action='store_true',
                        help='Pre-build check. The replacement Server.dll is tested after linking.')
    args = parser.parse_args()
    main(args.data, args.report, source_only=args.source_only)
