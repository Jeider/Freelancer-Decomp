"""Read-only dependency audit for the minimal design-source archive. No renders."""
import json
from pathlib import Path
import sys
import bpy
from blender_workspace import configure
from design_archive import Archive, ROOT, atomic_json, digest

configure('ship_design')
registry = json.loads((ROOT/'assets/design/retained_models.json').read_text(encoding='utf8'))
paths = [m['editable_scene']['path'] for m in registry['models']]
paths += ['out/character_rounding/hassler/native_upper/step_27/hassler_native_upper.blend',
          'out/ship_design/rh_freighter/rh_pir_freighter/rh_pir_freighter.blend']
other_topics = '--other-topics' in sys.argv
if other_topics:
    paths = [p for p in Archive().latest()[1]
             if p.endswith('.blend') and not p.startswith(('out/ship_design/', 'out/character_rounding/'))]
result = []
for rel in paths:
    original = ROOT/rel
    before = digest(original)
    bpy.ops.wm.open_mainfile(filepath=str(original), load_ui=False, use_scripts=False)
    configure('ship_design')
    dependencies = []
    for kind in ('images', 'libraries', 'sounds', 'movieclips', 'fonts', 'volumes', 'cache_files'):
        for asset in getattr(bpy.data, kind, []):
            raw = getattr(asset, 'filepath', '')
            if not raw or raw == '<builtin>': continue
            if kind == 'images' and asset.source not in ('FILE', 'TILED', 'SEQUENCE', 'MOVIE'): continue
            packed = bool(getattr(asset, 'packed_file', None) or getattr(asset, 'packed_files', []))
            source = Path(bpy.path.abspath(raw, start=str(original.parent))).resolve()
            dependencies.append(dict(kind=kind, name=asset.name, packed=packed, users=asset.users,
                                     path=str(source), exists=source.exists()))
    record = dict(path=rel, sha256=before, bytes=original.stat().st_size,
                  meshes=[o.name for o in bpy.data.objects if o.type=='MESH'],
                  armatures=[o.name for o in bpy.data.objects if o.type=='ARMATURE'],
                  collections=[c.name for c in bpy.data.collections],
                  actions=[a.name for a in bpy.data.actions], dependencies=dependencies)
    assert digest(original) == before
    result.append(record)
    print('AUDITED', rel, 'meshes', len(record['meshes']),
          'external', sum(not d['packed'] for d in dependencies), flush=True)
output = 'other_blend_audit.json' if other_topics else 'unique_blend_audit.json'
atomic_json(ROOT/'assets/design'/output, dict(scenes=result, originals_saved=False))
