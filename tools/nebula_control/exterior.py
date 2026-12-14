"""Exterior-to-volume handoff. Standalone checks and a client-only build."""
from pathlib import Path
import os
import sys

import walker_budget
import walker
from walker import ROOT, GAME, CLIENT, job, digest

OUT = ROOT / 'out/graphics_settings/nebula_exterior/light_cloud'
BUILD = OUT / 'build'
for module in (walker_budget, walker, job, job.abi, job.base, job.hidden):
    module.OUT, module.BUILD = OUT, BUILD


def install():
    client = job.read('client.json')
    optics = job.read('optics/checks.json')
    assert optics['passed'] and optics['binary'] == client['files'][str(CLIENT[0])]
    register = (OUT/'register.log').read_text()
    assert 'PASS continuous exterior fade' in register
    assert 'PASS light_cloud' in register
    for name, sha in optics['guards'].items():
        assert digest(Path(name)) == sha, name
    for name, sha in optics['sources'].items():
        assert digest(ROOT/name) == sha, name
    install_client(client)


def install_client(client):
    assert walker.client_sources() == client['sources']
    for name, sha in client['dependencies'].items():
        assert digest(GAME/'bin'/name) == sha, name
    for name, sha in client['before'].items():
        assert digest(job.base.safe(GAME/name, GAME)) == sha, name
    for name, sha in client['files'].items():
        assert digest(job.base.safe(BUILD/name, BUILD)) == sha, name

    old = {name: (GAME/name).read_bytes() for name in CLIENT}
    new = {name: (BUILD/name).read_bytes() for name in CLIENT}
    assert b'exterior_blend_inside' in new[CLIENT[0]]
    assert b'_light_cloud.ini' in new[CLIENT[0]]

    written = []
    job.base.idle()
    try:
        for name, data in new.items():
            dest = GAME/name
            assert dest.read_bytes() == old[name]
            if old[name] == data:
                continue
            written.append(name)
            dest.write_bytes(data)
        for name, data in new.items():
            assert (GAME/name).read_bytes() == data
        job.save('installation.json', dict(installed={str(n): digest(GAME/n) for n in new},
                 generated_ini_changed=False, game_launched=False))
    except BaseException:
        for name in reversed(written):
            dest = GAME/name
            if dest.read_bytes() != old[name]:
                dest.write_bytes(old[name])
        raise
    old.clear()
    new.clear()
    print('PASS installed client and current symbols')

    pending = []
    for directory, dirs, names in os.walk(job.base.safe(BUILD, OUT), followlinks=False):
        for name in dirs:
            job.base.safe(Path(directory)/name, BUILD)
        for name in names:
            file = job.base.safe(Path(directory)/name, BUILD)
            if file.suffix.lower() not in ('.log', '.json'):
                info = file.stat()
                pending.append((file, info.st_size, info.st_mtime_ns))
    for file, size, stamp in pending:
        info = file.stat()
        assert (info.st_size, info.st_mtime_ns) == (size, stamp)
        file.unlink()
    print('Cleaned temporary build, MiB', round(sum(size for _, size, _ in pending) / 2**20, 1))


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    action = sys.argv[1]
    OUT.mkdir(exist_ok=True, parents=True)
    job.hidden.run_hidden(action, __file__)
    if action == 'build':
        walker.build()
    elif action == 'check':
        walker_budget.check()
    elif action == 'install':
        install()
    else:
        raise ValueError(action)


if __name__ == '__main__':
    main()
