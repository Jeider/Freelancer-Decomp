"""Fill the gap between each Kaitlyn arm and the Higa pauldron. Arm verts stay put."""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from blender_workspace import configure

configure('character_rounding')
SRC = ROOT / 'out/character_rounding/higa/kaitlyn_arms/higa_fit_v2.blend'
OUT = ROOT / 'out/character_rounding/higa/kaitlyn_arms'


def ring(pts, sign):
    side = pts[np.sign(pts[:, 0]) == sign]
    top = side[side[:, 2] > np.percentile(side[:, 2], 86)]
    center = top.mean(0)
    ang = np.arctan2(top[:, 1] - center[1], top[:, 2] - center[2])
    order = np.argsort(ang)
    # one point per sector so the collar is not a 200-vert fan
    bins = np.linspace(-np.pi, np.pi, 13)
    chosen = []
    for i in range(len(bins) - 1):
        sl = top[order][(ang[order] >= bins[i]) & (ang[order] < bins[i + 1])]
        if len(sl):
            chosen.append(sl[np.argmax(sl[:, 2])])
    return np.array(chosen), center


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC))
    configure('character_rounding')
    body = bpy.data.objects['Higa scaled to Kaitlyn']
    arms = bpy.data.objects['Kaitlyn arms']
    bpts = np.array([v.co[:] for v in body.data.vertices])
    apts = np.array([v.co[:] for v in arms.data.vertices])
    verts = []
    faces = []
    for sign in (1.0, -1.0):
        arm_ring, center = ring(apts, sign)
        n = len(arm_ring)
        rows = [arm_ring]
        for lift, widen in ((0.05, 1.15), (0.10, 1.25), (0.15, 1.05)):
            row = []
            for p in arm_ring:
                q = center + (p - center) * widen
                q[2] = center[2] + lift
                q[0] += sign * 0.02
                row.append(q)
            rows.append(np.array(row))
        base = len(verts)
        for row in rows:
            verts.extend(row.tolist())
        for r in range(len(rows) - 1):
            for i in range(n):
                j = (i + 1) % n
                a = base + r * n + i
                b = base + r * n + j
                faces.append((a, b, b + n, a + n))
        print('side', int(sign), 'ring', n, 'arm', np.round(center, 3), 'top', np.round(rows[-1].mean(0), 3))
    mesh = bpy.data.meshes.new('pauldron collar')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new('pauldron collar', mesh)
    bpy.context.collection.objects.link(ob)
    mat = bpy.data.materials.new('collar')
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.72, 0.58, 0.48, 1)
    mat.use_backface_culling = False
    mesh.materials.append(mat)
    rig = bpy.data.objects['RIG - br_kaitlyn_body']
    for name in ('Spine3', 'RCollarBone', 'LCollarBone', 'UpperTorso'):
        if ob.vertex_groups.get(name) is None and rig.data.bones.get(name):
            ob.vertex_groups.new(name=name)
    # Collar stays on the torso, split by side.
    for i, co in enumerate(verts):
        side = 'R' if co[0] >= 0 else 'L'
        ob.vertex_groups['Spine3'].add([i], 0.45, 'REPLACE')
        ob.vertex_groups[side + 'CollarBone'].add([i], 0.40, 'REPLACE')
        ob.vertex_groups['UpperTorso'].add([i], 0.15, 'REPLACE')
    mod = ob.modifiers.new('Native Kaitlyn skin', 'ARMATURE')
    mod.object = rig
    ob.parent = rig
    blend = OUT / 'higa_fit_v3.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            scene.cycles.device = 'GPU'
    except Exception:
        pass
    scene.render.resolution_x = 900
    scene.render.resolution_y = 800
    if scene.world is None:
        scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.16, 0.16, 1)
    scene.view_settings.view_transform = 'AgX'
    if not any(o.type == 'LIGHT' for o in scene.objects):
        ld = bpy.data.lights.new('Key', 'AREA')
        ld.energy = 200
        ld.size = 1.2
        lamp = bpy.data.objects.new('Key', ld)
        scene.collection.objects.link(lamp)
        lamp.location = (1.2, -1.4, 1.6)
    cam = bpy.data.objects.get('Camera')
    if cam is None:
        cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
        scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'PERSP'
    cam.data.lens = 50
    preview = OUT / 'preview'
    preview.mkdir(exist_ok=True)
    for label, loc, target in (
        ('gap', (0.55, -0.7, 1.35), (0.12, 0.0, 1.25)),
        ('front', (0.0, -2.4, 1.15), (0.0, 0.0, 1.05)),
    ):
        cam.location = loc
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(preview / (label + '.png'))
        bpy.ops.render.render(write_still=True)
    print('BLEND', blend)


if __name__ == '__main__':
    main()
