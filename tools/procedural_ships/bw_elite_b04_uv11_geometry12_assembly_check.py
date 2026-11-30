"""Inspect the saved UV11-based geometry edit: lower bridge coverage and root-only entry."""
import sys,json,math,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import blender_workspace
blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_ray_tri
from rh_concept_b_final_blender import C
OUT=Path(__file__).resolve().parents[2]/'out/ship_design/bw_family/elite/prototypes/b04_uv_12/uv11_geometry_only'
path=OUT/'bw_pir_elite_b04_animated.blend'
bpy.ops.wm.open_mainfile(filepath=str(path));bpy.context.scene.frame_set(1)
parts=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.get('Native semantic owner') and not o.hide_render]
wings=[o for o in parts if 'wingX' in o['Native semantic owner']]

def points(o):return [C.transposed()@v.co for v in o.data.vertices]
def polygons(o):return [tuple(p.vertices) for p in o.data.polygons]
fixed={o.name:(points(o),polygons(o)) for o in parts if o not in wings}
trees={n:BVHTree.FromPolygons(v,p,all_triangles=True) for n,(v,p) in fixed.items()}
proof=[]
for side,label in [(-1,'Port'),(1,'Starboard')]:
    name=label+'_Lower_arch_to_core_blend';tree=trees[name]
    for x in (1.30,1.45,1.60,1.72):
        for z in (-2.8,-2.4,-2.0,-1.6,-1.2,-.6,0,.6,1.0):
            hit,normal,face,distance=tree.ray_cast(Vector((side*x,1.5,z)),Vector((0,-1,0)))
            assert hit is not None and normal.y>.5,(name,x,z)
            proof.append(dict(side=label,x=side*x,z=z,height=hit.y,normal=list(normal)))

contacts=[]
for i in range(31):
    t=i/30
    for o in wings:
        owner=o['Native semantic owner'];side=-1 if 'port' in owner else 1
        upper='X01' in owner;v=points(o);p=polygons(o)
        if upper:v=[q+Vector((-side*.85*t,0,0)) for q in v]
        else:
            pivot=Vector((side*1.58,-5.05,-.4955));r=Matrix.Rotation(side*math.pi/2*t,3,'Z')
            v=[pivot+r@(q-pivot) for q in v]
        tree=BVHTree.FromPolygons(v,p,all_triangles=True)
        for name,other in trees.items():
            hits=tree.overlap(other)
            if not hits:continue
            assert 'Square_pylon' not in o.name,(o.name,name,t)
            assert ('wing_sculpted' in o.name if upper else 'Lower_recesses' in o.name),o.name
            fv,fp=fixed[name];intersections=[]
            for wi,fi in hits:
                a=[v[j] for j in p[wi]];b=[fv[j] for j in fp[fi]]
                for src,dst in ((a,b),(b,a)):
                    for j in range(3):
                        start,end=src[j],src[(j+1)%3];d=end-start
                        if d.length<1e-9:continue
                        q=intersect_ray_tri(*dst,d,start,True)
                        if q is not None and -1e-6 <= (q-start).dot(d)/d.length_squared <= 1.000001:intersections.append(q)
            # Surface entry is intended; its points must remain at the root,
            # below the glazing, never at the external weapon-bearing blade.
            if intersections:
                limit=2.98 if upper else 1.82
                assert max(abs(q.x) for q in intersections)<limit,(o.name,name,t)
                if upper:assert max(q.y for q in intersections)<.25,(o.name,name,t)
            contacts.append(dict(phase=t,wing=o.name,other=name,pairs=len(hits),
                intersection_points=len(intersections),
                bounds=[[min(q[k] for q in intersections) for k in range(3)],
                        [max(q[k] for q in intersections) for k in range(3)]] if intersections else None))

report=dict(status='passed',blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    geometry_sha256=hashlib.sha256((OUT/'geometry.json').read_bytes()).hexdigest(),
    lower_bridge_upward_surface_probes=proof,root_entry_contacts=contacts,
    limits=dict(upper_root_abs_x_max=2.98,upper_contact_y_max=.25,lower_root_abs_x_max=1.82),
    equipment_pad_contacts=0,notes=['Solid wing roots deliberately enter hull as requested; this is not a mechanical cavity simulation.'])
(OUT/'assembly_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('Assembly passed',len(proof),'bridge probes;',len(contacts),'root entry records')
