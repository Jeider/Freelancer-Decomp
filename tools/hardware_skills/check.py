"""Offline hardware HUD regression and x86 production compilation; never launches the game."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

SOURCES = [ROOT / 'src/freelancer/Client' / name for name in
           ('hud_skills.cpp', 'hud_skills.h', 'hud_health.cpp', 'hud_health.h', 'hud_status_core.cpp',
            'hud_targeting.cpp', 'hud_targeting.h', 'hud_target_panel.cpp', 'hud_element_list.cpp',
            'hud_widescreen.cpp', 'hud_tilt.cpp', 'hud_tilt_math.h', 'hud_interface_ids.h',
            'hud_cargo_actions.inl', 'player_magnet_controls.h',
            'nn_tooltip.cpp', 'tooltip_hover.h', 'wire_controls.cpp', 'wire_controls.h',
            'nn_mission_message.cpp', 'hud_target.cpp')]


def run(native=False):
    output = ROOT / 'out/hardware_skills'
    output.mkdir(parents=True, exist_ok=True)
    compiler, env = compiler_env()
    checked = SOURCES + [Path(__file__), Path(__file__).with_name('fixture.h'),
                         Path(__file__).with_name('test.cpp'), Path(__file__).with_name('tooltip_fixture.h'),
                         Path(__file__).with_name('tooltip_test.cpp'), Path(__file__).with_name('panels_fixture.h'),
                         Path(__file__).with_name('panels_test.cpp'), ROOT/'src/freelancer/Client/targeting_window_state.h']
    checked += [Path(__file__).with_name('animation_fixture.h'), Path(__file__).with_name('animation_test.cpp'),
                ROOT/'src/freelancer/Client/button_mover.cpp', ROOT/'src/freelancer/Client/button_mover.h']
    checked += [Path(__file__).with_name('hail_test.h'), ROOT/'src/include/cargo_loading_bridge.h',
                ROOT/'src/include/cargo_route_bridge.h']
    before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in checked}
    with tempfile.TemporaryDirectory(prefix='check_', dir=output) as temporary:
        work = Path(temporary)
        production = SOURCES[0].read_text()
        gates = ''
        for filename, signature in [('nn_mission_message.cpp', 'bool NnScreenHidesFlightHud()'),
                                    ('hud_target.cpp', 'void HudShowPanelButton(')]:
            text = (ROOT / 'src/freelancer/Client' / filename).read_text()
            start = text.index(signature)
            gates += text[start:text.index('\n}', start)+2] + '\n'
        # Adapt only engine/UI boundaries. Compile the complete production implementation.
        source = '#include "fixture.h"\n#include "hud_skills.h"\n#include "hud_interface_ids.h"\n'
        source += gates
        source += '\n'.join(line for line in production.splitlines() if not line.startswith('#include "'))
        source += '\n' + Path(__file__).with_name('test.cpp').read_text()
        (work / 'test.cpp').write_text(source)
        targeting = (ROOT/'src/freelancer/Client/hud_targeting.cpp').read_text()
        # Use the real packet layout with the test object's Vector/Transform definitions.
        bridge = (ROOT/'src/include/cargo_loading_bridge.h').read_text()
        (work/'test_bridge.h').write_text(bridge.replace('#include "common_cobject.h"', '#include "common_csys.h"'))
        panels = '#include "panels_fixture.h"\n#include "test_bridge.h"\n#include "hail_test.h"\n' + gates
        host = (ROOT/'src/freelancer/Client/hud_target_panel.cpp').read_text()
        for signature in ('void HudTarget::UpdateViewControls()', 'void HudTarget::Draw()', 'int HudTarget::GetMode('):
            start = host.index(signature)
            panels += host[start:host.index('\n}', start)+2]+'\n'
        start = host.index('    case 0x54:', host.index('bool HudTarget::OnEvent('))
        end = host.index('    case 0x6d:', start)
        panels += 'bool HudTarget::OnEvent(unsigned id){switch(id){\n' + host[start:end] + '}return false;}\n'
        for signature in ('FVector HUD_Targeting::IconHome()', 'void HUD_Targeting::UpdateHostButtons()',
                          'void HUD_Targeting::UpdateButtons()', 'void HUD_Targeting::SetWindowOpen(',
                          'void HUD_Targeting::Draw()', 'intptr_t HUD_Targeting::SetProperty('):
            start = targeting.index(signature)
            panels += targeting[start:targeting.index('\n}', start)+2]+'\n'
        start = targeting.index('    FVector const home = IconHome();', targeting.index('bool HUD_Targeting::Init()'))
        end = targeting.index('    if (!windowButton) return false;', start)
        panels += 'bool HUD_Targeting::CreateWindowButton(){\n'+targeting[start:end]+'return windowButton!=nullptr;\n}\n'
        panels += Path(__file__).with_name('panels_test.cpp').read_text()
        (work/'panels.cpp').write_text(panels)
        animation = '#include "animation_fixture.h"\n'
        mover = (ROOT/'src/freelancer/Client/button_mover.cpp').read_text()
        animation += '\n'.join(line for line in mover.splitlines() if not line.startswith('#include "'))+'\n'
        for panel in ('HUD_Health', 'HUD_Targeting'):
            body = (ROOT/'src/freelancer/Client'/f'{panel.lower()}.cpp').read_text()
            for callback in ('OnMoveFinished', 'OnScaleFinished'):
                start = body.index(f'void {panel}::{callback}()')
                animation += body[start:body.index('\n}', start)+2]+'\n'
        animation += Path(__file__).with_name('animation_test.cpp').read_text()
        (work/'animation.cpp').write_text(animation)
        tips = (ROOT/'src/freelancer/Client/nn_tooltip.cpp').read_text()
        start = tips.index('void NnToolTipControl::RepositionAfterCaption(')
        body = tips[start:tips.index('\n}', start)+2]
        (work/'tooltip.cpp').write_text('#include "tooltip_fixture.h"\n'+body+'\n'+
            Path(__file__).with_name('tooltip_test.cpp').read_text())
        common = ['/nologo', '/std:c++17', '/EHsc', '/MD', '/D_ITERATOR_DEBUG_LEVEL=1',
                  '/D_CRT_SECURE_NO_WARNINGS', '/arch:IA32',
                  '/I' + str(ROOT / 'src/include'), '/I' + str(ROOT / 'src/Content'),
                  '/I' + str(ROOT / 'src/IMEUI'), '/I' + str(ROOT / 'src/freelancer/Client')]
        commands = [('regression_compile', [str(compiler / 'cl.exe'), *common, '/W4', '/WX',
                     '/I' + str(Path(__file__).parent), 'test.cpp', '/Fetest.exe']),
                    ('regression_run', [str(work / 'test.exe')]),
                    ('panels_compile', [str(compiler/'cl.exe'), *common, '/W4', '/WX',
                     '/I'+str(Path(__file__).parent), 'panels.cpp', '/Fepanels.exe']),
                    ('panels_run', [str(work/'panels.exe')]),
                    ('animation_compile', [str(compiler/'cl.exe'), *common, '/W4', '/WX',
                     '/I'+str(Path(__file__).parent), 'animation.cpp', '/Feanimation.exe']),
                    ('animation_run', [str(work/'animation.exe')]),
                    ('tooltip_compile', [str(compiler / 'cl.exe'), *common, '/W4', '/WX',
                     '/I' + str(Path(__file__).parent), 'tooltip.cpp', '/Fetooltip.exe']),
                    ('tooltip_run', [str(work/'tooltip.exe')])]
        if native:
            defines = ['FREELANCER_RPG_WORLD', 'FREELANCER_PLAYER_FLIGHT_ACTIONS', 'FREELANCER_FLSHARP',
                       'FREELANCER_PARTICLE_FX', 'FREELANCER_PRECISE_RENDER', 'FREELANCER_LANGUAGE',
                       'FREELANCER_MOD_PLUGINS', 'FREELANCER_EQUIPMENT_SLOTS', 'FREELANCER_PLAYER_AUTO_TURRETS',
                       'FREELANCER_ADOXA', 'FREELANCER_DBG_OPTIONS', 'FREELANCER_FLPLUSPLUS', 'FREELANCER_JFLP',
                       'FREELANCER_HUD_INVENTORY_VIEW', 'FREELANCER_HUD_STATUS_VIEW', 'FREELANCER_HUD_TARGET_VIEW',
                       'FREELANCER_WALK_MODE', 'FREELANCER_RP9', 'FREELANCER_WIDESCREEN_SUPPORT',
                       'FREELANCER_ENABLE_TICK_PROFILE=0', 'FREELANCER_EXPORTS', '_MBCS', 'WIN32']
            for path in (p for p in SOURCES if p.suffix == '.cpp'):
                commands.append((path.stem, [str(compiler / 'cl.exe'), *common, '/W3', '/Zs',
                                            *('/D' + d for d in defines), str(path)]))
        results = []
        for name, command in commands:
            result = subprocess.run(command, cwd=work, env=env, capture_output=True)
            (output / (name + '.log')).write_bytes(result.stdout + result.stderr)
            if result.returncode:
                print((result.stdout + result.stderr).decode(errors='replace'))
                result.check_returncode()
            print('PASS:', name, flush=True)
            results.append(name)
        assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in checked}
        (output / 'checks.json').write_text(json.dumps(dict(status='passed', checks=results,
            inputs=before, scope='Production HUD logic with engine/UI doubles; x86 syntax if requested. No game or GPU render.'), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true')
    run(parser.parse_args().native)
