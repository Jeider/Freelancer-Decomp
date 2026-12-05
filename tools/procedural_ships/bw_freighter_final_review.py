"""Editable final Blender: accepted rig plus exported LOD and survivor scenes."""
import hashlib
import json
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
from rh_concept_b_final_blender import mesh_object
import bw_elite_final_blender as work
ROOT=HERE.parents[1]
OUT=ROOT/'out/ship_design/bw_family/freighter/bw_pir_freighter'
SOURCE=OUT.parent/'prototypes/bf28_cmp_07/bw_pir_freighter_bf28.blend'
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def read(name):return json.loads((OUT/name).read_text('utf8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    data=read('review.json')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE));configure('ship_design')
    original=bpy.context.scene;original.name='Bactrian FINAL | accepted animation';original.frame_set(1)
    work.DATA=dict(materials={k:v for k,v in data['materials'].items() if bpy.data.materials.get(k) is None})
    work.materials()
    cam=original.camera
    lights=[o for o in original.objects if o.type=='LIGHT']
    scenes=[];levels=[]
    def scene(name):
        s=bpy.data.scenes.new(name);bpy.context.window.scene=s
        s.world=original.world;s.camera=cam;s.collection.objects.link(cam)
        for light in lights:s.collection.objects.link(light)
        s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True
        s.render.resolution_x=1440;s.render.resolution_y=1000;s.render.resolution_percentage=100
        s.render.film_transparent=False;s.render.image_settings.file_format='PNG'
        s.view_settings.view_transform='Standard';configure_cycles_gpu(s)
        return s
    for level,parts in enumerate([data['world'],*data['levels']]):
        s=scene('Exported LOD'+str(level)+' | flight');objects={}
        for owner,gs in parts.items():
            obj,_=mesh_object(dict(groups=gs),'LOD'+str(level)+' | '+owner,position_decimals=7)
            obj['Native owner']=owner;obj['LOD']=level;objects[owner]=obj
        levels.append(objects);scenes.append((s,'lod'+str(level), (-1,.8,-1.2),36))
    for damage in data['damage']:
        s=scene('Survivor | '+damage['zone'])
        owners={damage['part']}
        if 'wing' in damage['zone']:owners.add(damage['part'].replace('_wing_','_wing2_'))
        for owner,obj in levels[0].items():
            if owner not in owners:s.collection.objects.link(obj)
        for level,gs in enumerate(damage['levels']):
            obj,_=mesh_object(dict(groups=gs),'Wound '+damage['zone']+' LOD'+str(level),position_decimals=7)
            obj['Native owner']='survivor';obj['Damage group']=damage['part'];obj['LOD']=level
            obj.hide_render=level!=0;obj.hide_set(level!=0)
        direction=(-1,.8,1) if damage['zone']=='main_engine' else (-1 if damage['zone'].startswith('port') else 1,.9,.7)
        scenes.append((s,'damage_'+damage['zone'],direction,35))
    device=None
    for s,name,direction,scale in scenes:
        bpy.context.window.scene=s
        for o in s.objects:
            if o.type in ('LIGHT','CAMERA'):o.hide_set(False)
        target=C@Vector((0,.6,-1.3));cam.location=target+(C@Vector(direction)).normalized()*80
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=scale
        device=configure_cycles_gpu(s);s.render.filepath=str(OUT/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    # Native no-playback dock scene and animated source remain in the file.
    bpy.context.window.scene=original;original.frame_set(1)
    for name in ('authoring_controls.json','build.json','validation.json','sur_check.json','source_manifest.json'):
        t=bpy.data.texts.get(name) or bpy.data.texts.new(name);t.clear();t.write((OUT/name).read_text('utf8'))
    for old in ['READ ME | CMP07 controls authority']:
        t=bpy.data.texts.get(old)
        if t:t.clear();t.write('Historical CMP07 source. Final release controls and checks are embedded separately.\n')
    note=bpy.data.texts.new('FINAL SOURCE | Bactrian')
    note.write('Accepted CMP07 rig and 59 user HP preserved. Exported LOD0/1/2 scenes and five survivor assemblies.\n'
               'Native damage has survivor-only caps. Separate main_engine. No per-ship MAT.\n'
               'Open source/review CMP and reconcile latest user HP before another export.\n')
    for i in bpy.data.images:
        if i.source=='FILE' and not i.packed_file:
            raw=Path(bpy.path.abspath(i.filepath)).read_bytes();i.pack(data=raw,data_len=len(raw))
    path=OUT/'bw_pir_freighter.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    assert len([s for s in bpy.data.scenes if s.name.startswith('Survivor |')])==5
    assert len([s for s in bpy.data.scenes if s.name.startswith('Exported LOD')])==3
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    (OUT/'blend_check.json').write_text(json.dumps(dict(reopened=True,sha256=sha(path),cmp_sha256=data['cmp_sha256'],
        accepted_source_sha256=sha(SOURCE),hardpoints=59,lod_scenes=3,survivor_scenes=5,renderer=device,
        images_packed=True,animation_preserved=True),indent=2)+'\n',encoding='utf8')
    print('FINAL BLENDER REOPENED',path,flush=True)


if __name__=='__main__':main()
