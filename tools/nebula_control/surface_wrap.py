"""Validate and hot-reload only the foreground fog composite, with the installed client."""
import sys
import tempfile
from pathlib import Path

import check_object_volume as probe
from walker_performance import ROOT, GAME, SHADER, job, digest, replace_config

OUT = ROOT / 'out/graphics_settings/nebula_object_fog/surface_wrap'
COMPOSITE = SHADER.with_name('nebula_composite.hlsl')
job.OUT = job.hidden.OUT = OUT


def check():
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        probe.PROBE = Path(folder)
        probe.OUT = OUT
        probe.BUILD = GAME
        probe.REPAIR_OBJECT_DEPTH = True
        probe.CHECK_VOLUME_PALETTE = True
        probe.COMPARE_INSTALLED_COMPOSITE = True
        probe.ALLOW_SHADER_CHANGES = (COMPOSITE.name,)
        probe.main()


def install():
    report = job.read('checks.json')
    assert report['passed'] and report['compared_installed_composite']
    assert digest(GAME / 'bin/freelancer.exe') == report['binary']
    for path, sha in report['sources'].items():
        assert digest(ROOT / path) == sha, path
    for path, sha in report['guards'].items():
        assert digest(Path(path)) == sha, path
    path = job.base.safe(GAME / COMPOSITE, GAME)
    old, new = path.read_bytes(), (ROOT / COMPOSITE).read_bytes()
    replace_config(path, old, new)
    try:
        assert digest(path) == report['guards'][str(ROOT / COMPOSITE)]
        job.save('installation.json', dict(installed={str(path): digest(path)},
                 previous=report['guards'][str(GAME / COMPOSITE)], game_launched=False, generated_ini_changed=False))
    except BaseException:
        if path.read_bytes() == new:
            replace_config(path, new, old)
        raise
    print('Verified composite', digest(path))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True, parents=True)
    job.hidden.run_hidden(action, __file__)
    {'check': check, 'install': install}[action]()
