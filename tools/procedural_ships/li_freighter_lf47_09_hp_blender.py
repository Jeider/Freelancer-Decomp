"""Editable LF47/09 marker review. Draw measuring guides only after saving and reopening."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_freighter_lf47_09_ingame_blender import OUT as PRIOR, load, HUD, original_meshes, native, digest

OUT = PRIOR.parent/'hp_review_01/roof_fit'
BLEND = OUT/'li_pir_freighter_hp.blend'
C = Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def orientation(hp):
    rotation = Matrix(np.array(hp['values']['Orientation']).reshape(3,3))
    return C @ rotation @ C.transposed()


def update(scene,report,controls):
    if BLEND.exists():
        raise FileExistsError(BLEND)
    points = {p['name']:p for p in controls['hardpoints']}
    guides = bpy.data.collections.new('12   HP review')
    scene.collection.children.link(guides)
    for name,p in report['positions'].items():
        obj = scene.objects[name]
        assert not obj.parent
        obj.location = native(p)
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = orientation(points[name]).to_quaternion()
        guides.objects.link(obj)
        obj.empty_display_type = 'ARROWS'
        obj.empty_display_size = .32
        obj.show_name = True
        obj.show_in_front = True
        obj.hide_set(False)
    for name,data in [('LF47_controls.json',controls),('HUD_manifest.json',report['animated'])]:
        text = bpy.data.texts[name]
        text.clear()
        text.write(json.dumps(data,indent=2))
    for s in (scene,bpy.data.scenes[HUD]):
        s['cmp_sha256'] = report['animated']['sha256']
        s['native_cmp'] = report['animated']['path']
    scene['revision'] = 'LF47/09 HP review 01 / roof fit'
    scene['source_blend_sha256'] = report['blend_source']['sha256']
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = True
            space.overlay.show_extras = True
            space.overlay.show_relationship_lines = False
            space.overlay.show_floor = False
            space.overlay.show_axis_x = False
            space.overlay.show_axis_y = False
            space.region_3d.view_location = native((0,0,-12.7))
            space.region_3d.view_rotation = (-native((.42,.3,-1))).to_track_quat('-Z','Y')
            space.region_3d.view_distance = 10
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)


def verify(scene,report,controls,before,device):
    assert before==original_meshes()
    assert len([s for s in bpy.data.scenes if s.name.startswith('Loss   ')])==4
    assert json.loads(bpy.data.texts['LF47_controls.json'].as_string())==controls
    assert json.loads(bpy.data.texts['HUD_manifest.json'].as_string())==report['animated']
    assert sum(len(o.data.edges) for o in bpy.data.scenes[HUD].objects if o.type=='MESH')==658
    assert len(bpy.data.collections['12   HP review'].objects)==6
    bpy.data.collections['11   Hardpoints'].hide_viewport = False
    scene.frame_set(1)
    bpy.context.view_layer.update()
    wire = json.loads(bpy.data.texts['HUD_wire.json'].as_string())
    locations,rotations = {},{}
    for hp in controls['hardpoints']:
        pos = native(hp['values']['Position'])+native(wire['origins'][hp['owner']])
        name = hp['name']
        matrix = scene.objects[name].matrix_world
        locations[name] = (matrix.translation-pos).length
        if name in report['positions']:
            rotations[name] = float(np.max(np.abs(np.array(matrix.to_3x3())-np.array(orientation(hp)))))
    assert len(locations)==63 and max(locations.values())<.00001
    assert len(rotations)==6 and max(rotations.values())<.00001
    result = dict(path=str(BLEND),sha256=digest(BLEND),cmp=report['animated']['sha256'],
                  original_meshes=len(before),wire=658,loss_scenes=4,device=device,
                  checked_hp=len(locations),max_position_error=max(locations.values()),
                  rotation_errors=rotations,reopened=True)
    (OUT/'blender_check.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(result,flush=True)


def preview(scene,report):
    # All temporary marks are drawn in world space, outside the saved editable file.
    material = bpy.data.materials.new('Contact check')
    material.use_nodes = True
    nodes = material.node_tree.nodes
    emitter = nodes.new('ShaderNodeEmission')
    emitter.inputs['Color'].default_value = (.001,.81,1.,1.)
    emitter.inputs['Strength'].default_value = 2.4
    material.node_tree.links.new(emitter.outputs[0],nodes.get('Material Output').inputs[0])

    def line(points,thickness=.011,closed=False):
        curve = bpy.data.curves.new('Guide','CURVE')
        curve.dimensions = '3D'
        curve.bevel_depth = thickness
        curve.bevel_resolution = 2
        curve.materials.append(material)
        spline = curve.splines.new('POLY')
        spline.points.add(len(points)-1)
        for p,q in zip(spline.points,points):
            p.co = (*q,1.)
        spline.use_cyclic_u = closed
        item = bpy.data.objects.new('Guide',curve)
        item.visible_shadow = False
        scene.collection.objects.link(item)

    for name in report['positions']:
        if name=='HpEngineGlow':
            continue
        matrix = scene.objects[name].matrix_world
        engine = name.startswith('HpEngine')
        if engine:
            x,y,n = Vector((1,0,0)),Vector((0,0,1)),Vector((0,-1,0))
            radius = .16
        else:
            x,y,n = matrix.to_3x3().col
            radius = .25
        center = matrix.translation
        face = center if engine else center+n*.014
        line([face+radius*(x*np.cos(t)+y*np.sin(t)) for t in np.arange(96)*np.pi/48],closed=True)
        line([center,center+n*.31],.016)
        line([face-x*.065,face+x*.065])
        line([face-y*.065,face+y*.065])
    render_views(scene, [
        ('left',(-1.9,-.22,-13.6),(-1,.24,-.56),5.2),
        ('right',(1.9,-.22,-13.6),(1,.24,-.56),5.2),
        ('bow',(0,.30,-13.75),(0,.26,-1),7.3),
        ('roof',(0,6.1,4.6),(.42,1,-.38),4.6),
        ('exhaust',(0,1.38,14.7),(.32,.13,1),6.5)])


def place_samples(scene,path):
    models = json.loads(path.read_text('utf8'))
    paints = []
    for shade in [.38,.16,.29,.12]:
        material = bpy.data.materials.new('Sample')
        material.use_nodes = True
        shader = next(n for n in material.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = (.78*shade,.88*shade,shade,1.)
        shader.inputs['Metallic'].default_value = .51
        shader.inputs['Roughness'].default_value = .44
        paints.append(material)
    for name,pieces in models.items():
        for i,piece in enumerate(pieces):
            geo = bpy.data.meshes.new(name+' sample')
            points = [native(v) for tri in piece for v in tri]
            geo.from_pydata(points,[],[(k,k+1,k+2) for k in range(0,len(points),3)])
            geo.update()
            geo.materials.append(paints[i%len(paints)])
            scene.collection.objects.link(bpy.data.objects.new(geo.name,geo))


def fit(scene,path):
    place_samples(scene,path)
    render_views(scene,[
        ('fit_bow',(0,.45,-13.95),(.29,.30,-1),9.2),
        ('fit_left',(-2.20,-.35,-14.86),(-1,.5,-.74),4.4),
        ('fit_right',(2.20,-.35,-14.86),(1,.5,-.74),4.4),
        ('fit_roof',(0,6.15,3.8),(1,.52,-.30),4.7)])


def render_views(scene,views,out=OUT):
    cam = bpy.data.cameras.new('HP review')
    cam.type = 'ORTHO'
    item = bpy.data.objects.new(cam.name,cam)
    scene.collection.objects.link(item)
    scene.camera = item
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.cycles.samples = 12
    for name,focus,direction,width in views:
        cam.ortho_scale = width
        axis = native(direction).normalized()
        item.location = native(focus)+58*axis
        item.rotation_euler = (-axis).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath = str(out/(name+'.png'))
        bpy.ops.render.render(write_still=True)


def main():
    report = json.loads((OUT/'manifest.json').read_text('utf8'))
    controls = json.loads((OUT/'controls.json').read_text('utf8'))
    source = Path(report['blend_source']['path'])
    assert digest(source)==report['blend_source']['sha256']
    assert digest(Path(report['animated']['path']))==controls['source']['sha256']
    scene,device = load(source)
    before = original_meshes()
    if '--preview' not in sys.argv and '--fit' not in sys.argv:
        update(scene,report,controls)
    scene,device = load(BLEND)
    verify(scene,report,controls,before,device)
    if '--fit' in sys.argv:
        fit(scene,Path(sys.argv[sys.argv.index('--fit')+1]))
    else:
        preview(scene,report)


if __name__=='__main__':
    main()
