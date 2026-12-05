"""Read-only close-up of the reported front flank intersection."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from blender_workspace import configure, configure_cycles_gpu
configure('ship_design')
sys.path.insert(0, str(HERE))
from rh_concept_b_final_blender import C
ROOT = HERE.parents[1]
DIR = ROOT/'out/ship_design/bw_family/freighter/prototypes'
bpy.ops.wm.open_mainfile(filepath=str(DIR/'bf28_bactrian_03/bw_pir_freighter_bf28.blend'))
scene=bpy.context.scene
configure_cycles_gpu(scene)
scene.cycles.samples=16
camera=scene.camera
center=C@Vector((-2.8,2.8,-5.7))
camera.location=center+(C@Vector((-1,.32,-.12))).normalized()*60
camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.ortho_scale=7.8
scene.render.resolution_x=1440
scene.render.resolution_y=1000
for o in bpy.data.objects:
    if o.type=='LIGHT':o.hide_render=o.name=='Belly'
scene.render.filepath=str(DIR/'bf28_bactrian_04/diagnostic_texture.png')
if '--analysis-only' not in sys.argv:bpy.ops.render.render(write_still=True)
names=['Continuous shell and stepped recess entry','Upper bevel frame and recessed quadrilateral',
       'Lower inset wall beneath the upper return','Upper shoulder | Inner bevel',
       'Upper shoulder | Flat intermediate land','Upper shoulder | Outer bevel into flank']
colors=[(.08,.2,.65),(.7,.25,.04),(.08,.6,.22),(.7,.04,.12),(.45,.06,.65),(.42,.15,.06)]
for o in bpy.data.objects:
    if o.type!='MESH':continue
    col=(.25,.28,.32)
    for name,color in zip(names,colors):
        if name in o.name:col=color
    m=bpy.data.materials.new('Diagnostic '+o.name);m.use_nodes=True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*col,1)
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.8
    for i in range(len(o.data.materials)):o.data.materials[i]=m
scene.render.filepath=str(DIR/'bf28_bactrian_04/diagnostic_parts.png')
if '--analysis-only' not in sys.argv:bpy.ops.render.render(write_still=True)

# Find genuine surface crossings, excluding shared border contacts.
import json
import numpy as np
from mathutils.bvhtree import BVHTree
data=json.loads((DIR/'bf28_bactrian_03/geometry.json').read_text('utf8'))
parts=[]
for o in data['objects']:
    if not o['name'].startswith('Port'):continue
    ts=np.array([t for g in o['groups'] for t in g['corners']])[:,:,:3]
    ts=ts[(ts[:,:,2].min(1)<-4.2)&(ts[:,:,2].max(1)>-7.5)&(ts[:,:,1].max(1)>1.4)]
    if not len(ts):continue
    tree=BVHTree.FromPolygons([Vector(v) for t in ts for v in t],[(i,i+1,i+2) for i in range(0,len(ts)*3,3)],all_triangles=True)
    parts.append((o['name'],ts,tree))
crossings=[]
coplanar=[]
def overlap_area(a,b):
    n=np.cross(b[1]-b[0],b[2]-b[0]);n/=np.linalg.norm(n)
    if max(abs((a-b[0])@n))>1e-6:return 0
    axes=[k for k in range(3) if k!=np.argmax(abs(n))]
    q=a[:,axes];r=b[:,axes]
    cross=lambda v,w:v[0]*w[1]-v[1]*w[0]
    if cross(r[1]-r[0],r[2]-r[0])<0:r=r[::-1]
    for f,g in zip(r,np.roll(r,-1,axis=0)):
        result=[]
        if not len(q):return 0
        for s,t in zip(q,np.roll(q,-1,axis=0)):
            ds=cross(g-f,s-f);dt=cross(g-f,t-f)
            if ds>=0:result.append(s)
            if (ds>=0)!=(dt>=0):result.append(s+(t-s)*ds/(ds-dt))
        q=np.array(result)
    return abs(sum(cross(s,t) for s,t in zip(q,np.roll(q,-1,axis=0))))/2 if len(q)>2 else 0
for i,(na,ta,ba) in enumerate(parts):
    for nb,tb,bb in parts[i:]:
        hits=[]
        for ia,ib in ba.overlap(bb):
            if na==nb and ia>=ib:continue
            a,b=ta[ia],tb[ib]
            area=overlap_area(a,b)
            if area>1e-7:coplanar.append(dict(a=na,b=nb,area=area,center=a.mean(0).tolist()))
            for a,b in [(a,b),(b,a)]:
                n=np.cross(b[1]-b[0],b[2]-b[0]);n/=np.linalg.norm(n)
                ds=(a-b[0])@n
                if ds.min()>-1e-5 or ds.max()<1e-5:continue
                for k in range(3):
                    j=(k+1)%3
                    if ds[k]*ds[j]>=0:continue
                    q=a[k]+(a[j]-a[k])*ds[k]/(ds[k]-ds[j])
                    uv=np.linalg.lstsq(np.c_[b[1]-b[0],b[2]-b[0]],q-b[0],rcond=None)[0]
                    if min(uv[0],uv[1],1-uv.sum())>1e-4:hits.append(q.tolist())
        if hits:crossings.append(dict(a=na,b=nb,count=len(hits),points=hits[:30]))
(DIR/'bf28_bactrian_04/diagnostic_crossings.json').write_text(json.dumps(crossings,indent=2))
print('CROSSINGS',[(x['a'],x['b'],x['count']) for x in crossings])
(DIR/'bf28_bactrian_04/diagnostic_coplanar.json').write_text(json.dumps(coplanar,indent=2))
print('COPLANAR',len(coplanar))
