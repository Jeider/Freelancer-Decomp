"""SA02–04. Art department working model and matched orthographic views.

python tools/blender_workspace.py --topic stations --script tools/solar_satellite_views.py -- v01
"""
from math import cos, sin, radians, hypot, pi
from pathlib import Path
import json
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

import blender_workspace

blender_workspace.configure('stations')
ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index('--') + 1:]
version = args[0]
if not version.startswith('v') or not version[1:].isdigit():
    raise ValueError('Choose an unused version, for example v01')
OUT = ROOT / 'out/stations/solar_satellite/art' / version
OUT.mkdir(exist_ok=False)
BLEND = OUT / 'selector_study.blend'
bpy.ops.wm.read_factory_settings(use_empty=True)
blender_workspace.configure('stations')
# Sketch coordinates. +Y is the top cylinder, +Z faces the viewer.
FL = Matrix.Rotation(pi / 2, 4, 'X')
UP = Matrix.Rotation(-pi / 2, 4, 'X')
ID = Matrix.Identity(4)
materials = {}


def material(name, color, metallic=.35, roughness=.48):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    materials[name] = mat


material('basalt', (.061, .073, .082))
material('graphite', (.027, .033, .04), .12)
material('hull', (.18, .19, .185))
material('trim', (.32, .33, .30))
material('ivory', (.68, .59, .43))
material('bronze', (.54, .31, .12), .56, .39)
material('cell', (.077, .274, .30), .45, .34)
material('glass', (.56, .74, .91), .18, .28)
material('rubber', (.044, .049, .053), .05, .67)


def turn(angle):
    return Matrix.Rotation(radians(angle), 4, 'Z')


def plate(w, h, cut):
    x, y = w / 2, h / 2
    return [(-x+cut, -y), (x-cut, -y), (x, -y+cut), (x, y-cut),
            (x-cut, y), (-x+cut, y), (-x, y-cut), (-x, -y+cut)]


