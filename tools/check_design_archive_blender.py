"""Reopen restored ship authoring scenes without changing/saving any model.

Run with tools/blender_workspace.py --topic ship_design. Restore the registered
scenes into the specified cache directory with design_archive.py first.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy
from blender_workspace import configure
from design_archive import Archive, ROOT, digest

configure('ship_design')
parser = argparse.ArgumentParser()
parser.add_argument('--restored', type=Path, required=True)
parser.add_argument('--snapshot', required=True)
parser.add_argument('--retained', action='store_true', help='Check the selected released/active models instead of historical anchors')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])

archive = Archive()
_, archived = archive.latest()
registry = json.loads((ROOT/'docs/ru/ship_design/source_registry.json').read_text(encoding='utf8'))
records = registry['files']
if args.retained:
    selected = json.loads((ROOT/'assets/design/retained_models.json').read_text(encoding='utf8'))
    records = [dict(m['editable_scene'], path=str(ROOT/m['editable_scene']['path'])) for m in selected['models']]
scenes = []
problems = []
for record in records:
    original = Path(record['path'])
    if original.suffix != '.blend':
        continue
    rel = original.relative_to(ROOT).as_posix()
    restored = args.restored/rel
    if digest(restored) != record['sha256']:
        raise RuntimeError('Restored scene differs from registered source: '+str(restored))
    bpy.ops.wm.open_mainfile(filepath=str(restored), load_ui=False, use_scripts=False)
    configure('ship_design')
    mesh_objects = [o for o in bpy.data.objects if o.type == 'MESH']
    if not mesh_objects:
        problems.append('No mesh objects: '+rel)
    dependencies = []
    for collection in ('images', 'libraries', 'sounds', 'movieclips', 'fonts', 'volumes', 'cache_files'):
        for asset in getattr(bpy.data, collection, []):
            raw = getattr(asset, 'filepath', '')
            if not raw or raw == '<builtin>':
                continue
            if collection == 'images' and asset.source not in ('FILE', 'TILED', 'SEQUENCE', 'MOVIE'):
                continue
            packed = bool(getattr(asset, 'packed_file', None) or getattr(asset, 'packed_files', []))
            item = dict(kind=collection, name=asset.name, original_reference=raw, packed=packed)
            if not packed:
                source = Path(bpy.path.abspath(raw, start=str(original.parent))).resolve()
                item['resolved_source'] = str(source)
                if source.is_relative_to(ROOT):
                    source_rel = source.relative_to(ROOT).as_posix()
                    if source_rel in archived:
                        stored = archive.locate(source_rel, archived[source_rel])
                        item.update(archived_file=str(stored), sha256=archived[source_rel]['sha256'])
                    else:
                        problems.append('Unarchived dependency: '+str(source))
                else:
                    problems.append('External dependency needs a project copy: '+str(source))
            dependencies.append(item)
    scenes.append(dict(source=str(original), restored=str(restored), sha256=record['sha256'],
                       mesh_objects=len(mesh_objects), meshes=len(bpy.data.meshes),
                       actions=len(bpy.data.actions), dependencies=dependencies))
    print('REOPENED', original.name, 'mesh_objects', len(mesh_objects), flush=True)

report = dict(snapshot=args.snapshot, scenes=scenes, problems=sorted(set(problems)),
              model_files_saved=False, status='passed' if not problems else 'needs_dependency_preservation')
output = ROOT/'out/ship_design/source_preservation'
output.mkdir(parents=True, exist_ok=True)
filename = 'retained_reopen_check.json' if args.retained else 'archive_reopen_check.json'
(output/filename).write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
if problems:
    raise RuntimeError('\n'.join(sorted(set(problems))))
print('RESTORED_AUTHORING_SCENES_OK', len(scenes), flush=True)
