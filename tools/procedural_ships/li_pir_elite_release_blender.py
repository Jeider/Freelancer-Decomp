"""Editable export review of the intact ship, HUD lines and all five wounds."""
from pathlib import Path
import sys
import json
import bpy
import numpy as np
from mathutils import Vector
import blender_workspace

blender_workspace.configure('ship_design')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_pir_elite_dx_blender import make_part,motion,studio,native,material,sha

WORK=Path(__file__).resolve().parents[2]/'out/ship_design/li_elite/li_pir_elite/release_03'
SCENE=WORK/'li_pir_elite.blend'
REPORT=WORK/'blender.json'
DATA=WORK/'levels.json'
TAIL='Li_Spoiler_lod1'
UPPER='Li_Engine01_lod1'
LOWER='Li_Engine02_lod1'
PORT='Li_port_wing_lod1'
STAR='Li_star_wing_lod1'
DAMAGED=(TAIL,UPPER,LOWER,PORT,STAR)
VIEWS={
    'flight':((-.812,.367,.453),(0,-.04,1.3),20.5,1,()),
    'front':((-1,.69,-1.23),(0,-.39,1.86),21.8,1,()),
    'folded':((-1,.69,-1.23),(0,-.39,1.86),21.8,76,()),
    'hold':((-1.11,1.34,-.53),(0,.7,1.02),11.1,146,()),
    'aft':((-.71,.57,1.24),(0,.63,6.12),12.2,1,()),
    'lost':((-.71,.57,1.24),(0,.63,6.12),12.2,1,(TAIL,)),
    'upper':((-.71,.57,1.24),(0,.63,6.12),12.2,1,(UPPER,)),
    'both':((-.71,.57,1.24),(0,.63,6.12),12.2,1,(UPPER,TAIL)),
    'lower':((.62,-.51,1.1),(0,-.28,6.68),10.3,1,(LOWER,)),
    'wing':((-.87,.8,.41),(-2.01,-.43,2.1),12.6,1,(PORT,)),
    'star':((.87,.8,.41),(2.01,-.43,2.1),12.6,1,(STAR,)),
    'all':((-.812,.367,.453),(0,-.04,1.3),20.5,1,DAMAGED),
    'below':((.76,-.61,1),(0,-.08,4.52),14.9,1,DAMAGED),
}


def collection(scene,name):
    col=bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def assembly(part):
    if part.startswith('Li_port_wing'):
        return PORT
    if part.startswith('Li_star_wing'):
        return STAR
    return part


def build(scene,data,folder=WORK):
    mats={}
    for name,row in data['materials'].items():
        if row['image']:
            row['image']=str(folder/row['image'])
        mats[name]=material(name,row)
    rig=collection(scene,'Rig')
    parts={}
    positions={part:native(p) for part,p in data['origins'].items()}
    for part,origin in positions.items():
        parent='Root'
        for a,b in [('wing3','wing2'),('wing2','wing1'),('wing1','wing_poly'),('wing_poly','wing')]:
            if a in part:
                parent=part.replace(a,b)
                break
        offset=origin-positions[parent]
        parts[part]=make_part(part,rig,(offset.x,offset.z,-offset.y),parts.get(parent))
    wire=collection(scene,'HUD wire')
    wire.hide_viewport=wire.hide_render=True
    for part,lines in data['lines'].items():
        pos,idx=np.unique(np.array(lines).reshape(-1,3),axis=0,return_inverse=True)
        me=bpy.data.meshes.new('Wire '+part)
        me.from_pydata([native(p)-positions[part] for p in pos],idx.reshape(-1,2).tolist(),[])
        obj=bpy.data.objects.new('Wire '+part,me)
        wire.objects.link(obj)
        obj.parent=parts[part]
        obj.show_in_front=True
    controls=json.loads((folder/'controls.json').read_text('utf8'))
    hp=collection(scene,'Hardpoints')
    hp.hide_viewport=hp.hide_render=True
    for h in controls['hardpoints']:
        p=make_part(h['name'],hp,h['values']['Position'],parts[h['owner']])
        p['Orientation']=np.array(h['values']['Orientation']).ravel().tolist()
        p['Kind']=h['kind']
    for name in ('manifest','controls','collision','verified'):
        text=bpy.data.texts.new(name+'.json')
        text.write((folder/(name+'.json')).read_text('utf8'))
    for i,objs in enumerate(data['ship']):
        rows=[('',o) for o in objs]
        for cap,lods in data['caps'].items():
            rows.extend((cap,o) for o in lods[i])
        cols={}
        for j,(cap,row) in enumerate(rows):
            part=row['part']
            who=assembly(part)
            label=('Damage ' if cap else 'Intact ')+who
            if label not in cols:
                col=cols[label]=collection(scene,'LOD'+str(i)+' '+label)
                col['level']=i
                col['assembly']=who
                col['cap']=bool(cap)
                col.hide_viewport=col.hide_render=bool(i or cap)
            me=bpy.data.meshes.new(row['label'])
            verts,faces,uv,normals=[],[],[],[]
            lookup={}
            seen=set()
            indices=[]
            for mat,t in row['faces']:
                ids=[]
                for pt in t:
                    key=tuple(pt[:3])
                    if key not in lookup:
                        lookup[key]=len(verts)
                        verts.append(native(key)-positions[part])
                    ids.append(lookup[key])
                    normals.append(native(pt[3:6]))
                    uv.extend([pt[6],1-pt[7]])
                sig=tuple(sorted(ids))
                if sig in seen:
                    start=len(verts)
                    verts.extend(verts[k] for k in ids)
                    ids=[start,start+1,start+2]
                seen.add(sig)
                faces.append(ids)
                if mat not in me.materials:
                    me.materials.append(mats[mat])
                indices.append(me.materials.find(mat))
            me.from_pydata(verts,[],faces)
            assert not me.validate(),row['label']
            me.polygons.foreach_set('material_index',indices)
            me.uv_layers.new(name='NativeUV').data.foreach_set('uv',uv)
            me.polygons.foreach_set('use_smooth',[True]*len(faces))
            me.normals_split_custom_set(normals)
            obj=bpy.data.objects.new(row['label'],me)
            obj.parent=parts[part]
            obj['part']=part
            obj['id']=j
            cols[label].objects.link(obj)
    motion(scene)
    studio(scene)
    scene.render.resolution_x=1260
    scene.render.resolution_y=840
    scene.cycles.samples=10


