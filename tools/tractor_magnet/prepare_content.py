"""Prepare reviewable Pythonlancer source and DATA through DataFolder; no live writes."""
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from tractor_beam import configure_tractors, MagnetConfig

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/tractor_magnet'
PYL = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
GAME = PYL.parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare():
    data_api = importlib.util.spec_from_file_location('magnet_data_folder', PYL/'tools/data_folder.py')
    module = importlib.util.module_from_spec(data_api)
    data_api.loader.exec_module(module)
    source_files = {}
    # Full source copies stay in this topic only until deployment. Each carries
    # a before hash so concurrent Pythonlancer edits cannot be overwritten.
    new_source = Path(__file__).with_name('tractor_beam.py').read_bytes()
    originals = {'world/tractor_beam.py': (PYL/'world/tractor_beam.py').read_bytes() if (PYL/'world/tractor_beam.py').exists() else None}
    source_files['world/tractor_beam.py'] = new_source
    path = 'tools/data_folder.py'
    original = (PYL/path).read_bytes()
    content = original.decode('utf-8')
    method = '''    def sync_tractor_beams(self, configs=None):
        """Publish the configured magnet fields through the central DATA API."""
        from world.tractor_beam import configure_tractors
        relative = 'EQUIPMENT/misc_equip.ini'
        source = self.data_path(relative)
        if not source.exists():
            source = pathlib.Path(__file__).resolve().parents[3] / 'DATA' / relative
        return self.sync_data_file(relative, configure_tractors(source.read_bytes(), configs))

'''
    if '    def sync_tractor_beams(' not in content:
        marker = '    def sync_equip_root('
        assert content.count(marker) == 1
        content = content.replace(marker, method + marker)
    source_files[path] = content.encode('utf-8')
    originals[path] = original
    path = 'build.py'
    original = (PYL/path).read_bytes()
    content = original.decode('utf-8')
    if 'data_folder.sync_tractor_beams()' not in content:
        marker = "    data_folder = DataFolder(build_to_folder=build_props.folder)"
        assert content.count(marker) == 1
        content = content.replace(marker, marker+'\n    data_folder.sync_tractor_beams()')
    source_files[path] = content.encode('utf-8')
    originals[path] = original
    manifest = {'pythonlancer': {}, 'data': {}}
    changes = []
    for relative, data in source_files.items():
        target = OUT/'source'/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        before = originals[relative]
        compile(data, str(target), 'exec')
        manifest['pythonlancer'][relative] = dict(before=digest(before) if before is not None else None, after=digest(data))
        changes.extend(difflib.unified_diff((before or b'').decode('utf-8').splitlines(True), data.decode('utf-8').splitlines(True),
                                          fromfile=str(PYL/relative), tofile=str(target)))
    relative = 'EQUIPMENT/misc_equip.ini'
    before = (GAME/'DATA'/relative).read_bytes()
    after = configure_tractors(before)
    assert configure_tractors(after) == after
    assert b'magnet_force = 200' in after and b'magnet_effect = lapa_flash' in after
    module.DataFolder(root=OUT/'content').sync_data_file(relative, after)
    manifest['data'][relative] = dict(before=digest(before), after=digest(after))
    (OUT/'content_prepared.json').write_text(json.dumps(manifest, indent=2)+'\n')
    (OUT/'pythonlancer.patch').write_text(''.join(changes), encoding='utf-8')
    # No generated DATA outside this topic has been touched.
    print('Prepared Pythonlancer sources and tractor01 magnet configuration:', OUT)
    return manifest


if __name__ == '__main__':
    prepare()
