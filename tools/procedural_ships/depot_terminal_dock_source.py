"""Save current native controls in the editable working file; no archive operation."""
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
from depot_terminal_dock_blender import OUT,C,native


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest=json.loads((OUT/'manifest.json').read_text('utf8'))
    path=Path(manifest['source']['working_blend'])
    assert sha(path)==manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    scene=bpy.context.scene;scene.frame_set(1)
    before=working.export(scene)
    for name,file in [('NATIVE_authoring_controls.json','authoring_controls.json'),
            ('NATIVE_dock_checks.json','final_check.json'),('NATIVE_dock_animation.json','animation.json')]:
        text=bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear();text.write((OUT/file).read_text('utf8'))
    scene.name='DT16 CMP02 | white docks, lateral doors'
    scene['Current offline CMP']=str(OUT/'assets/depot_terminal.cmp')
    scene['Current offline CMP SHA256']=manifest['cmp_sha256']
    scene['Door preview']='Frame 1 closed; frame 81 both entrances open. Native clips independent.'
    scene['Authoring controls']='NATIVE_authoring_controls.json; supersedes historical CMP01 note'
    native.aim(scene,(-1,.65,1.6),(0,-2,0),260)
    for obj in scene.objects:obj.select_set(False)
    bpy.context.view_layer.objects.active=None
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    scene=bpy.context.scene;scene.frame_set(1)
    assert working.export(scene)==before,'Save/reopen changed native geometry or hardpoints'
    assert all(image.packed_file for image in bpy.data.images if image.source=='FILE')
    source=json.loads((OUT/'source_check.json').read_text('utf8'))
    source.update(working_blend_sha256=sha(path),reopened=True,packed_textures=True,
        native_controls_embedded=True,save_reopen_geometry_and_hp_exact=True)
    working.write('source_check.json',source)
    manifest['source']=source;working.write('manifest.json',manifest)
    print(json.dumps(source,indent=2))


if __name__=='__main__':main()