def configure(scene,view,level):
    direction,point,scale,frame,lost=VIEWS[view]
    for col in scene.collection.children:
        if 'level' in col:
            hidden=col['level']!=level or bool(col['cap'])!=(col['assembly'] in lost)
            col.hide_viewport=col.hide_render=hidden
    scene.frame_set(frame)
    scene.camera.rotation_euler=(-native(direction)).to_track_quat('-Z','Y').to_euler()
    scene.camera.location=native(point)+native(direction).normalized()*45
    scene.camera.data.ortho_scale=scale


def verify(scene,data):
    assert all(im.packed_file for im in bpy.data.images if im.source=='FILE' and im.users)
    assert sum(len(o.data.edges) for o in bpy.data.collections['HUD wire'].objects)==sum(map(len,data["lines"].values()))
    assert len(bpy.data.collections['Hardpoints'].objects)==56
    total=0
    for c in scene.collection.children:
        if 'level' not in c:
            continue
        i=c['level']
        source=list(data['ship'][i])
        for details in data['caps'].values():
            source.extend(details[i])
        for ob in c.objects:
            row=source[ob['id']]
            assert ob.parent.name==row['part']
            me=ob.data
            assert len(me.polygons)==len(row['faces'])
            for face,(mat,tri) in zip(me.polygons,row['faces']):
                assert me.materials[face.material_index].name==mat
                for a,b,p in zip(face.vertices,face.loop_indices,tri):
                    target=native(p[:3])-native(data['origins'][row['part']])
                    assert (me.vertices[a].co-target).length<.00001
                    assert (me.uv_layers.active.data[b].uv-Vector((p[6],1-p[7]))).length<.00001
                total+=1
    assert total==sum(len(o['faces']) for levels in [data['ship'],*data['caps'].values()] for lod in levels for o in lod)
    for f,amount in [(76,1),(1,0)]:
        scene.frame_set(f)
        for side,wing in zip((-1,1),(PORT,STAR)):
            name=wing.replace('wing','wing3')
            pos=scene.objects[name].matrix_world.translation
            expected=native(data['origins'][name])+amount*native((-side*2.5,1.07,-.60))
            assert (pos-expected).length<.00001
    return total


def main():
    data=json.loads(DATA.read_text('utf8'))
    assert sha(DATA)==json.loads((WORK/'verified.json').read_text())['levels']
    if not SCENE.exists():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_workspace.configure('ship_design')
        scene=bpy.context.scene
        blender_workspace.configure_cycles_gpu(scene)
        build(scene,data)
        configure(scene,'flight',0)
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE),compress=True)
        REPORT.write_text(json.dumps(dict(scene=sha(SCENE),levels=sha(DATA),renders={})))
    report=json.loads(REPORT.read_text())
    assert sha(SCENE)==report['scene'] and sha(DATA)==report['levels']
    bpy.ops.wm.open_mainfile(filepath=str(SCENE),load_ui=False,use_scripts=False)
    blender_workspace.configure('ship_design')
    scene=bpy.context.scene
    report['gpu']=blender_workspace.configure_cycles_gpu(scene)
    report['triangles_checked']=verify(scene,data)
    report['reopened']=True
    REPORT.write_text(json.dumps(report,indent=2))
    names=[n for n in sys.argv if n in VIEWS] or list(VIEWS)
    for name in names:
        for i in ([0,1,2] if name in ('flight','front','lost','all') else [0]):
            tag=name+str(i)
            path=WORK/(tag+'.png')
            if path.exists() and report['renders'].get(tag)==sha(path):
                continue
            configure(scene,name,i)
            scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True)
            report['renders'][tag]=sha(path)
            REPORT.write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
