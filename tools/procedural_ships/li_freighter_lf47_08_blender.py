"""Edit the LF47/07 working model in memory. Run via blender_workspace."""
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import li_freighter_lf47_07_blender as prev
from li_freighter_lf47_07_blender import lf,read,write,keys,inspect,extract_mesh,reduced_mesh

OUT=prev.OUT.parent/'lf47_08'
BLEND=OUT/'li_pir_freighter_08.blend'
GEOM=OUT/'geometry.json'
RELEASE=OUT/'release'
CAMS={
    'lift':((1,.78,.62),(0,5.99,-1.84),16.7,1580,1110),
    'rim':((1,.16,0),(0,5.72,-1.81),17.81,1592,968),
    'down':((.29,1,.41),(0,4.0,-2.16),12.65,1440,1230),
    'wide':((1,.54,.75),(0,2.77,-.22),29.95,1720,1060),
    'well':((.55,1,.62),(0,3.8,-1.64),9.35,1392,1180),
    'overview':((-1,.62,-.51),(0,1.93,-.62),31.4,1776,1124),
    'port_lift':((-1,.69,.36),(0,5.87,-1.83),16.81,1560,1110),
    'profile':((1,0,0),(0,2.54,-.05),32.7,1752,980),
}


def source():
    data=read(GEOM)
    for path,digest in data['sources'].items():
        assert lf.sha(Path(path))==digest
    for m in data['materials'].values():
        if m['image']:
            m['image']=str(prev.OUT/m['image'])
    return data


def edit(data):
    bpy.ops.wm.open_mainfile(filepath=str(prev.BLEND))
    scene,device=prev.prev.setup()
    prior=prev.source()
    assert not inspect(scene,prior,device)['errors']
    scene.name='li_pir_freighter   LF47 08'
    scene['revision']='LF47/08'
    scene['geometry_sha256']=lf.sha(GEOM)
    scene['source_blend_sha256']=lf.sha(prev.BLEND)
    former={r['label']:r for r in prior['objects']}
    keep={r['label'] for r in data['objects'] if r==former.get(r['label'])}
    for name in former:
        if name not in keep:
            ob=scene.objects[name]
            me=ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            if not me.users:
                bpy.data.meshes.remove(me)
    for name in ('L Side hatch','R Side hatch'):
        ob=scene.objects[name]
        action=ob.animation_data.action
        bpy.data.objects.remove(ob,do_unlink=True)
        if not action.users:
            bpy.data.actions.remove(action)
    hold=bpy.data.collections['08b  Cargo hold']
    hold.name='08b  Upper cargo hold'
    rig=bpy.data.collections[prev.DYNAMIC]
    rig.name='10   Cargo lid control'
    lid=bpy.data.objects.new('Roof lift',None)
    rig.objects.link(lid)
    lid.empty_display_size=.18
    lid.empty_display_type='PLAIN_AXES'
    origin=lf.native(data['origins']['BayDoor01_lod1'])
    lid.location=origin
    angle=data['angle']
    q=[.5-.5*np.cos(t*np.pi/48) for t in range(49)]
    keys(lid,'rotation_euler',[(241+i,(-angle*a,0,0)) for i,a in enumerate(q)]+
                          [(313+i,(-angle*(1-a),0,0)) for i,a in enumerate(q)])
    mats={k:bpy.data.materials[k] for k in data['materials']}
    for row in data['objects']:
        if row['label'] in keep:
            continue
        ob=lf.build_mesh(hold,row['label'],row['faces'],mats)
        ob['source_part']=row['owner']
        if row['owner'].startswith('BayDoor'):
            ob.parent=lid
            ob.matrix_parent_inverse=Matrix.Translation(-origin)
    rigs=bpy.data.collections['Cameras and lights']
    for name,(direction,focus,scale,w,h) in CAMS.items():
        name='Deck '+name
        cam=bpy.data.cameras.new(name)
        cam.type='ORTHO'
        ob=bpy.data.objects.new(name,cam)
        rigs.objects.link(ob)
        axis=lf.native(direction).normalized()
        cam.ortho_scale=scale
        ob.location=lf.native(focus)+58*axis
        ob.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
    scene.camera=scene.objects['Deck lift']
    scene.frame_set(1)
    bpy.context.view_layer.update()
    return scene,device


