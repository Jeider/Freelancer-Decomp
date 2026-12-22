"""Editable working scene from the exported Sphere 3DBs. Use blender_workspace."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import blender_workspace

CACHE = blender_workspace.configure('stations')
from generate_station_lods import read_tree, child
from repair_panel_normals import triangles


def material(name, dds):
    with tempfile.TemporaryDirectory(dir=CACHE) as temp:
        path = Path(temp)/(name+'.dds')
        path.write_bytes(dds)
        image = bpy.data.images.load(str(path))
        image.pack()
        image.filepath = '//'+path.name
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    tree = mat.node_tree
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    node.location = (-460, 200)
    tree.links.new(node.outputs['Color'], tree.nodes['Principled BSDF'].inputs['Base Color'])
    tree.nodes.active = node
    return mat


def main():
    version = int(sys.argv[sys.argv.index('--')+1])
    out = TOOLS.parent/'out/stations/sphere_dyson'/f'v{version:02d}'
    path = out/'sphere_dyson.blend'
    assert not path.exists(), 'Preserve the editable working file'
    manifest = json.loads((out/'manifest.json').read_text())
    library = Path('D:/Games/FL_MOD/DATA')/manifest['library']
    assert hashlib.sha256(library.read_bytes()).hexdigest() == manifest['library_sha256']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    _, (mat,) = read_tree(library.read_bytes())
    textures = child(mat, 'texture library')
    materials = {}
    for name in ('dyson_skin04', 'dyson_skin03'):
        dds = child(child(textures, name+'.tga'), 'MIPS').blob
        materials[name] = material('detailmap_'+name, dds)
    positions = [(-235, 0, 0), (50, -230, 0), (50, 165, 0), (390, 40, 0)]
    reference = {}
    for model, location in zip(manifest['models'].values(), positions):
        source = out/model['output']
        data = source.read_bytes()
        assert hashlib.sha256(data).hexdigest() == model['model_sha256']
        _, (root,) = read_tree(data)
        resource = child(child(root, 'VMeshLibrary'), model['vms'])
        _, groups, corners = triangles(child(resource, 'VMeshData').blob)
        mesh = bpy.data.meshes.new(source.stem)
        verts, faces, charts, normals, slots = {}, [], [], [], []
        for slot, block in enumerate(corners):
            for i in range(0, len(block), 3):
                face = []
                for vertex in block[i:i+3]:
                    x,y,z,nx,ny,nz,u,v = struct.unpack('<8f',vertex)
                    pos = (x, -z, y)
                    face.append(verts.setdefault(pos, len(verts)))
                    charts.append((u,1-v))
                    normals.append((nx,-nz,ny))
                faces.append(face)
                slots.append(slot)
        mesh.from_pydata(list(verts), [], faces)
        assert not mesh.validate()
        for mat in materials.values():
            mesh.materials.append(mat)
        uv = mesh.uv_layers.new(name='UVMap')
        for i, value in enumerate(charts):
            uv.data[i].uv = value
        for polygon, slot in zip(mesh.polygons, slots):
            polygon.material_index = slot
            polygon.use_smooth = True
        mesh.normals_split_custom_set(normals)
        mesh.update()
        obj = bpy.data.objects.new(source.stem,mesh)
        scene.collection.objects.link(obj)
        obj.location = location
        obj['3DB'] = str(source)
        obj['native_material_crc'] = [str(g[0]) for g in groups]
        reference[obj.name] = (list(verts), faces, charts, slots)
        if model['hardpoints']:
            for hp in child(child(root,'Hardpoints'),'Fixed').children:
                marker = bpy.data.objects.new(source.stem+' / '+hp.name,None)
                scene.collection.objects.link(marker)
                marker.parent = obj
                x,y,z = struct.unpack('<3f',child(hp,'Position').blob)
                marker.location = (x,-z,y)
                marker['orientation'] = list(struct.unpack('<9f',child(hp,'Orientation').blob))
                marker.empty_display_size = 8
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.clip_end = 20000
            space.shading.type = 'SOLID'
            space.shading.color_type = 'TEXTURE'
            space.shading.show_backface_culling = True
            region = space.region_3d
            region.view_distance = 1250
            region.view_location = (65,0,0)
            region.view_rotation = Vector((0,1,-1.7)).to_track_quat('-Z','Y')
            region.view_perspective = 'ORTHO'
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path))
    for name,(verts,faces,charts,slots) in reference.items():
        mesh = bpy.data.objects[name].data
        assert [tuple(v.co) for v in mesh.vertices] == verts
        assert [list(p.vertices) for p in mesh.polygons] == faces
        assert [p.material_index for p in mesh.polygons] == slots
        assert all((uv.uv - Vector(chart)).length < 1e-6 for uv,chart in zip(mesh.uv_layers.active.data,charts))
        assert all(mat.node_tree.nodes.get('Image Texture').image.packed_file for mat in mesh.materials)
    print('PASS: reopened 4 working meshes, positions, indices, materials, UV and packed DDS')


if __name__ == '__main__':
    main()
