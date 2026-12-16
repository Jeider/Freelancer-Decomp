"""Keep the LF47/09 HUD and loss scenes while correcting all exterior trim slots."""
import json
from pathlib import Path
import sys
import bpy
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_freighter_lf47_09_wire_blender import original_meshes, digest, native, HUD, OUT as WIRE

OUT = WIRE.parent/'ingame_01'
BLEND = OUT/'li_pir_freighter_ingame_01.blend'
SCENE = 'li_pir_freighter   LF47 09'
OLD = 'pir_freighter1W'
PLAIN = 'pir_freighter1'


def load(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    blender_workspace.configure('ship_design')
    scene = bpy.data.scenes[SCENE]
    bpy.context.window.scene = scene
    scene.frame_set(1)
    device = blender_workspace.configure_cycles_gpu(scene)
    return scene,device


def camera(scene):
    cam = bpy.data.cameras.new('Stern review')
    cam.type = 'ORTHO'
    cam.ortho_scale = 13.2
    ob = bpy.data.objects.new(cam.name,cam)
    bpy.data.collections['Cameras and lights'].objects.link(ob)
    axis = native((.57,.32,1.)).normalized()
    ob.location = native((0,1.53,10.15))+axis*58
    ob.rotation_euler = (-axis).to_track_quat('-Z','Y').to_euler()
    scene.camera=ob


def render(scene,name):
    scene.render.resolution_x=1180
    scene.render.resolution_y=904
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.filepath=str(OUT/(name+'.png'))
    scene.cycles.samples=12
    bpy.ops.render.render(write_still=True)


def main():
    report=json.loads((OUT/'manifest.json').read_text('utf8'))
    controls=json.loads((OUT/'controls.json').read_text('utf8'))
    src=Path(report['source_blend']['path'])
    assert digest(src)==report['source_blend']['sha256']
    assert digest(Path(report['animated']['path']))==controls['source']['sha256']
    scene,device=load(src)
    if '--mask' in sys.argv:
        # Diagnostic only, never save the emissive material into the corrected scene.
        tree=bpy.data.materials[OLD].node_tree
        texture=tree.nodes.new('ShaderNodeTexImage')
        texture.image=bpy.data.images.load(str(OUT/'diagnostic_et.png'))
        assert tuple(texture.image.size)==(256,256)
        shader=next(node for node in tree.nodes if node.type=='BSDF_PRINCIPLED')
        tree.links.new(texture.outputs['Color'],shader.inputs['Emission Color'])
        shader.inputs['Emission Strength'].default_value=2.
        camera(scene)
        render(scene,'window_mask_check')
        return
    before=original_meshes()
    slots={}
    for me in bpy.data.meshes:
        for i,mat in enumerate(me.materials):
            if mat.name == OLD:
                slots[me.name]=i
                me.materials[i]=bpy.data.materials[PLAIN]
    assert len(slots)>0
    for name,p in report['positions'].items():
        obj=scene.objects[name]
        assert not obj.parent
        obj.location=native(p)
    for name,payload in [('LF47_controls.json',controls),('HUD_manifest.json',report['animated'])]:
        text=bpy.data.texts[name]
        text.clear()
        text.write(json.dumps(payload,indent=2))
    for s in (scene,bpy.data.scenes[HUD]):
        s['cmp_sha256']=report['animated']['sha256']
        s['native_cmp']=report['animated']['path']
    scene['revision']='LF47/09 in-game review 01'
    scene['source_blend_sha256']=digest(src)
    camera(scene)
    if BLEND.exists():
        raise FileExistsError(BLEND)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    scene,device=load(BLEND)
    assert before==original_meshes()
    assert len([s for s in bpy.data.scenes if s.name.startswith('Loss   ')])==4
    assert all(OLD not in me.materials for me in bpy.data.meshes)
    assert all(bpy.data.meshes[me].materials[i].name==PLAIN for me,i in slots.items())
    assert json.loads(bpy.data.texts['LF47_controls.json'].as_string())==controls
    assert sum(len(o.data.edges) for o in bpy.data.scenes[HUD].objects if o.type=='MESH')==658
    bpy.data.collections['11   Hardpoints'].hide_viewport=False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    wire=json.loads(bpy.data.texts['HUD_wire.json'].as_string())
    for hp in controls['hardpoints']:
        pos=native(hp['values']['Position'])+native(wire['origins'][hp['owner']])
        assert (scene.objects[hp['name']].matrix_world.translation-pos).length<.00001
    result=dict(path=str(BLEND),sha256=digest(BLEND),cmp=report['animated']['sha256'],
                material_slots=slots,original_meshes=len(before),wire=658,device=device,
                checked_hp=len(controls['hardpoints']),reopened=True)
    (OUT/'blender_check.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    render(scene,'stern')


if __name__=='__main__':
    main()
