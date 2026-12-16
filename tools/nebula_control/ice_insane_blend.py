"""Editable LOD0 study of Insane with its unbroken shell and linked inspection view."""
import hashlib
import json
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ice_super_blend import HERE, add_piece, blender_workspace, ice_material

OUT = HERE.parent / "insane_01"
BLEND = OUT / "ice_ast_insane_12.blend"
ASSEMBLY = "01 | Insane | 12"
EXPLODED = "02 | Insane | Разлом"
INTACT = "03 | Insane | Целый"


def axes(value):
    x, y, z = value
    return Vector((x, -z, y))


def add_mesh(scene, number, part, points, material):
    obj = add_piece(scene.collection, number, part, points, material)
    center = axes(part["center"])
    for v in obj.data.vertices:
        v.co += obj.location - center
    obj.location = center
    obj.data.update()
    if number:
        group = obj.vertex_groups.new(name="Skin")
        ids = {v for f in obj.data.polygons[:part["skin"]] for v in f.vertices}
        group.add(sorted(ids), 1.0, "REPLACE")
    return obj


def check_mesh(obj, part, points):
    mesh = obj.data
    assert len(mesh.polygons) == len(part["faces"])
    assert (obj.location - axes(part["center"])).length < .0001
    assert mesh.materials[0].name == "ast_icecrystal2"
    assert tuple(obj.scale) == (1, 1, 1) and tuple(obj.rotation_euler) == (0, 0, 0)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(v.is_manifold for v in bm.verts)
    assert all(e.is_contiguous and e.is_manifold for e in bm.edges)
    assert abs(bm.calc_volume(signed=True) / part["volume"] - 1) < .00001
    bm.free()
    for polygon, face, chart in zip(mesh.polygons, part["faces"], part["uv"]):
        for v, loop, index, (u, w) in zip(polygon.vertices, polygon.loop_indices, face, chart):
            assert (obj.location + mesh.vertices[v].co - points[index]).length < .0001
            assert (mesh.uv_layers.active.data[loop].uv - Vector((u, 1-w))).length < .000002


def verify(data, points):
    assembled = bpy.data.scenes[ASSEMBLY]
    exploded = bpy.data.scenes[EXPLODED]
    assert len(assembled.objects) == len(exploded.objects) == 12
    whole, = bpy.data.scenes[INTACT].objects
    check_mesh(whole, data["whole"], points)
    pieces = []
    for i, part in enumerate(data["parts"], 1):
        obj = assembled.objects[f"ast{i:02}_lod1"]
        other = exploded.objects[f"Split {i:02}"]
        check_mesh(obj, part, points)
        assert obj.data == other.data
        pieces.append((obj, other))
    for step in (.01, .05, .1, .2, .4, .6, .8, 1.0):
        trees = []
        for obj, other in pieces:
            location = obj.location.lerp(other.location, step)
            tree = BVHTree.FromPolygons([v.co + location for v in obj.data.vertices],
                                        [list(p.vertices) for p in obj.data.polygons], all_triangles=True)
            assert all(not tree.overlap(prev) for prev in trees), (step, obj.name)
            trees.append(tree)
    image = bpy.data.images["ast_icecrystal2.dds"]
    assert image.packed_file and list(image.size) == [4096, 4096]
    print("PASS whole shell, 12 closed meshes, UVs, packed ice, linked split, 8 separation steps")


def main():
    data = json.loads((OUT / "study.json").read_text("utf8"))
    report = json.loads((OUT / "checks.json").read_text("utf8"))
    for source, digest in report["source_hashes"].items():
        assert hashlib.sha256(Path(source).read_bytes()).hexdigest() == digest
    points = [axes(p) for p in data["vertices"]]
    if "--verify" not in sys.argv:
        if BLEND.exists():
            raise FileExistsError("Keep the working scene. Use another revision for new cuts.")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure("graphics_settings")
        assembled = bpy.context.scene
        assembled.name = ASSEMBLY
        split = bpy.data.scenes.new(EXPLODED)
        intact = bpy.data.scenes.new(INTACT)
        material = ice_material()
        for i, part in enumerate(data["parts"], 1):
            obj = add_mesh(assembled, i, part, points, material)
            other = obj.copy()
            other.name = f"Split {i:02}"
            other.location += (obj.location - axes([-24, -4, 4])) * .95
            split.collection.objects.link(other)
        body = add_mesh(intact, 0, data["whole"], points, material)
        body.name = body.data.name = "Insane | Welded"
        assembled["instructions"] = "H скрывает секцию, Alt H возвращает все. Сцена 02 использует те же сетки. Сцена 03 содержит целую оболочку."
        bpy.data.texts.new("Insane | checks.json").write(json.dumps(report, indent=2))
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    space = area.spaces.active
                    space.shading.type = "SOLID"
                    space.shading.color_type = "TEXTURE"
                    space.overlay.show_overlays = False
                    space.clip_end = 20000
                    region = space.region_3d
                    region.view_perspective = "ORTHO"
                    region.view_rotation = Vector((.24, 1, -.26)).to_track_quat("-Z", "Y")
                    region.view_location = (-35, -7, -22)
                    region.view_distance = 1160
        bpy.context.view_layer.update()
        verify(data, points)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    verify(data, points)
    result = dict(blend=hashlib.sha256(BLEND.read_bytes()).hexdigest(),
                  study=hashlib.sha256((OUT / "study.json").read_bytes()).hexdigest(),
                  scenes=[s.name for s in bpy.data.scenes], reopened=True, separated_steps=8)
    (OUT / "blend.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
