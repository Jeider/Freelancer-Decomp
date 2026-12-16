"""Editable inspection model for the six removable pieces of the small Super ice crystal."""
from pathlib import Path
import json
import sys
import tempfile

import bpy
import bmesh
from mathutils import Vector

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import blender_workspace

CACHE = blender_workspace.configure("graphics_settings")
from generate_station_lods import read_tree, child

HERE = TOOLS.parent / "out/graphics_settings/nebula_asteroid_mesh/ice_mining/super_01"
BLEND = HERE / "ice_ast_super_six_01.blend"
MAT = Path("D:/Games/FL_MOD/DATA/SOLAR/ast_ice.mat")


def ice_material():
    _, roots = read_tree(MAT.read_bytes())
    textures = child(roots[0], "texture library")
    dds = child(child(textures, "ast_icecrystal2.tga"), "MIPS").blob
    assert dds.startswith(b"DDS ")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        path = Path(tmp) / "ast_icecrystal2.dds"
        path.write_bytes(dds)
        image = bpy.data.images.load(str(path))
        assert list(image.size) == [4096, 4096]
        image.pack()
        image.filepath = "//ast_icecrystal2.dds"
    material = bpy.data.materials.new("ast_icecrystal2")
    material.use_nodes = True
    tree = material.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.location = (-480, 200)
    surface = tree.nodes.get("Principled BSDF")
    surface.inputs["Roughness"].default_value = .42
    tree.links.new(texture.outputs["Color"], surface.inputs["Base Color"])
    tree.nodes.active = texture
    return material


def add_piece(collection, position, part, points, material):
    name = f"ast{position:02}_lod1"
    indices = sorted({i for face in part["faces"] for i in face})
    local = {old: new for new, old in enumerate(indices)}
    center = sum((points[i] for i in indices), Vector()) / len(indices)
    mesh = bpy.data.meshes.new(name)
    faces = [[local[i] for i in face] for face in part["faces"]]
    mesh.from_pydata([points[i] - center for i in indices], [], faces)
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name="UVMap")
    for polygon, chart in zip(mesh.polygons, part["uv"]):
        for i, (u, v) in zip(polygon.loop_indices, chart):
            uv.data[i].uv = (u, 1 - v)
    mesh.update()
    assert not mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    obj["volume_percent"] = part["share"]
    obj["outer_faces"] = part["skin"]
    collection.objects.link(obj)
    return obj


def verify(pieces, points):
    assert len(bpy.context.scene.objects) == 6
    for i, piece in enumerate(pieces, 1):
        obj = bpy.data.objects[f"ast{i:02}_lod1"]
        mesh = obj.data
        assert len(mesh.polygons) == len(piece["faces"])
        bm = bmesh.new()
        bm.from_mesh(mesh)
        assert all(e.is_contiguous and e.is_manifold for e in bm.edges)
        assert all(v.is_manifold for v in bm.verts)
        assert abs(bm.calc_volume(signed=True) / piece["volume"] - 1) < .00001
        bm.free()
        for polygon, face, chart in zip(mesh.polygons, piece["faces"], piece["uv"]):
            for vert, loop, j, (u, v) in zip(polygon.vertices, polygon.loop_indices, face, chart):
                assert (obj.matrix_world @ mesh.vertices[vert].co - points[j]).length < .0001
                assert (mesh.uv_layers.active.data[loop].uv - Vector((u, 1 - v))).length < .000002
    image = bpy.data.images["ast_icecrystal2.dds"]
    assert image.packed_file and list(image.size) == [4096, 4096]
    print("Validated six connected ice shells, volume, positions, UVs and packed ice texture")


def main():
    if BLEND.exists():
        raise FileExistsError("Preserve the editable study. Use a new revision for another build.")
    data = json.loads((HERE / "study.json").read_text("utf8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure("graphics_settings")
    scene = bpy.context.scene
    scene.name = "Super | 6 sections"
    group = bpy.data.collections.new("Ice | Sigma 13")
    scene.collection.children.link(group)
    material = ice_material()
    points = [Vector((x, -z, y)) for x, y, z in data["vertices"]]
    for i, part in enumerate(data["parts"], 1):
        add_piece(group, i, part, points, material)
    scene["instructions"] = "Select a piece and press H to inspect a fracture. Alt H restores all parts."
    scene["source"] = str(HERE / "checks.json")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.type = "SOLID"
            space.shading.color_type = "TEXTURE"
            space.overlay.show_overlays = False
            space.clip_end = 10000
            region = space.region_3d
            region.view_perspective = "ORTHO"
            region.view_rotation = Vector((1, .32, -.4)).to_track_quat("-Z", "Y")
            region.view_location = (0, -37, -10)
            region.view_distance = 410
    bpy.context.view_layer.update()
    verify(data["parts"], points)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    verify(data["parts"], points)


if __name__ == "__main__":
    main()
