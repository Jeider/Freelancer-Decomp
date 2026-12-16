"""Edit the ordinary Stingray cockpit and render both culling modes via blender_workspace."""
import json
from pathlib import Path
import sys
import bpy
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bh_freighter_regular_blender as regular
from bh_freighter_release_blender import model
from bh_freighter_bhf20_blender import material, native
from li_freighter_lf47_09_wire_blender import digest, original_meshes

BASE = regular.OUT
OUT = BASE/'cockpit_01'
BLEND = OUT/'bh_freighter.blend'


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))


def frames():
    result = [ob for ob in bpy.context.scene.objects if ob.name.startswith('LI window frame')]
    assert len(result)==2
    return sorted(result,key=lambda ob:-len(ob.data.polygons))


def edit(scene, report):
    replacement = bpy.data.materials['liberty1_256'].copy()
    replacement.name = 'liberty1_256_2side'
    replacement.use_backface_culling = False
    for ob,expected in zip(frames(),(78,40)):
        slots = ob.data.materials
        assert sum(slots[p.material_index].name in report['materials'] for p in ob.data.polygons)==expected
        for i,mat in enumerate(slots):
            if mat.name in report['materials']:
                slots[i] = bpy.data.materials[report['materials'][mat.name]]
    # Match the shared L_glass opacity in the working scene as well as the preview.
    glass = bpy.data.materials['L_glass']
    glass.diffuse_color[3] = .8
    glass.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = .8
    for name in ('manifest.json','controls.json'):
        block = bpy.data.texts['BHF20_'+name]
        block.clear()
        block.write((OUT/name).read_text(encoding='utf8'))
    scene['native_cmp'] = report['exports'][0]['path']
    scene['cmp_sha256'] = report['exports'][0]['sha256']
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)


def culling(mat):
    # Cycles ignores viewport culling. Explicitly transmit back faces on review copies.
    graph = mat.node_tree
    output = next(n for n in graph.nodes if n.type=='OUTPUT_MATERIAL')
    shader = output.inputs['Surface'].links[0].from_socket
    selector = graph.nodes.new('ShaderNodeMixShader')
    geom = graph.nodes.new('ShaderNodeNewGeometry')
    clear = graph.nodes.new('ShaderNodeBsdfTransparent')
    graph.links.new(geom.outputs['Backfacing'],selector.inputs[0])
    graph.links.new(shader,selector.inputs[1])
    graph.links.new(clear.outputs[0],selector.inputs[2])
    graph.links.new(selector.outputs[0],output.inputs['Surface'])


def pictures(scene, before):
    # Load the pilot only after saving, and never write it into the ship.
    pilot = read('preview/pilot.json')
    regular.study.OUT = OUT/'preview'
    for name,info in pilot['colors'].items():
        material(name,info)
    model(pilot,scene.collection,scene.objects['Root'])
    for mat in bpy.data.materials:
        if mat.use_backface_culling:
            culling(mat)
    cam = scene.objects['front']
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 4.65
    cam.data.shift_x = cam.data.shift_y = 0
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_x = 1000
    scene.render.resolution_y = 660
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 32
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.seed = 13
    scene.render.film_transparent = False
    # Avoid a solid studio softbox reflection over the cabin wall under inspection.
    for light in scene.objects:
        if light.type=='LIGHT':
            light.visible_glossy = False
    center = native((0,1.30,-5.27))
    wall = frames()[0]
    after = [mat.name for mat in wall.data.materials]
    for view,angle in [('oblique',(.55,.28,-1)),('quarter',(1,.17,-.55)),('opposite',(-.55,.28,-1))]:
        direction = native(angle).normalized()
        cam.location = center+direction*15
        cam.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
        for version,names in [('before',before[wall.data.name]),('after',after)]:
            for i,name in enumerate(names):
                wall.data.materials[i] = bpy.data.materials[name]
            scene.render.filepath = str(OUT/(view+'_'+version+'.png'))
            bpy.ops.render.render(write_still=True)


def main():
    report = read('manifest.json')
    src = Path(report['source_blend'])
    assert digest(src)==report['source_blend_sha256']
    scene,device = regular.load(src)
    original = original_meshes()
    before = {me.name:[m.name for m in me.materials] for me in bpy.data.meshes}
    slots = before.copy()
    for ob in frames():
        slots[ob.data.name] = [report['materials'].get(k,k) for k in before[ob.data.name]]
    if not BLEND.exists():
        edit(scene,report)
    elif '--link-installed' in sys.argv:
        assert report['installed'] and digest(BLEND)==read('scene.json')['sha256']
        scene,device = regular.load(BLEND)
        assert original_meshes()==original
        assert scene['cmp_sha256']==report['exports'][0]['sha256']
        scene['native_cmp'] = report['exports'][0]['path']
        for name in ('manifest.json','controls.json'):
            text = bpy.data.texts['BHF20_'+name]
            text.clear()
            text.write((OUT/name).read_text(encoding='utf8'))
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    scene,gpu = regular.load(BLEND)
    assert gpu==device
    regular.OUT = OUT
    regular.BLEND = BLEND
    for data in report['palette'].values():
        if data['image']:
            data['image'] = str(BASE/data['image'])
    for panel in frames():
        assert all(not m.use_backface_culling for m in panel.data.materials)
    assert abs(bpy.data.materials['L_glass'].diffuse_color[3]-.8)<1.e-6
    regular.check(scene,report,original,slots,gpu)
    if '--link-installed' not in sys.argv:
        pictures(scene,before)


if __name__=='__main__':
    main()
