"""Check production cargo rendering eligibility without launching the game."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

from check_transport import function

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/cargo_loading/surface'
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
from build_asf_hq import compiler_env


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    scene_path = ROOT / 'src/freelancer/Client/space_scene_obj_draw.cpp'
    scene = scene_path.read_text(encoding='utf-8-sig')
    definition = scene.index('    bool LocalShadowEligible(FClientGameobj* Go)\n    {')
    fixture = ROOT / 'tools/cargo_loading/surface_fixture.h'
    cases = ROOT / 'tools/cargo_loading/test_surface.cpp'
    source = '#include <initializer_list>\n#include "' + fixture.as_posix() + '"\n'
    source += function(scene[definition:], 'LocalShadowEligible')
    source += function(scene, 'GameobjEnvmapMaterial')
    source += re.search(r'int const Kinds\[\]=\{[^}]+\};', scene).group() + '\n'
    source += cases.read_text()
    test = OUT / 'surface.cpp'
    test.write_text(source)
    compiler, env = compiler_env()
    command = [str(compiler / 'cl.exe'), '/nologo', '/std:c++17', '/EHsc', '/W4', '/WX',
               str(test), '/Fe:surface.exe', '/Fo:surface.obj']
    for name, cmd in [('compile', command), ('run', [str(OUT / 'surface.exe')])]:
        result = subprocess.run(cmd, cwd=OUT, env=env, capture_output=True)
        (OUT / (name + '.log')).write_bytes(result.stdout + result.stderr)
        if result.returncode:
            print((result.stdout + result.stderr).decode(errors='replace'))
        result.check_returncode()
    inputs = [scene_path, fixture, cases, Path(__file__)]
    report = dict(status='passed', game_launched=False, installed=False,
                  scope='Production shadow eligibility, caster kinds and envmap selection; object boundary mocked, no in-game visual check',
                  inputs={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
    (OUT / 'checked.json').write_text(json.dumps(report, indent=2) + '\n')
    print((OUT / 'run.log').read_text().strip())


if __name__ == '__main__':
    main()