class Part:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.indices = []
        self.frame = ID

    def loop(self, points):
        start = len(self.vertices)
        self.vertices.extend(self.frame @ Vector(p) for p in points)
        return list(range(start, len(self.vertices)))

    def face(self, corners, color):
        self.faces.append(corners)
        self.indices.append(list(materials).index(color))

    def band(self, a, b, color, closed=True):
        for i in range(len(a) if closed else len(a) - 1):
            j = (i + 1) % len(a)
            self.face([a[i], a[j], b[j], b[i]], color)

    def extrusion(self, color, path, z1, z2, x=0, y=0):
        a = self.loop([(x+u, y+v, z1) for u, v in path])
        b = self.loop([(x+u, y+v, z2) for u, v in path])
        self.face(a[::-1], color)
        self.band(a, b, color)
        self.face(b, color)

    def pad(self, color, x, y, w, h, z1, z2, cut=.08):
        self.extrusion(color, plate(w, h, min(cut, w*.4, h*.4)), z1, z2, x, y)

    def round(self, color, radius, z1, z2, n=24, x=0, y=0):
        angles = [(i+.5)*2*pi/n for i in range(n)]
        self.extrusion(color, [(radius*cos(t), radius*sin(t)) for t in angles], z1, z2, x, y)

    def ring(self, color, section, n=12, arc=None):
        # A closed radial cross section swept around the local Z axis.
        angles = [(i+.5)*2*pi/n for i in range(n)]
        if arc:
            angles = [radians(k) for k in range(arc[0], arc[1]+1, 15)]
        rings = [self.loop([(r*cos(t), r*sin(t), z) for t in angles]) for r, z in section]
        for i in range(len(rings)):
            self.band(rings[i-1], rings[i], color, not arc)
        if arc:
            self.face([row[0] for row in rings], color)
            self.face([row[-1] for row in reversed(rings)], color)

    def mesh(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for mat in materials.values():
            mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index', self.indices)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        assert all(e.is_manifold for e in bm.edges)
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        return mesh


def drum():
    part = Part()
    part.ring('hull', [(1.26,-6.8), (9.9,-6.8), (12,-4.55), (12,4.55),
                       (9.9,6.8), (1.26,6.8)])
    for side in (ID, Matrix.Rotation(pi, 4, 'Y')):
        part.frame = side
        part.ring('basalt', [(1.26,6.69), (8.35,6.69), (8.35,7), (1.26,7)], 36)
        part.ring('graphite', [(8.03,6.73), (10.02,6.61), (10,6.91), (8.03,6.91)])
        for i in range(12):
            part.frame = side @ turn(i*30)
            part.pad('hull', 0, 8.73, 4.31, 1.62, 6.84, 7.025, .27)
            part.pad('graphite', 0, 8.73, 2.92, 1.12, 6.99, 7.05, .33)
            part.pad('glass', 0, 8.73, 2.47, .77, 7.04, 7.13, .29)
            for x in (-1.79, 1.79):
                part.round('basalt', .097, 6.99, 7.05, 8, x, 8.74)
            # Facets between the front lip and the cable belt.
            part.frame = side @ turn(i*30) @ Matrix.Translation((0,10.57,5.67)) @ Matrix.Rotation(radians(-48), 4, 'X')
            part.pad('basalt', 0, 0, 5.12, 2.71, -.13, .07, .42)
            part.pad('trim', 0, 0, 4.86, 2.42, .05, .13, .39)
            part.pad('hull', 0, 0, .08, 2.33, .12, .15, .02)
            for x in (-2.03, 2.03):
                part.round('basalt', .09, .12, .17, 8, x)
    for i in range(12):
        if i % 4 == 0:
            continue
        part.frame = turn(i*30) @ UP
        part.pad('basalt', 0, 0, 5.16, 8.43, 11.53, 11.65, .44)
        part.pad('hull', 0, 0, 4.89, 8.18, 11.64, 11.69, .37)
        if i % 4 == 2:
            part.pad('graphite', 0, 0, 2.42, 6.58, 11.68, 11.73, .24)
            for sign in (-1, 1):
                part.pad('bronze', sign*1.25, sign*1.68, 2.53, .21, 11.71, 11.89)
                part.pad('bronze', 0, sign*1.08, .21, 1.40, 11.72, 11.89)
                part.round('bronze', .41, 11.71, 11.96, 6, 0, sign*.43)
        else:
            part.pad('graphite', 0, 0, 1.68, 8.83, 11.55, 11.81, .21)
            part.pad('ivory', 0, 0, 1.30, 8.74, 11.73, 12.21, .19)
            for y in (-3.72, -3.09, -2.46, 2.46, 3.09, 3.72):
                part.round('bronze', .21, 12.19, 12.28, 8, 0, y)
    return part.mesh('Drum_12')


def socket():
    part = Part()
    part.frame = UP
    part.ring('ivory', [(2.6,10.45), (5.62,10.45), (5.51,11.38), (4.11,13.4), (2.6,13.4)], 8)
    part.round('basalt', 4.03, 13.35, 14.15, 16)
    part.round('hull', 3.92, 14, 17.83, 16)
    part.round('trim', 4, 14.07, 14.59, 16)
    part.round('graphite', 2.92, 17.7, 17.99, 16)
    # Ring inner radius includes faceting allowance to keep a true 6 m bore.
    part.ring('trim', [(3.07,17.1), (4,17.1), (4,18.55), (3.07,18.55)], 16)
    part.ring('hull', [(3.07,27.88), (4,27.88), (4,28.59),
                       (3.63,29), (3.07,29)], 16)
    for start in (-45, 135):
        part.ring('basalt', [(3.07,18.5), (3.88,18.5), (3.88,27.94), (3.07,27.94)],
                  arc=(start, start+90))
    for angle in (0, 180):
        part.frame = UP @ turn(angle) @ Matrix.Rotation(pi/2, 4, 'Y')
        part.pad('graphite', -23.2, 0, 7.48, 2.7, 3.58, 3.89, .22)
        for k in range(13):
            part.pad('hull', -20.04-.526*k, 0, .22, 2.45, 3.88, 3.99, .07)
    for angle in (45, -45, 135, 225):
        part.frame = UP @ turn(angle) @ Matrix.Rotation(pi/2, 4, 'Y')
        part.pad('ivory', -23.25, 0, 10.16, 1.17, 3.37, 3.94, .13)
        for z in (18.69, 19.29, 19.89, 26.61, 27.21, 27.81):
            part.round('bronze', .195, 3.91, 3.99, 10, -z, 0)
    return part.mesh('Socket_8x18')


def cartridge():
    part = Part()
    part.round('cell', 2.21, -5.69, 5.57)
    part.round('bronze', 1.8, -6, -5.62)
    for center in (-4.65, 3.62):
        part.round('basalt', 2.32, center-.53, center+.53)
        part.round('trim', 2.45, center-.38, center+.38)
    part.round('graphite', 2.36, 4.38, 5.59)
    part.round('bronze', 2.5, 5.32, 5.93)
    part.round('hull', 2.11, 5.84, 6)
    return part.mesh('Cell_5x12')


def selector(name):
    part = Part()
    part.round('trim', 1.16, -7.37, 7.37)
    for side in (ID, Matrix.Rotation(pi, 4, 'Y')):
        part.frame = side
        part.round('bronze', 4.05, 7.09, 7.32, 32)
        part.round('basalt', 3.84, 7.29, 7.48, 32)
        if name == 'SA02':
            part.pad('basalt', 0, 0, 3, 14, 7.39, 8.29, .41)
            part.pad('ivory', 0, 0, 2.87, 13.86, 8.23, 8.72, .36)
            part.pad('ivory', 0, 0, 1.11, 8.73, 8.67, 9, .18)
            for y in (-6.14, -5.44, 5.44, 6.14):
                part.pad('basalt', 0, y, 2.12, .29, 8.71, 8.74)
        elif name == 'SA03':
            half = [(1.26,0), (1.57,1.97), (3.25,3.32), (3.25,6.12), (2.52,6.93),
                    (-2.52,6.93), (-3.25,6.12), (-3.25,3.32), (-1.57,1.97)]
            part.extrusion('ivory', half + [(-x,-y) for x,y in half], 7.38, 8.72)
            for sign in (-1, 1):
                part.pad('graphite', 0, sign*5.01, 5.42, 2.77, 8.69, 8.83, .51)
                for k in range(-2, 3):
                    part.pad('rubber', 0, sign*5.01+k*.48, 5.04-.18*abs(k), .38, 8.8, 8.99)
            part.round('trim', 1.48, 8.44, 8.87, 16)
            part.round('bronze', .93, 8.86, 9, 16)
        else:
            # One continuous backing plate ties the two bridge feet to the shaft.
            part.pad('basalt', 0, 0, 2.71, 13.95, 7.24, 7.57, .32)
            for sign in (-1, 1):
                part.pad('ivory', 0, sign*5.97, 2.65, 2, 7.49, 10.19, .37)
                part.pad('bronze', 0, sign*5.97, 2.57, 1.94, 10.13, 10.76, .33)
            part.frame = side @ Matrix.Translation((0,0,9.79)) @ UP
            part.round('ivory', .92, -5.21, 5.21, 12)
            part.round('rubber', 1.05, -3.48, 3.48, 16)
            for y in (-3.44, -1.14, 1.14, 3.44):
                part.round('trim', 1.09, y-.086, y+.086, 16)
    return part.mesh(name+'_through_key')


def link(scene, name, data, pose):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.matrix_world = FL @ pose
    if obj.type == 'MESH':
        bevel = obj.modifiers.new('Small edge breaks', 'BEVEL')
        bevel.width = .052
        bevel.segments = 2
        bevel.angle_limit = radians(28)
        bevel.harden_normals = True
        obj.modifiers.new('Face normals', 'WEIGHTED_NORMAL')
    return obj


def view(scene, title, direction, up, target, width, height, density):
    z = Vector(direction).normalized()
    x = Vector(up).cross(z).normalized()
    y = z.cross(x)
    pose = Matrix((x, y, z)).transposed().to_4x4()
    pose.translation = Vector(target) + 115*z
    cam = bpy.data.cameras.new(title)
    cam.type = 'ORTHO'
    cam.sensor_fit = 'HORIZONTAL'
    cam.ortho_scale = width
    cam.clip_end = 300
    camera = link(scene, scene.name+' '+title, cam, pose)
    camera['width_px'] = width * density
    camera['height_px'] = height * density
    camera['view'] = title
    return camera


def use_camera(scene, cam):
    scene.camera = cam
    scene.render.resolution_x = cam['width_px']
    scene.render.resolution_y = cam['height_px']


def assembly(scene, body, sleeve, cell):
    device = blender_workspace.configure_cycles_gpu(scene)
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 3
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'AgX'
    scene.world = bpy.data.worlds.new(scene.name+' studio')
    scene.world.color = (.51,.56,.64)
    scene.unit_settings.system = 'METRIC'
    for title, pos, energy, size, color in [
        ('Main', (-31,53,52), 82000, 32, (1,.94,.82)),
        ('Edge', (48,26,-32), 59000, 29, (.85,.93,1)),
        ('Fill', (21,-36,38), 25000, 27, (.86,.91,1))]:
        lamp = bpy.data.lights.new(title, 'AREA')
        lamp.shape = 'DISK'
        lamp.size = size
        lamp.energy = energy
        lamp.color = color
        transform = Vector(pos).to_track_quat('Z','Y').to_matrix().to_4x4()
        transform.translation = Vector(pos)
        link(scene, scene.name+' '+title, lamp, transform)

    link(scene, scene.name+' Drum', body, ID)
    for num, angle in enumerate([0, -120, 120], 1):
        link(scene, f'{scene.name} Sleeve {num:02}', sleeve, turn(angle))
        pose = turn(angle) @ Matrix.Translation((0,24,0)) @ UP
        link(scene, f'{scene.name} Generator {num:02}', cell, pose)
    key = link(scene, scene.name+' Key', selector(scene.name), ID)
    scene['drawing_scale'] = 'Body views: 30 px per metre. Shaft detail: 64 px per metre.'
    scene['socket_layout'] = 'Upper +Y, lower right -120 deg, lower left +120 deg, all seated.'
    scene['reference'] = str(OUT.parent / (scene.name+'.png'))
    key['pose'] = 'Open. Rotate -90 degrees around local Z for horizontal.'
    key['axis'] = 'Local Z is the spindle. Both grips turn together.'
    front = view(scene, 'front', (0,0,1), (0,1,0), (0,6,0), 60,54,30)
    view(scene, 'side', (1,0,0), (0,1,0), (0,6,0), 26,54,30)
    view(scene, 'top', (0,1,0), (0,0,-1), (0,0,0), 60,26,30)
    view(scene, 'key', (.88,.24,1), (0,1,0), (0,0,0), 24,19,64)
    use_camera(scene, front)
    return device


def check(scene):
    key = scene.objects[scene.name+' Key']
    coords = [p.co for p in key.data.vertices]
    sweep = max(hypot(v.x,v.y) for v in coords)
    assert sweep < 8
    assert len({scene.objects[f'{scene.name} Sleeve {i:02}'].data for i in (1,2,3)}) == 1
    assert len({scene.objects[f'{scene.name} Generator {i:02}'].data for i in (1,2,3)}) == 1
    for i,angle in enumerate([0,-120,120], 1):
        obj = scene.objects[f'{scene.name} Generator {i:02}']
        axis = FL.to_3x3() @ turn(angle).to_3x3() @ Vector((0,1,0))
        assert (obj.matrix_world.translation - 24*axis).length < .001, (obj.name, obj.matrix_world.translation, axis)
        assert (obj.matrix_world.to_3x3() @ Vector((0,0,1)) - axis).length < .001
        assert max(hypot(p.co.x,p.co.y) for p in obj.data.vertices) <= 2.5001
    return dict(sweep_radius=round(sweep,4), end_z=round(max(v.z for v in coords),4),
                grip_width=round(2*max(abs(v.x) for v in coords if v.z > 7.59),4),
                grip_length=round(2*max(abs(v.y) for v in coords),4))


def main():
    report = {}
    body, sleeve, cell = drum(), socket(), cartridge()
    for i, name in enumerate(('SA02', 'SA03', 'SA04')):
        scene = bpy.context.scene if i == 0 else bpy.data.scenes.new(name)
        scene.name = name
        device = assembly(scene, body, sleeve, cell)
        scene.view_layers[0].update()
        scene.render.filepath = str(OUT / (name+'_front.png'))
        report[name] = dict(device=device, **check(scene))
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.color_type = 'MATERIAL'
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    for scene in sorted(bpy.data.scenes, key=lambda s:s.name):
        bpy.context.window.scene = scene
        scene.view_layers[0].update()
        assert len([o for o in scene.objects if o.type=='MESH']) == 8
        for field, measured in check(scene).items():
            assert measured == report[scene.name][field]
        blender_workspace.configure_cycles_gpu(scene)
    print('REOPEN',report, flush=True)
    (OUT / 'views.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    for scene in sorted(bpy.data.scenes, key=lambda s:s.name):
        bpy.context.window.scene = scene
        for cam in [o for o in scene.objects if o.type=='CAMERA']:
            label = cam['view']
            use_camera(scene,cam)
            scene.render.filepath = str(OUT / (scene.name+'_'+label+'.png'))
            for obj in scene.objects:
                if obj.type == 'MESH':
                    obj.hide_render = label == 'key' and obj.data.name != scene.name+'_through_key'
            print('RENDER',scene.name,label,flush=True)
            bpy.ops.render.render(scene=scene.name, write_still=True)


main()
