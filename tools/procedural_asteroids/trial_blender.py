"""Reduce the sculpted solids and keep an editable comparison scene for review."""
from pathlib import Path
import sys
import json
import numpy as np
import bpy
import bmesh
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('physics')
OUT = Path(__file__).resolve().parents[2]/'out/physics/retail_asteroid_fields/redesign/trials'
if '--revision2' in sys.argv:
    OUT = OUT/'revision_02'
if '--fields' in sys.argv:
    OUT = OUT.parent/'fields'
if '--sharp' in sys.argv:
    OUT = OUT/'sharp/revision_02'
if '--retail-badlands' in sys.argv:
    assert '--fields' in sys.argv and '--sharp' not in sys.argv
    OUT = OUT/'retail_badlands'
WORK = OUT/'work'


def inspect(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_contiguous for e in bm.edges)
    assert all(v.is_manifold for v in bm.verts)
    euler = len(bm.verts)-len(bm.edges)+len(bm.faces)
    assert bm.calc_volume(signed=True)>0
    tree = BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()
    hits = [(a,b) for a,b in tree.overlap(tree)
            if a<b and set(bm.faces[a].verts).isdisjoint(bm.faces[b].verts)]
    bm.free()
    return euler,hits


def reduce(files):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for path in files:
        data = np.load(path)
        key = path.stem
        master = bpy.data.meshes.new(key)
        master.from_pydata(data['points'].tolist(),[],data['quads'].tolist())
        obj = bpy.data.objects.new(key,master)
        bpy.context.scene.collection.objects.link(obj)
        mod = obj.modifiers.new('Shape error','DECIMATE')
        mod.use_collapse_triangulate = True
        limit = int(data['target'])
        for count in range(limit,limit-90,-4):
            mod.ratio = (count+.5)/(2*len(master.polygons))
            evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            euler,hits = inspect(mesh)
            if not hits and len(mesh.polygons)<=limit:
                break
            evaluated.to_mesh_clear()
        print('REDUCTION',key,len(mesh.polygons),'Euler',euler,'overlaps',len(hits),flush=True)
        assert euler==2 and not hits
        np.savez(WORK/(key+'_low.npz'),points=np.array([v.co[:] for v in mesh.vertices]),
                 faces=np.array([list(f.vertices) for f in mesh.polygons]))
        evaluated.to_mesh_clear()
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(master)


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('physics')
    scene = bpy.context.scene
    scene.unit_settings.system='METRIC'
    models = json.loads((WORK/'editor.json').read_text(encoding='utf-8'))
    families = list(dict.fromkeys(m['key'].rsplit('_',1)[0] for m in models))
    collections = {}
    if '--fields' in sys.argv:
        for name in families:
            collection = bpy.data.collections.new(name)
            scene.collection.children.link(collection)
            collections[name] = collection
    for i,rec in enumerate(models):
        data = np.load(WORK/(rec['key']+'_native.npz'))
        mesh = bpy.data.meshes.new(rec['vms'])
        mesh.from_pydata(data['points'].tolist(),[],data['faces'].tolist())
        obj = bpy.data.objects.new(rec['key'],mesh)
        if '--fields' in sys.argv:
            family = rec['key'].rsplit('_',1)[0]
            collections[family].objects.link(obj)
            row = families.index(family)
            col = sum(m['key'].rsplit('_',1)[0]==family for m in models[:i])
            obj.location = (680*(row//6)+[-300,-220,-119,19,214][col]-680,0,490-196*(row%6))
            if family in ('ice_spike','badlands'):
                obj.location.x = -226+220*col+680*(row//6)-680
            if family=='badlands':
                obj.location.z -= 104
            if family=='pumice':
                obj.location.x = -455
            if '--sharp' in sys.argv or '--retail-badlands' in sys.argv:
                if family=='badlands':
                    obj.location = (-245+230*col,0,-103)
                else:
                    obj.location = ([-308,-259,-177,-40,190][col],0,123)
        else:
            scene.collection.objects.link(obj)
            obj.location = ((i-1)*86,0,0) if len(models)==3 else ((i%4-1.5)*93,0,(.5-i//4)*102)
        obj['art'] = rec['art']
        obj['VMeshData'] = rec['vms']
        obj['shader'] = rec['style']
        for k in ('uv0','uv1'):
            if k not in data:
                continue
            uv = mesh.uv_layers.new(name=k)
            uv.data.foreach_set('uv',data[k].astype('f').ravel())
        color = mesh.color_attributes.new(name='Surface',type='FLOAT_COLOR',domain='CORNER')
        color.data.foreach_set('color',data['color'].astype('f').ravel())
        mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),dtype=bool))
        mesh.normals_split_custom_set(data['normals'].tolist())
        mat = bpy.data.materials.new(rec['mat'])
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(WORK/rec['texture']))
        tex.image.pack()
        tex.location=(-510,310)
        shader = mat.node_tree.nodes.get('Principled BSDF')
        mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        obj.data.materials.append(mat)
        mesh.update()
        result = inspect(mesh)
        assert result==(2,[]),(rec['key'],result)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active.region_3d
            view.view_distance=226 if len(models)==3 else 315
            if '--fields' in sys.argv:
                view.view_distance=2470
                view.view_location=(0,0,-90)
                area.spaces.active.clip_end=10000
                if '--sharp' in sys.argv or '--retail-badlands' in sys.argv:
                    view.view_distance=960
                    view.view_location=(0,0,0)
            view.view_rotation=(.70710678,.70710678,0,0)
            view.view_perspective='ORTHO'
    target = OUT/'asteroids.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target))
    assert len(bpy.context.scene.objects)==len(models)
    for o in bpy.context.scene.objects:
        channels = 2
        if '--retail-badlands' in sys.argv:
            channels = 2 if o.name=='badlands_large' else 1
            with np.load(WORK/(o.name+'_native.npz')) as data:
                normals = np.array([n.vector[:] for n in o.data.corner_normals])
                assert np.allclose(normals,data['normals'],atol=2.e-4)
                for i,layer in enumerate(o.data.uv_layers):
                    assert np.array_equal([p.uv[:] for p in layer.data],data['uv'+str(i)].astype('f'))
        assert len(o.data.uv_layers)==channels and o.data.color_attributes.get('Surface')
        assert inspect(o.data)==(2,[])
        print('REOPEN',o.name,len(o.data.polygons))


if __name__=='__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--revision2' in args:
        args.remove('--revision2')
    if '--fields' in args:
        args.remove('--fields')
    if '--sharp' in args:
        args.remove('--sharp')
    if '--retail-badlands' in args:
        args.remove('--retail-badlands')
        assert args==['scene']
    if args==['scene']:
        scene()
    else:
        files = [WORK/(key+'.npz') for key in args] if args else sorted(p for p in WORK.glob('*.npz') if not p.stem.endswith(('_low','_native')))
        reduce(files)
