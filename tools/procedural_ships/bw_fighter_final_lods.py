"""Simplify only the fighter root; keep native belly UV and reuse elite appendage LODs."""
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
sys.path.insert(0,str(HERE))
import bpy
import numpy as np
from rh_concept_b_final_blender import mesh_object,groups_from_mesh

ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/fighter/bw_pir_fighter'
ELITE=ROOT/'out/ship_design/bw_family/elite/bw_pir_elite'


def main():
    data=json.loads((OUT/'input.json').read_text(encoding='utf8'))
    old=json.loads((ELITE/'medium_world.json').read_text(encoding='utf8'))
    projectors=json.loads((ELITE/'projectors.json').read_text(encoding='utf8'))
    for ob in list(bpy.data.objects):bpy.data.objects.remove(ob,do_unlink=True)
    for key in data['materials']:bpy.data.materials.new(key)
    root=[];report=[]
    for entry in data['objects']:
        if entry['owner']!='Root':continue
        if entry['name']=='Native_cockpit_shell_and_frame':
            root+=entry['groups'];continue
        ob,slots=mesh_object(entry,entry['name']);ob.data.validate(verbose=False,clean_customdata=False)
        modifier=ob.modifiers.new('Distance silhouette','DECIMATE');modifier.ratio=.27;modifier.use_collapse_triangulate=True
        evaluated=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evaluated.to_mesh()
        gs=groups_from_mesh(mesh,slots);evaluated.to_mesh_clear();bpy.data.objects.remove(ob,do_unlink=True)
        projected=[];native=[];views=projectors['Nose' if entry['name'].startswith('Spear_') else 'Root']
        for g in gs:
            keep=[]
            for t in np.array(g['corners'],float):
                # Preserve the approved belly art on its physical relief at LOD1.
                if entry['name'].startswith('Octagonal_') and t[:,1].max()<-.30:
                    keep.append(t);continue
                n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);length=np.linalg.norm(n)
                if length<1e-10:continue
                p=max(views,key=lambda q:n@q['normal']);co=t[:,:3]-p['center'];x,y=p['tile']
                t[:,6]=(x+co@p['u']/p['scale']+.5)/8;t[:,7]=(y+.5-co@p['v']/p['scale'])/8
                projected.append(t)
            if keep:native.append(dict(material=g['material'],corners=keep,unused=204))
        if projected:root.append(dict(material=0,corners=projected,unused=204))
        root+=native
        report.append(dict(object=entry['name'],triangles=len(projected)+sum(len(g['corners']) for g in native),native_belly_triangles=sum(len(g['corners']) for g in native)))
    result={k:v for k,v in old.items() if k in data['parts'] and k!='Root'};result['Root']=root
    def default(x):return x.tolist() if hasattr(x,'tolist') else float(x)
    (OUT/'medium_world.json').write_text(json.dumps(result,default=default,separators=(',',':')),encoding='utf8')
    (OUT/'lod_reuse.json').write_text(json.dumps(dict(root=report,elite_appendages_reused=list(k for k in result if k!='Root'),shared_atlas='bw_pir_elite_b04_projection_lod',new_materials=0),indent=2),encoding='utf8')
    print('MEDIUM READY',sum(len(g['corners']) for gs in result.values() for g in gs),flush=True)


if __name__=='__main__':main()
