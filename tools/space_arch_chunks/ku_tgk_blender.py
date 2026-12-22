"""Game UVs for the existing Space Arch 1A meshes. Run via blender_workspace."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cliff_1a_blender as cliff
from field_blender import digest
from bank_materials_blender import fingerprint
import ku_tgk_layers as layers

BASE = cliff.BASE
OUT = BASE/'15_asteroid/native'
WORK = OUT/'arch_ast1_ku_tgk.blend'
SOURCE = BASE/'15/space_arch_chunk1a.blend'
COUNTS = [7400,3800,1150,440]
NAMES = ['arch_ast1','arch_ast2']
LAYERS = 'layers' in sys.argv
if LAYERS:
    SOURCE = WORK
    OUT = BASE/'15_asteroid/ku_layers'
    WORK = OUT/'arch_ast1_layers.blend'
    NAMES = list(layers.MAPS)


def preview_material(name, diffuse='rock3c.tga', grain='rock_detail.tga2'):
    # Approximate native DetailMapMaterial: Dt * 2 * Dm, TileRate 8.
    # The exporter writes only the external material ID.
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    tree = mat.node_tree
    link = tree.links.new
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = -1310,400
    scale = tree.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 8
    scale.location = -1090,-50
    link(uv.outputs['UV'],scale.inputs[0])
    base = tree.nodes.new('ShaderNodeTexImage')
    base.location = -820,400
    base.image = bpy.data.images[diffuse]
    link(uv.outputs['UV'],base.inputs[0])
    if grain is None:
        tree.nodes.remove(scale)
        shader = tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value = .88
        link(base.outputs[0],shader.inputs['Base Color'])
        return mat
    detail = tree.nodes.new('ShaderNodeTexImage')
    detail.location = -820,-50
    detail.image = bpy.data.images[grain]
    detail.image.colorspace_settings.name = 'Non-Color'
    link(scale.outputs[0],detail.inputs[0])
    multiply = tree.nodes.new('ShaderNodeVectorMath')
    multiply.location = -470,240
    multiply.operation = 'MULTIPLY'
    link(base.outputs[0],multiply.inputs[0])
    link(detail.outputs[0],multiply.inputs[1])
    factor = tree.nodes.new('ShaderNodeVectorMath')
    factor.operation = 'SCALE'
    factor.inputs['Scale'].default_value = 2
    factor.location = -230,240
    link(multiply.outputs[0],factor.inputs[0])
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = .88
    link(factor.outputs[0],shader.inputs['Base Color'])
    return mat


def game_uv(mesh):
    # Use a fixed scale in metres through all LODs. Both side projections
    # keep the native vertical axis. Use X/Z on upward and downward faces.
    uv = mesh.uv_layers.new(name='Ku Tgk',do_init=False)
    mesh.uv_layers.active = uv
    uv.active_render = True
    for face in mesh.polygons:
        axis = max(range(3),key=lambda a:abs(face.normal[a]))
        for i in face.loop_indices:
            x,y,z = mesh.vertices[mesh.loops[i].vertex_index].co
            u = -y if axis==0 else x
            v = -y if axis==2 else z
            uv.data[i].uv = (u/790 + 2.348, 1-(v/790 + 4.886))
    mesh.update()


def make_layers(preview):
    assert digest(SOURCE)=='3781a3d7d7ed5aee9ed7b52e1f155b26f93de9241797611135cbe68dc28de584'
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    blender_workspace.configure_cycles_gpu(scene)
    scene.name = 'Space Arch 1A • Brecciated rock'
    catalog = json.loads((BASE/'15_materials/sources.json').read_text())
    layers.load_images(OUT,catalog['samples'])
    materials = [preview_material(name,*layers.MAPS[name]) for name in NAMES]
    basis = np.load(BASE/'13/sculpt.npz')['basis']
    for i in range(4):
        ob = bpy.data.objects[cliff.NAME+'_LOD'+str(i)]
        ob.data.materials.clear()
        for mat in materials:
            ob.data.materials.append(mat)
        layers.assign(ob,basis)
    cliff.choose_lod(0)
    if preview:
        scene.render.resolution_percentage = 78
        scene.cycles.samples = 10
        scene.render.use_persistent_data = True
        for view,frame in [('angle',41),('angle',110),('back',41)]:
            scene.frame_set(frame)
            cliff.base.set_view(scene,view)
            scene.render.filepath = str(OUT/f'test_{view}{frame}.png')
            bpy.ops.render.render(write_still=True)
        return
    if WORK.exists():
        raise FileExistsError(WORK)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


def make():
    if WORK.exists():
        raise FileExistsError(WORK)
    assert digest(SOURCE)=='fcfef3e44e1b863a0dac0214bcebf97ce570a17a82ecf10991ce451439677516'
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    blender_workspace.configure_cycles_gpu(scene)
    scene.name = 'Space Arch 1A • Ku Tgk'
    hashes = json.loads((BASE/'15_asteroid/source_meshes.json').read_text())
    old = cliff.DATA['original']
    surface = BVHTree.FromPolygons(old['vertices'],old['faces'],all_triangles=True)
    materials = [preview_material(name) for name in NAMES]
    for i in range(4):
        ob = bpy.data.objects[cliff.NAME+'_LOD'+str(i)]
        mesh = ob.data
        assert fingerprint(mesh)==hashes[i]
        mesh.materials.clear()
        for mat in materials:
            mesh.materials.append(mat)
        for face in mesh.polygons:
            # Original 1A has 166 arch_ast1 and then 123 arch_ast2 triangles.
            source_face = surface.find_nearest(face.center)[2]
            face.material_index = 0 if source_face < 166 else 1
        game_uv(mesh)
    scene.frame_set(41)
    scene.render.filepath = '//angle.png'
    cliff.choose_lod(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


def verify():
    bpy.ops.wm.open_mainfile(filepath=str(WORK))
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    old = np.load(BASE/'15/checked_geometry.npz')
    hashes = json.loads((BASE/'15_asteroid/source_meshes.json').read_text())
    data = {}
    for i,count in enumerate(COUNTS):
        ob = bpy.data.objects[cliff.NAME+'_LOD'+str(i)]
        me = ob.data
        assert not ob.modifiers and not ob.animation_data
        assert np.array_equal(np.array(ob.matrix_world),np.eye(4))
        assert not bpy.data.libraries and ob.hide_get()==ob.hide_render==(i>0)
        assert [m.name for m in me.materials]==NAMES
        assert me.uv_layers.active.name=='Ku Tgk' and me.uv_layers.active.active_render
        me.uv_layers.active_index = 0
        assert fingerprint(me)==hashes[i]
        me.uv_layers.active_index = 1
        assert len(me.polygons)==count and len(me.loops)==count*3
        assert np.array_equal(old['v'+str(i)],[v.co[:] for v in me.vertices])
        assert np.array_equal(old['f'+str(i)],[p.vertices[:] for p in me.polygons])
        rows = np.array([(*me.vertices[l.vertex_index].co,*me.corner_normals[l.index].vector,
                         *me.uv_layers.active.data[l.index].uv) for l in me.loops],dtype='<f4')
        game = rows[:,[0,2,1,3,5,4,6,7]]
        game[:,[2,5]] *= -1
        game[:,7] = 1-game[:,7]
        data['mesh'+str(i)] = game.reshape(-1,3,8)
        data['mat'+str(i)] = np.array([p.material_index for p in me.polygons])
        print(i, count, np.bincount(data['mat'+str(i)]), flush=True)
    data['source'] = digest(WORK)
    np.savez_compressed(OUT/'verified.npz',**data)
    (OUT/'gpu.json').write_text(json.dumps(gpu,indent=2))
    return scene


def render(scene):
    scene.render.use_persistent_data = True
    for level,view,frame,name in [(0,'angle',41,'angle'),(0,'angle',110,'light'),
            (0,'back',41,'back'),(1,'angle',41,'lod1'),(2,'angle',41,'lod2'),(3,'angle',41,'lod3')]:
        cliff.choose_lod(level)
        scene.frame_set(frame)
        cliff.base.set_view(scene,view)
        scene.render.resolution_percentage = 100 if level==0 else 68
        scene.cycles.samples = 18 if level==0 else 10
        scene.render.filepath = str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if LAYERS and ('preview' in args or 'make' in args):
        make_layers('preview' in args)
    elif 'make' in args:
        make()
    if 'preview' not in args:
        scene = verify()
        if 'render' in args:
            render(scene)

