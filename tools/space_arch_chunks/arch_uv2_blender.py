"""Edit a copy of the packed Crown scene and verify the saved UV layers."""
import hashlib
import json
from pathlib import Path
import bpy
import numpy as np
import blender_workspace

blender_workspace.configure('space_arch_chunks')
OUT = Path(__file__).resolve().parents[2]/'out/space_arch_chunks/series/uv2'
SOURCE = OUT.parent/'crown/crowns.blend'
WORK = OUT/'arch_uv2.blend'
RELEASE = json.loads((OUT/'export.json').read_text())
OLD = json.loads((SOURCE.parent/'installation.json').read_text())
CHANNELS = np.load(OUT/'channels.npz')


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def signature(me):
    h = hashlib.sha256()
    for data,prop,n,dtype in [(me.vertices,'co',3,'f'),(me.loops,'vertex_index',1,'i'),
                             (me.polygons,'material_index',1,'i'),(me.corner_normals,'vector',3,'f'),
                             (me.uv_layers['Game'].data,'uv',2,'f')]:
        v = np.empty(n*len(data),dtype)
        data.foreach_get(prop,v)
        h.update(v.tobytes())
    return h.hexdigest()


def grain(stem):
    coords = CHANNELS[stem].reshape(-1,2).copy()
    coords[:,1] = 1.-coords[:,1]
    return coords.ravel()


def bind(mat):
    tree = mat.node_tree
    for tex in list(tree.nodes):
        if tex.type!='TEX_IMAGE':
            continue
        uv = tree.nodes.new('ShaderNodeUVMap')
        old = tex.inputs[0].links[0].from_node
        uv.location = -1120,tex.location.y
        if old.type=='VECT_MATH':
            assert old.operation=='SCALE' and 'TileRate' in mat
            tree.nodes.remove(old)
            del mat['TileRate']
            uv.uv_map = 'Grain'
        else:
            assert old.bl_idname=='ShaderNodeTexCoord', (old.type,old.bl_idname)
            uv.uv_map = 'Game'
        tree.links.new(uv.outputs[0],tex.inputs[0])
    for n in list(tree.nodes):
        if n.bl_idname=='ShaderNodeTexCoord' and not any(o.is_linked for o in n.outputs):
            tree.nodes.remove(n)


def prepare():
    names = {old:new for row in RELEASE.values() for old,new in row['materials'].items()}
    assert len(names)==sum(len(row['materials']) for row in RELEASE.values())
    for mat in list(bpy.data.materials):
        if mat.name in names:
            mat.name = names[mat.name]
        if mat.node_tree:
            bind(mat)
    bpy.context.scene.name = 'Arch • UV2'
    for ob in bpy.data.objects:
        key = ob.name.split('_')[0]
        assert ob['sha256']==RELEASE[key]['before']
        ob['sha256'] = RELEASE[key]['after']
        ob.hide_set(ob.hide_render)
        if ob['hardware_reference']:
            continue
        layers = ob.data.uv_layers
        layer = layers.new(name='Grain',do_init=False)
        layer.data.foreach_set('uv',grain(ob.name))
        layers.active = layers['Game']
        layers.active.active_render = True
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(WORK),compress=True)


assert sha(SOURCE.read_bytes())==OLD['blend']
bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False)
blender_workspace.configure('space_arch_chunks')
source = {ob.name:signature(ob.data) for ob in bpy.data.objects}
textures = {im.name:sha(im.packed_file.data) for im in bpy.data.images if im.packed_file}
if not WORK.exists():
    prepare()
bpy.ops.wm.open_mainfile(filepath=str(WORK),load_ui=False)
blender_workspace.configure('space_arch_chunks')
assert textures=={im.name:sha(im.packed_file.data) for im in bpy.data.images if im.packed_file}
assert source=={ob.name:signature(ob.data) for ob in bpy.data.objects}
checked = {}
used = set()
for ob in bpy.data.objects:
    key = ob.name.split('_')[0]
    assert ob['sha256']==RELEASE[key]['after']
    layers = ob.data.uv_layers
    assert layers.active.name=='Game' and layers.active.active_render
    if ob['hardware_reference']:
        assert len(layers)==1
        continue
    coords = np.empty(2*len(ob.data.loops),'f')
    layers['Grain'].data.foreach_get('uv',coords)
    assert np.array_equal(coords,grain(ob.name))
    checked[ob.name] = sha(coords.tobytes())
    for mat in ob.data.materials:
        assert 'TileRate' not in mat
        links = {}
        for tex in mat.node_tree.nodes:
            if tex.type=='TEX_IMAGE':
                uv = tex.inputs[0].links[0].from_node
                links[uv.uv_map] = sha(tex.image.packed_file.data)
        assert 'Game' in links
        if mat.name in RELEASE[key]['materials'].values():
            assert links['Grain']==OLD['detail']
            used.add(mat.name)
        else:
            assert len(links)==1
assert set(checked)==set(CHANNELS.files) and len(checked)==34
assert len(used)==sum(len(row['materials']) for row in RELEASE.values())
report = dict(source=OLD['blend'],blend=sha(WORK.read_bytes()),objects=source,packed=textures,
              materials=sorted(used),channels=checked)
(OUT/'blender.json').write_text(json.dumps(report,indent=2))
print('Verified',len(source),'originals,',len(checked),'UV2 meshes,',len(used),'Bt materials')

