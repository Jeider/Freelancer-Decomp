"""Two editable, offline scale studies. Run via blender_workspace.py, topic ship_design."""
from pathlib import Path
import math
import json
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

import blender_workspace

blender_workspace.configure('ship_design')
STUDY = Path(__file__).resolve().parents[2] / 'out/ship_design/tradelane/core_01'
REF = STUDY / 'refs'
SOLID = '--solid' in sys.argv
OUT = STUDY.parent / 'core_02/scale_03' if SOLID else STUDY / 'scale_02'
OUT.mkdir(parents=True, exist_ok=True)
DATA = json.loads((REF / 'horizontal.json').read_text(encoding='utf8'))
FILE = OUT / 'horizontal.blend'
bpy.ops.wm.read_factory_settings(use_empty=True)
blender_workspace.configure('ship_design')
scene = bpy.context.scene
scene.name = 'Horizontal | TC03 + TC04' if SOLID else 'Horizontal | TC01 + TC02'
gpu = blender_workspace.configure_cycles_gpu(scene)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'AgX'
scene.world = bpy.data.worlds.new('Studio')
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get('Background')
background.inputs['Color'].default_value = (.20,.27,.39,1)
background.inputs['Strength'].default_value = .5
nodes = scene.world.node_tree.nodes
mix = nodes.new('ShaderNodeMixShader')
ray = nodes.new('ShaderNodeLightPath')
studio = nodes.new('ShaderNodeBackground')
studio.inputs['Color'].default_value = (.012,.019,.032,1)
links = scene.world.node_tree.links
links.new(ray.outputs['Is Camera Ray'], mix.inputs[0])
links.new(background.outputs[0], mix.inputs[1])
links.new(studio.outputs[0], mix.inputs[2])
links.new(mix.outputs[0], nodes.get('World Output').inputs[0])


def material(name, color, glow=False):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = .57
    shader.inputs['Metallic'].default_value = .22
    if glow:
        shader.inputs['Emission Color'].default_value = mat.diffuse_color
        shader.inputs['Emission Strength'].default_value = 1.4
    if name in DATA['textures']:
        node = mat.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = bpy.data.images.load(str(REF / DATA['textures'][name]))
        node.image.pack()
        mat.node_tree.links.new(node.outputs['Color'], shader.inputs['Base Color'])
    return mat


olive = material('TLR_mat4', (.2,.28,.18))
vent = material('TLR_mat1', (.18,.18,.22))
pale = material('STADTL2_256', (.55,.53,.5))
rim = material('Rim | study', (.38,.37,.31))
dark = material('Vent | study', (.055,.065,.07))
light = material('Utility lights | study', (1,.74,.36), True)


