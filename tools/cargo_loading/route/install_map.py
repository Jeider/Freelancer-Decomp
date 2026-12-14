"""Install the prepared cargo-map client only; no DATA changes or game launch."""
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route'
BUILD = OUT / 'map_build'
GAME = Path('D:/Games/FL_MOD/bin')
FILES = ('freelancer.exe', 'freelancer.pdb')
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base


def main():
    base.idle()
    manifest = json.loads((OUT / 'map_prepared.json').read_text())
    assert set(manifest['files']) == set(FILES)
    assert base.digest(OUT / 'map_prebuild.json') == manifest['checks']
    for path, expected in manifest['sources'].items():
        assert base.digest(Path(path)) == expected, 'Changed source: ' + path
    for name, expected in manifest['dependencies'].items():
        assert base.digest(GAME / name) == expected, 'Changed dependency: ' + name

    previous, staged = {}, {}
    for name in FILES:
        destination = base.safe(GAME / name, GAME)
        source = base.safe(BUILD / 'bin' / name, BUILD)
        assert base.digest(destination) == manifest['files'][name]['before'], name
        assert base.digest(source) == manifest['files'][name]['after'], name
        previous[name] = destination.read_bytes()
        staged[name] = source.read_bytes()
    base.idle()
    written = []
    try:
        for name in FILES:
            assert (GAME / name).read_bytes() == previous[name], 'Target changed: ' + name
            written.append(name)
            (GAME / name).write_bytes(staged[name])
        for name in FILES:
            assert base.digest(GAME / name) == manifest['files'][name]['after'], name
        base.verify_resource(GAME / 'freelancer.exe')
    except BaseException:
        for name in reversed(written):
            (GAME / name).write_bytes(previous[name])
        raise
    previous.clear()
    staged.clear()
    manifest.update(installed=True, game_launched=False, data_written=False)
    (OUT / 'map_installed.json').write_text(json.dumps(manifest, indent=2) + '\n')

    # This task's isolated build only. Preserve logs, source manifests and mission backup.
    candidates = []
    for directory, children, files in os.walk(base.safe(BUILD, OUT), followlinks=False):
        for child in children:
            base.safe(Path(directory) / child, BUILD)
        for name in files:
            path = base.safe(Path(directory) / name, BUILD)
            if path.suffix.lower() not in ('.log', '.json', '.def'):
                candidates.append((path, path.stat()))
    cleaned = 0
    for path, before in candidates:
        now = path.stat()
        assert (now.st_size, now.st_mtime_ns) == (before.st_size, before.st_mtime_ns), path
        path.unlink()
        cleaned += before.st_size
    manifest['cleaned_bytes'] = cleaned
    (OUT / 'map_installed.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print('Installed and verified cargo-map client; cleaned', cleaned, 'build bytes.')


if __name__ == '__main__':
    main()
