"""Layered Arch rocks. Use the existing F + regolith Cycles authoring setup."""
import hashlib
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import regolith_blender as bake
from regolith_blender import digest, study, IRON

OUT = Path(__file__).resolve().parents[2]/'out/space_arch_chunks/series/sill'
WORK = OUT/'rocks.blend'
META = json.loads((OUT/'sources.json').read_text())
assert digest(OUT/'beds.npz')==META['beds']
DATA = np.load(OUT/'beds.npz')


def inspect():
    for key,counts in META['counts'].items():
        for i in range(len(counts)):
            stem = key+str(i)
            p,f = DATA[stem+'_p'],DATA[stem+'_f']
            bvh = BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
            errors = [(i,j) for i,j in bvh.overlap(bvh) if i<j and not set(f[i]).intersection(f[j])]
            if errors:
                print(stem,len(errors),errors[:4],flush=True)


def make_rock(key,i,mats):
    stem = key+str(i)
    p,f,slots = DATA[stem+'_p'],DATA[stem+'_f'],DATA[stem+'_s']
    me = bpy.data.meshes.new(stem)
    me.from_pydata(p.tolist(),[],f.tolist())
    me.update()
    assert not me.validate() and len(me.polygons)==len(f)
    for mat in mats:
        me.materials.append(mat)
    me.polygons.foreach_set('material_index',slots)
    uv = me.uv_layers.new(name='Ku Tgk',do_init=False)
    me.uv_layers.active = uv
    uv.active_render = True
    extent = max(np.ptp(p,axis=0))
    scale = 1.15 if key=='spur' else np.clip(extent/4650,.135,1.3)
    coords = p[f].astype(float)
    normals = np.cross(coords[:,1]-coords[:,0],coords[:,2]-coords[:,0])
    axis = np.argmax(abs(normals),axis=1)
    sizes = np.array([515.,335.,640.,725.])[slots]*scale
    u = np.where((axis==0)[:,None],coords[:,:,1],coords[:,:,0])/sizes[:,None]+2.348
    v = np.where((axis==2)[:,None],coords[:,:,1],coords[:,:,2])/sizes[:,None]-3.886
    uv.data.foreach_set('uv',np.stack([u,v],axis=2).astype('f').ravel())
    ob = bpy.data.objects.new('Arch '+key+' LOD'+str(i),me)
    bpy.context.scene.collection.objects.link(ob)
    ob['Scale factor'] = float(scale)
    ob.hide_render = True
    ob.hide_set(True)
    return ob


def pages(keys):
    scene,originals,gpu = bake.open_scene(study.WORK)
    assert digest(study.WORK)==bake.STUDY_SHA
    for ob in originals:
        ob.hide_render = True
        ob.hide_set(True)
    for key in keys:
        folder = OUT/key
        folder.mkdir(exist_ok=True)
        if (folder/'pages.json').exists():
            assert json.loads((folder/'pages.json').read_text())['geometry']==META['beds']
            continue
        bake.OUT = folder
        bake.SIZE = 2048 if key in ['arch','palace','1b'] else 1024
        mats = [m.copy() for m in originals[0].data.materials]
        objects = [make_rock(key,i,mats) for i in range(len(META['counts'][key]))]
        data = {}
        report = dict(geometry=META['beds'],source=bake.STUDY_SHA,gpu=gpu,size=bake.SIZE,pages={})
        for slot,name in bake.SLOTS.items():
            mat = mats[slot]
            factor = objects[0]['Scale factor']
            for node in mat.node_tree.nodes:
                if node.type=='VECT_MATH' and node.operation=='SCALE' and node.inputs['Scale'].default_value<.01:
                    node.inputs['Scale'].default_value /= factor
            ob,row = bake.atlas_mesh(objects,slot)
            uv = np.empty(len(ob.data.loops)*2,'f')
            ob.data.uv_layers.active.data.foreach_get('uv',uv)
            data[name] = uv.reshape(-1,3,2)
            bake.bake_colour(scene,ob,mat,name)
            row.update(slot=slot,sha256=digest(folder/(name+'.png')))
            report['pages'][name] = row
            bpy.data.objects.remove(ob,do_unlink=True)
        np.savez_compressed(folder/'layouts.npz',**data)
        report['layout'] = digest(folder/'layouts.npz')
        (folder/'pages.json').write_text(json.dumps(report,indent=2))
        print('Baked',key,flush=True)
        for ob in objects:
            bpy.data.objects.remove(ob,do_unlink=True)


