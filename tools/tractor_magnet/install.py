"""Install verified magnet binaries/configuration while the game is closed; never launch."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/tractor_magnet'
BUILD = OUT/'build'
GAME = Path('D:/Games/FL_MOD')
PYL = GAME/'Assets/Pythonlancer'
sys.path.insert(0, str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, BUILD


def main():
    base.idle()
    manifest = json.loads((OUT/'prepared.json').read_text())
    content = json.loads((OUT/'content_prepared.json').read_text())
    assert base.digest(OUT/'content_prepared.json') == manifest['content']
    assert base.digest(OUT/'checks.json') == manifest['checks']
    assert base.digest(OUT/'prebuild.json') == manifest['prebuild']
    for path, expected in manifest['sources'].items():
        assert base.digest(Path(path)) == expected, 'Source changed: '+path
    for name, expected in manifest['dependencies'].items():
        assert base.digest(GAME/'bin'/name) == expected, 'Dependency changed: '+name
    previous, prepared, categories = {}, {}, {}
    for name, hashes in manifest['files'].items():
        path = base.safe(GAME/'bin'/name, GAME/'bin')
        staged = base.safe(BUILD/'bin'/name, BUILD)
        assert base.digest(path)==hashes['before'], 'Installed binary changed: '+name
        assert base.digest(staged)==hashes['after'], 'Prepared binary changed: '+name
        previous[path], prepared[path], categories[path] = path.read_bytes(), staged.read_bytes(), 'binary'
    for name, hashes in content['pythonlancer'].items():
        path = base.safe(PYL/name, PYL)
        staged = base.safe(OUT/'source'/name, OUT/'source')
        assert (base.digest(path) if path.exists() else None)==hashes['before'], 'Pythonlancer source changed: '+name
        assert base.digest(staged)==hashes['after'], 'Prepared source changed: '+name
        previous[path], prepared[path], categories[path] = path.read_bytes() if path.exists() else None, staged.read_bytes(), 'source'
    for name, hashes in content['data'].items():
        path = base.safe(GAME/'DATA'/name, GAME/'DATA')
        staged = base.safe(OUT/'content/DATA'/name, OUT/'content/DATA')
        assert base.digest(path)==hashes['before'], 'DATA changed: '+name
        assert base.digest(staged)==hashes['after'], 'Prepared DATA changed: '+name
        previous[path], prepared[path], categories[path] = path.read_bytes(), staged.read_bytes(), 'data'
    # The central API is the only DATA writer, including rollback.
    spec = importlib.util.spec_from_file_location('magnet_data_install', PYL/'tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=GAME)
    written = []
    base.idle()
    try:
        for path, data in prepared.items():
            written.append(path)
            if categories[path]=='data':
                folder.sync_data_file(path.relative_to(GAME/'DATA'), data)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        for path, data in prepared.items():
            assert path.read_bytes()==data, 'Installation mismatch: '+str(path)
        base.verify_resource(GAME/'bin/freelancer.exe')
    except BaseException:
        for path in reversed(written):
            data = previous[path]
            if categories[path]=='data':
                folder.sync_data_file(path.relative_to(GAME/'DATA'), data)
            elif data is None:
                base.safe(path, PYL).unlink()
            else:
                path.write_bytes(data)
        raise
    previous.clear()
    manifest['installed'] = True
    manifest['content_manifest'] = content
    (OUT/'installed.json').write_text(json.dumps(manifest, indent=2)+'\n')
    manifest['cleaned_bytes'] = base.cleanup()
    (OUT/'installed.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Installed and verified Common/client, Pythonlancer and tractor01; cleaned', manifest['cleaned_bytes'], 'bytes')


if __name__=='__main__':
    main()
