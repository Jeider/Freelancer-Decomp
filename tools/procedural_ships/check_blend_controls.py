"""Read-only comparison of specified Blend/CMP pairs via blender_workspace.py.

Pass one or more absolute source.blend installed.cmp pairs after --.
Only the embedded native controls are compared, independently of Blender actions.
"""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure

configure('ship_design')

import bpy
from archive_authoring_controls import extract


def hardpoints(record):
    result = {}
    for hp in record['hardpoints']:
        key = hp['owner'], hp['kind'], hp['name']
        if key in result:
            raise ValueError(f'Duplicate hardpoint {key}')
        result[key] = {leaf['name']: leaf['hex'] for leaf in hp['tree']['children']}
    return result


def controls(record):
    trees = {t['name'].lower(): t for t in record['control_trees']}
    parts = trees['cmpnd']['children']
    cons = next((p for p in parts if p['name'].lower() == 'cons'), None)
    return dict(constructs=cons, animation=trees.get('animation'),
                owners=sorted(record['components'].values()))


def compare(blend, cmp_path):
    control = extract(cmp_path)
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False, use_scripts=False)
    configure('ship_design')
    block = bpy.data.texts.get('ARCHIVE_authoring_controls.json')
    if block is None:
        block = bpy.data.texts.get('NATIVE_authoring_controls.json')
    if block is None:
        raise ValueError(f'No embedded controls in {blend}')
    stored = json.loads(block.as_string())
    old = hardpoints(stored)
    live = hardpoints(control)
    changed = {}
    for key in sorted(old.keys() & live.keys()):
        if old[key] != live[key]:
            changed['/'.join(key)] = sorted(name for name in old[key].keys() | live[key].keys()
                                            if old[key].get(name) != live[key].get(name))
    images = [im for im in bpy.data.images if im.source == 'FILE']
    before = controls(stored)
    after = controls(control)
    return dict(blend=blend.name, cmp=cmp_path.name, text=block.name,
                stored_sha=stored['source']['sha256'], live_sha=control['source']['sha256'],
                scenes=len(bpy.data.scenes), meshes=len(bpy.data.meshes), images=len(images),
                actions=len(bpy.data.actions),
                external_images=[im.name for im in images if not im.packed_file],
                linked_libraries=[lib.filepath for lib in bpy.data.libraries],
                stored_hp=len(old), live_hp=len(live), changed=changed,
                only_live=sorted(live.keys() - old.keys()), only_blend=sorted(old.keys() - live.keys()),
                stored_animation=before['animation'] is not None, live_animation=after['animation'] is not None,
                control_differences=[field for field in before if before[field] != after[field]],
                same_cmpnd_animation=stored['control_trees'] == control['control_trees'])


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    if not args or len(args) % 2:
        raise SystemExit('Pass absolute paths in pairs: source.blend installed.cmp ...')
    for i in range(0, len(args), 2):
        paths = [Path(arg) for arg in args[i:i+2]]
        if not all(path.is_absolute() and path.is_file() for path in paths):
            raise ValueError(paths)
        print('CONTROL_CHECK', json.dumps(compare(*paths)), flush=True)