def collection(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def mesh(col, name, verts, faces, mat, bevel=0, source_uv=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    col.objects.link(obj)
    data.materials.append(mat)
    if source_uv is None:
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(data)
        bm.free()
        data.update()
    uv = data.uv_layers.new(name='Layout')
    for f in data.polygons:
        axis = max(range(3),key=lambda j: abs(f.normal[j]))
        for li in f.loop_indices:
            if source_uv is not None:
                u, v = source_uv[li]
                uv.data[li].uv = (u, 1-v)
            else:
                x,y,z = data.vertices[data.loops[li].vertex_index].co
                u,v = [(y,z), (x,z), (x,y)][axis]
                if SOLID and mat == pale:
                    # The plain exterior panels are between the windows and the first grille.
                    uv.data[li].uv = ((950+7*v)/2048, 1-(317+6*u)/2048)
                elif mat == pale:
                    uv.data[li].uv = (.41+u/145, .56+abs(v)/170)
                else:
                    uv.data[li].uv = (.43+u/88, .54+v/88)
    if bevel:
        edge = obj.modifiers.new('Small edge bevel','BEVEL')
        edge.width = bevel
        edge.segments = 1
        edge.angle_limit = .25
    return obj


def world(p):
    x,y,z = p
    return (x,-z,y)


def rotors():
    col = collection('Source | horizontal rotors')
    for name, pos in DATA['origins'].items():
        parent = bpy.data.objects.new(name, None)
        col.objects.link(parent)
        parent.location = world(pos)
        parent.empty_display_size = 8
        parent['Source'] = DATA['source']
        for g in DATA['rotors']:
            if g['part'] != name:
                continue
            corners = np.array(g['corners']).reshape(-1,8)
            verts, ids = np.unique(corners[:,:3]-pos, axis=0, return_inverse=True)
            faces = ids.reshape(-1,3)
            obj = mesh(col, name + ' | ' + g['material'], [world(p) for p in verts],
                       faces.tolist(), bpy.data.materials[g['material']], source_uv=corners[:,6:8])
            obj.parent = parent
            normals = np.array([world(p) for p in corners[:,3:6]])
            for f in obj.data.polygons:
                f.use_smooth = True
                if Vector(normals[f.loop_start]).dot(f.normal) < 0:
                    f.use_smooth = False
            obj.data.normals_split_custom_set(normals.tolist())
    return col


def plate(col, name, xy, depth, center, mat, bevel=.45):
    # All core dimensions are in the native XY plane, centred 30 units forward.
    verts = [world((x,y,30+center+dz)) for dz in (-depth/2,depth/2) for x,y in xy]
    n = len(xy)
    faces = [list(range(n)), list(range(n,2*n))]
    for i in range(n):
        j = (i+1)%n
        faces.append((i,j,j+n,i+n))
    return mesh(col, name, verts, faces, mat, bevel)


def cylinder(col, name, profile, mat):
    verts = []
    n = 16
    for y,r in profile:
        for i in range(n):
            angle = 2*math.pi*(i+.5)/n
            verts.append(world((r*math.cos(angle),y,30+r*math.sin(angle))))
    faces = [list(range(n))]
    for k in range(len(profile)-1):
        for i in range(n):
            a = k*n + i
            b = k*n + (i+1)%n
            faces.append((a,b,b+n,a+n))
    faces.append(list(range(len(verts)-n,len(verts))))
    return mesh(col, name, verts, faces, mat, .1)


def solid_body(col, small):
    # Each horizontal section is a filled octagon. Widths include the overlap
    # under the curved shells. The two faces serve opposite directions of travel.
    if small:
        sections = [(0, 10, 8), (9, 10, 8), (16, 11, 6.4),
                    (32, 13, 6.4), (38, 13, 6.4), (49, 5, 5.3), (53, 3.1, 4)]
    else:
        sections = [(0, 10, 7.3), (12, 10, 7.3), (19, 11, 7),
                    (37, 15, 7), (46, 16, 7), (60, 6, 5.6), (66, 2.4, 4)]
    rows = [(-y,w,d) for y,w,d in sections[:0:-1]] + sections
    verts = []
    faces = [list(range(8))]
    for y, w, d in rows:
        b = min(2, w*.34)
        edge = [(-w+b,d),(w-b,d),(w,d-b),(w,b-d),
                (w-b,-d),(b-w,-d),(-w,b-d),(-w,d-b)]
        start = len(verts)
        verts.extend(world((x,y,30+z)) for x,z in edge)
        if start:
            for i in range(8):
                a = start + i
                b = start + (i+1)%8
                faces.append((a-8,b-8,b,a))
    faces.append(list(range(len(verts)-8,len(verts))))
    mesh(col, 'Continuous hull', verts, faces, pale, .22)

    # Shallow closed service covers on the upper and lower halves.
    if small:
        cover = [(-4,18),(4,18),(7.7,30),(6,36),(-6,36),(-7.7,30)]
        depth = 6.4
        grille = 25
    else:
        cover = [(-4.5,22),(4.5,22),(9.5,40),(2.5,51),(-2.5,51),(-9.5,40)]
        depth = 7
        grille = 35
    for end in (-1,1):
        xy = [(x,y*end) for x,y in cover]
        plate(col,'Service cover',xy,depth*2+1.6,0,pale,.6)
        # A complete equipment panel from the shared station atlas on each face.
        height = 2 if small else 2.4
        width = 4.5 if small else 5.4
        y = (32 if small else 43)*end
        xy = [(-width,y-height),(width,y-height),(width,y+height),(-width,y+height)]
        panel = plate(col,'Inset equipment',xy,depth*2+2,0,pale,.14)
        for f in panel.data.polygons[:2]:
            for li in f.loop_indices:
                v = panel.data.vertices[panel.data.loops[li].vertex_index].co
                panel.data.uv_layers.active.data[li].uv = (
                    (805+204*v.x/width)/2048, 1-(686-92*(v.z-y)/height)/2048)
        for side in (-1,1):
            y = grille*end
            pad = [(-4,y-2.7),(4,y-2.7),(4,y+2.7),(-4,y+2.7)]
            plate(col,'Louvre back',pad,.38,side*(depth+.85),dark,.1)
            for dy in (-1.6,0,1.6):
                strip = [(-3.8,y+dy-.48),(3.8,y+dy-.48),
                         (3.8,y+dy+.48),(-3.8,y+dy+.48)]
                plate(col,'Louvre blade',strip,.6,side*(depth+1.2),rim,.08)


def core(number):
    small = number in (2,4)
    names = ['TC01 | Open', 'TC02 | Compact', 'TC03 | Solid', 'TC04 | Solid compact']
    col = collection(names[number-1])
    if SOLID:
        solid_body(col, small)
    # Sample the width of the bowed cheeks at the seams of the five plates.
    if small:
        rail = [(12,5.6,17.4), (25,6.8,20.3), (38,11.0,24.5)]
        cap = [(0,53),(3.1,53),(14,37),(10.7,30),(4,37),(0,37),(0,40),(3,45),(0,45)]
        depth = 16
    else:
        rail = [(10,6.3,21.8), (29,8.2,24.1), (46,14.4,29)]
        cap = [(0,66),(2.4,66),(17.4,38),(11.8,33),(0,55)]
        depth = 20
    lines = [(-y,a,b) for y,a,b in reversed(rail)] + rail
    for side in (-1,1):
        for left,right in zip(lines,lines[1:]):
            y1,a1,b1 = left
            y2,a2,b2 = right
            low = y1+3 if y1 == -lines[-1][0] else y1
            high = y2-3 if y2 == lines[-1][0] else y2
            xy = [(side*a1,y1),(side*b1,low),(side*b2,high),(side*a2,y2)]
            plate(col,'Arc panel',xy,depth,0,olive,.46)
        for end in (-1,1):
            if not SOLID:
                shape = [(side*x,end*y) for x,y in cap]
                plate(col,'Diamond shoulder',shape,depth*.72,-1,pale,.28)
            x = side*(13.9 if small else 17.4)
            y = end*(35 if small else 43)
            plate(col,'Vent',[(x-2,y-2),(x+2,y-2),(x+2,y+2),(x-2,y+2)],1,depth/2,dark,.24)
            for dx in [-1,0,1]:
                plate(col,'Vent slat',[(x+dx-.18,y-1.6),(x+dx+.18,y-1.6),
                      (x+dx+.18,y+1.6),(x+dx-.18,y+1.6)],.4,depth/2+.5,rim,.05)
    if small:
        cylinder(col,'Central cabin',[(-11,5),(-8,9),(-4,10.6),(4,10.6),(8,9),(11,5)],pale)
        cylinder(col,'Window belt',[(-3.9,10.8),(3.9,10.8)],dark)
        rows = [0]
        width = 10.8
    else:
        cylinder(col,'Central cabin',[(-12,5),(-9,9),(-7,10),(7,10),(9,9),(12,5)],pale)
        cylinder(col,'Service belt',[(-3,10.1),(3,10.1)],dark)
        for y in (-7.2,7.2):
            cylinder(col,'Collar',[(y-.5,10.3),(y+.5,10.3)],rim)
        rows = [-5,5]
        width = 10
    for y in rows:
        for x in [-4.6,-1.55,1.55,4.6]:
            z = math.sqrt(width*width-x*x)
            xy = [(x-1,y-1),(x+1,y-1),(x+1,y+1),(x-1,y+1)]
            for side in (-1,1):
                plate(col,'Window',xy,1.2,z*side,light,.17)
    return col

def sun(name, location, energy, color):
    data = bpy.data.lights.new(name, 'SUN')
    data.energy = energy
    data.angle = .18
    data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (-obj.location).to_track_quat('-Z','Y').to_euler()


def bounds(col):
    verts = np.array([ob.matrix_world @ v.co for ob in col.objects if ob.type=='MESH'
                      for v in ob.data.vertices])
    pts = np.stack((verts[:,0],verts[:,2],-verts[:,1]),axis=1)
    return dict(extent=np.ptp(pts,axis=0).tolist(), low=pts.min(0).tolist(), high=pts.max(0).tolist())


if FILE.exists():
    raise FileExistsError('Keep previous editable work intact. Choose a new version.')
native = rotors()
cores = [core(3),core(4)] if SOLID else [core(1),core(2)]
labels = [col.name[:4] for col in cores]
sun('Primary',(-3,-5,4), 3.4, (1,.94,.87))
sun('Fill',(4,-4,-1), 1.3, (.77,.87,1))
sun('Rim',(1,2,3), 3.2, (.7,.87,1))
cam = bpy.data.cameras.new('Orthographic')
scene.camera = bpy.data.objects.new('Along lane',cam)
scene.collection.objects.link(scene.camera)
cam.type = 'ORTHO'
cam.clip_end = 4000
scene.camera.location = (0,-1100,0)
scene.camera.rotation_euler = (math.pi/2,0,0)
cam.ortho_scale = 1000
scene.render.resolution_x = 2000
scene.render.resolution_y = 1000
bpy.context.view_layer.update()
result = dict(gpu=gpu, source=DATA['source'], sha256=DATA['sha256'], degrees=DATA['degrees'],
              origins=DATA['origins'], rotors=bounds(native))
for col in cores:
    name = col.name[:4]
    section = bounds(col)
    section['min_axial_gap'] = section['low'][2] - result['rotors']['high'][2]
    assert section['min_axial_gap'] > 1
    result[name] = section
cores[1].hide_viewport = True
cores[1].hide_render = True
scene['Notes'] = 'Design scale only. Switch the TC collections together for viewport and render. Native X,Y,Z maps to Blender X,-Z,Y.'
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.region_3d.view_perspective = 'CAMERA'
        area.spaces.active.overlay.show_overlays = False
        area.spaces.active.shading.color_type = 'MATERIAL'
bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(FILE),load_ui=False,use_scripts=False)
blender_workspace.configure('ship_design')
scene = bpy.context.scene
result['reopened_device'] = blender_workspace.configure_cycles_gpu(scene)
assert all(img.packed_file for img in bpy.data.images if img.source=='FILE' and img.filepath)
for mat in DATA['textures']:
    image = next(n.image for n in bpy.data.materials[mat].node_tree.nodes if n.type == 'TEX_IMAGE')
    assert image.size[0] > 0 and image.size[1] > 0, image.name
for col in bpy.data.collections:
    if col.name.startswith('TC'):
        assert np.allclose(bounds(col)['extent'],result[col.name[:4]]['extent'])
        if SOLID:
            col.hide_viewport = False
            bpy.context.view_layer.update()
            hull = next(ob for ob in col.objects if ob.name.startswith('Continuous hull'))
            bm = bmesh.new()
            bm.from_object(hull, bpy.context.evaluated_depsgraph_get())
            assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
            assert len(bm.verts) - len(bm.edges) + len(bm.faces) == 2
            result[col.name[:4]]['body_closed'] = True
            bm.free()
(OUT/'scale.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print('MEASUREMENTS',result,flush=True)
for label in labels:
    for col in bpy.data.collections:
        if col.name.startswith('TC'):
            col.hide_viewport = not col.name.startswith(label)
            col.hide_render = col.hide_viewport
    views = [('pair',1000,2000,1000),('center',325,1300,950)]
    if SOLID:
        views.extend([('front',158,1050,1440),('angle',158,1050,1440)])
    for view,scale,width,height in views:
        scene.camera.location = (500,-900,290) if view == 'angle' else (0,-1100,0)
        scene.camera.rotation_euler = (-scene.camera.location).to_track_quat('-Z','Y').to_euler()
        bpy.data.collections['Source | horizontal rotors'].hide_render = view in ('front','angle')
        scene.camera.data.ortho_scale = scale
        scene.render.resolution_x = width
        scene.render.resolution_y = height
        scene.render.filepath = str(OUT / (label+'_'+view+'.png'))
        bpy.ops.render.render(write_still=True)
