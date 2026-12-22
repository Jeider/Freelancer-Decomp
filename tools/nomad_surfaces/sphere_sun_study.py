"""Architectural studies for the laboratory micro-sun. Native metres, no DATA export."""
import hashlib
import json
from math import cos, sin, pi
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
import blender_workspace

blender_workspace.configure('stations')
TOPIC = TOOLS.parent/'out/stations/sphere_dyson'
OUT = TOPIC/'sun/round_01'
SCENE = OUT/'sun_obelisks_02.blend'
LAB = TOPIC/'power_block/gk_04/sphere_kmb.blend'
LAB_SHA = '3674ac7f297f281bbcb8646836315d729f1338979e66049fc78b8554b3ffd6ef'
CENTER = Vector((3250,-2000,0))
STONE = 'detailmap_dyson_skin05'
BASALT = 'detailmap_dyson_skin03'
SHADOW = 'detailmap_dyson_skin01'
SEAM = 'Cobalt inlay'
RIM = 'Silver edge'


def group(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def solid(col,name,rings,skin=STONE,facings=None):
    # Local drawing coordinates are screen right (+native Z), depth (+X), height (+Y).
    pts = [(d,-x,y) for row in rings for x,d,y in row]
    n = len(rings[0])
    faces = [list(reversed(range(n)))]
    slots = [skin]
    for i in range(len(rings)-1):
        for j in range(n):
            a = i*n+j
            b = i*n+(j+1)%n
            faces.append([a,b,b+n,a+n])
            slots.append(facings[j] if facings else skin)
    faces.append(list(range(len(pts)-n,len(pts))))
    slots.append(skin)
    mesh = bpy.data.meshes.new(col.name[0]+' '+name)
    mesh.from_pydata(pts,[],faces)
    assert not mesh.validate(),name
    mesh.update()
    names = list(dict.fromkeys(slots))
    for mat in names:
        mesh.materials.append(bpy.data.materials[mat])
    uv = mesh.uv_layers.new(name='Dyson')
    for f,mat in zip(mesh.polygons,slots):
        f.material_index = names.index(mat)
        # World-space texel density, fixed vertical axis along the shafts.
        axis = max(range(3),key=lambda j:abs(f.normal[j]))
        u,v = [(1,2),(0,2),(1,0)][axis]
        for j in f.loop_indices:
            p = mesh.vertices[mesh.loops[j].vertex_index].co
            uv.data[j].uv = p[u]/480,p[v]/480
    ob = bpy.data.objects.new(mesh.name,mesh)
    col.objects.link(ob)
    ob.location = CENTER
    mod = ob.modifiers.new('Cut edges','BEVEL')
    mod.width = 3 if skin==SEAM else 9
    mod.segments = 1
    mod.harden_normals = True
    return ob


def slab(col,name,rows,skin=STONE,cut=.15,faces=None):
    # Cross sections from bottom to top. Last value is the diagonal cut slope.
    rings = []
    for h,left,right,front,back,slope in rows:
        a = min(right-left,back-front)*cut
        xy = [(left+a,front),(right-a,front),(right,front+a),(right,back-a),
              (right-a,back),(left+a,back),(left,back-a),(left,front+a)]
        rings.append([(x,d,h+x*slope) for x,d in xy])
    return solid(col,name,rings,skin,faces)


def buttresses(col,opposite=False):
    for side in (-1,1):
        q = 1 if side==1 else 0
        shoulder = [
            (-3590,660,1330,-180,1630,0),
            (-3050,635,1190,-160,1540,0),
            (-2910,620,1130,-140,1460,0),
            (-2500,585,945,40,1300,0),
            (-1850+q*190,440,705,260,1160,-.37)]
        heel = [(-3610,835,1650,190,1950,0),
                (-3130,800,1460,235,1900,0),
                (-2750,795,1290,430,1900,-.12),
                (-2340,660,930,645,1900,-.18)]
        for label,rows,mat in [('Fin',shoulder,STONE),('Anchor',heel,BASALT)]:
            if side<0:
                rows = [(h,-r,-l,f,b,-a) for h,l,r,f,b,a in rows]
            if opposite:
                rows = [(-h,-r,-l,f,b,a) for h,l,r,f,b,a in rows[::-1]]
            slab(col,label,rows,mat,.19)


def needle(col):
    buttresses(col)
    slab(col,'Wall root',[(-3560,-1130,1130,325,1950,0),
                          (-2790,-920,920,300,1940,0),
                          (-1770,-663,663,270,1920,0),
                          (-1150,-520,520,250,1840,0)],BASALT)
    slab(col,'Foot',[(-3630,-1270,1270,-730,1540,0),
                      (-3130,-1210,1210,-700,1440,0),
                      (-2860,-1050,1050,-562,1330,0)],SHADOW,.22)
    slab(col,'Coping',[(-2960,-1090,1090,-600,1380,0),(-2890,-1070,1070,-590,1360,0)],STONE)
    slab(col,'Groove',[(-3200,-590,590,-414,1100,0),(-445,-64,64,-32,122,0)],BASALT)
    for side in (-1,1):
        rows = [(-2980,68,931,-552,1260,0),(-2380,62,720,-467,1020,0),
                (-810,30,223,-201,359,0),(-368,22,101,-117,143,0)]
        if side<0:
            rows = [(h,-r,-l,f,b,a) for h,l,r,f,b,a in rows]
        slab(col,'Split tip',rows,STONE,.22,[STONE,RIM,SHADOW,BASALT,STONE,SHADOW,SHADOW,RIM])
    slab(col,'Luminous spine',[(-2930,-11,11,-440,-360,0),(-480,-7,7,-54,-20,0)],SEAM)


def fracture(col):
    for top in (False,True):
        buttresses(col,top)
        def part(label,rows,mat,cut=.14,faces=None):
            if top:
                rows = [(-h,-r,-l,f,b,a) for h,l,r,f,b,a in rows[::-1]]
            slab(col,label,rows,mat,cut,faces)
        part('Stepped root',[(-3600,-1110,1110,312,1920,0),
            (-2160,-1000,1010,282,1920,0),(-1950,-810,805,225,1920,0),
            (-1730,-770,720,215,1920,0)],BASALT)
        part('Black seam',[(-3650,-934,924,-422,1220,0),
            (-2280,-725,687,-354,966,0),(-919,-412,465,-181,415,1.03)],BASALT)
        for side in (-1,1):
            if side<0:
                rows = [(-3620,-1145,-283,-647,1500,0),(-2900,-945,-265,-578,1230,0),
                        (-2250,-766,-231,-528,1090,0),(-920,-499,-152,-240,473,1.03)]
            else:
                rows = [(-3620,-161,1120,-640,1410,0),(-2900,-153,933,-580,1210,0),
                        (-2160,-132,778,-505,1050,0),(-920,-77,557,-236,490,1.03)]
            part('Cut monolith',rows,STONE,.18,[STONE,RIM,SHADOW,BASALT,STONE,BASALT,SHADOW,RIM])
            l,r = (-1230,-283) if side<0 else (-161,1230)
            part('Talus',[(-3610,l,r,-820,870,0),(-3020,l*.90,r*.90,-728,789,0),
                          (-2870,l*.86,r*.86,-606,680,0)],BASALT)
        part('Channel',[(-3630,-248,-191,-476,-396,0),
                        (-2180,-197,-158,-389,-314,0),(-1180,-141,-106,-249,-173,0)],SEAM)
        part('Edge of cut',[(-941,-491,550,-253,490,1.03),
                            (-902,-503,555,-248,483,1.03)],RIM,.15)


def eclipse(col):
    buttresses(col)
    slab(col,'Wall root',[(-3610,-1090,1090,420,1900,0),
                          (-1350,-948,948,513,1900,0),
                          (980,-827,827,650,1890,0),(1860,-540,540,765,1880,0)],BASALT)
    slab(col,'Keel',[(-3600,-1250,1250,115,1480,0),(-2710,-1230,1230,153,1580,0),
                     (0,-1020,1020,514,1590,0),(980,-804,804,551,1540,0),
                     (2830,-32,32,895,956,0)],STONE,.16,[STONE,RIM,SHADOW,BASALT,BASALT,BASALT,SHADOW,RIM])
    slab(col,'Shoe',[(-3620,-1360,1360,-582,1412,0),(-3030,-1208,1208,-526,1331,0),
                     (-2900,-1050,1050,-410,1190,0)],BASALT,.18)
    for side in (-1,1):
        for name,rows in [
            ('Lower vane',[(-3040,109,739,-471,584,0),(-1490,120,385,-174,615,0),
                           (-1090,142,201,158,601,0)]),
            ('Crown vane',[(718,115,314,187,702,0),(1580,102,201,390,819,0),
                           (1970,95,121,564,782,0)])]:
            if side<0:
                rows = [(h,-r,-l,f,b,a) for h,l,r,f,b,a in rows]
            slab(col,name,rows,STONE,.22)
    slab(col,'Spine',[(-3080,-88,88,-271,575,0),(-680,-69,69,267,618,0)],SHADOW)
    slab(col,'Spear',[ (686,-87,87,136,631,0),(2330,-43,43,573,904,0),
                       (2800,-8,8,819,930,0)],STONE)
    # A blind dark plate, then four interrupted concentric quarter arcs.
    def ring(a,r,d):
        return r*cos(a),d,r*sin(a)
    circle = np.linspace(0,2*pi,65)[:-1]
    solid(col,'Occulting plate',[[ring(a,r,d) for a in circle] for d,r in
                [(797,817),(440,827),(361,782),(352,743)]],BASALT)
    for i in range(4):
        arc = np.linspace(pi*i/2+.088,pi*(i+1)/2-.088,17)
        sections = []
        for a in arc:
            sections.append([ring(a,r,d) for r,d in [(672,111),(760,111),(824,189),(838,435),
                              (829,586),(645,584),(615,222)]])
        solid(col,'Arc',sections,STONE,[STONE,RIM,STONE,SHADOW,BASALT,SHADOW,RIM])
        solid(col,'Inlay',[[ring(a,r,d) for r,d in [(641,153),(655,135),(682,164),(658,194)]]
                           for a in arc],SEAM)


def study_light(col,name,pos,power,radius,color):
    light = bpy.data.lights.new(name,'POINT')
    light.energy,light.shadow_soft_size,light.color = power,radius,color
    ob = bpy.data.objects.new(name,light)
    col.objects.link(ob)
    ob.location = CENTER+Vector(pos)


def emitter(col):
    # Only a light and a small plasma proxy. Actual effects remain in the loadout.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=32,radius=157,location=CENTER)
    sun = bpy.context.object
    sun.name = 'HpFx02 · luminous proxy'
    for old in list(sun.users_collection):
        old.objects.unlink(sun)
    col.objects.link(sun)
    mat = bpy.data.materials.new('Micro-sun · preview')
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (.45,.96,1,1)
    bs.inputs['Emission Color'].default_value = (.26,.87,1,1)
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 7
    gain = tree.nodes.new('ShaderNodeMath')
    gain.operation = 'MULTIPLY'
    gain.inputs[1].default_value = 26
    tree.links.new(noise.outputs['Fac'],gain.inputs[0])
    tree.links.new(gain.outputs[0],bs.inputs['Emission Strength'])
    sun.data.materials.append(mat)
    sun.visible_shadow = False
    study_light(col,'Stellar light',(0,0,0),56000000,187,(.22,.84,1.))
    study_light(col,'Rake',(-1460,1460,1490),76000000,817,(.76,.91,1.))
    study_light(col,'Edge',(-1090,-2040,-190),33200000,426,(.30,.65,1.))


def setup():
    assert hashlib.sha256(LAB.read_bytes()).hexdigest()==LAB_SHA
    bpy.ops.wm.open_mainfile(filepath=str(LAB))
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    bpy.context.view_layer.objects.active = None
    for ob in scene.objects:
        ob.select_set(False)
    old = group('0 · D07 + B17')
    for key in ['sphere_core_d07','sphere_core_box_b17']:
        ob = bpy.data.objects[key]
        bpy.data.collections['Site · Neighbours'].objects.unlink(ob)
        old.objects.link(ob)
    old.hide_render = old.hide_viewport = True
    for col in scene.collection.children:
        if col.name.startswith('Site ·'):
            col.hide_render = col.hide_viewport = False
    for ob in scene.objects:
        if ob.type=='LIGHT':
            ob.hide_render = ob.data.type=='SUN'
            ob.data.energy *= .35
    for name,color in [(RIM,(.29,.40,.48,1)),(SEAM,(.016,.246,.95,1))]:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bs = mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value = color
        bs.inputs['Metallic'].default_value = .47
        if name==SEAM:
            bs.inputs['Emission Color'].default_value = color
            bs.inputs['Emission Strength'].default_value = 1.4
    a,b,c = group('A · Needle'),group('B · Fracture'),group('C · Eclipse')
    needle(a)
    fracture(b)
    eclipse(c)
    for col in (a,c):
        col.hide_render = col.hide_viewport = True
    fx = group('Sun · study')
    emitter(fx)
    for name,pos,target,lens in [
        ('Front',(-5610,-620,140),(0,0,0),29),
        ('Lab',(-3170,-2190,-300),(0,0,0),19),
        ('Arrival',(-685,4970,418),(0,0,-55),26),
        ('Outward',(-1780,-3730,-180),(0,0,-50),21)]:
        cam = bpy.data.cameras.new(name)
        cam.clip_start,cam.clip_end,cam.lens = 1,65000,lens
        ob = bpy.data.objects.new(name,cam)
        fx.objects.link(ob)
        ob.location = CENTER+Vector(pos)
        ob.rotation_euler = (CENTER+Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
        if name=='Lab':
            scene.camera = ob
    scene['native_sun'] = [-21500,0,2000]
    scene['study'] = 'Only one of 0, A, B and C at a time. Sun and seam highlights are stand-ins.'
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.view_settings.exposure = -.5
    glow = bpy.data.node_groups.new('Sun · camera glow','CompositorNodeTree')
    scene.compositing_node_group = glow
    glow.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    render = glow.nodes.new('CompositorNodeRLayers')
    glare = glow.nodes.new('CompositorNodeGlare')
    glare.inputs['Type'].default_value = 'Fog Glow'
    if 'Threshold' in glare.inputs:
        glare.inputs['Threshold'].default_value = 1.8
    if 'Size' in glare.inputs:
        glare.inputs['Size'].default_value = .51
    output = glow.nodes.new('NodeGroupOutput')
    glow.links.new(render.outputs['Image'],glare.inputs['Image'])
    glow.links.new(glare.outputs['Image'],output.inputs['Image'])
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view = area.spaces.active.region_3d
                view.view_location = CENTER
                view.view_distance = 6680
                view.view_rotation = scene.camera.rotation_euler.to_quaternion()
    return scene


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if not SCENE.exists():
        scene = setup()
        blender_workspace.configure_cycles_gpu(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE))
    bpy.ops.wm.open_mainfile(filepath=str(SCENE))
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    variants = {col.name[0]:col for col in scene.collection.children if col.name[1:4]==' · ' and col.name[0] in '0ABC'}
    assert len(variants)==4 and not variants['B'].hide_render
    assert (bpy.data.objects['HpFx02 · luminous proxy'].location-CENTER).length < .01
    report = {}
    for key,col in variants.items():
        report[key] = {}
        for ob in col.objects:
            assert ob.type=='MESH' and ob.data.uv_layers.active
            # Hidden variants have no evaluated world matrix after reopening.
            assert ob.parent is None and not ob.constraints
            points = [ob.matrix_basis@v.co for v in ob.data.vertices]
            report[key][ob.name] = [[round(p.x-24750,3),round(p.z,3),round(-p.y,3)] for p in points]
            if key!='0':
                assert all(m.name in (STONE,BASALT,SHADOW,RIM,SEAM) for m in ob.data.materials)
    print('Verified',[(k,len(v)) for k,v in report.items()],gpu,flush=True)
    (OUT/'geometry.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf8')
    for key in args:
        code,view = key.split('_')
        for k,col in variants.items():
            col.hide_viewport = col.hide_render = k!=code
        if view=='Gate':
            scene.camera = bpy.data.objects['Arrival']
            scene.camera.location = CENTER+Vector((900,6500,0))
            scene.camera.rotation_euler = (CENTER-scene.camera.location).to_track_quat('-Z','Y').to_euler()
            scene.camera.data.lens = 30
        else:
            scene.camera = bpy.data.objects[view]
        scene.render.filepath = str(OUT/'review'/('v2_'+key+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    main()
