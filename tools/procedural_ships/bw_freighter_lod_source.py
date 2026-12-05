"""Save the revised WORKING Blender; no archive packing or snapshots."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(HERE))
from blender_workspace import configure
configure('ship_design')
import bpy
from rh_concept_b_final_blender import mesh_object
BASE=HERE.parents[1]/'out/ship_design/bw_family/freighter/bw_pir_freighter'
OUT=BASE/'lod_revision'


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BASE/'bw_pir_freighter.blend'));configure('ship_design')
    scene=next(s for s in bpy.data.scenes if s.name=='Exported LOD2 | flight')
    bpy.context.window.scene=scene
    for ob in list(scene.objects):
        if ob.type=='MESH':bpy.data.objects.remove(ob,do_unlink=True)
    data=json.loads((OUT/'minimum_world.json').read_text('utf8'))
    info=json.loads((OUT/'atlas.json').read_text('utf8'));key=str(info['material_crc'])
    mat=bpy.data.materials.new(key);mat.use_nodes=True;mat.use_backface_culling=True
    ns=mat.node_tree.nodes;ns.clear();links=mat.node_tree.links
    out=ns.new('ShaderNodeOutputMaterial');sh=ns.new('ShaderNodeBsdfPrincipled');sh.inputs['Roughness'].default_value=.82
    tex=ns.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(OUT/(info['material']+'.png')))
    tex.image.pack();links.new(tex.outputs['Color'],sh.inputs['Base Color']);links.new(sh.outputs[0],out.inputs['Surface'])
    for owner,gs in data.items():
        ob,_=mesh_object(dict(groups=gs),'LOD2 silhouette | '+owner,position_decimals=7)
        ob['Native owner']=owner;ob['LOD']=2
    for filename in ('authoring_controls.json','validation.json','native_fix.json','atlas.json'):
        t=bpy.data.texts.get(filename) or bpy.data.texts.new(filename);t.clear();t.write((OUT/filename).read_text('utf8'))
    note=bpy.data.texts.get('FINAL SOURCE | Bactrian');note.clear()
    note.write('WORKING REVISION: Part* native load fix and 794-triangle silhouette LOD2.\n'
        'LOD0/LOD1, rig and all 59 HP preserved. Atlas texture packed for editing.\n'
        'Offline CMP needs bw_pir_freighter_projection_lod in the USER-maintained shared BW MAT.\n'
        'No game deployment or archive snapshot for this revision.\n')
    path=OUT/'bw_pir_freighter.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene=bpy.data.scenes['Exported LOD2 | flight']
    count=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in scene.objects if o.type=='MESH')
    assert count==794,count
    assert bpy.data.materials[key].node_tree.nodes.get('Image Texture').image.packed_file
    (OUT/'blend_check.json').write_text(json.dumps(dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        reopened=True,lod2_triangles=count,atlas_packed=True,archived=False),indent=2)+'\n')
    print('WORKING BLEND REOPENED',count,flush=True)


if __name__=='__main__':main()
