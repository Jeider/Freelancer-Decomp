"""Save current native controls in the editable four-scene working source."""
import hashlib
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
import bpy
import depot_terminal_dock_blender as working

OUT=HERE.parents[1]/'out/ship_design/depot_terminal/prototypes/dt16_lod_01'


def signature(scene):
    bpy.context.window.scene=scene;scene.frame_set(1)
    return working.export(scene)


def main():
    path=OUT/'depot_terminal_lods.blend';manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    scenes=[s for s in bpy.data.scenes if s.name.startswith('DT16 LOD')]
    before={s.name:signature(s) for s in scenes};assert len(before)==4
    for label,file in [('NATIVE_authoring_controls.json','authoring_controls.json'),
            ('NATIVE_LOD_manifest.json','manifest.json'),('NATIVE_LOD_checks.json','validation.json'),
            ('NATIVE_LOD_material.json','lod_material.json')]:
        text=bpy.data.texts.get(label) or bpy.data.texts.new(label);text.clear();text.write((OUT/file).read_text('utf8'))
    for scene in scenes:
        scene['Current offline CMP']=manifest['cmp'];scene['Current offline CMP SHA256']=manifest['cmp_sha256']
        scene['LOD ranges']=manifest['lod_ranges'];scene['Native controls']='NATIVE_authoring_controls.json'
    bpy.context.window.scene=next(s for s in scenes if s.name.startswith('DT16 LOD0'))
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    assert {s.name:signature(s) for s in bpy.data.scenes if s.name in before}==before
    check=json.loads((OUT/'source_check.json').read_text('utf8'))
    check.update(working_blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),all_four_scenes_reopened_exact=True,
        current_native_controls_embedded=True,archive_created=False)
    (OUT/'source_check.json').write_text(json.dumps(check,indent=2)+'\n')
    manifest['source']=check;(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Four editable LOD scenes reopened exactly; controls embedded; no archive.')


if __name__=='__main__':main()
