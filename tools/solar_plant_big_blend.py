"""Editable LOD and SUR review. Run via blender_workspace.py --topic stations."""
from pathlib import Path
import hashlib
import json
import sys
import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('stations')
TOPIC = Path(__file__).resolve().parents[1]/'out/stations/solar_plant'
OUT = TOPIC/'solar_plant_big'
SOURCE = TOPIC/'prototype_03/solar_plant_stuttgart_03.blend'
FILE = OUT/'solar_plant_big.blend'
REVIEW = OUT/'blend_review.json'
manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
data = json.loads((TOPIC.parent/'tool_cache/solar_native/review.json').read_text(encoding='utf8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    col.hide_render = True
    col.hide_viewport = True
    return col


def atlas():
    mat = bpy.data.materials.new('solar_plant_lod_textures')
    if not mat.use_nodes:
        mat.use_nodes = True
    mat['FL material CRC'] = '49943035'
    mat['FL diffuse'] = 'solar_plant_lod_textures.tga'
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(TOPIC.parent/'tool_cache/solar_native/dt_name.png'))
    tex.image.pack()
    tex.location = (-430,160)
    bs = mat.node_tree.nodes.get('Principled BSDF')
    et = mat.node_tree.nodes.new('ShaderNodeTexImage')
    et.location = (-430,-200)
    et.image = bpy.data.images.load(str(TOPIC.parent/'tool_cache/solar_native/et_name.png'))
    et.image.pack()
    mat.node_tree.links.new(et.outputs['Color'],bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.
    mat.node_tree.nodes.active = tex
    mat.node_tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = .75


def local_mesh(col,name,owner,triangles):
    verts,faces = np.unique(triangles[:,:,:3].reshape(-1,3),axis=0,return_inverse=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((verts[:,[0,2,1]]*[1,-1,1]).tolist(),[],faces.reshape(-1,3).tolist())
    mesh.update()
    assert len(mesh.polygons)==len(triangles)
    ob = bpy.data.objects.new(name,mesh)
    col.objects.link(ob)
    ob.parent = bpy.data.objects[owner]
    return ob


def build():
    if FILE.exists() and (not REVIEW.exists() or digest(FILE)!=json.loads(REVIEW.read_text())['sha256']):
        raise ValueError('Edited working scene. Start a new revision.')
    assert digest(SOURCE)==manifest['source'][str(SOURCE)]
    for key in ('cmp_sha256','sur_sha256'):
        assert data[key]==manifest.get(key,manifest['sur']['sha256'])
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    scene.name = 'Solar Plant Big'
    scene.frame_set(1)
    scene.camera = bpy.data.objects['01_station']
    bpy.data.objects['Root']['Variant'] = 'solar_plant_big'
    for ob in scene.objects:
        if ob.type=='MESH' and not ob.name.startswith('Test |'):
            ob['Detail'] = 0
    atlas()
    for i,parts in enumerate(data['lods'],1):
        col = collection(f'LOD{i} | CMP')
        for owner,groups in parts.items():
            tri = np.concatenate([g['corners'] for g in groups])
            ob = local_mesh(col,f'L{i} | {owner}',owner,tri)
            ob['Detail'] = i
            mesh = ob.data
            indices = []
            for slot,g in enumerate(groups):
                mat = manifest['materials'][str(g['material'])]['material']
                mesh.materials.append(bpy.data.materials[mat])
                indices.extend([slot]*len(g['corners']))
            mesh.polygons.foreach_set('material_index',indices)
            mesh.polygons.foreach_set('use_smooth',[True]*len(tri))
            layer = mesh.uv_layers.new(name='NativeUV')
            uv = tri[:,:,6:].reshape(-1,2).copy()
            uv[:,1] = 1-uv[:,1]
            layer.data.foreach_set('uv',uv.astype(np.float32).ravel())
            normals = tri[:,:,3:6].reshape(-1,3)[:,[0,2,1]]*[1,-1,1]
            mesh.normals_split_custom_set(normals.tolist())
    col = collection('SUR | Convex hulls')
    for owner,cells in data['sur'].items():
        for i,cell in enumerate(cells):
            ob = local_mesh(col,f'SUR | {owner} {i+1:02}',owner,np.array(cell))
            ob.display_type = 'WIRE'
            ob.show_in_front = True
    bpy.data.texts.new('solar_plant_big | CMP + SUR.json').write(json.dumps(manifest,indent=2))
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)


def check():
    bpy.ops.wm.open_mainfile(filepath=str(FILE),load_ui=False,use_scripts=False)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    counts = [sum(len(o.data.polygons) for o in scene.objects if o.get('Detail')==i) for i in range(3)]
    assert counts==manifest['triangles'],counts
    for i,parts in enumerate(data['lods'],1):
        for owner,groups in parts.items():
            ob = scene.objects[f'L{i} | {owner}']
            assert ob.parent.name==owner
            m = ob.data
            uv = np.empty(len(m.loops)*2,np.float32)
            m.uv_layers.active.data.foreach_get('uv',uv)
            c = np.concatenate([g['corners'] for g in groups]).reshape(-1,8)
            assert np.max(abs(uv.reshape(-1,2)-c[:,6:]*[1,-1]-[0,1]))<1e-6
            xyz = np.array([v.co[:] for v in m.vertices])[[l.vertex_index for l in m.loops]]
            assert np.max(abs(xyz-c[:,[0,2,1]]*[1,-1,1]))<1e-5
    hull_count = len(bpy.data.collections['SUR | Convex hulls'].objects)
    assert hull_count==sum(p['own'] for p in manifest['sur']['parts'].values())
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.users)
    gpu = blender_workspace.configure_cycles_gpu(scene)
    report = dict(sha256=digest(FILE),cmp_sha256=data['cmp_sha256'],sur_sha256=data['sur_sha256'],
                  gpu=str(gpu),triangles=counts,cells=hull_count,reopened=True)
    REVIEW.write_text(json.dumps(report,indent=2)+'\n')
    print('REOPENED',report,flush=True)
    return scene


def preview(scene):
    scene.render.resolution_x = 640
    scene.render.resolution_y = 600
    scene.cycles.samples = 6
    for i in (0,1,2):
        for j in (1,2):
            col = bpy.data.collections[f'LOD{j} | CMP']
            col.hide_render = j!=i
            col.hide_viewport = j!=i
        for ob in scene.objects:
            if 'Detail' in ob:
                ob.hide_render = ob['Detail']!=i
        for key,cam,frame in [('array','01_station',1),('dock','03_dock',761),('side','04_windows',211),
                              ('closed','13_face',1)]:
            scene.frame_set(frame)
            scene.camera = bpy.data.objects[cam]
            scene.render.filepath = str(OUT/f'{key}_lod{i}.png')
            bpy.ops.render.render(write_still=True)


build()
scene = check()
if 'preview' in sys.argv:
    preview(scene)
