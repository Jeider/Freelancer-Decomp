"""Wall-mounted micro-sun. Offline scale studies based on the laser generator."""
import hashlib
import json
from math import sin, cos, pi
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sphere_sun_study import (blender_workspace, TOPIC, CENTER, LAB, LAB_SHA,
                              group, solid, emitter, study_light, STONE, BASALT, SHADOW)

OUT = TOPIC/'sun/round_02'
REF = OUT/'reference'
BLEND = OUT/'wall_sun_03.blend'
SHELL = 'sphere_beast_gen1'
TRIM = 'sphere_beast_gen2'
LIGHT = 'sphere_beast_energy1'
POWER = 'sphere_beast_power1'


def generator(col):
    report = json.loads((REF/'emitter.json').read_text())
    for name,digest in report['textures'].items():
        file = REF/(name+'.dds')
        assert hashlib.sha256(file.read_bytes()).hexdigest()==digest
        image = bpy.data.images.load(str(file))
        image.pack()
        image.filepath = '//'+file.name
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes['Principled BSDF']
        bs.inputs['Metallic'].default_value = .25
        bs.inputs['Roughness'].default_value = .47
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        tex.location = (-400,200)
        tree.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        if name==LIGHT:
            tree.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = 1.3
    # Native +Y (the HpFx01 axis) points into the room along -X.
    # This reference keeps all 168 original triangles and the four diffuse maps.
    data = bpy.data.meshes.new('sphere_generator')
    g = report['groups']
    t = np.concatenate([p['faces'] for p in g]).reshape(-1,8)
    data.from_pydata(np.column_stack((-t[:,1],-t[:,2],t[:,0])).tolist(),[],
                     np.arange(len(t)).reshape(-1,3).tolist())
    uv = data.uv_layers.new(name='Native')
    uv.data.foreach_set('uv',np.column_stack((t[:,6],1-t[:,7])).astype('f').ravel())
    names = list(report['textures'])
    for name in names:
        data.materials.append(bpy.data.materials[name])
    indices = [names.index(p['material']) for p in g for face in p['faces']]
    for f,idx in zip(data.polygons,indices):
        f.material_index = idx
    data.update()
    ob = bpy.data.objects.new('sphere_generator · axial reference',data)
    col.objects.link(ob)
    ob.location = CENTER+Vector((500,0,0))
    ob['source'] = 'sphere_core_F/G/K/M'
    ob['HpFx01'] = report['hp']['HpFx01']
    return ob


