"""Compile and exercise the client capture stack and Controls dialog without running the game."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'src/freelancer/Client'
OUT = ROOT / 'out/crash_diagnostics/keymap'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
sys.path.insert(0, str(ROOT / 'tools/flight_actions'))
from build_asf_hq import compiler_env
from check_hotkeys import STUB, extract


def run(sources=CLIENT):
    windows = (sources / 'win3d.cpp').read_text(encoding='utf-8')
    controls = (CLIENT / 'wincontrol_base.cpp').read_text(encoding='utf-8')
    preferences = (sources / 'nn_preferences.cpp').read_text(encoding='utf-8')
    header = (CLIENT / 'nn_preferences.h').read_text(encoding='utf-8')
    keymap = (CLIENT / 'menu_keymap.cpp').read_text(encoding='utf-8')

    definitions = STUB + header[header.index('struct FKeyRowKey'):header.index('static_assert(sizeof(FKeyRow)')]
    definitions += extract(preferences, 'int const kForbiddenKeys[').rstrip() + ';\n'
    for signature in ('void BindDefaultMagnetKey(', 'int LoadUserKeyMapIni(', 'int SaveUserKeyMapIni(',
                      'bool KeyMapFindCommandBinding(', 'bool KeyMapFindPrimaryBinding(',
                      'bool KeyMapFindAltBinding(', 'FKeyCmd* FindKeyCmdById(', 'bool UpdateKeyCmdBinding('):
        definitions += extract(keymap, signature)

    code = extract(windows, 'void Win3DRemoveCapture(')
    code += extract(windows, 'void Win3DPushCapture(')
    code += extract(windows, 'Win3D* Win3DGetCapture(')
    code += extract(controls, 'void WinControl::CaptureMouse(')
    code += extract(controls, 'void WinControl::ReleaseMouse(')
    code += extract(keymap, 'unsigned KeyMapGetModifierState(')
    for signature in ('void NnPreferences::AddKeyRow(', 'std::vector<FKeyRow> NnPreferences::GetCategoryRows(',
                      'std::vector<FKeyRow> NnPreferences::GetCurGroupRows(', 'void NnPreferences::BeginKeyCapture(',
                      'void NnPreferences::CloseKeyDialogRestoreRows(', 'bool NnPreferences::TryBindKey(',
                      'bool NnPreferences::MouseEvent(', 'bool NnPreferences::KeyEvent('):
        code += extract(preferences, signature)
    # Keep the real overwrite, clear and cancel branches of SetProperty.
    prop = extract(preferences, 'intptr_t NnPreferences::SetProperty(')
    code += 'int NnPreferences::Click(int Msg, Win3D* Source) {\n'
    code += extract(prop, 'if (bKeyCapture != 0)') + 'return 0;\n}\n'

    compiler, env = compiler_env()
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as directory:
        work = Path(directory)
        (work / 'bindings.inc').write_text(definitions, encoding='utf-8')
        (work / 'handlers.inc').write_text(code, encoding='utf-8')
        fixture = Path(__file__).with_name('keymap_fixture.cpp')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/O2', '/std:c++17', '/utf-8', '/MT',
                        '/wd4996', '/DFREELANCER_PLAYER_AUTO_TURRETS', '/DFREELANCER_PLAYER_FLIGHT_ACTIONS',
                        '/I' + str(CLIENT), '/I' + str(work), fixture, '/Fecheck.exe'],
                       env=env, cwd=work, check=True)
        subprocess.run([work / 'check.exe'], cwd=work, timeout=10, check=True)


if __name__ == '__main__':
    run()
