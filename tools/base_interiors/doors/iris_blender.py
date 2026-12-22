"""Editable prototype and renders from the verified native CMP."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import blender_workspace
blender_workspace.configure('base_interiors')
sys.path.insert(0,str(HERE))
from blender import animate, BASIS, scheduled
import blender

OUT=ROOT/'out/base_interiors/doors/bretonia_iris'
FILE=OUT/'br_iris.blend'
CENTER=Vector((0,28.74755,3.57847))
blender.FPS=30
materials={}


def surface(entry):
    name=entry['name']
    if name in materials:
        return materials[name]
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    graph=mat.node_tree
    bsdf=graph.nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value=.51
    bsdf.inputs['Metallic'].default_value=.38
    bsdf.inputs['Specular IOR Level'].default_value=.22
    if entry['image']:
        tex=graph.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(str(OUT/'textures'/entry['image']),check_existing=True)
        tex.location=(-420,310)
        graph.links.new(tex.outputs['Color'],bsdf.inputs['Base Color'])
        graph.links.new(tex.outputs['Color'],bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value=.41
    else:
        bsdf.inputs['Base Color'].default_value=(1.,.51,.05,1)
        bsdf.inputs['Emission Color'].default_value=(1.,.47,.038,1)
        bsdf.inputs['Emission Strength'].default_value=3.0
    materials[name]=mat
    return mat


def part(scene, name, groups, data, poses, times):
    corners=np.concatenate(groups)
    xyz=corners[:,:,:3]
    mats=[surface(item) for item in data['materials']]
    if poses is not None:
        obj=animate(scene,name,xyz,times,poses,mats[0],range(len(times)))
    else:
        mesh=bpy.data.meshes.new(name)
        vertices,idx=np.unique(xyz.reshape(-1,3),axis=0,return_inverse=True)
        mesh.from_pydata(vertices.tolist(),[],idx.reshape(-1,3).tolist())
        obj=bpy.data.objects.new(name,mesh)
        scene.collection.objects.link(obj)
        mesh.materials.append(mats[0])
        pose=data['pose']
        obj.rotation_mode='QUATERNION'
        obj.rotation_quaternion=(BASIS @ Matrix(np.array(pose[:9]).reshape(3,3))).to_quaternion()
        obj.location=BASIS @ Vector(pose[9:])
    mesh=obj.data
    for m in mats[1:]:
        mesh.materials.append(m)
    uv=corners[:,:,6:8].reshape(-1,2).copy()
    uv[:,1]=1-uv[:,1]
    layer=mesh.uv_layers.new(name='Native')
    layer.data.foreach_set('uv',uv.ravel())
    indices=np.repeat(np.arange(len(groups),dtype=np.int32),[len(g) for g in groups])
    mesh.polygons.foreach_set('material_index',indices)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    mesh.normals_split_custom_set(corners[:,:,3:6].reshape(-1,3).tolist())
    mesh.update()
    return obj


def point_at(obj, position, target):
    obj.location=Vector(position)
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()


def lamp(scene,name,position,tint,energy,size):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=energy
    data.shape='DISK'
    data.size=size
    data.color=tint
    obj=bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    point_at(obj,position,CENTER)


def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_workspace.configure('base_interiors')
    scene=bpy.context.scene
    scene.name='Bretonia · Iris'
    gpu=blender_workspace.configure_cycles_gpu(scene)
    scene.render.fps=30
    scene.render.resolution_percentage=100
    scene.render.resolution_x=960
    scene.render.resolution_y=960
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.cycles.samples=6
    scene.cycles.max_bounces=2
    scene.cycles.use_denoising=True
    scene.render.use_persistent_data=True
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.world=bpy.data.worlds.new('Night')
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.011,.020,.034,1)
    bg.inputs['Strength'].default_value=.6
    info=json.loads((OUT/'mesh.json').read_text())
    raw=np.load(OUT/'mesh.npz')
    track=np.load(OUT/'motion.npz')
    names=list(track['names'])
    poses=track['poses'][::2]
    frames=np.concatenate([poses,poses[::-1]])
    times=np.r_[np.arange(101),130+np.arange(101)]/30
    room=bpy.data.collections.new('Original hangar')
    scene.collection.children.link(room)
    iris=bpy.data.collections.new('Iris mechanism')
    scene.collection.children.link(iris)
    for name,item in info.items():
        groups=[raw[f'{name}_{i}'] for i in range(len(item['materials']))]
        motion=frames[:,names.index(name)] if name in names else None
        obj=part(scene,name,groups,item,motion,times)
        scene.collection.objects.unlink(obj)
        if motion is None:
            room.objects.link(obj)
        else:
            iris.objects.link(obj)
    room.hide_render=True
    room.hide_viewport=True
    scene.frame_start=1
    scene.frame_end=231
    for label,idx in [('Closed',1),('Hexagon',45),('Open',101),('Close',131),('Sealed',231)]:
        scene.timeline_markers.new(label,frame=idx)
    data=bpy.data.cameras.new('Iris portrait')
    camera=bpy.data.objects.new('Camera',data)
    scene.collection.objects.link(camera)
    scene.camera=camera
    data.type='ORTHO'
    data.ortho_scale=49
    point_at(camera,(0,-50,CENTER.z),CENTER)
    lamp(scene,'Key',(-13,10,26),(.86,.95,1.),27500,23)
    lamp(scene,'Rim',(23,18,3),(.48,.79,1.),12200,11)
    lamp(scene,'Lower edge',(-12,16,-14),(1.,.67,.43),10300,13)
    lamp(scene,'Fill',(4,-4,4),(.85,.96,1.),10500,20)
    lamp(scene,'Tunnel',(-1,48,13),(.36,.74,1.),25000,10)
    scene.frame_set(50)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.shading.color_type='TEXTURE'
    for name in ['manifest.json','aperture.json']:
        data=bpy.data.texts.new(name)
        data.write((OUT/name).read_text())
    bpy.ops.wm.save_as_mainfile(filepath=str(FILE),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(FILE))
    scene=bpy.context.scene
    assert len(bpy.data.collections['Iris mechanism'].objects)==len(names)
    for name in names:
        obj=scene.objects[name]
        assert len(obj.data.uv_layers)==1 and len(obj.data.polygons)==scheduled[name][1]
    for i in [0,20,45,75,100,130,159,230]:
        scene.frame_set(i+1)
        for j,name in enumerate(names):
            obj=scene.objects[name]
            transform=frames[i if i<=100 else i-29,j]
            assert (obj.location-BASIS@Vector(transform[9:])).length<.0002
            expected=np.array(BASIS) @ transform[:9].reshape(3,3)
            assert np.max(abs(np.array(obj.rotation_quaternion.to_matrix())-expected))<.00015
    (OUT/'blender_check.json').write_text(json.dumps(dict(gpu=gpu,objects=names,
        model=json.loads((OUT/'manifest.json').read_text())['sha256'],saved=str(FILE)),indent=2))
    return scene


def render(scene,frame,name):
    scene.frame_set(frame)
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def context_camera(scene):
    room=bpy.data.collections['Original hangar']
    room.hide_render=False
    room.hide_viewport=False
    scene.camera.data.type='PERSP'
    scene.camera.data.lens=23.5
    point_at(scene.camera,(2.5,-13,6.0),(0,27,10.6))
    scene.render.resolution_x=1280
    scene.render.resolution_y=720


if '--preview' in sys.argv:
    scene=load()
    render(scene,50,'iris')
    render(scene,1,'closed')
    render(scene,101,'open')
    context_camera(scene)
    render(scene,46,'hangar')
elif '--movie' in sys.argv or '--room' in sys.argv:
    bpy.ops.wm.open_mainfile(filepath=str(FILE))
    scene=bpy.context.scene
    blender_workspace.configure_cycles_gpu(scene)
    scene.cycles.samples=8
    scene.cycles.denoiser='OPTIX'
    scene.cycles.use_adaptive_sampling=False
    scene.render.image_settings.compression=8
    scene.render.resolution_x=800
    scene.render.resolution_y=800
    if '--room' in sys.argv:
        context_camera(scene)
        scene.render.filepath=str(OUT/'room_frames'/'frame_')
    else:
        scene.render.filepath=str(OUT/'frames'/'frame_')
    bpy.ops.render.render(animation=True)
