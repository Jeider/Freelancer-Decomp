"""Verify spatial fade in the shared tractor build; remove only this task's copies."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/graphics_settings/sun_halo/planet_occlusion/position_fade'
GAME = Path('D:/Games/FL_MOD')
sys.path.insert(0, str(ROOT/'tools/shader_startup'))
import install_animation as base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cleanup', action='store_true')
    args = parser.parse_args()
    manifest_path = ROOT/'out/tractor_magnet/installed.json'
    manifest = json.loads(manifest_path.read_text())
    assert manifest['installed']
    files = {}
    for name in ('freelancer.exe', 'freelancer.pdb'):
        path = GAME/'bin'/name
        actual = base.digest(path)
        assert actual == manifest['files'][name]['after'], name
        files[str(path)] = actual
    pdb = (GAME/'bin/freelancer.pdb').read_bytes()
    sources = {}
    for name in ('src/include/nebula_visibility.h', 'src/freelancer/Client/space_scene_obj_draw.cpp'):
        digest = hashlib.sha256((ROOT/name).read_bytes()).digest()
        offset = pdb.find(digest)
        assert offset >= 0, 'Current source SHA256 missing from installed PDB: '+name
        sources[name] = {'sha256': digest.hex(), 'pdb_checksum_offset': offset}
    assert b'nebula_visibility.h' in pdb.lower()
    assert b'planet_appearance_fade.h' not in pdb.lower()
    renderer = json.loads((OUT.parent/'appearance_fade/install.json').read_text())
    for name, values in renderer['files'].items():
        if 'freelancer.' in name.lower():
            continue
        actual = base.digest(Path(name))
        assert actual == values['after'], name
        files[name] = actual
    report = {'verified_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'installed': True, 'installed_via': str(manifest_path),
              'installed_manifest_sha256': base.digest(manifest_path),
              'files': files, 'sources_in_installed_pdb': sources,
              'old_tracker_absent': True, 'renderer_matches_tested_alpha_build': True,
              'game_launched': False, 'game_files_written': False}
    if args.cleanup:
        pending = []
        for folder in (OUT/'build', OUT/'probe'):
            if not folder.exists():
                continue
            for directory, dirs, names in os.walk(base.safe(folder, OUT), followlinks=False):
                for name in dirs:
                    base.safe(Path(directory)/name, folder)
                for name in names:
                    path = base.safe(Path(directory)/name, folder)
                    binary = path.suffix.lower() in ('.exe','.obj','.pdb','.dll','.lib','.exp','.ilk','.bin','.tga','.cso')
                    intermediate = folder.name == 'build' and path.suffix.lower() not in ('.log','.json','.def')
                    if binary or intermediate:
                        stat = path.stat()
                        pending.append((path, stat.st_size, stat.st_mtime_ns))
        for path, size, mtime in pending:
            stat = path.stat()
            assert (stat.st_size, stat.st_mtime_ns) == (size, mtime), 'Active output changed: '+str(path)
        for path, _, _ in pending:
            path.unlink()
        report['cleaned_bytes'] = sum(size for _, size, _ in pending)
    (OUT/'installed_via_tractor.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS installed client/PDB: current spatial fade; old tracker absent; tested RP9/shaders match')
    print('Task copies cleaned:', report.get('cleaned_bytes', 0), 'bytes; no game writes or launch')


if __name__ == '__main__':
    main()
