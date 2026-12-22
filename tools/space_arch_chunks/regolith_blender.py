"""Space Arch 1A. Transfer the study's object-space colour to game UVs."""
import hashlib
import json
from pathlib import Path
import secrets
import sys

import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('space_arch_chunks')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import ku_tgk_study as study
from ku_tgk_study import cliff, digest, fingerprint, IRON

OUT = study.OUT.parent/'f_regolith'
WORK = OUT/'arch_ast1_game.blend'
SLOTS = {0:'breccia',1:'regolith',3:'crown'}
SIZE = 2048
STUDY_SHA = '4caee5fb1c276bcd75c39ba8e9f39493296fe6566e6f99d4b2bd41922c401149'


def open_scene(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    gpu = blender_workspace.configure_cycles_gpu(scene)
    objects = [bpy.data.objects[cliff.NAME+'_LOD'+str(i)] for i in range(4)]
    signatures = json.loads((study.OUT/'study.json').read_text())['meshes']
    for ob in objects:
        assert not ob.modifiers and not ob.animation_data
        assert np.array_equal(np.array(ob.matrix_world),np.eye(4))
        me = ob.data
        index = me.uv_layers.active_index
        me.uv_layers.active = me.uv_layers['Ku Tgk']
        assert fingerprint(me)==signatures[me.name]
        me.uv_layers.active_index = index
        assert me.materials[2].name==IRON
    return scene,objects,gpu


def atlas_mesh(objects,slot):
    # Each family has one page, with successively smaller islands for distant LODs.
    # Work in the same local metres as the study, retaining its original sampling UVs.
    vertices = []
    faces = []
    normals = []
    original = []
    layout = []
    for ob,weight in zip(objects,(1.,.50,.26,.15)):
        me = ob.data
        first = len(vertices)
        vertices.extend(v.co[:] for v in me.vertices)
        uv = me.uv_layers['Ku Tgk'].data
        split = me.corner_normals
        for p in me.polygons:
            if p.material_index!=slot:
                continue
            faces.append([first+i for i in p.vertices])
            # Use the same dominant-axis charts as Ku Tgk. Split opposite
            # projections at a fold before packing, avoiding mirrored overlaps.
            axis = max(range(3),key=lambda a:abs(p.normal[a]))
            side = 2*axis + int(p.normal[axis]<0)
            for i in p.loop_indices:
                u,v = uv[i].uv
                original.append((u,v))
                normals.append(split[i].vector[:])
                layout.append((u*weight+side*16,v*weight))

    mesh = bpy.data.meshes.new(SLOTS[slot])
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    mesh.normals_split_custom_set(normals)
    src = mesh.uv_layers.new(name='Source',do_init=False)
    src.data.foreach_set('uv',np.asarray(original,'f').ravel())
    atlas = mesh.uv_layers.new(name='Atlas',do_init=False)
    atlas.data.foreach_set('uv',np.asarray(layout,'f').ravel())
    mesh.uv_layers.active = atlas
    atlas.active_render = True
    ob = bpy.data.objects.new(mesh.name,mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    separate = set()
    for attempt in range(5):
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.pack_islands(rotate=True,rotate_method='ANY',margin_method='FRACTION',
                                margin=4/SIZE,shape_method='AABB')
        bpy.ops.object.mode_set(mode='OBJECT')
        conflicts = []
        report = cliff.uv_check(mesh,conflicts)
        print(ob.name,report,flush=True)
        if not conflicts:
            report['separated'] = len(separate)
            return ob,report
        # A long return can overlap its own chart around the rift.
        # Detach those triangles only. Restart from the metre-based UVs.
        separate.update(conflicts)
        coords = np.array(layout).reshape(-1,3,2)
        for i,face in enumerate(sorted(separate)):
            coords[face] -= coords[face].mean(axis=0)
            coords[face] += (i%10,30+i//10)
        mesh.uv_layers.active.data.foreach_set('uv',coords.astype('f').ravel())
    raise ValueError('Overlapping UVs in '+ob.name)


def bake_colour(scene,ob,source,name):
    mat = source.copy()
    ob.data.materials.append(mat)
    tree = mat.node_tree
    link = tree.links.new
    coord = next(n for n in tree.nodes if n.type=='TEX_COORD')
    source_uv = tree.nodes.new('ShaderNodeUVMap')
    source_uv.uv_map = 'Source'
    for old in list(coord.outputs['UV'].links):
        link(source_uv.outputs[0],old.to_socket)
    # Emission here captures only the shader's colour input, with no sun,
    # shadows, specular or bump baked into the diffuse texture.
    shader = tree.nodes['Principled BSDF']
    emission = tree.nodes.new('ShaderNodeEmission')
    link(shader.inputs['Base Color'].links[0].from_socket,emission.inputs['Color'])
    link(emission.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
    image = bpy.data.images.new(name,SIZE,SIZE,alpha=False)
    target = tree.nodes.new('ShaderNodeTexImage')
    target.image = image
    tree.nodes.active = target
    scene.cycles.samples = 2
    result = bpy.ops.object.bake(type='EMIT',margin=48,margin_type='EXTEND',use_clear=True,
                                 use_selected_to_active=False,uv_layer='Atlas')
    assert result=={'FINISHED'}
    image.filepath_raw = str(OUT/(name+'.png'))
    image.file_format = 'PNG'
    image.save()


def bake():
    assert digest(study.WORK)==STUDY_SHA
    assert not (OUT/'bake.json').exists()
    OUT.mkdir(exist_ok=True)
    scene,objects,gpu = open_scene(study.WORK)
    for name,check in study.HASHES.items():
        assert hashlib.sha256(bpy.data.images[name].packed_file.data).hexdigest()==check
    for ob in objects:
        ob.hide_render = True
        ob.hide_set(True)
    pages = []
    layouts = {}
    for slot,name in SLOTS.items():
        ob,row = atlas_mesh(objects,slot)
        lay = np.empty(len(ob.data.loops)*2,'f')
        ob.data.uv_layers.active.data.foreach_get('uv',lay)
        layouts[name] = lay.reshape(-1,3,2)
        bake_colour(scene,ob,objects[0].data.materials[slot],name)
        row.update(name=name,slot=slot,png=digest(OUT/(name+'.png')))
        pages.append(row)
        bpy.data.objects.remove(ob,do_unlink=True)
    np.savez_compressed(OUT/'layouts.npz',**layouts)
    report = dict(source=STUDY_SHA,gpu=gpu,pages=pages,layouts=digest(OUT/'layouts.npz'),
                  salt=secrets.token_hex(6),size=SIZE)
    (OUT/'bake.json').write_text(json.dumps(report,indent=2))


def game_material(name,identity):
    mat = bpy.data.materials.new(identity)
    tree = mat.node_tree
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(OUT/(name+'_upload.dds')))
    assert list(tex.image.size)==[SIZE,SIZE]
    tex.image.name = identity+'.tga'
    tex.image.pack()
    tex.location = -470,340
    shader = tree.nodes['Principled BSDF']
    shader.inputs['Roughness'].default_value = .88
    tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    return mat


def assemble(report,names):
    assert digest(study.WORK)==report['source']==STUDY_SHA
    assert digest(OUT/'layouts.npz')==report['layouts']
    assert not WORK.exists()
    scene,objects,gpu = open_scene(study.WORK)
    layouts = np.load(OUT/'layouts.npz')
    scene.name = 'Space Arch 1A • F + regolith'
    scene.render.filepath = '//angle.png'
    for ob in objects:
        me = ob.data
        uv = me.uv_layers.new(name='Game',do_init=True)
        me.uv_layers.active = uv
        uv.active_render = True
    for slot,name in SLOTS.items():
        mat = game_material(name,names[slot])
        values = layouts[name]
        start = 0
        for ob in objects:
            me = ob.data
            me.materials[slot] = mat
            target = me.uv_layers['Game'].data
            for face in me.polygons:
                if face.material_index==slot:
                    for idx,coord in zip(face.loop_indices,values[start]):
                        target[idx].uv = coord
                    start += 1
        assert start==len(values)
    cliff.choose_lod(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


def check(names):
    scene,objects,gpu = open_scene(WORK)
    previous = np.load(study.OUT/'verified.npz')
    packed = json.loads((OUT/'compression.json').read_text())
    data = {}
    for i,ob in enumerate(objects):
        me = ob.data
        assert not bpy.data.libraries and ob.hide_get()==ob.hide_render==(i>0)
        assert [m.name for m in me.materials]==names
        uv = me.uv_layers.active
        assert uv.name=='Game' and uv.active_render
        for slot,name in SLOTS.items():
            tex = next(n for n in me.materials[slot].node_tree.nodes if n.type=='TEX_IMAGE')
            assert tex.image.name==names[slot]+'.tga'
            expected = packed[name]['_upload']['sha256']
            assert hashlib.sha256(tex.image.packed_file.data).hexdigest()==expected
        values = np.array([(*me.vertices[l.vertex_index].co,*me.corner_normals[l.index].vector,
                            *uv.data[l.index].uv) for l in me.loops],dtype='<f4')
        game = values[:,[0,2,1,3,5,4,6,7]]
        game[:,[2,5]] *= -1
        game[:,7] = 1-game[:,7]
        mesh = game.reshape(-1,3,8)
        faces = np.array([p.material_index for p in me.polygons])
        old = previous['mesh'+str(i)]
        assert np.array_equal(faces,previous['mat'+str(i)])
        assert np.array_equal(mesh[:,:,:6],old[:,:,:6])
        assert np.array_equal(mesh[faces==2],old[faces==2])
        data['mesh'+str(i)] = mesh
        data['mat'+str(i)] = faces
    data['source'] = digest(WORK)
    data['names'] = names
    np.savez_compressed(OUT/'verified.npz',**data)
    print(names,data['source'],flush=True)
    return scene


def render(scene):
    scene.render.use_persistent_data = True
    for level,view,frame,name in [(0,'angle',41,'angle'),(0,'angle',110,'light'),
            (0,'back',41,'back'),(1,'angle',41,'lod1'),(2,'angle',41,'lod2'),(3,'angle',41,'lod3')]:
        cliff.choose_lod(level)
        scene.frame_set(frame)
        cliff.base.set_view(scene,view)
        scene.render.resolution_percentage = 100 if level==0 else 68
        scene.cycles.samples = 16 if level==0 else 10
        scene.render.filepath = str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if args==['bake']:
        bake()
    elif args and args[0] in ('make','verify'):
        report = json.loads((OUT/'bake.json').read_text())
        names = [IRON]*4
        for slot,name in SLOTS.items():
            names[slot] = 'a1_'+name+'_'+report['salt']
        if 'make' in args:
            assemble(report,names)
        scene = check(names)
        if 'render' in args:
            render(scene)
    else:
        raise SystemExit('Specify bake, make or verify and optional render')

