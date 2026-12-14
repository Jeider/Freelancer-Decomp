"""Client receipt verification and offline checks for the per-nebula volume parameters."""
import json
import os
import sys
import tempfile
from pathlib import Path

import walker
from walker import ROOT, GAME, CLIENT, SHADER, CONFIG, job, digest

OUT = ROOT / 'out/graphics_settings/nebula_object_fog/volume_palette'
BUILD = OUT / 'build'
for module in (walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


def installed_client():
    # The concurrent client build may already include these source changes.
    receipt = json.loads(Path(os.environ['NEBULA_CLIENT_RECEIPT']).read_text())
    source = ROOT/'src/freelancer/Client/nebula_volume.cpp'
    assert receipt['installed'] and receipt['sources'][str(source)] == digest(source)
    for file in CLIENT:
        assert receipt['files'][file.name]['after'] == digest(GAME/file)
    return {str(file): digest(GAME/file) for file in CLIENT}


def check():
    import check_object_volume as optics
    binaries = installed_client()
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe = Path(folder)
        job.run('register', [sys.executable, '-B', ROOT/'tools/nebula_control/check.py', probe])
        optics.OUT, optics.PROBE, optics.BUILD = OUT/'optics', probe, GAME
        optics.OUT.mkdir(exist_ok=True)
        optics.ALLOW_SHADER_CHANGES = (SHADER.name,)
        optics.REPAIR_OBJECT_DEPTH = True
        optics.CHECK_VOLUME_PALETTE = True
        optics.VOLUME_CONFIG = ROOT / CONFIG
        optics.main()
        assert installed_client() == binaries
        job.save('verified_client.json', binaries)


def install():
    binaries = installed_client()
    assert binaries == job.read('verified_client.json')
    checks = job.read('optics/checks.json')
    assert checks['passed'] and checks['binary'] == binaries[str(CLIENT[0])]
    guards = dict(checks['guards'])
    for path, sha in checks['sources'].items():
        assert digest(ROOT/path) == sha
    for path, sha in guards.items():
        assert digest(Path(path)) == sha, path
    target = job.base.safe(GAME/SHADER, GAME)
    previous = guards.pop(str(GAME / SHADER))
    old, new = target.read_bytes(), (ROOT/SHADER).read_bytes()
    job.base.idle()
    assert digest(target) == previous
    try:
        target.write_bytes(new)
        assert digest(target) == guards[str(ROOT/SHADER)]
        assert binaries == installed_client()
        job.save('installation.json', dict(installed={**binaries, str(SHADER): digest(target)},
            guards=guards, generated_ini_changed=False, game_launched=False))
    except BaseException:
        target.write_bytes(old)
        raise
    print('Verified existing client, symbols and updated shader. Removed build MiB', round(job.base.cleanup()/1024**2, 1))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    if len(sys.argv) > 2:
        os.environ['NEBULA_CLIENT_RECEIPT'] = sys.argv[2]
    OUT.mkdir(parents=True, exist_ok=True)
    job.hidden.run_hidden(action, __file__)
    {'check': check, 'install': install}[action]()
