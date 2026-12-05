"""Extract the current DT16 working mesh and author its native CMP ownership."""
import hashlib
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure
configure('ship_design')
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT=HERE.parents[1]
TOPIC=ROOT/'out/ship_design/depot_terminal'
SOURCE=TOPIC/'prototypes/dt16_06/depot_terminal_dt16_hatch.blend'
OUT=TOPIC/'prototypes/dt16_cmp_01'
C=Matrix(((1,0,0),(0,0,-1),(0,1,0)))


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def owner(obj):
    group=obj['assembly']
    if group in ('Control tower | inhabited decks','Smallstation communications mast'):
        return 'upper_tower'
    if group=='Native lower module':return 'lower_tower'
    if group=='Continuous convex hull':return 'Root'
    center=sum((C.transposed()@(obj.matrix_world@v.co) for v in obj.data.vertices),Vector())/len(obj.data.vertices)
    if group=='Broad end perimeter and branching ribs' or 'gas miner service hatch' in group:
        return 'front_face' if center.z>0 else 'rear_face'
    if abs(center.x)<5:return 'Root'
    return 'port_bank' if center.x<0 else 'starboard_bank'


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    before=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    assert before==json.loads((SOURCE.parent/'validation.json').read_text('utf8'))['blend_sha256'],'Inspect manual source edits before export'
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False)
    configure('ship_design')
    scene=bpy.context.scene
    source_hp={o.name:[list(r) for r in o.matrix_world] for o in scene.objects if o.type=='EMPTY'}
    objects=[];materials={};counts=defaultdict(int);missing_uv=[]
    for obj in list(scene.objects):
        if obj.type!='MESH' or not obj.get('assembly'):continue
        name=owner(obj);obj['Native semantic owner']=name
        data=obj.data
        assert not obj.modifiers,obj.name
        if not data.uv_layers.active:
            layer=data.uv_layers.new(name='Native export missing UV repair')
            for face in data.polygons:
                normal=face.normal
                seed=Vector((0,0,1)) if abs(normal.z)<.8 else Vector((1,0,0))
                u=(seed-normal*seed.dot(normal)).normalized();v=normal.cross(u)
                for li in face.loop_indices:
                    p=data.vertices[data.loops[li].vertex_index].co
                    layer.data[li].uv=(p.dot(u)/18,p.dot(v)/18)
            missing_uv.append(obj.name)
        data.calc_loop_triangles()
        transform=C.transposed().to_4x4()@obj.matrix_world
        normal_matrix=transform.to_3x3().inverted().transposed()
        groups=defaultdict(list)
        for tri in data.loop_triangles:
            mat=data.materials[tri.material_index]
            mid=int(mat['native_material_crc'])
            materials[str(mid)]=dict(name=mat.get('native_material_name',mat.name),
                texture=mat.get('native_texture',''),library_hint=mat.get('external_library',''))
            loops=list(tri.loops)
            if transform.to_3x3().determinant()<0:loops=[loops[0],loops[2],loops[1]]
            corners=[]
            for li in loops:
                p=transform@data.vertices[data.loops[li].vertex_index].co
                n=(normal_matrix@data.corner_normals[li].vector).normalized()
                uv=data.uv_layers.active.data[li].uv
                corners.append([*p,*n,uv.x,1-uv.y])
            groups[mid].append(corners)
        groups=[dict(material=mid,unused=0,corners=ts) for mid,ts in sorted(groups.items())]
        count=sum(len(g['corners']) for g in groups);counts[name]+=count
        objects.append(dict(name=obj.name,owner=name,assembly=obj['assembly'],groups=groups))
    assert sum(counts.values())==9195,counts
    assert max(counts.values())<4096,counts
    places=json.loads((SOURCE.parent/'cargo_places.json').read_text('utf8'))['places']
    places=sorted(places,key=lambda p:(p['bottom'][0]>0,-p['bottom'][2]))
    collection=bpy.data.collections.new('Native CMP | 12 receiver centers')
    scene.collection.children.link(collection)
    receivers=[]
    for index,place in enumerate(places,1):
        side=1 if place['bottom'][0]>0 else -1
        # Local +Z points into the center wall; +Y remains vertically up.
        r=Matrix(((0,0,-side),(0,1,0),(side,0,0)))
        name=f'HpReceive{index:02d}'
        hp=bpy.data.objects.new(name,None);collection.objects.link(hp)
        hp.matrix_world=(C@r@C.transposed()).to_4x4()
        hp.location=C@Vector(place['bottom'])
        hp.empty_display_type='ARROWS';hp.empty_display_size=2
        hp['Native semantic owner']='Root'
        hp['Purpose']='Visual container center at bottom; local +Z enters solid wall, +Y up'
        hp['Bay']=place['id']
        receivers.append(dict(name=name,bay=place['id'],number=index,
            center=place['bottom'],entry=place['mouth'],inward=[-side,0,0],
            orientation=[list(row) for row in r],owner='Root',kind='Fixed'))
    bpy.context.view_layer.update()
    hardpoints=[]
    for obj in scene.objects:
        if obj.type!='EMPTY' or not obj.name.startswith('Hp'):continue
        transform=C.transposed().to_4x4()@obj.matrix_world@C.to_4x4()
        hardpoints.append(dict(name=obj.name,owner='Root',kind='Fixed',
            position=list(transform.translation),orientation=[list(row) for row in transform.to_3x3()]))
        obj['Native semantic owner']='Root'
    assert len(hardpoints)==36
    by_name={h['name']:h for h in hardpoints}
    for r in receivers:
        assert np.allclose(by_name[r['name']]['position'],r['center'],atol=5e-6,rtol=0)
        assert np.allclose(by_name[r['name']]['orientation'],r['orientation'],atol=1e-6,rtol=0)
    assert all([list(r) for r in bpy.data.objects[name].matrix_world]==matrix for name,matrix in source_hp.items())
    for obj in scene.objects:
        if obj.type=='MESH' and not obj.get('assembly'):
            obj['Export excluded']='Scale reference cargo; not fixed terminal geometry'
    report=dict(source=str(SOURCE),source_sha256=before,objects=objects,materials=materials,
        triangles_by_part=dict(counts),triangles=sum(counts.values()),hardpoints=hardpoints,
        receivers=receivers,source_hardpoints_preserved=list(source_hp),
        axes='Freelancer Y up, +Z front; tower aft at negative Z',
        missing_uv_repaired=missing_uv,runtime_implemented=False,animations=False)
    write('geometry.json',report)
    scene.name='DT16 CMP01 | components and 12 receiver centers'
    note=bpy.data.texts.new('AUTHORING | DT16 CMP01 native components')
    note.write(json.dumps({k:v for k,v in report.items() if k!='objects'},ensure_ascii=False,indent=2))
    target=OUT/'depot_terminal_dt16_cmp.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False,use_scripts=False)
    configure('ship_design')
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    assert all(bpy.data.objects[r['name']].get('Bay')==r['bay'] for r in receivers)
    write('source_check.json',dict(source_sha256=before,source_unchanged=hashlib.sha256(SOURCE.read_bytes()).hexdigest()==before,
        working_blend=str(target),working_blend_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        reopened=True,packed_textures=True,triangles_by_part=dict(counts),hardpoints=len(hardpoints)))
    print(json.dumps(dict(parts=dict(counts),hardpoints=len(hardpoints)),indent=2),flush=True)


if __name__=='__main__':main()
