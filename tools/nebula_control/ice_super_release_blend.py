"""Verify the approved scene and save a separate editable seven-LOD model."""
from pathlib import Path
import hashlib
import json
import struct
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ice_super_blend import HERE, BLEND, blender_workspace, child, read_tree, verify

OUT = HERE / "release"
WORK = OUT / "ice_ast_super_six.blend"


def axes(value):
    x, y, z = value
    return Vector((x, -z, y))


def read_mesh(library, name):
    data = child(child(library, name), "VMeshData").blob
    _, _, groups, count, fvf, verts = struct.unpack_from("<II4H", data)
    assert groups == 1 and fvf == 0x112
    indices = struct.unpack_from(f"<{count}H", data, 28)
    rows = list(struct.iter_unpack("<8f", data[28+2*count:]))
    assert len(rows) == verts
    return [rows[i] for i in indices]


def add_lod(collection, label, rows, material, center):
    # Rejoin exported position splits, retaining each corner's own UV and normal.
    index = {}
    corners = [index.setdefault(r[:3], len(index)) for r in rows]
    mesh = bpy.data.meshes.new(label)
    mesh.from_pydata([axes(p) for p in index], [], [corners[i:i+3] for i in range(0,len(rows),3)])
    mesh.materials.append(material)
    layer = mesh.uv_layers.new(name="UVMap")
    for loop, row in zip(layer.data, rows):
        loop.uv = row[6], 1-row[7]
    mesh.update()
    assert not mesh.validate()
    obj = bpy.data.objects.new(label, mesh)
    obj.location = center
    collection.objects.link(obj)
    return obj


def check_scene(records, manifest):
    assert len(bpy.context.scene.objects) == 42+8
    for name, pos in manifest["fixed"].items():
        assert (bpy.data.objects[name].location - axes(pos)).length < .0001
    for label, (rows, center) in records.items():
        obj = bpy.data.objects[label]
        mesh = obj.data
        assert obj.parent is None and tuple(obj.scale) == (1,1,1) and tuple(obj.rotation_euler) == (0,0,0)
        assert (obj.location - center).length < .0001
        assert len(rows) == len(mesh.loops)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_contiguous and e.is_manifold for e in bm.edges)
        assert bm.calc_volume(signed=True) > 0
        bm.free()
        for loop, row in zip(mesh.loops, rows):
            point = mesh.vertices[loop.vertex_index].co
            assert (point - axes(row[:3])).length < .0001, (label, point, row[:3])
            assert (mesh.uv_layers.active.data[loop.index].uv - Vector((row[6],1-row[7]))).length < .000002
            assert mesh.corner_normals[loop.index].vector.dot(axes(row[3:6])) > .9999
    assert bpy.data.images["ast_icecrystal2.dds"].packed_file


def main():
    assert not WORK.exists()
    manifest = json.loads((OUT/"model.json").read_text())
    source = (OUT/"ice_ast_super.cmp").read_bytes()
    assert hashlib.sha256(source).hexdigest() == manifest["export"]["ice_ast_super.cmp"]
    library = child(read_tree(source)[1][0], "VMeshLibrary")
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    blender_workspace.configure("graphics_settings")
    study = json.loads((HERE/"study.json").read_text())
    verify(study["parts"], [axes(v) for v in study["vertices"]])
    scene = bpy.context.scene
    scene.name = "Super | 6 sections | 7 LOD"
    scene.collection.children[0].name = "LOD0"
    material = bpy.data.materials["ast_icecrystal2"]
    records = {}
    for lod in range(7):
        if lod:
            collection = bpy.data.collections.new(f"LOD{lod}")
            scene.collection.children.link(collection)
            collection.hide_render = collection.hide_viewport = True
        for name, part in manifest["parts"].items():
            center = axes(part["position"])
            rows = read_mesh(library, manifest["resources"][name]["meshes"][lod])
            label = name if lod==0 else f"{name} | LOD{lod}"
            if lod==0:
                obj = bpy.data.objects[name]
                shift = obj.location - center
                for vert in obj.data.vertices:
                    vert.co += shift
                obj.location = center
            else:
                obj = add_lod(collection, label, rows, material, center)
            obj["Object name"] = name
            obj["Hardpoint"] = part["hardpoint"]
            for face in obj.data.polygons:
                face.use_smooth = True
            obj.data.normals_split_custom_set([axes(row[3:6]) for row in rows])
            obj.data.update()
            records[label] = (rows, center)
    points = bpy.data.collections.new("Root | Fixed")
    scene.collection.children.link(points)
    for name, pos in manifest["fixed"].items():
        obj = bpy.data.objects.new(name, None)
        obj.location = axes(pos)
        obj.empty_display_size = 8
        obj.show_name = True
        obj["Owner"] = "Root"
        points.objects.link(obj)
    scene["instructions"] = "One LOD collection at a time. HpFX01–06 on Root match ast01_lod1–ast06_lod1."
    bpy.data.texts.new("ice_ast_super.json").write(json.dumps(manifest, indent=2))
    bpy.context.view_layer.update()
    check_scene(records, manifest)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK))
    bpy.ops.wm.open_mainfile(filepath=str(WORK))
    check_scene(records, manifest)
    (OUT/"blend.json").write_text(json.dumps(dict(export=manifest["export"], blend=hashlib.sha256(WORK.read_bytes()).hexdigest())))
    print("PASS reopened 42 ice meshes, normals, UVs, 8 HP and packed texture")


if __name__ == "__main__":
    main()
