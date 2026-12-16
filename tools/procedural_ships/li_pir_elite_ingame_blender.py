"""Keep the accepted airframe and native controls. Compare the trim with the real Et mask."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base

out=base.WORK.parent/'ingame_01'
original=base.WORK.parent/'release_04/li_pir_elite_04.blend'
target=out/'li_pir_elite_ingame_01.blend'
base.VIEWS['emblem']=((-1,-.12,-.22),(-1.28,.6,.70),9.2,1,())
base.VIEWS['side']=((1,.15,.23),(0,-.06,.96),22.4,1,())


def read(path):
    return json.loads(path.read_text('utf8'))


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    gpu=blender_workspace.configure_cycles_gpu(scene)
    return scene,gpu


def tint(name,materials):
    mat=bpy.data.materials[name]
    dc=tuple(c**2 for c in materials[name]['colour'])+(1.,)
    mat.diffuse_color=dc
    nodes=mat.node_tree.nodes
    mix=next(n for n in nodes if n.type=='MIX_RGB')
    mix.inputs[2].default_value=dc
    nodes['Principled BSDF'].inputs['Base Color'].default_value=dc


def render(scene,view,name):
    base.configure(scene,view,0)
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def run():
    report=read(out/'manifest.json')
    assert base.sha(original)==report['source_blend']
    assert base.sha(out/'levels.json')==report['levels']
    data=read(out/'levels.json')
    controls=read(out/'controls.json')
    names=('controls.json','collision.json','manifest.json','verified.json')
    old=report['material']['old']
    plain=report['material']['material']
    if not target.exists():
        scene,gpu=load(original)
        tint('pir_elite_256',data['materials'])
        # Diagnostic preview only. The Cycles strength is illustrative.
        tree=bpy.data.materials[old].node_tree
        mask=tree.nodes.new('ShaderNodeTexImage')
        mask.image=bpy.data.images.load(str(out/'diagnostic_et.png'))
        shader=tree.nodes['Principled BSDF']
        tree.links.new(mask.outputs['Color'],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=2.
        render(scene,'emblem','before')

        scene,gpu=load(original)
        assert plain not in bpy.data.materials
        bpy.data.materials[old].name=plain
        tint(plain,data['materials'])
        tint('pir_elite_256',data['materials'])
        collision=read(original.parent/'collision.json')
        assert collision['cmp']==report['source_cmp']
        collision['cmp']=report['animated']['sha256']
        (out/'collision.json').write_text(json.dumps(collision,indent=2)+'\n','utf8')
        for name in names:
            text=bpy.data.texts[name]
            text.clear()
            text.write((out/name).read_text('utf8'))
        base.configure(scene,'flight',0)
        scene.render.filepath=str(out/'flight.png')
        bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)

    scene,gpu=load(target)
    count=base.verify(scene,data)
    for name in names:
        assert json.loads(bpy.data.texts[name].as_string())==read(out/name)
    assert json.loads(bpy.data.texts['manual_controls.json'].as_string())==read(original.parent/'manual_controls.json')
    assert old not in bpy.data.materials
    shader=bpy.data.materials[plain].node_tree.nodes['Principled BSDF']
    assert not shader.inputs['Emission Color'].is_linked
    assert not any(shader.inputs['Emission Color'].default_value[:3]) or not shader.inputs['Emission Strength'].default_value
    for h in controls['hardpoints']:
        obj=scene.objects[h['name']]
        assert obj.parent.name==h['owner'] and obj['Kind']==h['kind']
        assert np.allclose(obj['Orientation'],h['values']['Orientation'],atol=1.e-6)
        assert (obj.location-base.native(h['values']['Position'])).length<.00001
    views={'after':'emblem','flight':'flight','other':'side','damaged':'all'}
    for name,view in views.items():
        render(scene,view,name)
    checked=dict(reopened=True,scene=base.sha(target),base=base.sha(original),gpu=gpu,
                 controls=base.sha(out/'controls.json'),hp_checked=len(controls['hardpoints']),
                 triangles_checked=count,cmp=report['animated']['sha256'],
                 renders={n:base.sha(out/(n+'.png')) for n in ['before',*views]})
    (out/'blender.json').write_text(json.dumps(checked,indent=2)+'\n','utf8')
    print(checked)


if __name__=='__main__':
    run()
