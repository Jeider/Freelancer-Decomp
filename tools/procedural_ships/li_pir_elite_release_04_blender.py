"""Keep the accepted UV 03 mesh and move the four trail controls in a working copy."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base

out=base.WORK.parent/'release_04'
original=base.WORK.parent/'uv_03/li_pir_elite_uv03.blend'
target=out/'li_pir_elite_04.blend'


def read(path):
    return json.loads(path.read_text('utf8'))


def run():
    report=read(out/'manifest.json')
    assert base.sha(original)==report['source'][str(original)]
    controls=read(out/'controls.json')
    changes=read(out/'changed.json')
    if not target.exists():
        bpy.ops.wm.open_mainfile(filepath=str(original),load_ui=False,use_scripts=False)
        blender_workspace.configure('ship_design')
        scene=bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        for name,change in changes.items():
            obj=scene.objects[name]
            assert obj.parent.name==change['before']['owner']
            new=change['after']
            obj.parent=scene.objects[new['owner']]
            obj.location=base.native(new['values']['Position'])
        for name in ('controls.json','collision.json','manifest.json','verified.json','manual_controls.json'):
            text=bpy.data.texts.get(name) or bpy.data.texts.new(name)
            text.clear()
            text.write((out/name).read_text('utf8'))
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    count=base.verify(scene,read(original.parent/'levels.json'))
    for name in ('controls.json','manual_controls.json','verified.json','manifest.json','collision.json'):
        assert json.loads(bpy.data.texts[name].as_string())==read(out/name)
    for h in controls['hardpoints']:
        obj=scene.objects[h['name']]
        assert obj.parent.name==h['owner'] and obj['Kind']==h['kind']
        assert np.allclose(obj['Orientation'],h['values']['Orientation'],atol=1.e-6)
        assert (obj.location-base.native(h['values']['Position'])).length<.00001
    checked=dict(reopened=True,scene=base.sha(target),base=base.sha(original),gpu=gpu,
                 controls=base.sha(out/'controls.json'),hp_checked=len(controls['hardpoints']),
                 triangles_checked=count,changed=list(changes),cmp=report['animated']['sha256'])
    (out/'blender.json').write_text(json.dumps(checked,indent=2)+'\n','utf8')
    print(checked)


if __name__=='__main__':
    run()
