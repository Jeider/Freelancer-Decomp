"""DT16/06: native gas-miner hatch, quiet tower cladding and reversed layout.

Edit the accepted working Blend locally. Keep cargo and all other hull geometry.
No native export, live game changes or final archival save.
"""
import copy
import hashlib
import json
import math
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import depot_terminal_dt16_facade as previous
from depot_terminal_dt16_facade import skin, part, native, C, M, STATION, D
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_06'
REFERENCE=TOPIC/'analysis/gas_miner_hatch'
SOURCE=TOPIC/'prototypes/dt16_05/depot_terminal_dt16_facade.blend'
SOURCE_SHA='92e61bfa15e41397504cb96e405a6128c26c48d27ff35e921e02f02b78a008ca'


def mesh_hash(obj):
    h=hashlib.sha256()
    for row in ([v.co[:] for v in obj.data.vertices],
        [list(p.vertices) for p in obj.data.polygons],
        [p.material_index for p in obj.data.polygons],
        [m.name if m else None for m in obj.data.materials],
        [[loop.uv[:] for loop in layer.data] for layer in obj.data.uv_layers]):
        h.update(json.dumps(row).encode())
    return h.hexdigest()


def import_materials():
    table=json.loads((REFERENCE/'materials.json').read_text('utf8'))
    for mid in (4073089810,4068125644):
        row=table[str(mid)]
        mat=native.material(row['name']+' | gas miner hatch',row['colour'])
        mat['native_material_crc']=str(mid)
        mat['native_material_name']=row['name']
        mat['native_texture']=row['texture']
        mat['external_library']='solar/solar_mat_misc01.mat'
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(row['image'],check_existing=True);tex.image.pack()
        tint=mat.node_tree.nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1;tint.inputs[2].default_value=(*row['colour'],1)
        mat.node_tree.links.new(tex.outputs['Color'],tint.inputs[1])
        mat.node_tree.links.new(tint.outputs[0],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
        native.NATIVE[mid]=mat
    M.update(pale=bpy.data.materials['STADTLS2_128G'],
        plate=bpy.data.materials['STADTL1_256'],
        light_olive=bpy.data.materials['STADTL1_256LDr'])


def hatches():
    groups=json.loads((REFERENCE/'hatch_geometry.json').read_text('utf8'))
    coords=np.concatenate([np.asarray(g['corners'])[:,:,:3].reshape(-1,3) for g in groups])
    scale=18/np.linalg.norm(coords[:,:2],axis=1).max()
    rear_z=float(coords[:,2].max())
    removed=[]
    for obj in list(STATION):
        if obj.get('assembly') in ('Circular service face','Rear circular service face'):
            removed.append(obj.name);STATION.remove(obj);bpy.data.objects.remove(obj,do_unlink=True)
    # Native face has a 12-sided vent annulus and two closed leaves. Its original
    # throat ends behind the leaves; exclude that long tunnel from this service hatch.
    ring=[g for g in groups if g['part'].startswith('main_')]
    doors=[g for g in groups if g['part'].startswith('dock01_door')]
    # Trace the source annulus' outer boundary for a short return to the hull.
    edges=Counter();positions={}
    for group in ring:
        for tri in group['corners']:
            keys=[tuple(round(c,3) for c in v[:3]) for v in tri]
            for key,corner in zip(keys,tri):positions[key]=corner[:3]
            for a,b in zip(keys,keys[1:]+keys[:1]):edges[tuple(sorted((a,b)))]+=1
    outer=[edge for edge,count in edges.items() if count==1 and
        min(math.hypot(p[0],p[1]) for p in edge)>45]
    assert outer
    errors=[]
    for label,z,n in [('Rear',-D-6,-1),('Front',D,1)]:
        part.GROUP=label+' | gas miner service hatch'
        collection=bpy.data.collections.new('Station | '+part.GROUP)
        bpy.context.scene.collection.children.link(collection)
        rotation=Matrix.Identity(3) if n==-1 else Matrix.Diagonal((-1,1,-1))
        origin=Vector((0,-10,z-n*.7))
        transform=(C@rotation@C.transposed()).to_4x4()
        transform=transform@Matrix.Diagonal((scale,scale,scale,1))
        transform.translation=C@(origin-rotation@Vector((0,0,rear_z*scale)))
        for title,source in [('ventilation annulus',ring),('closed native leaves',doors)]:
            obj=part.keep(native.native_mesh(label+' | '+title,source));obj.matrix_world=transform
            for old in list(obj.users_collection):old.objects.unlink(obj)
            collection.objects.link(obj)
            source_corners=[v for g in source for tri in g['corners'] for v in tri]
            error=max((uv.uv-Vector((corner[6],1-corner[7]))).length
                for uv,corner in zip(obj.data.uv_layers.active.data,source_corners))
            assert error<1e-6;errors.append(error)
        points=[];faces=[]
        for a,b in outer:
            pa,pb=[origin+rotation@(Vector(positions[p])-Vector((0,0,rear_z)))*scale for p in (a,b)]
            qa,qb=pa.copy(),pb.copy();qa.z=qb.z=z-n*.15
            start=len(points);points.extend((tuple(pa),tuple(pb),tuple(qb),tuple(qa)))
            faces.append(tuple(range(start,start+4)))
        obj=part.mesh(label+' | fitted outer return',points,faces,M['plate'])
        previous.edge_uv(obj,18)
        for old in list(obj.users_collection):old.objects.unlink(obj)
        collection.objects.link(obj)
    return dict(removed=removed,source_triangles=128,uniform_scale=float(scale),
        outer_radius=18,door_back_depth=.7,outer_return_edges=len(outer),
        native_uv_max_error=max(errors),native_uv_unchanged=True)


def tower():
    changed=[]
    tower_objects=[o for o in STATION if o.get('assembly') in
        ('Control tower | inhabited decks','Smallstation communications mast')]
    for obj in tower_objects:
        if obj.get('assembly')!='Control tower | inhabited decks':continue
        slots=[i for i,m in enumerate(obj.data.materials) if m and
            str(m.get('native_texture','')).lower().startswith('stadtls1_128')]
        if not slots:continue
        for i in slots:
            obj.data.materials[i]=M['light_olive'] if 'cantilever' in obj.name else M['pale']
        skin.metric_uv(obj,18)
        changed.append(obj.name)
    stem=bpy.data.objects['Tower | tapered occupied stem']
    points=[C.transposed()@(stem.matrix_world@v.co) for v in stem.data.vertices]
    old_center=(min(p.z for p in points)+max(p.z for p in points))/2
    new_center=-51.0
    transform=(C@Matrix.Diagonal((-1,1,-1))@C.transposed()).to_4x4()
    transform.translation=C@Vector((0,0,new_center+old_center))
    for obj in tower_objects:obj.matrix_world=transform@obj.matrix_world
    housing=bpy.data.objects['Roof central housing 0']
    housing.location+=C@Vector((0,0,old_center-new_center))
    bpy.context.view_layer.update()
    assert not any(str(o.data.materials[p.material_index].get('native_texture','')).lower().startswith('stadtls1_128')
        for o in tower_objects if o.get('assembly')=='Control tower | inhabited decks'
        for p in o.data.polygons)
    return dict(reclad_objects=changed,moved_objects=[o.name for o in tower_objects],
        old_center_z=old_center,new_center_z=new_center,rotation_degrees=180,
        moved_roof_panel=housing.name,front_direction='Native +Z; former rear end',
        cargo_moved=False)


def main():
    assert shutil.disk_usage(ROOT).free>4*1024**3
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA,'Source has manual changes; inspect before replacing.'
    OUT.mkdir(parents=True,exist_ok=True);part.OUT=OUT
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),load_ui=False,use_scripts=False);native.configure('ship_design')
    STATION[:]=[o for o in bpy.context.scene.objects if o.type=='MESH' and o.get('assembly')]
    before={o.name:dict(mesh=mesh_hash(o),matrix=[list(row) for row in o.matrix_world]) for o in bpy.context.scene.objects if o.type=='MESH'}
    controls={o.name:[list(row) for row in o.matrix_world] for o in bpy.context.scene.objects if o.type=='EMPTY'}
    import_materials();hatch=hatches();tower_report=tower()
    allowed=set(hatch['removed'])|set(tower_report['reclad_objects'])
    moved=set(tower_report['moved_objects'])|{tower_report['moved_roof_panel']}
    unchanged=0
    for name,row in before.items():
        if name in allowed:continue
        obj=bpy.data.objects[name]
        assert mesh_hash(obj)==row['mesh'],name
        if name not in moved:assert [list(r) for r in obj.matrix_world]==row['matrix'],name
        unchanged+=1
    assert controls=={o.name:[list(row) for row in o.matrix_world] for o in bpy.context.scene.objects if o.type=='EMPTY'}
    cargo=json.loads((SOURCE.parent/'cargo_places.json').read_text('utf8'))
    part.PLAN=copy.deepcopy(part.INPUT['plan'])
    for bay,place in zip(part.PLAN['bays'],cargo['places']):
        assert bay['id']==place['id']
        bay['mouth_center']=place['mouth'];bay['seated_center']=place['bottom']
    lower=bpy.data.objects['Lower module | exact trading_outpost']
    body=next(o for o in STATION if o.get('assembly')=='Continuous convex hull')
    report=part.checks(body,lower);report.pop('requested_triangle_target')
    report.update(previous_blend_sha256=SOURCE_SHA,source=str(SOURCE),hatch=hatch,tower=tower_report,
        unchanged_meshes_checked=unchanged,controls_unchanged=True,uv_metric=skin.uv_checks(),
        triangle_limit=previous.LIMIT,gas_miner_source=json.loads((REFERENCE/'source.json').read_text('utf8')))
    assert report['station_triangles']<=report['triangle_limit']
    donor=report['gas_miner_source']
    assert hashlib.sha256(Path(donor['path']).read_bytes()).hexdigest()==donor['sha256']
    scene=bpy.context.scene;scene.name='DT16 06 | gas miner hatch and aft tower'
    report['gpu']=native.configure_cycles_gpu(scene)
    note=bpy.data.texts.new('AUTHORING | DT16 06 local changes and checks')
    note.write(json.dumps(report,ensure_ascii=False,indent=2))
    native.aim(scene,(-1,.65,1.6),(0,-2,0),260)
    for obj in scene.objects:obj.select_set(False)
    bpy.context.view_layer.objects.active=None
    path=OUT/'depot_terminal_dt16_hatch.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);native.configure('ship_design')
    assert not bpy.data.actions
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report.update(reopened=True,packed_textures=True,blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    part.write('validation.json',report)
    shutil.copyfile(SOURCE.parent/'cargo_places.json',OUT/'cargo_places.json')
    print(json.dumps({k:v for k,v in report.items() if k not in ('gas_miner_source','tower')},indent=2),flush=True)
    if '--no-render' in sys.argv:return
    scene=bpy.context.scene;native.configure_cycles_gpu(scene)
    for name,direction,center,width in [
        ('front_native',(-1,.65,1.6),(0,-2,0),260),
        ('front_hatch',(0,.04,1),(0,-10,D),46),
        ('hatch_oblique',(-.4,.15,1),(0,-10,D),55),
        ('tower_detail',(-1,.3,1.4),(0,30,-47),73),
        ('top_layout',(0,1,.00001),(0,0,0),200),
        ('side_layout',(1,.35,0),(0,0,0),205),
        ('rear_native',(1,.6,-1.5),(0,-2,0),260)]:
        part.render(scene,name,direction,center,width)
    scene.view_layers[0].material_override=native.material('Review clay 06',(.47,.52,.52))
    part.render(scene,'hatch_clay',(-.4,.15,1),(0,-10,D),55)
    print('DT16 revision 06 ready',flush=True)


if __name__=='__main__':main()
