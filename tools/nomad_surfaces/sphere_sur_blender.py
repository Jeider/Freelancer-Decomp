"""Editable diagnostic layers in native metres, separate from the model sources."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
import blender_workspace

blender_workspace.configure('stations')
OUT = TOOLS.parent/'out/stations/sphere_dyson/collision'
FILE = OUT/'sphere_collision.blend'
source = Path(sys.argv[sys.argv.index('--')+1])
info = json.loads((source/'records.json').read_text())
arrays = np.load(source/'view.npz')
assert not FILE.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
blender_workspace.configure('stations')
scene = bpy.context.scene
device = blender_workspace.configure_cycles_gpu(scene)
scene.unit_settings.system = 'METRIC'
layers = {'mesh':(.22,.31,.36,1.),'wire':(.06,.94,.85,1.),'sur':(1.,.32,.06,1.)}
counts = {}
for i,(name,record) in enumerate(info.items()):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    for layer,color in layers.items():
        key = name+'_'+layer
        src = arrays[key]
        xyz = src.reshape(-1,3)[:,[0,2,1]]*[1,-1,1]
        verts,index = np.unique(xyz,axis=0,return_inverse=True)
        geom = bpy.data.meshes.new(key)
        elements = index.reshape(-1,src.shape[1]).tolist()
        if layer=='wire':
            geom.from_pydata(verts.tolist(),elements,[])
        else:
            geom.from_pydata(verts.tolist(),[],elements)
        geom.update()
        ob = bpy.data.objects.new(key,geom)
        col.objects.link(ob)
        ob.color = color
        ob.show_in_front = layer=='wire'
        ob.hide_viewport = ob.hide_render = layer=='sur'
        if layer=='sur':
            ob.display_type = 'WIRE'
        for prop,value in record.items():
            ob[prop] = value
        counts[key] = (len(geom.vertices),len(geom.edges),len(geom.polygons))
    col.hide_viewport = col.hide_render = i!=0
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.shading.color_type = 'OBJECT'
            view.overlay.show_floor = False
            view.clip_end = 200000
            view.region_3d.view_distance = 9750
scene['review'] = 'One collection per updated file. Toggle mesh, wire and sur independently. Geometry inspection only.'
bpy.ops.wm.save_as_mainfile(filepath=str(FILE))
bpy.ops.wm.open_mainfile(filepath=str(FILE))
blender_workspace.configure('stations')
assert len(bpy.data.objects)==len(counts)
for key,expected in counts.items():
    geom = bpy.data.objects[key].data
    assert (len(geom.vertices),len(geom.edges),len(geom.polygons))==expected
    if key.endswith('_wire'):
        assert len(geom.edges)==len(arrays[key])
(OUT/'blender_check.json').write_text(json.dumps(dict(device=device,objects=counts),indent=2))
print('Reopened',len(counts),'layers')
