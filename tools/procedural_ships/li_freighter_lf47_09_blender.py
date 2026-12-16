"""Edit and check the LF47/09 paired roof slides via blender_workspace."""
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Matrix
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_08_blender as prev
from li_freighter_lf47_06_blender import setup
from li_freighter_lf47_07_blender import editable,check_editable,OUT as PALETTE
from li_freighter_lf47_08_blender import lf,read,write,keys,inspect,validate,probe,extract_mesh

OUT=prev.OUT.parent/'lf47_09'
BLEND=OUT/'li_pir_freighter_09.blend'
GEOM=OUT/'geometry.json'
RELEASE=OUT/'release'
CAMS={
    'slide':((.66,1.30,.43),(0,3.98,-2.05),13.3,1600,1120),
    'plan':((0,1,.001),(0,3.9,-2.),13.34,1510,1120),
    'aft':((.23,.67,1),(0,3.82,-2.05),11.7,1400,1030),
    'wide':((1,.78,.62),(0,.99,-.48),30.81,1592,1030),
    'fore':((-.69,.89,-.64),(0,3.9,-2.08),14.7,1572,1092),
}


def source():
    data=read(GEOM)
    for path,digest in data['sources'].items():
        assert lf.sha(Path(path))==digest
    for m in data['materials'].values():
        if m['image']:
            m['image']=str(PALETTE/m['image'])
    return data


def edit(data):
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=setup()
    assert not inspect(scene,prev.source(),device)['errors']
    scene.name='li_pir_freighter   LF47 09'
    scene['revision']='LF47/09'
    scene['geometry_sha256']=lf.sha(GEOM)
    scene['source_blend_sha256']=lf.sha(prev.BLEND)
    lid=scene.objects['Roof lift']
    action=lid.animation_data.action
    for ob in list(lid.children):
        me=ob.data
        bpy.data.objects.remove(ob,do_unlink=True)
        if not me.users:
            bpy.data.meshes.remove(me)
    bpy.data.objects.remove(lid,do_unlink=True)
    if not action.users:
        bpy.data.actions.remove(action)
    hold=bpy.data.collections['08b  Upper cargo hold']
    rig=bpy.data.collections['10   Cargo lid control']
    rig.name='10   Cargo slides'
    mats={k:bpy.data.materials[k] for k in data['materials']}
    ease=[.5-.5*np.cos(t*np.pi/48) for t in range(49)]
    for sign,side,owner in [(-1,'L','BayDoor01_lod1'),(1,'R','BayDoor02_lod1')]:
        guide=bpy.data.objects.new(side+' Deck slide',None)
        rig.objects.link(guide)
        guide.empty_display_size=.18
        guide.empty_display_type='PLAIN_AXES'
        origin=lf.native(data['origins'][owner])
        end=origin+lf.native([sign*data['travel'],0,0])
        keys(guide,'location',[(241+i,origin.lerp(end,a)) for i,a in enumerate(ease)]+
                              [(313+i,end.lerp(origin,a)) for i,a in enumerate(ease)])
        for row in data['objects']:
            if row['owner']==owner:
                ob=lf.build_mesh(hold,row['label'],row['faces'],mats)
                ob['source_part']=owner
                ob.parent=guide
                ob.matrix_parent_inverse=Matrix.Translation(-origin)
    rigs=bpy.data.collections['Cameras and lights']
    for name,(direction,focus,scale,w,h) in CAMS.items():
        name='Cargo '+name
        cam=bpy.data.cameras.new(name)
        cam.type='ORTHO'
        ob=bpy.data.objects.new(name,cam)
        rigs.objects.link(ob)
        axis=lf.native(direction).normalized()
        cam.ortho_scale=scale
        ob.location=lf.native(focus)+58*axis
        ob.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.camera=scene.objects['Cargo slide']
    scene.frame_set(1)
    bpy.context.view_layer.update()
    return scene,device


def picture(scene,name,f,filename,scale):
    scene.frame_set(f)
    scene.camera=scene.objects['Cargo '+name]
    w,h=CAMS[name][-2:]
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    scene.render.filepath=str(OUT/(filename+'.jpg'))
    bpy.ops.render.render(write_still=True)


def levels(scene,data):
    if (RELEASE/'manifest.json').exists():
        raise FileExistsError('Keep issued LOD levels')
    payload=read(prev.RELEASE/'levels.json')
    scene.frame_set(1)
    leaves=[]
    for row in data['objects']:
        if row['owner'].startswith('BayDoor'):
            tris=extract_mesh(scene.objects[row['label']].data,False)
            leaves.append(dict(owner=row['owner'],label=row['label'],triangles=tris))
    for i,level in enumerate(payload['ship']):
        fixed=[o for o in level if not o['owner'].startswith('BayDoor')]
        if i==0:
            for o in fixed:
                assert extract_mesh(scene.objects[o['label']].data,False)==o['triangles']
        fixed.extend(o for o in leaves if not i or 'Lid liner' not in o['label'])
        payload['ship'][i]=fixed
    payload['sha256']=lf.sha(BLEND)
    write(RELEASE/'levels.json',payload)
    print('QA Levels',[sum(len(o['triangles']) for o in l) for l in payload['ship']])


def main():
    job=sys.argv[-1]
    data=source()
    if job in ('study','save'):
        scene,device=edit(data)
        report=validate(scene,data,device)
        if job=='study':
            write(OUT/'probe.json',report)
            scene.cycles.samples=6
            for name,f in [('slide',241),('slide',265),('slide',289),('plan',289),('wide',289)]:
                picture(scene,name,f,'test_'+name+str(f),55)
            return
        assert not report['errors'] and not report['contacts']
        assert report['rays']=={'241':{'lid':153},'289':{'floor':153}}
        if BLEND.exists():
            raise FileExistsError(BLEND)
        scene.render.filepath='//'
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
        scene,device=setup()
        checked=validate(scene,data,device)
        for k,m in report.pop('motion').items():
            assert np.allclose(m,checked['motion'][k],atol=2e-6)
        write(OUT/'motion.json',checked.pop('motion'))
        assert checked==report
        checked.update(sha256=lf.sha(BLEND),geometry=lf.sha(GEOM))
        write(OUT/'review.json',checked)
        levels(scene,data)
        return
    assert lf.sha(BLEND)==read(OUT/'review.json')['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=setup()
    if job=='gallery':
        scene.cycles.samples=12
        for view in CAMS:
            for frame in (241,265,289):
                picture(scene,view,frame,view+str(frame),100)
    if job=='movie':
        (OUT/'motion').mkdir(exist_ok=True)
        scene.cycles.samples=4
        for i in range(49):
            picture(scene,'slide',241+i,'motion/f%03d'%i,65)
    if job=='editable':
        editable(scene,data,OUT,BLEND,probe)
    if job=='check_editable':
        check_editable(data,OUT,BLEND,probe)


if __name__=='__main__':
    main()
