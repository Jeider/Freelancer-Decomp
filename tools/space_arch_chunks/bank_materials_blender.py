"""Use blender_workspace with topic space_arch_chunks. Only writes local studies."""
import hashlib
import json
from pathlib import Path
import sys
import bpy
import blender_workspace
from mathutils import Vector
import numpy as np

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cliff_1a_blender as cliff
from field_blender import digest, reset
from bank_surface import bank_material
from asteroid_surface import asteroid_material

SOURCE = cliff.BASE/'15'
LIBRARY = cliff.BASE/'15_materials'
ASTEROID = 'asteroid' in sys.argv[sys.argv.index('--')+1:]
OUT = cliff.BASE/'15_asteroid' if ASTEROID else LIBRARY
ASSET = cliff.NAME+'.blend'
ORIGINAL = json.loads((SOURCE/'verification.json').read_text(encoding='utf-8'))
SOURCES = json.loads((LIBRARY/'sources.json').read_text(encoding='utf-8'))['samples']


def sample(index):
    row = SOURCES[index]
    name = row['name']
    if name in bpy.data.images:
        image = bpy.data.images[name]
        assert hashlib.sha256(image.packed_file.data).hexdigest() == row['sha256']
        return image
    path = LIBRARY/'mips'/row['file']
    assert digest(path) == row['sha256']
    image = bpy.data.images.load(str(path))
    image.name = name
    assert tuple(image.size) == (row['width'],row['height'])
    image.pack()
    return image


