"""Decimate the real Higa and write a game-space mesh. No install."""
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure
from mathutils import Vector

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/ku_higa_body/higa_on_kaitlyn.blend'
OUT = ROOT / 'out/character_rounding/higa/ku_higa_body'
GROUND = 0.96956336
TARGET = 28000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa on Kaitlyn']
    for mod in list(body.modifiers):
        if mod.type == 'ARMATURE':
            body.modifiers.remove(mod)
    before = len(body.data.vertices)
    ratio = min(0.9, TARGET / before)
    dec = body.modifiers.new('Game decimate', 'DECIMATE')
    dec.decimate_type = 'COLLAPSE'
    dec.ratio = ratio
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_apply(modifier=dec.name)
    mesh = body.data
    mesh.calc_loop_triangles()
    print('verts', before, '->', len(mesh.vertices), 'tris', len(mesh.loop_triangles))
    if len(mesh.vertices) > 50000:
        raise SystemExit('still too dense')
    names = [g.name for g in body.vertex_groups]
    weights = np.zeros((len(mesh.vertices), len(names)), np.float32)
    for v in mesh.vertices:
        for g in v.groups:
            if g.group < len(names):
                weights[v.index, g.group] = g.weight
    empty = weights.sum(1) < 1e-6
    if empty.any():
        weights[empty, names.index('UpperTorso')] = 1
    weights /= weights.sum(1, keepdims=True)
    uv_layer = mesh.uv_layers.active
    if uv_layer is None:
        raise SystemExit('no uv')
    loops = mesh.loops
    corners = mesh.loop_triangles
    normals = np.zeros((len(corners) * 3, 3), np.float32)
    mesh.calc_normals_split() if hasattr(mesh, 'calc_normals_split') else None
    points, uvs, norms, faces, skin = [], [], [], [], []
    lookup = {}
    for tri in corners:
        face = []
        for li in tri.loops:
            vi = loops[li].vertex_index
            co = mesh.vertices[vi].co
            n = tri.split_normals[list(tri.loops).index(li)] if hasattr(tri, 'split_normals') else mesh.vertices[vi].normal
            uv = uv_layer.data[li].uv
            key = (vi, round(uv.x, 5), round(uv.y, 5))
            if key not in lookup:
                lookup[key] = len(points)
                points.append((co.x, co.z - GROUND, -co.y))
                nn = Vector(n).normalized()
                norms.append((nn.x, nn.z, -nn.y))
                uvs.append((uv.x, 1 - uv.y))
                skin.append(weights[vi])
            face.append(lookup[key])
        if len(set(face)) == 3:
            faces.append(face)
    points = np.array(points, np.float32)
    print('split verts', len(points), 'faces', len(faces))
    if len(points) >= 65536:
        raise SystemExit('split verts exceed the game index limit')
    np.savez_compressed(
        OUT / 'mesh.npz',
        points=points,
        normals=np.array(norms, np.float32),
        uv=np.array(uvs, np.float32),
        weights=np.array(skin, np.float32),
        faces=np.array(faces, np.uint16),
        bone_names=np.array(names),
    )
    print('SAVED', OUT / 'mesh.npz')


if __name__ == '__main__':
    main()
