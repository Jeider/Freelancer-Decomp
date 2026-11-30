"""Cut actual receiving slots, preserving the original material/UV layers."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from blender_workspace import configure
configure('ship_design')
import bpy,bmesh,numpy as np
from collections import defaultdict
OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_05'
data=json.loads((OUT/'geometry.json').read_text(encoding='utf8'))
manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
W=next(int(k) for k,v in data['materials'].items() if v['name']=='b04_review_bronze')
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
audit=[]
for entry in data['objects']:
    if 'Angular_integrated' not in entry['name'] and 'Octagonal' not in entry['name']:continue
    groups=entry['groups'];points=[];faces=[];mids=[];uvs=[]
    materials=list(dict.fromkeys([g['material'] for g in groups]+[W]))
    for g in groups:
        for t in np.array(g['corners']):
            at=len(points);points.extend(t[:,:3]);faces.append([at,at+1,at+2]);mids.append(materials.index(g['material']));uvs.extend(t[:,6:8])
    mesh=bpy.data.meshes.new(entry['name']);mesh.from_pydata(points,[],faces);mesh.update()
    obj=bpy.data.objects.new(entry['name'],mesh);bpy.context.collection.objects.link(obj)
    for mid in materials:mesh.materials.append(bpy.data.materials.get(str(mid)) or bpy.data.materials.new(str(mid)))
    uv=mesh.uv_layers.new()
    for p,mid in zip(mesh.polygons,mids):p.material_index=mid
    for loop,coord in zip(uv.data,uvs):loop.uv=coord
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001);bm.to_mesh(mesh);bm.free()
    for side in [-1,1]:
        bpy.ops.mesh.primitive_cube_add(size=1,location=(side*3.51,.025,.55));cut=bpy.context.object
        cut.dimensions=(2.98,1.01,8.1)
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        cut.data.materials.append(mesh.materials[materials.index(W)])
        bpy.context.view_layer.objects.active=obj
        mod=obj.modifiers.new('Actual blade receiver','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=cut
        bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(cut,do_unlink=True)
    bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(obj.data);bm.free();obj.data.update()
    out=defaultdict(list)
    for p in obj.data.polygons:
        coords=np.array([obj.data.vertices[i].co[:] for i in p.vertices]);n=np.array(p.normal[:])
        if np.linalg.norm(np.cross(coords[1]-coords[0],coords[2]-coords[0]))<1e-10:continue
        uv=np.array([obj.data.uv_layers.active.data[i].uv[:] for i in p.loop_indices]);mid=int(obj.data.materials[p.material_index].name)
        iscut=any(np.all(abs(coords[:,axis]-value)<1e-5) for axis,value in [(0,2.02),(0,-2.02),(1,-.48),(1,.53),(2,-3.5),(2,4.6)])
        a=uv[1]-uv[0];c=uv[2]-uv[0]
        if iscut or abs(a[0]*c[1]-a[1]*c[0])<1e-12:
            mid=W;axis=np.argmax(abs(n));axes=[i for i in range(3) if i!=axis]
            uv=np.array([.46,.54])+coords[:,axes]*.075
        out[mid].append(np.c_[coords,np.tile(n,(3,1)),uv])
    entry['groups']=[dict(material=k,corners=np.array(v)) for k,v in out.items()]
    audit.append(dict(object=entry['name'],before=len(faces),after=sum(len(g['corners']) for g in entry['groups'])))
manifest['receiver_cuts']=audit
for filename,value in [('geometry.json',data),('manifest.json',manifest)]:
    (OUT/filename).write_text(json.dumps(value,indent=2,default=lambda a:a.tolist()),encoding='utf8')
print('RECEIVER CUTS',audit)
