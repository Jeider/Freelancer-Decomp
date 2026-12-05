"""Diffuse-only OptiX projections for the terminal's distant LOD texture."""
import hashlib
import json
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
import bpy
import numpy as np
from mathutils import Matrix,Vector
from depot_terminal_dock_blender import C

TOPIC=HERE.parents[1]/'out/ship_design/depot_terminal'
SOURCE=TOPIC/'prototypes/dt16_cmp_02'
OUT=TOPIC/'prototypes/dt16_lod_01'


def main():
    manifest=json.loads((SOURCE/'manifest.json').read_text('utf8'))
    path=Path(manifest['source']['working_blend'])
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    scene=bpy.context.scene;scene.frame_set(1)
    objects=[o for o in scene.objects if o.type=='MESH' and o.get('assembly')]
    for mat in bpy.data.materials:
        if not mat.get('native_material_crc'):continue
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        shader=nodes.get('Principled BSDF');output=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        emit=nodes.new('ShaderNodeEmission')
        multiply=nodes.new('ShaderNodeMixRGB');multiply.blend_type='MULTIPLY';multiply.inputs[0].default_value=1
        if shader.inputs['Base Color'].is_linked:
            links.new(shader.inputs['Base Color'].links[0].from_socket,multiply.inputs[1])
        else:multiply.inputs[1].default_value=shader.inputs['Base Color'].default_value
        ao=nodes.new('ShaderNodeAmbientOcclusion');ao.inputs['Distance'].default_value=22;ao.samples=16
        strength=nodes.new('ShaderNodeMath');strength.operation='MULTIPLY_ADD'
        strength.inputs[1].default_value=.65;strength.inputs[2].default_value=.35
        links.new(ao.outputs['AO'],strength.inputs[0]);links.new(strength.outputs[0],multiply.inputs[2])
        links.new(multiply.outputs[0],emit.inputs['Color'])
        links.new(emit.outputs[0],output.inputs['Surface'])
    gpu=configure_cycles_gpu(scene)
    scene.cycles.samples=16;scene.cycles.use_denoising=False
    scene.render.film_transparent=True;scene.render.resolution_x=scene.render.resolution_y=512
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='Standard'
    scene.view_settings.look='None';scene.view_settings.exposure=0;scene.view_settings.gamma=1
    scene.render.dither_intensity=0
    camera=scene.camera;camera.data.type='ORTHO';camera.data.clip_end=2000
    directions=[((1,0,0),(0,0,-1),(0,1,0)),((-1,0,0),(0,0,1),(0,1,0)),
        ((0,1,0),(1,0,0),(0,0,-1)),((0,-1,0),(1,0,0),(0,0,1)),
        ((0,0,1),(1,0,0),(0,1,0)),((0,0,-1),(-1,0,0),(0,1,0))]
    (OUT/'photos').mkdir(parents=True,exist_ok=True)
    projectors={}
    for group_index,group in enumerate(('hull','upper_tower','lower_tower')):
        selected=[o for o in objects if (o['Native semantic owner']==group if group!='hull'
            else o['Native semantic owner'] not in ('upper_tower','lower_tower') and not o['Native semantic owner'].startswith('dock_'))]
        for obj in scene.objects:
            if obj.type=='MESH':obj.hide_render=obj not in selected
        points=np.array([C.transposed()@(o.matrix_world@v.co) for o in selected for v in o.data.vertices])
        center=(points.min(0)+points.max(0))/2;projectors[group]=[]
        for index,(normal,u,v) in enumerate(directions):
            normal,u,v=map(np.array,(normal,u,v));scale=max(np.ptp(points@u),np.ptp(points@v))*1.07
            camera.location=C@Vector(center+normal*600)
            camera.rotation_euler=(C@Matrix(np.column_stack((u,v,normal)).tolist())).to_euler()
            camera.data.ortho_scale=float(scale)
            image=f'photos/{group}_{index}.png';scene.render.filepath=str(OUT/image)
            bpy.ops.render.render(write_still=True)
            if group=='hull':tile=[index%4*512,index//4*512,512]
            else:
                j=(group_index-1)*6+index;tile=[j%8*256,1024+j//8*256,256]
            projectors[group].append(dict(center=center.tolist(),u=u.tolist(),v=v.tolist(),normal=normal.tolist(),
                scale=float(scale),tile=tile,image=image))
        print('PROJECTED',group,flush=True)
    (OUT/'projectors.json').write_text(json.dumps(projectors,indent=2)+'\n',encoding='utf8')
    (OUT/'projection_check.json').write_text(json.dumps(dict(gpu=gpu,source_sha256=manifest['cmp_sha256'],
        views=18,method='Native diffuse colour plus restrained ambient occlusion, three structural regions, doors excluded from static hull'),indent=2)+'\n')


if __name__=='__main__':main()
