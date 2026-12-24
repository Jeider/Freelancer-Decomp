"""Editable HUD lines in the local coordinates of the original ten Beast parts."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
from mathutils import Matrix

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(TOOLS))
import blender_workspace

blender_workspace.configure('stations')
src,stamp = sys.argv[sys.argv.index('--')+1:]
out = Path(src).parent
file = out/'beast_wire.blend'
assert not file.exists()
arrays = np.load(src)
bpy.ops.wm.read_factory_settings(use_empty=True)
blender_workspace.configure('stations')
scene = bpy.context.scene
device = blender_workspace.configure_cycles_gpu(scene)
scene['cmp_sha256'] = stamp
scene.unit_settings.system = 'METRIC'
scene.frame_start,scene.frame_end = 1,2
scene.timeline_markers.new('Closed',frame=1)
scene.timeline_markers.new('Open',frame=2)
basis = Matrix.Rotation(np.pi/2,4,'X')
names = [k[:-5] for k in arrays.files if k.endswith('_wire')]
for layer in ('wire','mesh'):
    collection = bpy.data.collections.new('HUD' if layer=='wire' else 'Reference geometry')
    scene.collection.children.link(collection)
    for name in names:
        key = name+'_'+layer
        elements = arrays[key]
        pts,ids = np.unique(elements.reshape(-1,3),axis=0,return_inverse=True)
        indices = ids.reshape(-1,elements.shape[1]).tolist()
        geo = bpy.data.meshes.new(key)
        if layer=='wire':
            geo.from_pydata(pts.tolist(),indices,[])
        else:
            geo.from_pydata(pts.tolist(),[],indices)
        geo.update()
        obj = bpy.data.objects.new(key,geo)
        collection.objects.link(obj)
        obj['Object'] = name
        obj.show_in_front = layer=='wire'
        obj.rotation_mode = 'QUATERNION'
        for phase in (0,1):
            mat = Matrix(arrays[name+'_'+str(phase)].tolist()+[[0,0,0,1]])
            obj.matrix_world = basis@mat
            if name.startswith('Door'):
                obj.keyframe_insert(data_path='location',frame=phase+1)
                obj.keyframe_insert(data_path='rotation_quaternion',frame=phase+1)
    collection.hide_viewport = collection.hide_render = layer=='mesh'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.overlay.show_floor = False
            view.overlay.show_axis_x = view.overlay.show_axis_y = False
            view.clip_end = 50000
            view.region_3d.view_distance = 4200
            view.region_3d.view_perspective = 'ORTHO'
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(file))
bpy.ops.wm.open_mainfile(filepath=str(file))
blender_workspace.configure('stations')
scene = bpy.context.scene
assert scene['cmp_sha256']==stamp and len(scene.objects)==20
count = 0
for name in names:
    obj = scene.objects[name+'_wire']
    count += len(obj.data.edges)
    for i in (0,1):
        scene.frame_set(i+1)
        pose = np.array(basis.inverted()@obj.matrix_world)[:3]
        np.testing.assert_allclose(pose,arrays[name+'_'+str(i)],atol=.0005,rtol=0)
assert count==244
(out/'blender_check.json').write_text(json.dumps(dict(device=device,parts=names,wire_edges=count,
    poses=['closed','open'],cmp_sha256=stamp),indent=2))
print('Checked 10 parts in both poses and',count,'HUD edges')
