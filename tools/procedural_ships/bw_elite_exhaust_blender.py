"""Patch only three exhaust HP guides in the accepted Blender, without renders."""
import sys, json, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy,numpy as np
from mathutils import Matrix,Vector
from rh_concept_b_final_blender import C
root=HERE.parents[1]/'out/ship_design/bw_family/elite/bw_pir_elite'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
out=root/'exhaust_alignment'
report=json.loads((root/'blend_check.json').read_text(encoding='utf8'))
original=root/'bw_pir_elite.blend'
assert sha(original)==report['sha256'],'Blender changed after the accepted review'
path=out/'bw_pir_elite.blend'
cmp=out/'bw_pir_elite.cmp'
hps=json.loads((root/'review.json').read_text(encoding='utf8'))['hardpoints']
revision=json.loads((out/'manifest.json').read_text(encoding='utf8'))
for key,entry in revision['changes'].items():hps[key]['position']=entry['after']
def matrix(h):
    m=(C@Matrix(h['orientation'])@C.transposed()).to_4x4();m.translation=C@Vector(h['position']);return m
def verify():
    scene=bpy.data.scenes['01 Animated ship - flight 61'];bpy.context.window.scene=scene;scene.frame_set(61);bpy.context.view_layer.update()
    error=max(float(np.max(abs(np.array(scene.objects[h['name']].matrix_world)-np.array(matrix(h))))) for h in hps.values())
    assert error<2e-5,error
    return error
bpy.ops.wm.open_mainfile(filepath=str(original))
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.file_preview_type='NONE'
scene=bpy.data.scenes['01 Animated ship - flight 61'];bpy.context.window.scene=scene;scene.frame_set(61);bpy.context.view_layer.update()
for key in ('hpengine01','hpengine02','hpengineglow'):
    h=hps[key];ob=scene.objects[h['name']];ob.matrix_basis=ob.parent.matrix_world.inverted()@matrix(h)
bpy.context.view_layer.update();verify()
bpy.ops.wm.save_as_mainfile(filepath=str(path))
bpy.ops.wm.open_mainfile(filepath=str(path));error=verify()
(out/'blend_check.json').write_text(json.dumps(dict(path=str(path),sha256=sha(path),source_sha256=report['sha256'],
    cmp_sha256=sha(cmp),saved_reopened=True,hardpoints=57,max_hp_error=error,only_three_hp_guides_changed=True),indent=2),encoding='utf8')
print('BLENDER HP PATCH VERIFIED',error,flush=True)
