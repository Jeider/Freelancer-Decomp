"""GPU projection sheets for the BF28 silhouette. Never creates a MAT library."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent));sys.path.insert(0,str(HERE))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
import bpy
import numpy as np
from mathutils import Vector,Matrix
from rh_concept_b_final_blender import mesh_object,C
import bw_elite_final_blender as work

BASE=HERE.parents[1]/'out/ship_design/bw_family/freighter/bw_pir_freighter'
OUT=BASE/'lod_revision'


def main():
    data=json.loads((BASE/'input.json').read_text('utf8'))
    proxy=json.loads((OUT/'proxy_world.json').read_text('utf8'))
    work.clear();work.DATA=data;work.materials(True)
    scene=bpy.context.scene;device=configure_cycles_gpu(scene)
    scene.cycles.samples=1;scene.cycles.use_denoising=False
    scene.render.film_transparent=True;scene.render.resolution_x=scene.render.resolution_y=512
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None';scene.render.dither_intensity=0
    camera=bpy.data.objects.new('Atlas camera',bpy.data.cameras.new('Atlas lens'))
    scene.collection.objects.link(camera);scene.camera=camera;camera.data.type='ORTHO';camera.data.clip_end=200
    directions=[((1,0,0),(0,0,-1),(0,1,0)),((-1,0,0),(0,0,1),(0,1,0)),
        ((0,1,0),(1,0,0),(0,0,-1)),((0,-1,0),(1,0,0),(0,0,1)),
        ((0,0,1),(1,0,0),(0,1,0)),((0,0,-1),(-1,0,0),(0,1,0))]
    (OUT/'photos').mkdir(exist_ok=True)
    cachepath=OUT/'projection_sources.json';cache=json.loads(cachepath.read_text()) if cachepath.exists() else {}
    fingerprints={};projectors={};tile=0
    for owner,low in proxy.items():
        if not any(g['material']==0 for g in low):continue
        gs=[g for o in data['objects'] if o['owner']==owner for g in o['groups']]
        used={str(g['material']) for g in gs}
        material_sources={key:dict(data['materials'][key]) for key in sorted(used)}
        for material in material_sources.values():
            if material.get('image_path'):
                material['image_sha256']=hashlib.sha256(Path(material['image_path']).read_bytes()).hexdigest()
        fingerprint=hashlib.sha256(json.dumps([gs,material_sources],separators=(',',':')).encode()).hexdigest()
        fingerprints[owner]=fingerprint
        ob,_=mesh_object(dict(groups=gs),owner)
        p=np.concatenate([np.array(g['corners'])[...,:3].reshape(-1,3) for g in gs])
        center=(p.min(0)+p.max(0))/2;projectors[owner]=[]
        for normal,u,v in directions:
            normal,u,v=map(np.array,(normal,u,v));scale=max(np.ptp(p@u),np.ptp(p@v))*1.055
            camera.location=C@Vector(center+normal*65)
            camera.rotation_euler=(C@Matrix(np.column_stack((u,v,normal)).tolist())).to_euler()
            camera.data.ortho_scale=float(scale)
            image=owner+'_'+str(len(projectors[owner]))+'.png';scene.render.filepath=str(OUT/'photos'/image)
            if not (OUT/'photos'/image).exists() or cache.get(owner)!=fingerprint:bpy.ops.render.render(write_still=True)
            projectors[owner].append(dict(center=center.tolist(),u=u.tolist(),v=v.tolist(),normal=normal.tolist(),
                scale=float(scale),tile=[tile%8,tile//8],image='photos/'+image));tile+=1
        bpy.data.objects.remove(ob,do_unlink=True)
        print('PROJECTED',owner,tile,flush=True)
    assert tile<=64
    (OUT/'projectors.json').write_text(json.dumps(projectors,indent=2)+'\n')
    cachepath.write_text(json.dumps(fingerprints,indent=2)+'\n')
    (OUT/'projection_check.json').write_text(json.dumps(dict(device=device,photos=tile,
        source='CMP07 native diffuse colour, independent physical owners'),indent=2)+'\n')


if __name__=='__main__':main()