def camera(col,name,pos,aim,lens):
    name = 'D07 · '+name
    data = bpy.data.cameras.new(name)
    data.clip_start,data.clip_end,data.lens = 1,65000,lens
    ob = bpy.data.objects.new(name,data)
    col.objects.link(ob)
    ob.location = CENTER+Vector(pos)
    ob.rotation_euler = (CENTER+Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob


def reference_shot():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    col = group('Reference')
    generator(col)
    study_light(col,'Key',(-500,350,620),34000000,450,(.94,.97,1.))
    study_light(col,'Fill',(180,-850,100),18500000,530,(.58,.85,1.))
    study_light(col,'Edge',(1050,250,450),50000000,410,(.5,.75,1.))
    world = bpy.data.worlds.new('Studio')
    world.color = (.022,.036,.048)
    scene.world = world
    scene.render.resolution_percentage = 100
    scene.render.resolution_x,scene.render.resolution_y = 1032,810
    scene.cycles.samples = 12
    scene.cycles.use_denoising = True
    for name,pos in [('Emitter',(-719,-1030,368)),('Axis',(-1040,0,0))]:
        scene.camera = camera(col,name,pos,(204,0,0),50)
        scene.render.filepath = str(REF/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    print(gpu)


# d runs from the sun towards the wall. Obelisks run along decreasing d.
# In this frame u and h are the two axes of the emitter's face.
SILVER = 'Pale edge'
AZURE = 'Azure inlay'


def disk(col,name,profile,mat,n=24,relief=0):
    rings = []
    for depth,radius in profile:
        ring = []
        for i in range(n):
            angle = 2*pi*i/n
            r = radius+relief*(i%2)
            ring.append((r*cos(angle),depth,r*sin(angle)))
        rings.append(ring)
    return solid(col,name,rings,mat)


def socket(col):
    disk(col,'Wall anchor',[(2040,827),(1650,869),(1535,941),(1365,952)],BASALT,16,128)
    disk(col,'Rear bevel',[(1550,966),(1480,1008),(1330,1008),(1290,973)],SHELL,16,112)
    disk(col,'Black reveal',[(1330,947),(1140,940)],SHADOW,16,99)
    disk(col,'Stepped rim',[(1240,970),(1185,1012),(1080,1012),(1010,929)],TRIM,16,109)
    disk(col,'Rim facing',[(1103,1014),(1083,1019),(1050,986)],STONE,16,109)
    disk(col,'Socket',[(1070,920),(966,850),(939,788)],BASALT,16,80)
    disk(col,'Bezel',[(947,783),(905,788),(850,735),(811,715)],SHELL,16)
    disk(col,'Inner shadow',[(844,690),(790,675),(775,652)],SHADOW,32)
    disk(col,'Hot band',[(789,622),(764,625),(753,620)],LIGHT,48)
    disk(col,'Shield',[(774,597),(749,589),(722,546),(711,493)],BASALT,48)
    disk(col,'Emitter face',[(716,464),(698,441),(680,234)],TRIM,24)
    disk(col,'Pupil',[(686,254),(664,233),(658,194)],SHADOW,24)
    disk(col,'Iris',[(667,192),(650,186),(637,122)],SHELL,12)
    # Radial ribs on a sealed face. Leave the actual centre clear of the FX.
    for i in range(24):
        a = i*pi/12
        def spoke(r,d,span):
            return [(r*cos(a+b),d+offset,r*sin(a+b))
                    for b,offset in [(-span,0),(-span,34),(span,34),(span,0)]]
        solid(col,'Ray',[spoke(245,666,.028),spoke(431,680,.039),
                         spoke(481,706,.039)],STONE if i%3==0 else SHELL)


def project(x,d,h,turn):
    # Keep the solar disc visible above and below the normal flight plane.
    x += 52
    h += 52
    for i in range(turn):
        x,h = -h,x
    return (x,d,h)


def obelisk(col,turn):
    def beam(name,rows,mat,faces=None):
        rings = []
        for d,inner,outer,cut in rows:
            a,b = inner,outer
            xy = [(a+cut,a),(b-cut,a),(b,a+cut),(b,b-cut),
                  (b-cut,b),(a+cut,b),(a,b-cut),(a,a+cut)]
            rings.append([project(x,d,h,turn) for x,h in xy])
        return solid(col,name,rings,mat,faces)

    beam('Collar',[(1480,228,889,103),(1288,226,892,102),
                   (999,231,814,92),(870,241,773,85)],SHADOW)
    beam('Shoulder',[(1240,212,879,104),(1090,215,883,97),
                     (957,227,819,78),(905,235,807,77)],SHELL)
    beam('Flange',[(1027,223,863,92),(982,220,852,88),(943,222,826,82)],STONE)

    # The long sides taper towards the free end. The inner edge stays almost
    # parallel to the light axis, as in the actual sphere_generator.
    def outside(d):
        return 596+.16*d
    def inside(d):
        return 283-.018*d
    rows = [(d,inside(d),outside(d),c) for d,c in [(1070,61),(660,54),(-835,25),(-1010,20)]]
    beam('Obelisk',rows,SHELL,[STONE,STONE,SHADOW,STONE,SHADOW,STONE,STONE,TRIM])
    beam('End ferrule',[(-909,294,460,26),(-981,299,448,22),
                         (-1010,309,437,20)],STONE)
    beam('Chisel',[(-995,301,434,18),(-1048,317,413,17),
                   (-1100,351,387,9)],TRIM)
    beam('Seal',[(-1091,346,390,10),(-1106,359,379,6)],SILVER)

    # Raised cheek facings, dog-leg armour strips and a blue inset on each
    # outward side. Coordinates follow the same slope as the parent shaft.
    for top in [False,True]:
        def plate(name,path,lo,hi,mat,bevel):
            rings = []
            for lift in [lo,hi]:
                row = []
                for d,h in path:
                    x = outside(d)+lift
                    if top:
                        row.append(project(h,d,x,turn))
                    else:
                        row.append(project(x,d,h,turn))
                if top:
                    row.reverse()
                rings.append(row)
            ob = solid(col,name,rings,mat)
            ob.modifiers[0].width = bevel

        plate('Outer armour',[(-918,329),(896,326),(903,654),
              (-207,516),(-818,435),(-918,404)],-14,13,BASALT,5)
        plate('Bright ridge',[(-936,394),(-728,432),(813,634),(908,632),
              (924,690),(782,688),(-757,460),(-936,412)],-9,24,STONE,4)
        plate('Channel',[(-922,343),(114,398),(398,494),(142,455),
              (-132,424),(-925,380)],9,24,SHADOW,3)
        plate('Blue line',[(-928,356),(-204,403),(130,428),(-742,379),
              (-925,369)],20,29,AZURE,1.8)
        plate('Shoulder backing',[(74,304),(251,371),(624,373),(770,522),
              (996,522),(1010,609),(724,583),(571,435),(217,423)],-22,56,TRIM,6)
        plate('Shoulder rim',[(31,315),(238,408),(575,415),(721,562),
              (954,568),(961,593),(706,591),(561,446),(204,435)],-4,83,STONE,4)
        plate('Return step',[(312,303),(615,312),(771,459),(932,460),
              (938,492),(759,492),(601,350),(367,344)],-9,68,SHELL,5)


def model(col):
    socket(col)
    for turn in range(4):
        obelisk(col,turn)


def setup():
    assert hashlib.sha256(LAB.read_bytes()).hexdigest()==LAB_SHA
    bpy.ops.wm.open_mainfile(filepath=str(LAB))
    blender_workspace.configure('stations')
    scene = bpy.context.scene
    bpy.context.view_layer.objects.active = None
    for ob in scene.objects:
        ob.select_set(False)
        if ob.type=='LIGHT':
            ob.hide_render = ob.data.type=='SUN' or ob.name=='Shield'
            ob.data.energy *= .42
    for col in scene.collection.children:
        if col.name.startswith('Site ·'):
            col.hide_viewport = col.hide_render = False
    old = group('0 · D07 + B17')
    for key in ['sphere_core_d07','sphere_core_box_b17']:
        ob = bpy.data.objects[key]
        bpy.data.collections['Site · Neighbours'].objects.unlink(ob)
        old.objects.link(ob)
    old.hide_render = old.hide_viewport = True

    ref = group('Reference · Sphere laser')
    generator(ref)
    ref.hide_viewport = ref.hide_render = True
    for name,color in [(SILVER,(.48,.61,.65,1)),(AZURE,(.009,.122,.69,1))]:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bs = mat.node_tree.nodes['Principled BSDF']
        bs.inputs['Base Color'].default_value = color
        bs.inputs['Metallic'].default_value = .54
        if name==AZURE:
            bs.inputs['Emission Color'].default_value = color
            bs.inputs['Emission Strength'].default_value = 3.8
    model(group('D · Solar emitter'))
    fx = group('Sun · study')
    emitter(fx)
    bpy.data.lights['Stellar light'].energy = 24800000
    bpy.data.lights['Stellar light'].color = (.15,.58,1.)
    study_light(fx,'Inlet light',(-2210,-1380,1430),100000000,680,(.93,.89,.76))
    study_light(fx,'Upper fillet',(286,-1960,1330),44600000,677,(.57,.82,1.))
    study_light(fx,'Wall wash',(910,2320,2350),91900000,555,(.44,.69,.79))
    study_light(fx,'Core bounce',(408,0,0),4600000,314,(.27,.66,1.))
    study_light(fx,'Lower edge',(280,-600,-1900),25000000,415,(.38,.67,.95))
    tree = bpy.data.materials['Micro-sun · preview'].node_tree
    bs = tree.nodes['Principled BSDF']
    noise = tree.nodes.get('Noise Texture')
    noise.inputs['Scale'].default_value = 5
    noise.inputs['Detail'].default_value = 6.
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = .35
    ramp.color_ramp.elements[0].color = (.002,.032,.17,1)
    ramp.color_ramp.elements[1].position = .65
    ramp.color_ramp.elements[1].color = (.58,.92,1.,1)
    mid = ramp.color_ramp.elements.new(.53)
    mid.color = (.008,.19,.68,1)
    tree.links.new(noise.outputs['Fac'],ramp.inputs[0])
    tree.links.new(ramp.outputs[0],bs.inputs['Emission Color'])
    bs.inputs['Base Color'].default_value = (.001,.006,.02,1)
    tree.nodes.get('Math').inputs[1].default_value = 18
    scene.camera = camera(fx,'ThreeQuarter',(-1730,-3300,360),(305,0,0),35)
    camera(fx,'Front',(-4720,0,0),(60,0,0),50)
    camera(fx,'Lab',(-3170,-2190,-300),(250,0,0),39)
    camera(fx,'Gate',(900,6500,0),(180,0,0),35)
    camera(fx,'Approach',(-685,4970,418),(220,0,0),34)
    camera(fx,'Side',(-138,-3620,163),(297,0,0),32)
    camera(fx,'Room',(-3070,-3150,938),(440,645,-180),22)
    scene['native_sun'] = [-21500,0,2000]
    scene['study'] = 'Use D or 0. Reference is a separate native emitter. Star and light are preview only.'
    scene.render.resolution_x,scene.render.resolution_y = 1440,1000
    scene.render.resolution_percentage = 100
    scene.view_settings.exposure = -.55
    glow = bpy.data.node_groups.new('Sun · camera glow','CompositorNodeTree')
    scene.compositing_node_group = glow
    glow.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    render = glow.nodes.new('CompositorNodeRLayers')
    glare = glow.nodes.new('CompositorNodeGlare')
    glare.inputs['Type'].default_value = 'Fog Glow'
    glare.inputs['Threshold'].default_value = 1.3
    glare.inputs['Size'].default_value = .61
    output = glow.nodes.new('NodeGroupOutput')
    glow.links.new(render.outputs['Image'],glare.inputs['Image'])
    glow.links.new(glare.outputs['Image'],output.inputs['Image'])
    scene.cycles.samples = 20
    scene.cycles.max_bounces = 3
    scene.cycles.use_denoising = True
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                view = area.spaces.active.region_3d
                view.view_location = CENTER
                view.view_distance = 4050
                view.view_rotation = scene.camera.rotation_euler.to_quaternion()
    return scene


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if args==['reference']:
        reference_shot()
        return
    if not BLEND.exists():
        scene = setup()
        blender_workspace.configure_cycles_gpu(scene)
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND))
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    variants = {'D':bpy.data.collections['D · Solar emitter'],'0':bpy.data.collections['0 · D07 + B17']}
    assert not variants['D'].hide_render and variants['0'].hide_render
    assert (bpy.data.objects['HpFx02 · luminous proxy'].location-CENTER).length < .01
    report = {}
    for key,col in variants.items():
        report[key] = {}
        for ob in col.objects:
            assert ob.type=='MESH' and ob.data.uv_layers.active
            assert ob.parent is None and not ob.constraints
            points = [ob.matrix_basis@v.co for v in ob.data.vertices]
            report[key][ob.name] = [[round(p.x-24750,3),round(p.z,3),round(-p.y,3)] for p in points]
            if key=='D':
                assert all(m.name in (STONE,BASALT,SHADOW,SHELL,TRIM,SILVER,LIGHT,AZURE) for m in ob.data.materials)
                assert ob.data.polygons and ob.data.vertices
    print('Verified',[(k,len(v)) for k,v in report.items()],gpu,flush=True)
    (OUT/'geometry.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf8')
    for key in args:
        code,view = key.split('_')
        for k,col in variants.items():
            col.hide_viewport = col.hide_render = k!=code
        scene.camera = bpy.data.objects['D07 · '+view]
        assert scene.camera.type=='CAMERA'
        scene.render.filepath = str(OUT/'review'/('v3_'+key+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    main()