def choose(key,level=0):
    for ob in bpy.context.scene.objects:
        if ob.type=='MESH':
            visible = ob.get('body')==key and ob.get('level',level)==level
            ob.hide_set(not visible)
            ob.hide_render = not visible


def aim(scene,key,side='front'):
    p = DATA[key+'0_p']
    camera = scene.camera
    center = Vector((p.max(0)+p.min(0))*.5)
    extent = max(np.ptp(p,axis=0))
    direction = (.46,-1.,.34)
    if side=='back':
        direction = (-.59,1.,.26)
    if side in ['socket','ridge']:
        center = Vector((667.,0.,310.))
        extent = 780
        direction = (-.86,-1.,.71)
        if side=='ridge':
            direction = (-.55,.22,1.)
    camera.location = center+Vector(direction).normalized()*extent*2.7
    camera.rotation_euler = (center-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale = float(extent)*1.62


def lighting(scene):
    scene.world = bpy.data.worlds.new('Low fill')
    scene.world.color = (.19,.23,.31)
    scene.world.use_nodes = True
    tree = scene.world.node_tree
    bg = tree.nodes.get('Background')
    bg.inputs[0].default_value = (.20,.25,.35,1)
    bg.inputs[1].default_value = .58
    path = tree.nodes.new('ShaderNodeLightPath')
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value = (.20,.25,.35,1)
    mix.inputs[2].default_value = (.012,.021,.036,1)
    tree.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    tree.links.new(mix.outputs[0],bg.inputs[0])
    for name,direction,power,colour in [('Sun',(-1,-.61,.64),5.2,(1,.9,.82)),
                                          ('Rim',(.57,1,.35),2.6,(.75,.87,1))]:
        lamp = bpy.data.lights.new(name,'SUN')
        lamp.energy = power
        lamp.angle = .055
        lamp.color = colour
        ob = bpy.data.objects.new(name,lamp)
        ob.rotation_euler = Vector(direction).to_track_quat('Z','Y').to_euler()
        scene.collection.objects.link(ob)
    cam = bpy.data.cameras.new('Survey')
    cam.clip_end = 100000.
    cam.type = 'ORTHO'
    scene.camera = bpy.data.objects.new('Survey',cam)
    scene.collection.objects.link(scene.camera)
    scene.render.engine = 'CYCLES'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 840
    scene.render.image_settings.file_format = 'PNG'
    scene.cycles.samples = 10
    scene.cycles.max_bounces = 2
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = .38


def assemble():
    assert not WORK.exists()
    scene,originals,gpu = bake.open_scene(study.WORK)
    iron = originals[0].data.materials[2]
    assert iron.name==IRON
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob,do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    scene.name = 'Arch • Tekagi • Palace'
    scene.animation_data_clear()
    if hasattr(scene,'compositing_node_group'):
        scene.compositing_node_group = None
    scene.render.filepath = '//arch.png'
    lighting(scene)
    metalwork = bpy.data.materials.new('Station • reference only')
    metalwork.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value = (.12,.14,.17,1.)
    maps = json.loads((OUT/'maps.json').read_text())
    for key,counts in META['counts'].items():
        body = 'palace' if key=='spur' else key
        if key!='spur':
            collection = bpy.data.collections.new(key.upper())
            scene.collection.children.link(collection)
        folder = OUT/key
        report = json.loads((folder/'pages.json').read_text())
        assert digest(folder/'layouts.npz')==report['layout'] and report['geometry']==META['beds']
        layout = np.load(folder/'layouts.npz')
        bake.OUT = folder
        bake.SIZE = report['size']
        mats = [iron]*4
        for slot,name in bake.SLOTS.items():
            label = key+'_'+name
            assert digest(folder/(name+'_upload.dds'))==maps[label]
            mats[slot] = bake.game_material(name,label)
        start = {k:0 for k in bake.SLOTS}
        for i,count in enumerate(counts):
            ob = make_rock(key,i,mats)
            collection.objects.link(ob)
            scene.collection.objects.unlink(ob)
            ob['body'] = body
            ob['level'] = i
            me = ob.data
            uv = me.uv_layers.new(name='Game',do_init=True)
            me.uv_layers.active = uv
            uv.active_render = True
            values = np.empty(len(me.loops)*2,'f')
            uv.data.foreach_get('uv',values)
            values = values.reshape(-1,3,2)
            for slot,name in bake.SLOTS.items():
                selected = DATA[key+str(i)+'_s']==slot
                end = start[slot]+selected.sum()
                values[selected] = layout[name][start[slot]:end]
                start[slot] = end
            uv.data.foreach_set('uv',values.ravel())
            me.update()
        for slot,name in bake.SLOTS.items():
            assert start[slot]==len(layout[name])
        if key in ['arch','palace']:
            pts = DATA[key+'_hardware'].reshape(-1,3)
            me = bpy.data.meshes.new(key+' station reference')
            me.from_pydata(pts.tolist(),[],np.arange(len(pts)).reshape(-1,3).tolist())
            me.materials.append(metalwork)
            hardware = bpy.data.objects.new(me.name,me)
            hardware['body'] = body
            collection.objects.link(hardware)
    bpy.context.view_layer.update()
    choose('arch')
    aim(scene,'arch')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.clip_end = 100000.
            area.spaces.active.region_3d.view_distance = 12500.
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


def verify(render):
    bpy.ops.wm.open_mainfile(filepath=str(WORK),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    data = dict(source=digest(WORK))
    maps = json.loads((OUT/'maps.json').read_text())
    for key,counts in META['counts'].items():
        for i,count in enumerate(counts):
            stem = key+str(i)
            me = bpy.data.objects['Arch '+key+' LOD'+str(i)].data
            for slot,name in bake.SLOTS.items():
                tex = next(n for n in me.materials[slot].node_tree.nodes if n.type=='TEX_IMAGE')
                assert hashlib.sha256(tex.image.packed_file.data).hexdigest()==maps[key+'_'+name]
            assert me.materials[2].name==IRON
            assert me.uv_layers.active.name=='Game'
            uv = me.uv_layers.active
            values = np.array([(*me.vertices[l.vertex_index].co,*me.corner_normals[l.index].vector,
                                *uv.data[l.index].uv) for l in me.loops],dtype='<f4')
            coords = values.reshape(-1,3,8)
            assert np.array_equal(coords[:,:,:3],DATA[stem+'_p'][DATA[stem+'_f']])
            assert np.array_equal([p.material_index for p in me.polygons],DATA[stem+'_s'])
            game = values[:,[0,2,1,3,5,4,6,7]]
            game[:,[2,5]] *= -1
            game[:,7] = 1-game[:,7]
            data[stem] = game.reshape(-1,3,8)
    if (OUT/'verified.npz').exists():
        with np.load(OUT/'verified.npz') as saved:
            assert all(np.array_equal(saved[k],v) for k,v in data.items())
    else:
        np.savez_compressed(OUT/'verified.npz',**data)
    print('Reopened',len(data)-1,'meshes',gpu,flush=True)
    if render=='lods':
        scene.render.use_persistent_data = True
        scene.render.resolution_percentage = 80
        for key,counts in META['counts'].items():
            for i in range(1,len(counts)):
                choose(key,i)
                aim(scene,key)
                scene.render.filepath = str(OUT/key/('lod'+str(i)+'.png'))
                bpy.ops.render.render(write_still=True)
    elif render=='render':
        scene.render.use_persistent_data = True
        for key in META['counts']:
            if key=='spur':
                continue
            for side in ['front','back']+(['socket','ridge'] if key=='palace' else []):
                choose(key)
                aim(scene,key,side)
                scene.render.filepath = str(OUT/key/(side+'.png'))
                bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if args[0]=='test':
        inspect()
    elif args[0]=='bake':
        pages(args[1:] or META['counts'])
    elif args[0] in ('make','verify'):
        if args[0]=='make':
            assemble()
        verify(args[-1])