def probe(scene,data):
    static=[]
    moving=[]
    motion={}
    hits=[]
    scene.frame_set(1)
    for row in data['objects']:
        ob=scene.objects[row['label']]
        if row['owner'].startswith('BayDoor'):
            moving.append(ob)
        else:
            static.append((ob.name,BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())))
    door_meshes=('L Deck lid','R Deck lid') if 'travel' in data else ('Deck lid','Crown rib')
    for f in range(1,362):
        scene.frame_set(f)
        for name in (*door_meshes,'L Fan casting','R Fan casting'):
            ob=scene.objects[name]
            motion.setdefault(ob['source_part'],[]).append([list(v) for v in ob.matrix_world])
        if 241<=f<=289:
            opposite=[]
            for ob in moving:
                pts=[ob.matrix_world@v.co for v in ob.data.vertices]
                tree=BVHTree.FromPolygons(pts,[list(p.vertices) for p in ob.data.polygons])
                if 'travel' in data:
                    for other,bvh in opposite:
                        if other['source_part']!=ob['source_part'] and tree.overlap(bvh):
                            hits.append([f,ob.name,other.name])
                    opposite.append((ob,tree))
                for name,other in static:
                    if tree.overlap(other):
                        hits.append([f,ob.name,name])
    print('QA swept',len(hits),hits[:6])
    rays={}
    for f in (241,289):
        scene.frame_set(f)
        dg=bpy.context.evaluated_depsgraph_get()
        results={}
        for x in np.linspace(-.9,.9,9):
            for z in np.linspace(-3.78,.44,17):
                hit,p,n,idx,obj,mat=scene.ray_cast(dg,lf.native((x,15,z)),Vector((0,0,-1)),distance=17.)
                assert hit
                kind='lid' if obj.get('source_part','').startswith('BayDoor') else 'floor' if p.z<1.5 else obj.name
                results[kind]=results.get(kind,0)+1
        print('QA rays',f,results)
        rays[str(f)]=results
    scene.frame_set(1)
    return dict(motion=motion,contacts=hits,rays=rays)


def picture(scene,name,f,filename,scale):
    scene.frame_set(f)
    scene.camera=scene.objects['Deck '+name]
    w,h=CAMS[name][-2:]
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.resolution_percentage=scale
    scene.render.use_persistent_data=True
    scene.render.filepath=str(OUT/(filename+'.jpg'))
    bpy.ops.render.render(write_still=True)


def validate(scene,data,device):
    result=inspect(scene,data,device)
    result.update(probe(scene,data))
    print('QA mesh problems',result['errors'])
    return result


def levels(scene,data):
    previous=read(prev.OUT/'release'/'levels.json')
    old={r['label']:r for r in prev.source()['objects']}
    ship=[[],[],[]]
    scene.frame_set(1)
    for row in data['objects']:
        label=row['label']
        ob=scene.objects[label]
        tris=extract_mesh(ob.data,False)
        for i,level in enumerate(ship):
            if i and row==old.get(label):
                level.extend(x for x in previous['ship'][i] if x['label']==label)
                continue
            if i and ('Hold web' in label or 'Lid liner' in label or 'Floor track' in label):
                continue
            part=tris
            if i and label=='Main pressure hull':
                part=reduced_mesh(scene,ob,.55 if i==1 else .27)
            if i and label=='Power house':
                part=reduced_mesh(scene,ob,.54 if i==1 else .27)
            if i and label.startswith(('Aft ','Forward ')):
                part=reduced_mesh(scene,ob,.66 if i==1 else .36)
            level.append(dict(owner=row['owner'],label=label,triangles=part))
    for owner,rows in data['caps'].items():
        for row,part in zip(rows,previous['caps'][owner][0]):
            assert extract_mesh(scene.objects[owner+' '+row['label']].data,False)==part['triangles']
    print('QA Levels',[sum(len(o['triangles']) for o in l) for l in ship])
    if (RELEASE/'manifest.json').exists():
        raise FileExistsError('Keep issued LOD levels')
    write(RELEASE/'levels.json',dict(sha256=lf.sha(BLEND),ship=ship,caps=previous['caps']))


def main():
    job=sys.argv[-1]
    data=source()
    if job in ('study','save','probe'):
        scene,device=edit(data)
        report=validate(scene,data,device)
        if job!='save':
            write(OUT/'probe.json',report)
            if job=='study':
                scene.cycles.samples=6
                for view,f in [('lift',289),('lift',241),('profile',289),('well',289),('rim',265),('overview',1)]:
                    picture(scene,view,f,'test_'+view+str(f),55)
            return
        assert not report['errors'] and not report['contacts']
        assert report['rays']=={'241':{'lid':153},'289':{'floor':153}}
        if BLEND.exists():
            raise FileExistsError(BLEND)
        scene.render.filepath='//'
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND),compress=True)
        bpy.ops.wm.open_mainfile(filepath=str(BLEND))
        scene,device=prev.prev.setup()
        checked=validate(scene,data,device)
        for k,m in report.pop('motion').items():
            assert np.allclose(m,checked['motion'][k],atol=2e-6)
        write(OUT/'motion.json',checked.pop('motion'))
        assert checked==report
        checked.update(sha256=lf.sha(BLEND),geometry=lf.sha(GEOM))
        write(OUT/'review.json',checked)
        print('QA saved',checked['sha256'])
        return
    assert lf.sha(BLEND)==read(OUT/'review.json')['sha256']
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    scene,device=prev.prev.setup()
    if job=='gallery':
        scene.cycles.samples=12
        for view in CAMS:
            for frame in (241,289):
                picture(scene,view,frame,view+str(frame),100)
        picture(scene,'lift',265,'lift265',100)
    if job=='movie':
        (OUT/'motion').mkdir(exist_ok=True)
        scene.cycles.samples=4
        for i in range(49):
            picture(scene,'lift',241+i,'motion/f%03d'%i,65)
    if job=='levels':
        levels(scene,data)
    if job=='editable':
        prev.editable(scene,data,OUT,BLEND,probe)
    if job=='check_editable':
        prev.check_editable(data,OUT,BLEND,probe)


if __name__=='__main__':
    main()
