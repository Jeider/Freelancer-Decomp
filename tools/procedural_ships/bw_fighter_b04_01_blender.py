"""Static, textured offline Blender review of the BW fighter prototype."""
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0, str(HERE))
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from rh_concept_b_final_blender import mesh_object, C

ROOT = HERE.parents[1]
OUT = ROOT/'out/ship_design/bw_family/fighter/prototypes/b04_01'
DATA = json.loads((OUT/'geometry.json').read_text(encoding='utf8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    for path, sha in DATA['sources'].items():
        assert digest(Path(path)) == sha, path
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.name = 'BW FIGHTER B04 | static prototype 01'
    for key, entry in DATA['materials'].items():
        mat = bpy.data.materials.new(key)
        mat.use_nodes = True
        mat.use_backface_culling = True
        mat['Native material'] = entry['name']
        colour = (*entry['colour'], 1)
        if 'glass' in entry['name'].lower():
            colour = (.10, .23, .28, 1)
        mat.diffuse_color = colour
        nt = mat.node_tree
        shader = nt.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value = colour
        shader.inputs['Roughness'].default_value = .78
        if entry.get('image_path'):
            tex = nt.nodes.new('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(entry['image_path'], check_existing=True)
            tex.image.pack()
            multiply = nt.nodes.new('ShaderNodeMixRGB')
            multiply.blend_type = 'MULTIPLY'
            multiply.inputs[0].default_value = 1
            multiply.inputs[2].default_value = colour
            nt.links.new(tex.outputs['Color'], multiply.inputs[1])
            nt.links.new(multiply.outputs[0], shader.inputs['Base Color'])
        if 'two' not in entry['kind'].lower():
            geo = nt.nodes.new('ShaderNodeNewGeometry')
            transparent = nt.nodes.new('ShaderNodeBsdfTransparent')
            mix = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(geo.outputs['Backfacing'], mix.inputs[0])
            nt.links.new(shader.outputs['BSDF'], mix.inputs[1])
            nt.links.new(transparent.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], nt.nodes.get('Material Output').inputs['Surface'])
    model = bpy.data.collections.new('BW fighter | editable LOD0')
    scene.collection.children.link(model)
    visible = []
    entries = {}
    topology = []
    for entry in DATA['objects']:
        obj, _ = mesh_object(entry, entry['name'], position_decimals=6)
        for col in list(obj.users_collection):
            col.objects.unlink(obj)
        model.objects.link(obj)
        obj['Native semantic owner'] = entry['owner']
        obj['Source object'] = entry['name']
        if entry.get('smooth_angle_degrees'):
            for face in obj.data.polygons: face.use_smooth = True
            obj.data.set_sharp_from_angle(angle=math.radians(entry['smooth_angle_degrees']))
        helper = entry['category'] == 'Native rig helpers'
        obj.hide_render = helper
        obj.hide_set(helper)
        if not helper: visible.append(obj)
        entries[obj.name] = entry
        bm = bmesh.new(); bm.from_mesh(obj.data)
        topology.append(dict(name=obj.name, boundary_edges=sum(e.is_boundary for e in bm.edges),
            nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
            inconsistent_edges=sum(e.is_manifold and not e.is_contiguous for e in bm.edges)))
        bm.free()
    guides = bpy.data.collections.new('Inherited hardpoints | provisional fighter layout')
    scene.collection.children.link(guides)
    guides.hide_render = True
    guides.hide_viewport = True
    for hp in DATA['hardpoints'].values():
        obj = bpy.data.objects.new(hp['name'], None)
        guides.objects.link(obj)
        obj.empty_display_type = 'ARROWS'; obj.empty_display_size = .18
        obj.matrix_world = Matrix.Translation(C@Vector(hp['position']))@(C@Matrix(hp['orientation'])).to_4x4()
        obj['Hardpoint name'] = hp['name']; obj['Native semantic owner'] = hp['owner']
    studio = bpy.data.collections.new('Offline review studio')
    scene.collection.children.link(studio)
    centre = C@Vector((0, .45, -2.7))
    def area(name, position, power, size):
        light = bpy.data.lights.new(name, 'AREA'); light.energy = power; light.size = size
        obj = bpy.data.objects.new(name, light); studio.objects.link(obj)
        obj.location = C@Vector(position)
        obj.rotation_euler = (centre-obj.location).to_track_quat('-Z','Y').to_euler()
    area('Key', (8,14,-11), 3200, 9)
    area('Fill', (-12,7,-6), 2300, 10)
    area('Rear', (3,11,12), 3000, 7)
    area('Belly', (-5,-12,-1), 2600, 10)
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.065,.075,.09,1)
    bg.inputs['Strength'].default_value = .60
    camera = bpy.data.cameras.new('Review camera'); camera.type = 'ORTHO'; camera.clip_end = 300
    cam = bpy.data.objects.new('Review camera', camera); studio.objects.link(cam); scene.camera = cam
    scene.render.resolution_x = 1600; scene.render.resolution_y = 1100; scene.render.resolution_percentage = 100
    device = blender_workspace.configure_cycles_gpu(scene)
    scene.cycles.samples = 32; scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    def view(direction, center=None, scale=None):
        target = C@Vector(center) if center is not None else centre
        cam.location = target+(C@Vector(direction)).normalized()*40
        cam.rotation_euler = (target-cam.location).to_track_quat('-Z','Y').to_euler()
        inverse = cam.rotation_euler.to_matrix().transposed()
        if scale is None:
            points = [inverse@(obj.matrix_world@v.co-target) for obj in visible for v in obj.data.vertices]
            lo = Vector([min(p[i] for p in points) for i in range(3)])
            hi = Vector([max(p[i] for p in points) for i in range(3)])
            cam.location += cam.rotation_euler.to_matrix()@Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,0))
            camera.ortho_scale = max(hi.x-lo.x, (hi.y-lo.y)*1600/1100)*1.12
        else: camera.ortho_scale = scale
    views = [('front',(-1,.7,-1.15),None,None), ('rear',(1,.65,1.25),None,None),
        ('bottom',(-.7,-1,1),None,None), ('bottom_plan',(0,-1,.000001),None,None),
        ('side',(-1,0,0),None,None), ('belly_detail',(-.45,-1,.45),(0,-.4,.05),9.4)]
    if '--only' in sys.argv:
        selected = sys.argv[sys.argv.index('--only')+1].split(',')
        views = [v for v in views if v[0] in selected]
    for name, direction, target, scale in views:
        view(direction,target,scale)
        scene.render.filepath = str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    view((-1,.7,-1.15))
    scene.frame_start = scene.frame_end = 1
    for screen in bpy.data.screens:
        for ar in screen.areas:
            if ar.type == 'VIEW_3D':
                ar.spaces.active.shading.type = 'MATERIAL'
                ar.spaces.active.overlay.show_overlays = False
                rv = ar.spaces.active.region_3d
                rv.view_distance = 22; rv.view_location = centre
                rv.view_rotation = cam.rotation_euler.to_quaternion()
    path = OUT/'bw_pir_fighter_b04.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    maximum = 0.
    for entry in DATA['objects']:
        mesh = bpy.data.objects[entry['name']].data; index = 0
        for group in entry['groups']:
            for triangle in group['corners']:
                face = mesh.polygons[index]; index += 1
                assert mesh.materials[face.material_index].name == str(group['material'])
                for li, vertex in zip(face.loop_indices, triangle):
                    p = C.transposed()@mesh.vertices[mesh.loops[li].vertex_index].co
                    uv = mesh.uv_layers.active.data[li].uv
                    maximum = max(maximum,float(np.max(abs(np.array([*p,uv.x,1-uv.y])-np.array(vertex)[[0,1,2,6,7]]))))
        assert index == len(mesh.polygons)
    assert maximum < 2e-6, maximum
    result = dict(blend=str(path), sha256=digest(path), reopened=True,
        geometry_sha256=digest(OUT/'geometry.json'), maximum_position_uv_error=maximum,
        render_device=device, actual_backface_culling=True, topology=topology,
        static_flight_pose=True, game_launched=False)
    (OUT/'blend_validation.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print('BLEND SAVED AND REOPENED', maximum, flush=True)


if __name__ == '__main__': main()