def swatches():
    scene = reset()
    print(blender_workspace.configure_cycles_gpu(scene),flush=True)
    scene.view_settings.view_transform = 'Standard'
    scene.cycles.samples = 2
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    bpy.ops.object.camera_add(location=(0,0,9))
    scene.camera = bpy.context.object
    scene.camera.data.type = 'ORTHO'
    scene.camera.data.ortho_scale = 10
    for i, row in enumerate(SOURCES):
        x,y = (i%5-2)*2,(1.5-i//5)*2
        bpy.ops.mesh.primitive_plane_add(size=1.97,location=(x,y,0))
        mat = bpy.data.materials.new(row['name'])
        bpy.context.object.data.materials.append(mat)
        tree = mat.node_tree
        tree.nodes.clear()
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = sample(i)
        ink = tree.nodes.new('ShaderNodeEmission')
        tree.links.new(tex.outputs['Color'],ink.inputs['Color'])
        tree.links.new(ink.outputs[0],tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    scene.render.filepath = str(OUT/'samples.png')
    bpy.ops.render.render(write_still=True)


if ASTEROID:
    SCENES = {'K':'K • Ku Tgk', 'P':'P • Impact craters', 'F':'F • Impact breccia'}
    MAPS = {'K':[0], 'P':[0,1,19], 'F':[0,3]}
    BASE_KEY = 'K'
    ACTIVE = 'F'
    TILE = 'impact_breccia.png'
    TILE_SHA = 'e0031efe80c535472387b251968cabf11763af008ebbc23c379cdc0238ccd640'
    WORK = OUT/'space_arch_chunk1a_asteroid.blend'
else:
    SCENES = {'15':'15 • Original', 'A':'A • Graphite', 'B':'B • Sandstone', 'C':'C • Limestone'}
    MAPS = {'15':[0,1,2,3], 'A':[1,12,10,13], 'B':[9,15,10,3], 'C':[1,2,3]}
    BASE_KEY = '15'
    ACTIVE = 'C'
    TILE = 'limestone.png'
    TILE_SHA = '6dbe11517821b13e0a91eff7d1e9ec365fc0dd9fb79d870daf72c93778443b55'
    WORK = OUT/'space_arch_chunk1a_materials_02.blend'


def fingerprint(mesh):
    # Compare every position, corner, normal, UV and bedding height,
    # including orientation and ordering, against the saved revision 15.
    sha = hashlib.sha256()
    for elements, field, size, dtype in [
            (mesh.vertices, 'co', 3, 'f'), (mesh.loops, 'vertex_index', 1, 'i'),
            (mesh.corner_normals, 'vector', 3, 'f'),
            (mesh.uv_layers.active.data, 'uv', 2, 'f'),
            (mesh.attributes['Bed height'].data, 'value', 1, 'f')]:
        values = np.empty(len(elements)*size, dtype=dtype)
        elements.foreach_get(field,values)
        sha.update(values.tobytes())
    return sha.hexdigest()


def open_source():
    path = SOURCE/ASSET
    assert digest(path) == ORIGINAL['blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    scene.name = SCENES[BASE_KEY]
    blender_workspace.configure_cycles_gpu(scene)
    objects = [bpy.data.objects[cliff.NAME+'_LOD'+str(i)] for i in range(4)]
    signatures = [fingerprint(o.data) for o in objects]
    assert [len(o.data.polygons) for o in objects] == [7400,3800,1150,440]
    return scene,objects,signatures


def material(key):
    images = {}
    for i in MAPS[key]:
        image = sample(i)
        images[image.name] = image
    if key == ACTIVE:
        path = OUT/TILE
        assert digest(path) == TILE_SHA
        image = bpy.data.images.load(str(path))
        image.pack()
        images[image.name] = image
    if ASTEROID:
        mat = asteroid_material(images,key)
    else:
        mat = bank_material(images,key)
    mat.name = SCENES[key]
    return mat


def activate(key, level=0):
    scene = bpy.data.scenes[SCENES[key]]
    bpy.context.window.scene = scene
    objects = sorted([ob for ob in scene.objects if ob.type=='MESH'],key=lambda ob:ob.name)
    assert len(objects) == 4
    for i,ob in enumerate(objects):
        ob.hide_set(i!=level)
        ob.hide_render = i!=level
        ob.select_set(i==level)
    bpy.context.view_layer.objects.active = objects[level]
    return scene


def build():
    if WORK.exists():
        raise FileExistsError(WORK)
    source, objects, signatures = open_source()
    source.use_fake_user = True
    if ASTEROID:
        native = material(BASE_KEY)
        for ob in objects:
            ob.data.materials[0] = native
        source.render.filepath = '//K.png'
    for key in MAPS:
        if key == BASE_KEY:
            continue
        scene = source.copy()
        scene.use_fake_user = True
        scene.name = SCENES[key]
        for group in list(scene.collection.children):
            if group.name.startswith('LOD'):
                scene.collection.children.unlink(group)
        mat = material(key)
        for level, ob in enumerate(objects):
            group = bpy.data.collections.new(key+' • LOD '+str(level))
            scene.collection.children.link(group)
            copy = ob.copy()
            copy.name = key+'_'+ob.name
            group.objects.link(copy)
            copy.material_slots[0].link = 'OBJECT'
            copy.material_slots[0].material = mat
        activate(key)
        blender_workspace.configure_cycles_gpu(scene)
        for ob in scene.objects:
            if ob.type in ('LIGHT','CAMERA'):
                ob.hide_set(True)
        scene.render.filepath = '//'+key+'.png'
    activate(ACTIVE)
    for key,name in SCENES.items():
        objects = [ob for ob in bpy.data.scenes[name].objects if ob.type=='MESH']
        assert len(objects)==4 and all(ob.active_material for ob in objects)
        print('Scene', name, [ob.name for ob in objects], flush=True)
    assert len(bpy.data.meshes)==4
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)
    (OUT/'source_meshes.json').write_text(json.dumps(signatures,indent=2),encoding='utf-8')


def verify():
    assert digest(SOURCE/ASSET) == ORIGINAL['blend_sha256']
    hashes = json.loads((OUT/'source_meshes.json').read_text(encoding='utf-8'))
    bpy.ops.wm.open_mainfile(filepath=str(WORK),load_ui=True)
    blender_workspace.configure('space_arch_chunks')
    assert not bpy.data.libraries and len(bpy.data.meshes)==4
    print('Opening scene',bpy.context.scene.name,list(bpy.data.scenes.keys()),flush=True)
    report = dict(sha256=digest(WORK),source=ORIGINAL['blend_sha256'],
                  active=bpy.context.scene.name,scenes={})
    expected = {r['name']:r['sha256'] for r in SOURCES}
    assert bpy.context.scene.name == SCENES[ACTIVE]
    expected[TILE] = TILE_SHA
    for key,name in SCENES.items():
        scene = bpy.data.scenes[name]
        bpy.context.window.scene = scene
        gpu = blender_workspace.configure_cycles_gpu(scene)
        objects = sorted([ob for ob in scene.objects if ob.type=='MESH'],key=lambda ob:ob.name)
        assert [fingerprint(ob.data) for ob in objects] == hashes
        assert all(ob.hide_get() == ob.hide_render == (i>0) for i,ob in enumerate(objects))
        mat = objects[0].active_material
        assert all(ob.active_material==mat and not ob.modifiers for ob in objects)
        images = {}
        for node in mat.node_tree.nodes:
            if node.type != 'TEX_IMAGE':
                continue
            image = node.image
            assert image.packed_file
            sha = hashlib.sha256(image.packed_file.data).hexdigest()
            assert sha==expected[image.name]
            images[image.name] = sha
        names = {SOURCES[i]['name'] for i in MAPS[key]}
        if key == ACTIVE:
            names.add(TILE)
        assert set(images)==names
        if ASTEROID:
            assert mat.name == name
            assert all(node.type!='ATTRIBUTE' for node in mat.node_tree.nodes)
        report['scenes'][key] = dict(name=name,material=mat.name,images=images,device=gpu,
                                     triangles=[len(ob.data.polygons) for ob in objects])
        print(key, name, list(images), flush=True)
    (OUT/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


def render(scene, filename, view='angle', frame=41, close=False):
    scene.frame_set(frame)
    q, center, span = cliff.base.set_view(scene,view)
    if close:
        scene.camera.data.ortho_scale = span*.316
        scene.camera.location += q @ Vector((649, 386, 0))
    scene.render.filepath = str(OUT/(filename+'.png'))
    bpy.ops.render.render(write_still=True)


def preview():
    scene, objects, _ = open_source()
    scene.cycles.samples = 8
    scene.render.resolution_percentage = 70
    scene.render.use_persistent_data = True
    for key in MAPS:
        objects[0].data.materials[0] = material(key)
        render(scene,'test_'+key)
        render(scene,'test_wall_'+key,close=True)


def gallery():
    verify()
    files = {}
    for key in SCENES:
        scene = activate(key)
        scene.cycles.use_adaptive_sampling = False
        scene.render.use_persistent_data = True
        scene.render.image_settings.file_format = 'PNG'
        for shot, view, frame, close in [
                ('angle','angle',41,False), ('wall','angle',41,True),
                ('opposite','angle',110,False), ('back','back',41,False),
                ('front','front',41,False), ('top','top',41,False)]:
            scene.render.resolution_percentage = 110 if shot in ('angle','wall') else 85
            scene.cycles.samples = 18 if shot in ('angle','wall') else 10
            name = key+'_'+shot
            render(scene,name,view,frame,close)
            files[name+'.png'] = digest(OUT/(name+'.png'))
        scene.render.resolution_percentage = 65
        scene.cycles.samples = 9
        for level in range(1,4):
            activate(key,level)
            name = key+'_lod'+str(level)
            render(scene,name)
            files[name+'.png'] = digest(OUT/(name+'.png'))
    files[WORK.name] = digest(WORK)
    files[TILE] = digest(OUT/TILE)
    if not ASTEROID:
        files['samples.png'] = digest(OUT/'samples.png')
    (OUT/'renders.json').write_text(json.dumps(files,indent=2),encoding='utf-8')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if 'samples' in args:
        swatches()
    if 'preview' in args:
        preview()
    if 'make' in args:
        build()
    if 'verify' in args:
        verify()
    if 'render' in args:
        gallery()

