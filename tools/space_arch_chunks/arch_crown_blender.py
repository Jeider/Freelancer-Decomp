"""Reopen the packed crown working scene. Blender Z up, game V flipped."""
import hashlib
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('space_arch_chunks')
OUT = Path(__file__).resolve().parents[2]/'out/space_arch_chunks/series/crown'
WORK = OUT/'crowns.blend'
SOURCE = OUT/'editing'
LAYOUT = json.loads((SOURCE/'scene.json').read_text())
DATA = np.load(SOURCE/'corners.npz')
RELEASE = json.loads((OUT/'export.json').read_text())


def packed(path):
    im = bpy.data.images.load(str(path),check_existing=True)
    if not im.packed_file:
        im.pack()
    return im


def material(name,file,rate):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    link = tree.links.new
    bs = tree.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value = .94
    if file is None:
        bs.inputs['Base Color'].default_value = (.16,.2,.24,1.)
        return mat
    uv = tree.nodes.new('ShaderNodeTexCoord')
    uv.location = -1280,260
    base = tree.nodes.new('ShaderNodeTexImage')
    base.location = -850,340
    base.image = packed(SOURCE/file)
    link(uv.outputs['UV'],base.inputs[0])
    result = base
    if rate:
        mat['TileRate'] = rate
        scale = tree.nodes.new('ShaderNodeVectorMath')
        scale.operation = 'SCALE'
        scale.inputs['Scale'].default_value = rate
        scale.location = -1080,-60
        link(uv.outputs['UV'],scale.inputs[0])
        dm = tree.nodes.new('ShaderNodeTexImage')
        dm.location = -850,-60
        dm.image = packed(OUT/'strata.dds')
        dm.image.colorspace_settings.name = 'Non-Color'
        link(scale.outputs[0],dm.inputs[0])
        gain = tree.nodes.new('ShaderNodeVectorMath')
        gain.location = -540,-60
        gain.operation = 'SCALE'
        gain.inputs['Scale'].default_value = 2.
        link(dm.outputs[0],gain.inputs[0])
        result = tree.nodes.new('ShaderNodeVectorMath')
        result.location = -350,260
        result.operation = 'MULTIPLY'
        link(base.outputs[0],result.inputs[0])
        link(gain.outputs[0],result.inputs[1])
    link(result.outputs[0],bs.inputs['Base Color'])
    return mat


def corners(stem):
    v = np.vstack([DATA[stem+str(i)] for i in range(len(LAYOUT[stem]))]).reshape(-1,8)
    b = v[:,[0,2,1,3,5,4,6,7]]
    b[:,[1,4]] *= -1
    b[:,7] = 1-b[:,7]
    return b


def assemble():
    assert not WORK.exists()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('space_arch_chunks')
    scene = bpy.context.scene
    scene.name = 'Arch • Crowns • DetailMap'
    bodies = {}
    for stem,items in LAYOUT.items():
        key,level,kind = stem.split('_')
        if key not in bodies:
            bodies[key] = bpy.data.collections.new(key.upper())
            scene.collection.children.link(bodies[key])
        v = corners(stem)
        p,f = np.unique(v[:,:3],axis=0,return_inverse=True)
        me = bpy.data.meshes.new(stem)
        me.from_pydata(p.tolist(),[],f.reshape(-1,3).tolist())
        me.update()
        assert len(me.loops)==len(v)
        slots = []
        for i,item in enumerate(items):
            me.materials.append(material(*item))
            slots.extend([i]*len(DATA[stem+str(i)]))
        me.polygons.foreach_set('material_index',np.array(slots,'i'))
        uv = me.uv_layers.new(name='Game',do_init=False)
        uv.data.foreach_set('uv',v[:,6:].ravel())
        me.polygons.foreach_set('use_smooth',np.ones(len(slots),bool))
        me.normals_split_custom_set(v[:,3:6].tolist())
        ob = bpy.data.objects.new(stem,me)
        bodies[key].objects.link(ob)
        ob['model'] = RELEASE[key]['file']
        ob['sha256'] = RELEASE[key]['after']
        ob['level'] = int(level)
        ob['hardware_reference'] = kind=='hardware'
        ob.hide_render = key!='arch' or level!='0'
        ob.hide_set(ob.hide_render)
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.clip_end = 200000.
            area.spaces.active.region_3d.view_distance = 12200.
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


def verify():
    bpy.ops.wm.open_mainfile(filepath=str(WORK),load_ui=False)
    blender_workspace.configure('space_arch_chunks')
    report = {}
    for stem,items in LAYOUT.items():
        ob = bpy.data.objects[stem]
        me = ob.data
        v = corners(stem)
        assert ob['sha256']==RELEASE[stem.split('_')[0]]['after']
        p = np.array([a.co[:] for a in me.vertices])
        f = np.array([a.vertex_index for a in me.loops]).reshape(-1,3)
        assert np.array_equal(p[f.ravel()],v[:,:3])
        uv = np.empty(len(v)*2,'f')
        me.uv_layers.active.data.foreach_get('uv',uv)
        assert np.array_equal(uv.reshape(-1,2),v[:,6:])
        assert np.array_equal([a.material_index for a in me.polygons],
                              np.repeat(range(len(items)),[len(DATA[stem+str(i)]) for i in range(len(items))]))
        if ob['hardware_reference']:
            continue
        for mat,(name,file,rate) in zip(me.materials,items):
            assert mat.name==name and mat.get('TileRate',0)==rate
            hashes = {hashlib.sha256(n.image.packed_file.data).hexdigest()
                      for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'}
            assert file[:-4] in hashes
            if rate:
                assert hashlib.sha256((OUT/'strata.dds').read_bytes()).hexdigest() in hashes
        normals = np.array([n.vector[:] for n in me.corner_normals])
        dot = np.sum(normals*v[:,3:6],axis=1)
        bvh = BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
        conflicts = [(a,b) for a,b in bvh.overlap(bvh) if a<b and not set(f[a]).intersection(f[b])]
        # The Palace spur beds into the main face. Check both surfaces for
        # self-intersections independently, and report their shared contact.
        contacts = 0
        if stem=='palace_0_rock':
            split = sum(len(DATA[stem+str(i)]) for i in range(4))
            contacts = sum(a<split<=b for a,b in conflicts)
            assert contacts>0
        assert contacts==len(conflicts) and dot.min()>.999
        report[stem] = dict(triangles=len(f),min_dot=float(dot.min()),overlaps=len(conflicts)-contacts,
                            embedded_contacts=contacts)
        print(stem,len(f),float(dot.min()),len(conflicts),flush=True)
    (OUT/'blender.json').write_text(json.dumps(dict(source=hashlib.sha256(WORK.read_bytes()).hexdigest(),
                                          objects=len(LAYOUT),meshes=report),indent=2))


if not WORK.exists():
    assemble()
verify()

