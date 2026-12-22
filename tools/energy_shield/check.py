"""Exercise the client shield's draw path against a recording render pipeline."""
from pathlib import Path
import subprocess
import sys
import tempfile

from install import EFFECTS, ROOT, original, opt_in

sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env

HERE = Path(__file__).resolve().parent
src = ROOT / 'src/freelancer/Client'
ini = opt_in(original(EFFECTS))
assert ini.count(b'shader = energy_shield') == 1
shield = ini.split(b'nickname = msn3_base_shield', 1)[1].split(b'[VisEffect]', 1)[0]
for field in (br'alchemy = fx\mod\msn3_base_shield.ale', b'effect_crc = -4088188636',
              b'shader = energy_shield', b'shader_radius = 4000', b'shader_color = 0.23, 0.90, 1.00',
              b'shader_feed = rh_kgb, kgb_core, kgb_lasergen, gf_msn3_laser01_beam',
              b'shader_feed_color = 0.32, 0.96, 0.54'):
    assert field in shield
assert shield.count(b'textures = ') == 10
assert opt_in(ini) == ini
assert ini.count(b'shader_feed = ') == 1
for laser in (b'gf_msn3_laser01_beam', b'gf_msn3_laser02_beam'):
    assert ini.split(b'nickname = ' + laser, 1)[1].split(b'[VisEffect]', 1)[0] == (
        original(EFFECTS).split(b'nickname = ' + laser, 1)[1].split(b'[VisEffect]', 1)[0])

with tempfile.TemporaryDirectory(prefix='shield_test_') as work:
    # Compile the actual function bodies with a recording backend instead of the game.
    code = (src / 'energy_shield.cpp').read_text(encoding='utf-8')
    (Path(work) / 'draw.inl').write_text(code[code.index('namespace EnergyShield'):code.rindex('#endif')])
    effects = (src / 'cli_projectile_fx.cpp').read_text(encoding='utf-8')
    start = effects.index('bool CliHasAttachedEffect(')
    (Path(work) / 'attached.inl').write_text(effects[start:effects.index('\n}', start) + 2])
    compiler, env = compiler_env()
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/std:c++17', '/O2', '/MT',
                    '/I' + work, '/I' + str(src), HERE / 'check.cpp'], env=env, cwd=work, check=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    result = subprocess.run([Path(work) / 'check.exe'], cwd=work, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout.decode('ascii', errors='replace'))
    result.check_returncode()
    assert result.stdout.count(b'PASS') == 7
