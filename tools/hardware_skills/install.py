"""Install only the prepared client and current symbols; verify, then remove this build's binaries."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/hardware_skills'
BUILD = OUT / 'build'
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, BUILD
FILES = ('freelancer.exe', 'freelancer.pdb')


def main(allow_newer_sources=()):
    base.idle()
    manifest = json.loads((OUT/'prepared.json').read_text())
    files = tuple(manifest['files'])
    assert set(files) in (set(FILES), set(FILES) | {'Common.dll', 'Common.pdb'},
                         set(FILES) | {'RP9.dll', 'RP9.pdb'},
                         set(FILES) | {'Common.dll', 'Common.pdb', 'RP9.dll', 'RP9.pdb'})
    if 'Common.dll' in files:
        native = manifest['native_validation']
        assert native['status'] == 'passed'
        for path, expected in native['inputs'].items():
            assert base.digest(Path(path)) == expected, 'Native check input changed: ' + path
    allowed = {Path(name).as_posix() for name in allow_newer_sources}
    assert allowed <= {Path(name).as_posix() for name in manifest['sources']}, 'Source not in prepared manifest'
    newer_sources = {}
    for relative, expected in manifest['sources'].items():
        current = base.digest(ROOT/relative)
        if current != expected:
            assert Path(relative).as_posix() in allowed, 'Source changed: ' + relative
            newer_sources[relative] = dict(compiled=expected, left_unbuilt=current)
    for name, expected in manifest['dependencies'].items():
        assert base.digest(base.GAME/name) == expected, 'Dependency changed: ' + name
    assert base.digest(OUT/'prebuild.json') == manifest['prebuild']
    assert base.digest(OUT/'checks.json') == manifest['checks']
    previous = {}
    for name in files:
        target, staged = base.safe(base.GAME/name, base.GAME), base.safe(BUILD/'bin'/name, BUILD)
        assert base.digest(target) == manifest['files'][name]['before'], 'Installed file changed: ' + name
        assert base.digest(staged) == manifest['files'][name]['after'], 'Staging changed: ' + name
        previous[name] = target.read_bytes()
    written = []
    try:
        for name in files:
            written.append(name)
            (base.GAME/name).write_bytes((BUILD/'bin'/name).read_bytes())
        for name in files:
            assert base.digest(base.GAME/name) == manifest['files'][name]['after'], name
        base.verify_resource(base.GAME/'freelancer.exe')
    except BaseException:
        for name in written:
            (base.GAME/name).write_bytes(previous[name])
        raise
    previous.clear()
    manifest['installed'] = True
    if newer_sources:
        # Explicitly requested installation of the frozen build. Source edits stay intact.
        manifest['newer_sources_left_unbuilt'] = newer_sources
    (OUT/'installed.json').write_text(json.dumps(manifest, indent=2)+'\n')
    # No DATA/shader/cache writes. Cleanup is restricted to this task's build,
    # checks absolute paths/reparse points, and preserves its logs/manifests.
    manifest['cleaned_bytes'] = base.cleanup()
    if 'Common.dll' in files:
        for name in ('test_native.obj', 'test_native.pdb'):
            path = base.safe(ROOT/'out/cargo_loading/native'/name, ROOT/'out/cargo_loading/native')
            if path.exists():
                manifest['cleaned_bytes'] += path.stat().st_size
                path.unlink()
    (OUT/'installed.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Installed and hash-verified', ', '.join(files), '; cleaned', manifest['cleaned_bytes'], 'bytes')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-newer-source', action='append', default=[],
                        help='Keep one explicitly accepted newer source out of this frozen build; repeat per file')
    main(parser.parse_args().allow_newer_source)
