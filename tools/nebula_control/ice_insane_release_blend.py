"""Reopen the accepted Insane and add all exported detail levels and fixed points."""
import hashlib
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ice_insane_blend import ASSEMBLY, BLEND, OUT as STUDY, axes, blender_workspace, verify
from ice_super_release_blend import add_lod, child, read_mesh, read_tree

OUT = STUDY / "release"
WORK = OUT / BLEND.name


def check_scene(records, manifest):
    scene = bpy.data.scenes[ASSEMBLY]
    assert len(scene.objects) == 84 + 14
    for name, pos in manifest["fixed"].items():
        obj = scene.objects[name]
        assert obj["Owner"] == "Root"
        assert (obj.location - axes(pos)).length < .0001
    for label, (rows, center) in records.items():
        obj = scene.objects[label]
        mesh = obj.data
        assert obj.parent is None and tuple(obj.scale) == (1, 1, 1) and tuple(obj.rotation_euler) == (0, 0, 0)
        assert (obj.location - center).length < .0001
        assert len(rows) == len(mesh.loops)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_contiguous and e.is_manifold for e in bm.edges)
        assert all(v.is_manifold for v in bm.verts)
        assert bm.calc_volume(signed=True) > 0
        bm.free()
        for loop, row in zip(mesh.loops, rows):
            point = mesh.vertices[loop.vertex_index].co
            assert (point - axes(row[:3])).length < .0001, (label, point, row[:3])
            assert (mesh.uv_layers.active.data[loop.index].uv - Vector((row[6], 1-row[7]))).length < .000002
            assert mesh.corner_normals[loop.index].vector.dot(axes(row[3:6])) > .9999
    assert bpy.data.images["ast_icecrystal2.dds"].packed_file


def main():
    manifest = json.loads((OUT / "model.json").read_text())
    assert not WORK.exists()
    assert hashlib.sha256(BLEND.read_bytes()).hexdigest() == manifest["source"][str(BLEND)]
    source = (OUT / "ice_ast_insane_cmp.cmp").read_bytes()
    assert hashlib.sha256(source).hexdigest() == manifest["export"]["ice_ast_insane_cmp.cmp"]
    library = child(read_tree(source)[1][0], "VMeshLibrary")
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    blender_workspace.configure("graphics_settings")
    study = json.loads((STUDY / "study.json").read_text())
    verify(study, [axes(v) for v in study["vertices"]])
    scene = bpy.data.scenes[ASSEMBLY]
    material = bpy.data.materials["ast_icecrystal2"]
    records = {}
    for lod in range(7):
        collection = bpy.data.collections.new(f"LOD{lod}")
        scene.collection.children.link(collection)
        collection.hide_render = collection.hide_viewport = lod != 0
        for name, part in manifest["parts"].items():
            center = axes(part["position"])
            label = name if lod == 0 else f"{name} | LOD{lod}"
            rows = read_mesh(library, manifest["resources"][name]["meshes"][lod])
            if lod == 0:
                obj = scene.objects[name]
                collection.objects.link(obj)
                scene.collection.objects.unlink(obj)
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
    scene["instructions"] = "Включать по одному LOD. HpFX01–12 на Root совпадают с центрами соответствующих секций. Сцена 02 показывает разлом, 03 содержит целую оболочку."
    bpy.data.texts.new("ice_ast_insane_cmp.json").write(json.dumps(manifest, indent=2))
    bpy.context.view_layer.update()
    check_scene(records, manifest)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK))
    bpy.ops.wm.open_mainfile(filepath=str(WORK))
    check_scene(records, manifest)
    report = dict(export=manifest["export"], blend=hashlib.sha256(WORK.read_bytes()).hexdigest())
    (OUT / "blend.json").write_text(json.dumps(report, indent=2))
    print("PASS reopened 84 ice meshes, normals, UVs, 14 HP and packed texture")


if __name__ == "__main__":
    main()
