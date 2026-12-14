"""Run through blender_workspace. The editable source and renders stay offline."""
from collections import Counter
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector
import blender_workspace

blender_workspace.configure('ship_design')
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from rh_concept_b_final_blender import mesh_object, groups_from_mesh
import bh_freighter_bhf20_blender as study

BASE = HERE.parents[1] / 'out/ship_design/bh_family/freighter'
OUT = BASE/'bh_pir_freighter/refit_02'
SRC = BASE/'prototypes/bhf20_cmp_03/bh_pir_freighter.blend'
BLEND = OUT/SRC.name
C = Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf8'))


def simplify(item,ratio):
    slots = {}
    for name,t in item['triangles']:
        slots.setdefault(name,[]).append(t)
    entry = dict(groups=[dict(material=n,corners=t) for n,t in slots.items()])
    obj,names = mesh_object(entry,item['label'],position_decimals=7)
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new('Distance','DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    if item['label'].endswith(('dorsal fairing','rolled coaming','intake ramp')):
        # A low geometric error can still erase the whole dark stripe.
        eligible = obj.vertex_groups.new(name='Outside painted rail')
        eligible.add(list(range(len(obj.data.vertices))),1,'REPLACE')
        uv = obj.data.uv_layers.active
        for face in obj.data.polygons:
            if names[face.material_index]!='freighter1D':
                continue
            if all(875<=1024*(1-uv.data[k].uv.y)<=946 for k in face.loop_indices):
                eligible.add(list(face.vertices),0,'REPLACE')
        mod.vertex_group = eligible.name
        mod.vertex_group_factor = 100
    bpy.ops.object.modifier_apply(modifier=mod.name)
    groups = groups_from_mesh(obj.data,names,area_epsilon=1e-10)
    bpy.data.objects.remove(obj,do_unlink=True)
    # Remove the opposed, coincident remnants of collapsed grille blades.
    faces = [[g['material'],tri] for g in groups for tri in g['corners']]
    # A collapsed bevel can spread its thin atlas strip over a large panel.
    # Reproject only those triangles onto a quiet portion of the same sheet.
    for mat,t in faces:
        if mat not in ('freighter1','freighter1D','freighter1B','liberty1_256','elite_256LB'):
            continue
        a = np.array(t)
        p = a[:,:3]
        delta = a[1:]-a[:1]
        gradient = np.linalg.pinv(delta[:,:3])@delta[:,6:]
        high,low = np.linalg.svd(gradient,compute_uv=False)
        if low>.038 and high/low<3.2 and high<.62:
            continue
        normal = np.cross(delta[0,:3],delta[1,:3])
        axis = np.argmax(abs(normal))
        plane = np.delete(p,axis,axis=1)
        center = plane.mean(0)
        if mat=='liberty1_256':
            target = [.32,.58]
            margin = .19
        elif mat=='elite_256LB':
            target = [.5,.755]
            margin = .228
        else:
            target = [.59,.52]
            margin = .215
        uv = (plane-center)/max(7,abs(plane-center).max()/margin)+target
        for v,q in zip(t,uv):
            v[6:] = q.tolist()
    keys = [tuple(sorted(tuple(v[:3]) for v in tri)) for _,tri in faces]
    counts = Counter(keys)
    return dict(item,triangles=[f for f,k in zip(faces,keys) if counts[k]==1])


def lods():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('ship_design')
    result = []
    previous = json.loads((OUT.parent/'refit_01/medium.json').read_text(encoding='utf8'))
    for item in read('geometry.json')['objects']:
        label = item['label']
        if label in ('Aft service hatch','Keel exchanger','port stern stile','starboard stern stile'):
            continue
        # Preserve the paired rails and the narrow gap above the foredeck.
        # Remove the three internal louvres instead of collapsing the rim
        # of the central hatch into the painted bed.
        if label=='Centre intake':
            faces = item['triangles']
            assert len(faces)==180
            result.append(dict(item,triangles=faces[:134]+faces[170:]))
        elif label.endswith(('seat',' brow',' foredeck')):
            result.append(item)
        elif label.endswith('intake ramp'):
            # The entire crest survives in LOD1. Reuse its simplified sides
            # and transfer the pale top without another decimation pass.
            ramp = next(o for o in previous if o['label']==label)
            # A shared position can have two UVs at a panel seam.
            charts = {}
            for i in [0,16,32,48,80,112,128,144,160]:
                for mat,tri in item['triangles'][i:i+2]:
                    assert mat=='liberty1_256'
                    chart = {tuple(np.round(v[:3],5)):v[6:] for v in tri}
                    charts[frozenset(chart)] = chart
            assert len(charts)==18
            for face in ramp['triangles']:
                corners = [tuple(np.round(v[:3],5)) for v in face[1]]
                chart = charts.pop(frozenset(corners),None)
                if chart is None:
                    continue
                face[0] = 'liberty1_256'
                for v,key in zip(face[1],corners):
                    v[6:] = chart[key]
            assert not charts,label
            result.append(ramp)
        elif label.endswith(('dorsal fairing','rolled coaming')):
            result.append(simplify(item,.51))
        elif label in ('LI glazing','LI window frame','Cargo bay','Roof hatch','Cargo body'):
            result.append(simplify(item,.59))
        else:
            result.append(simplify(item,.37))
    (OUT/'medium.json').write_text(json.dumps(result),encoding='utf8')
    print('Medium',sum(len(o['triangles']) for o in result))


def model(item,col,parent):
    label = item['label']
    me = bpy.data.meshes.new(label)
    slots,indices,faces,uv,normals,points = {},[],[],[],[],{}
    for name,t in item['triangles']:
        if name not in slots:
            slots[name] = len(slots)
            me.materials.append(bpy.data.materials[name])
        indices.append(slots[name])
        face = []
        for v in t:
            face.append(points.setdefault(tuple(study.native(v[:3])),len(points)))
            normals.append(study.native(v[3:6]))
            uv.append((v[6],1-v[7]))
        faces.append(face)
    me.from_pydata(list(points),[],faces)
    assert not me.validate(),label
    layer = me.uv_layers.new(name='Native UV')
    for loop,coord in zip(layer.data,uv):
        loop.uv = coord
    for p,k in zip(me.polygons,indices):
        p.material_index = k
        p.use_smooth = True
    me.normals_split_custom_set(normals)
    obj = bpy.data.objects.new(label,me)
    obj.parent = parent
    col.objects.link(obj)
    return obj


def working():
    if BLEND.exists():
        assert (OUT/'scene.json').exists() and study.sha(BLEND)==read('scene.json')['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(SRC),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    scene.frame_set(1)
    data = read('geometry.json')
    hp = read('controls.json')['hardpoints']
    study.OUT = OUT
    for key,info in data['materials'].items():
        old = bpy.data.materials.get(key)
        if old:
            old.name = 'Source '+key
        study.material(key,info)
    for side in ('port','starboard'):
        key = side+'_sidepanel_lod1'
        col = bpy.data.collections.new(key)
        scene.collection.children.link(col)
        part = bpy.data.objects.new(key,None)
        part.parent = scene.objects['Root']
        col.objects.link(part)
        wing = side+'_wing_lod1'
        scene.objects[wing].parent = part
        slider = bpy.data.collections[wing]
        scene.collection.children.unlink(slider)
        col.children.link(slider)
    for ob in list(scene.objects):
        if ob.type=='MESH':
            bpy.data.objects.remove(ob,do_unlink=True)
    for i,level in enumerate([data['objects'],read('medium.json'),read('far.json')]):
        if i:
            col = bpy.data.collections.new('LOD'+str(i))
            scene.collection.children.link(col)
            col.hide_viewport = col.hide_render = True
        for item in level:
            parent = scene.objects[item['owner']]
            model(item,col if i else bpy.data.collections[parent.name],parent)
    for h in hp:
        ob = scene.objects[h['name']]
        if not bpy.data.collections[h['owner']].objects.get(ob.name):
            for old in list(ob.users_collection):
                old.objects.unlink(ob)
            bpy.data.collections[h['owner']].objects.link(ob)
        ob.parent = scene.objects[h['owner']]
        ob.location = study.native(h['values']['Position'])
        rot = Matrix(np.reshape(h['values']['Orientation'],(3,3)))
        ob.rotation_euler = (C @ rot @ C.transposed()).to_euler()
        for field in ('Axis','Min','Max'):
            if field in h['values']:
                ob[field] = h['values'][field]
    for owner,cap in read('caps.json').items():
        for i,level in enumerate(cap['levels']):
            key = 'Damage '+owner+' L'+str(i)
            col = bpy.data.collections.new(key)
            scene.collection.children.link(col)
            col.hide_viewport = col.hide_render = True
            anchor = bpy.data.objects.new(key,None)
            anchor.parent = scene.objects[cap['dp']]
            col.objects.link(anchor)
            for item in level:
                model(item,col,anchor)
    for name in ('manifest.json','controls.json'):
        block = bpy.data.texts['BHF20_'+name]
        block.clear()
        block.write((OUT/name).read_text(encoding='utf8'))
    for key,info in data['materials'].items():
        bpy.data.materials[key].name = info['name']
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    assert blender_workspace.configure_cycles_gpu(scene)==gpu
    meshes = [o for o in scene.objects if o.type=='MESH']
    assert all(o.data.has_custom_normals and o.data.uv_layers.active for o in meshes)
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.users)
    assert {m.name for o in meshes for m in o.data.materials}=={v['name'] for v in data['materials'].values()}
    basis = C.to_4x4()
    motion = json.loads((SRC.parent.parent/'bhf20_cmp_01/motion.json').read_text('utf8'))
    for frame in range(1,242):
        scene.frame_set(frame)
        for owner,poses in motion['transforms'].items():
            transform = basis.transposed() @ scene.objects[owner].matrix_world @ basis
            assert np.allclose(np.array(transform)[:3],poses[frame-1],atol=1.e-6)
    scene.frame_set(1)
    for h in hp:
        ob = scene.objects[h['name']]
        assert ob.parent.name==h['owner']
        assert (ob.location-study.native(h['values']['Position'])).length<1e-5
    info = dict(sha256=study.sha(BLEND),gpu=gpu,reopened=True,meshes=len(meshes),markers=len(hp),frames=241)
    (OUT/'scene.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print(info)


def render():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene = bpy.context.scene
    print(blender_workspace.configure_cycles_gpu(scene))
    owners = list(read('geometry.json')['parts'])
    caps = list(read('caps.json'))
    scene.cycles.samples = 10
    details = {
        'nose': ((0,.84,-1),(0,.3,-6.7),15.5),
        'retracted': ((0,.84,-1),(0,.3,-6.7),15.5),
        'port_rail': ((-.67,.87,-.69),(-1.5,.55,-4.25),13.8),
        'starboard_rail': ((.67,.87,-.69),(1.5,.55,-4.25),13.8),
        'drive': ((-.95,.27,-1),(-3.48,.31,4.7),10.7),
        'under': ((1,-.58,.95),(3.3,-.67,6.52),11.4),
    }
    for name,view,broken,lod in [
            ('top','top',[],0), ('cut','top',[caps[1]],0),
            ('damage','front',[caps[0],caps[2]],0),
            ('folded','front',[caps[0]],0), ('open','aft',[caps[1]],0),
            ('both','belly',caps,0), ('port','aft',[caps[1],caps[3]],0),
            ('flight','front',[],0),('aft','aft',[],0),
            ('nose','front',[],0),('retracted','front',[],0),
            ('port_rail','front',[],0),('starboard_rail','front',[],0),
            ('drive','front',[],0),('under','front',[],0),
            ('medium','front',[],1),('far','front',[],2)]:
        if 'quick' in sys.argv and name not in ('flight','top','nose','medium'):
            continue
        scene.frame_set({'folded':49,'retracted':49,'open':169}.get(name,1))
        hidden = broken
        for owner in owners:
            bpy.data.collections[owner].hide_render = lod>0 or owner in hidden
        for i in [1,2]:
            bpy.data.collections['LOD'+str(i)].hide_render = lod!=i
        for owner in caps:
            bpy.data.collections['Damage '+owner+' L0'].hide_render = owner not in broken
        scene.camera = scene.objects[view]
        if name in details:
            direction,focus,width = details[name]
            camera = scene.camera.copy()
            camera.data = scene.camera.data.copy()
            scene.collection.objects.link(camera)
            delta = study.native(direction).normalized()
            camera.location = study.native(focus)+delta*44
            camera.rotation_euler = (-delta).to_track_quat('-Z','Y').to_euler()
            camera.data.ortho_scale = width
            scene.camera = camera
        if view=='top':
            scene.camera.rotation_euler = (0,0,0)
            scene.camera.location.x = scene.camera.location.y = 0
        scene.render.resolution_x,scene.render.resolution_y = next((w,h) for k,d,w,h in study.VIEWS if k==view)
        scene.render.filepath = str(OUT/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)


if 'lods' in sys.argv:
    lods()
if 'working' in sys.argv:
    working()
if 'render' in sys.argv:
    render()
