"""Edit the existing packed working scene and render both sides with temporary game props."""
import json
from pathlib import Path
import sys
import bpy
import numpy as np
from mathutils import Matrix
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_pir_elite_release_blender as base
from li_pir_elite_ingame_02_blender import load,read

out=base.WORK.parent/'ingame_03'
original=base.WORK.parent/'ingame_02/li_pir_elite_ingame_02.blend'
target=out/'li_pir_elite_ingame_03.blend'
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def palette(data):
    source=Path(sys.argv[sys.argv.index('--')+1]).parent
    if (source/'palette.json').exists():
        current=read(source/'palette.json')
        for image in current['images']:
            updated=bpy.data.images.load(str(source/image),check_existing=False)
            updated.pack()
            assert updated.packed_file
            for key,info in data['materials'].items():
                if info['image']==image:
                    mat=bpy.data.materials[key]
                    tex=next(node for node in mat.node_tree.nodes if node.type=='TEX_IMAGE')
                    previous=tex.image
                    tex.image=updated
                    if not previous.users:
                        bpy.data.images.remove(previous)
            updated.name=image
            updated.filepath='//'+image
        for key,values in current['materials'].items():
            data['materials'][key]['colour']=values
        text=bpy.data.texts.new('preview_palette.json')
        text.write(json.dumps(current,indent=2))
    for name,row in data['materials'].items():
        mat=bpy.data.materials[name]
        dc=tuple(c**2 for c in row['colour'])+(1.,)
        mat.diffuse_color=dc
        nodes=mat.node_tree.nodes
        nodes['Principled BSDF'].inputs['Base Color'].default_value=dc
        for n in nodes:
            if n.type=='MIX_RGB':
                n.inputs[2].default_value=dc


def update(scene,data,report):
    for key,row in report['changes'].items():
        obj=scene.objects[key]
        assert np.allclose(obj['Orientation'],row['before']['Orientation'])
        assert (obj.location-base.native(row['before']['Position'])).length<.00001
        obj.location=base.native(row['after']['Position'])
        obj['Orientation']=row['after']['Orientation']
        obj.rotation_euler=(0,0,0)
    for i,level in enumerate(data['ship']):
        group=bpy.data.collections['LOD'+str(i)+' Intact Root']
        obj=next(o for o in group.objects if level[o['id']]['label']=='Airframe')
        me=obj.data
        row=level[obj['id']]
        normals=[None]*len(me.loops)
        indices=report['vents'][i]['faces']
        for face,(mat,triangle) in zip(me.polygons,row['faces'],strict=True):
            for vi,li,v in zip(face.vertices,face.loop_indices,triangle,strict=True):
                normals[li]=base.native(v[3:6])
                if face.index in indices:
                    me.vertices[vi].co=base.native(v[:3])
                    me.uv_layers.active.data[li].uv=(v[6],1.-v[7])
        me.update()
        me.normals_split_custom_set(normals)
    for name in ('manifest.json','verified.json','controls.json','collision.json'):
        text=bpy.data.texts[name]
        text.clear()
        text.write((out/name).read_text('utf8'))
    base.configure(scene,'flight',0)
    scene.render.filepath=str(target.parent/'flight.png')
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)


def sample(scene,path):
    # Preview-only neutral materials. Nothing from this step enters the working file.
    groups=read(path)
    for i,piece in enumerate(groups):
        shade=(.30,.13,.245,.17)[i%4]
        mat=bpy.data.materials.new('Preview')
        mat.use_nodes=True
        shader=mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value=(.82*shade,.9*shade,shade,1.)
        shader.inputs['Metallic'].default_value=.48
        shader.inputs['Roughness'].default_value=.46
        points=[base.native(v) for tri in piece for v in tri]
        me=bpy.data.meshes.new('Preview')
        me.from_pydata(points,[],[(k,k+1,k+2) for k in range(0,len(points),3)])
        me.materials.append(mat)
        me.update()
        for key in ('HpWeapon03','HpWeapon04'):
            hp=scene.objects[key]
            obj=bpy.data.objects.new('Preview',me)
            scene.collection.objects.link(obj)
            obj.parent=hp.parent
            obj.location=hp.location
            basis=Matrix(np.array(hp['Orientation']).reshape(3,3))
            obj.rotation_euler=(C@basis@C.transposed()).to_euler()


def render(scene,label,path):
    sample(scene,path)
    scene.render.resolution_x=1104
    scene.render.resolution_y=736
    scene.render.resolution_percentage=100
    scene.cycles.samples=14
    views={
        'vent':((-1,.11,-.44),(-1.07,.35,-2.445),1.99,1,()),
        'vent_right':((1,.08,-.28),(1.07,.35,-2.445),2.27,1,()),
        'fold':((-.98,.22,.46),(-4.294,-1.47,3.54),2.63,76,()),
        'flight':((1,.14,-.38),(6.794,-2.48,4.0),2.84,1,()),
        'front':((.32,.08,-1),(6.794,-2.53,4.404),1.68,1,())}
    base.VIEWS.update(views)
    images={}
    for view in views:
        base.configure(scene,view,0)
        file=target.parent/(label+'_'+view+'.png')
        scene.render.filepath=str(file)
        bpy.ops.render.render(write_still=True)
        images[file.name]=base.sha(file)
    return images


def run():
    global target
    report=read(out/'manifest.json')
    assert base.sha(original)==report['source_blend']
    assert base.sha(out/'levels.json')==report['levels']
    data=read(out/'levels.json')
    controls=read(out/'controls.json')
    prop=Path(sys.argv[sys.argv.index('--')+1])
    path=prop.parent/'palette.json'
    if path.exists():
        current=read(path)
        if current['mat']!=report['source_mat']:
            directory=out/('palette_'+current['mat'][:8])
            directory.mkdir(exist_ok=True)
            target=directory/target.name
            (directory/'palette.json').write_text(path.read_text('utf8'),'utf8')
    scene,gpu=load(original)
    palette(data)
    if not target.exists():
        update(scene,data,report)
    scene,gpu=load(target)
    count=base.verify(scene,data)
    for key in ('controls.json','collision.json','manifest.json','verified.json'):
        assert json.loads(bpy.data.texts[key].as_string())==read(out/key)
    for h in controls['hardpoints']:
        obj=scene.objects[h['name']]
        assert obj.parent.name==h['owner'] and obj['Kind']==h['kind']
        assert np.allclose(obj['Orientation'],h['values']['Orientation'],atol=1.e-6)
        assert (obj.location-base.native(h['values']['Position'])).length<.00001
    checked=dict(reopened=True,scene=base.sha(target),base=base.sha(original),gpu=gpu,
                 controls=base.sha(out/'controls.json'),hp_checked=len(controls['hardpoints']),
                 triangles_checked=count,cmp=report['animated']['sha256'],edges=report['wire'])
    print(checked,flush=True)
    images=render(scene,'after',prop)
    scene,gpu=load(original)
    palette(data)
    images.update(render(scene,'before',prop))
    checked['renders']=images
    if path.exists():
        checked['mat']=current['mat']
    (target.parent/'blender.json').write_text(json.dumps(checked,indent=2)+'\n','utf8')


if __name__=='__main__':
    run()
