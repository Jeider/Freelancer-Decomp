"""Inspect changed wing/side sweep in the current offline prototype."""
import sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy,numpy as np
from mathutils import Matrix,Vector
import bw_elite2_b04_03_blender as p

bpy.ops.wm.open_mainfile(filepath=str(p.OUT/'bw_pir_elite2_b04.blend'))
scene=bpy.context.scene
objects=[o for o in bpy.data.objects if o.type=='MESH' and 'Native semantic owner' in o]
lower=[o for o in objects if o['Native semantic owner']=='bw_star_wingX02_lod1']
bar=next(o for o in objects if o['Native semantic owner']=='bw_star_sidebar_lod1')
scene.frame_set(61);bpy.context.view_layer.update()
flight={o.name:o.matrix_world.copy() for o in objects}
face_map=[]
for ob in lower:face_map.extend((ob,poly) for poly in ob.data.polygons)
result=[]
for frame in [62,64,66,70,75,81,91,101,111,116,121]:
    scene.frame_set(frame);bpy.context.view_layer.update()
    hits=p.geometry_tree([bar]).overlap(p.geometry_tree(lower))
    points=[]
    for i,j in hits:
        ob,poly=face_map[j]
        points.extend(p.C.transposed()@(flight[ob.name]@ob.data.vertices[v].co) for v in poly.vertices)
    if points:
        q=np.array(points)
        result.append(dict(frame=frame,pairs=len(hits),lower_flight_bounds=[q.min(0).tolist(),q.max(0).tolist()]))
print('CONTACTS',json.dumps(result),flush=True)
p.dump('motion_probe.json',result)
