"""Edit DT16 locally: correctly facing windows, branch UVs and working gas-miner docks."""
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path
from collections import defaultdict

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(HERE.parent))
from blender_workspace import configure,configure_cycles_gpu
configure('ship_design')
import bpy
import bmesh
import numpy as np
from mathutils import Matrix,Vector
import depot_terminal_dt16_facade as facade
from depot_terminal_dt16_facade import skin,part,native,C,M,STATION,D

ROOT=HERE.parents[1]
TOPIC=ROOT/'out/ship_design/depot_terminal'
SOURCE=TOPIC/'prototypes/dt16_cmp_01'
OUT=TOPIC/'prototypes/dt16_cmp_02'
REF=TOPIC/'analysis/dock_02'
EDGES=[((29,-11),(47,-11),2.6),((29,-11),(11.5,5.7),2.9),
    ((29,-11),(14,-23.4),2.9),((47,-11),(53,-4.5),2.5),
    ((47,-11),(52,-20),2.5),((29,-11),(29,-24),2.2),
    ((23,-5.3),(34,1.3),2.5)]


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,
        default=lambda x:x.tolist())+'\n',encoding='utf8')


def clip(poly,axis,bound,greater):
    result=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        da,db=a.dot(axis)-bound,b.dot(axis)-bound
        ia=da>=-1e-9 if greater else da<=1e-9
        ib=db>=-1e-9 if greater else db<=1e-9
        if ia:result.append(a)
        if ia!=ib:result.append(a+(b-a)*(da/(da-db)))
    return result


def split_rectangle(poly,a,u,v,length,width):
    current=poly;outside=[]
    for axis,bound,greater in [(u,a.dot(u)+1.8,True),(u,a.dot(u)+length-1.8,False),
        (v,a.dot(v)-width/2,True),(v,a.dot(v)+width/2,False)]:
        if not current:break
        other=clip(current,axis,bound,not greater)
        if len(other)>2:outside.append(other)
        current=clip(current,axis,bound,greater)
    return current,outside


def branch_uv(obj):
    """Partition only UV charts along the real branches, keeping their union outline."""
    data=obj.data;data.calc_loop_triangles()
    points=[];faces=[];coords=[];slots=[];area_before=area_after=0
    joints=bpy.data.materials['STADTLS2_128G']
    materials=list(data.materials)+[joints]
    segments=[]
    for a,b,w in EDGES:
        a,b=Vector((*a,0)),Vector((*b,0));u=(b-a).normalized()
        segments.append((a,u,Vector((-u.y,u.x,0)),(b-a).length,w))
    for triangle in data.loop_triangles:
        poly=[C.transposed()@data.vertices[i].co for i in triangle.vertices]
        normal=C.transposed()@triangle.normal
        area_before+=(poly[1]-poly[0]).cross(poly[2]-poly[0]).length/2
        fields=[]
        if abs(normal.z)>.99:
            remain=[poly]
            for a,u,v,length,width in segments:
                remainder=[]
                for polygon in remain:
                    inside,outside=split_rectangle(polygon,a,u,v,length,width)
                    if len(inside)>2:fields.append((inside,a,u,v,triangle.material_index))
                    remainder.extend(outside)
                remain=remainder
            for polygon in remain:
                fields.append((polygon,Vector(),Vector((1,0,0)),Vector((0,1,0)),len(materials)-1))
        else:
            # A continuous length/height chart for each straight side of the beam.
            u=Vector((-normal.y,normal.x,0)).normalized()
            if u.x<-.001 or (abs(u.x)<.001 and u.y<0):u=-u
            v=Vector((0,0,1))
            fields=[(poly,Vector(),u,v,triangle.material_index)]
        for polygon,a,u,v,slot in fields:
            for i in range(1,len(polygon)-1):
                tri=[polygon[0],polygon[i],polygon[i+1]]
                area=(tri[1]-tri[0]).cross(tri[2]-tri[0]).length/2
                if area<1e-8:continue
                area_after+=area
                start=len(points);points.extend(C@p for p in tri);faces.append((start,start+1,start+2))
                coords.extend((((p-a).dot(u)/18,.25+(p-a).dot(v)/18) for p in tri));slots.append(slot)
    assert abs(area_before-area_after)<.001,(obj.name,area_before,area_after)
    replacement=bpy.data.meshes.new(obj.name+' | branch-aligned UV')
    replacement.from_pydata(points,[],faces)
    for mat in materials:replacement.materials.append(mat)
    uv=replacement.uv_layers.new(name='Continuous branch directions, square texels')
    for loop,value in zip(uv.data,coords):loop.uv=value
    for face,slot in zip(replacement.polygons,slots):face.material_index=slot
    # Clipping can leave microscopic junction edges which collapse in native
    # float32 coordinates. Weld and dissolve them in the connected source mesh.
    bm=bmesh.new();bm.from_mesh(replacement)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0001)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0001)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.to_mesh(replacement);bm.free();replacement.update()
    obj.data=replacement;obj['Branch UV follows actual directions']=True
    area_final=sum(p.area for p in replacement.polygons)
    assert abs(area_final-area_before)<.01
    return dict(name=obj.name,area_error=abs(area_before-area_final),triangles=len(replacement.polygons))


def windows():
    fixed=[];checked=[]
    for obj in STATION:
        if not obj.get('native_window_strip'):continue
        points=[C.transposed()@(obj.matrix_world@obj.data.vertices[i].co) for i in obj.data.polygons[0].vertices]
        center=sum(points,Vector())/len(points)
        normal=(points[1]-points[0]).cross(points[2]-points[0]).normalized()
        if 'field windows' in obj.name:outward=Vector((0,0,math.copysign(1,center.z)))
        elif 'accommodation' in obj.name or 'collar outside' in obj.name:
            outward=Vector((math.copysign(1,center.x),0,0))
        elif 'collar front' in obj.name:outward=Vector((0,0,1))
        else:outward=Vector((center.x,0,center.z+47))
        if normal.dot(outward)<0:
            bm=bmesh.new();bm.from_mesh(obj.data)
            bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
            bm.to_mesh(obj.data);bm.free();obj.data.update();fixed.append(obj.name)
        face=obj.data.polygons[0]
        corners=[C.transposed()@(obj.matrix_world@obj.data.vertices[i].co) for i in face.vertices]
        assert (corners[1]-corners[0]).cross(corners[2]-corners[0]).dot(outward)>0,obj.name
        checked.append(obj.name)
    # This pale backing was also facing inward, exposing the dark boolean cap.
    backing=bpy.data.objects['Tower | recessed front structure | technical inset']
    bm=bmesh.new();bm.from_mesh(backing.data)
    world_rotation=C.transposed()@backing.matrix_world.to_3x3()
    for face in bm.faces:
        if (world_rotation@face.normal).z<0:face.normal_flip()
    bm.to_mesh(backing.data);bm.free();backing.data.update()
    backing.location+=C@Vector((0,0,.02))
    return dict(fixed=fixed,checked=checked,tower_backing_outward=True,tower_backing_offset=.02)


def export(scene):
    objects=[];counts=defaultdict(int);materials={}
    for obj in scene.objects:
        if obj.type!='MESH' or not obj.get('assembly'):continue
        owner=obj['Native semantic owner']
        data=obj.data;data.calc_loop_triangles();assert data.uv_layers.active,obj.name
        transform=C.transposed().to_4x4()@obj.matrix_world
        normals=transform.to_3x3().inverted().transposed();groups=defaultdict(list)
        for tri in data.loop_triangles:
            mat=data.materials[tri.material_index];mid=int(mat['native_material_crc'])
            materials[str(mid)]=dict(name=mat.get('native_material_name',mat.name),texture=mat.get('native_texture',''))
            loops=list(tri.loops)
            if transform.to_3x3().determinant()<0:loops=[loops[0],loops[2],loops[1]]
            corners=[]
            for li in loops:
                p=transform@data.vertices[data.loops[li].vertex_index].co
                n=(normals@data.corner_normals[li].vector).normalized();uv=data.uv_layers.active.data[li].uv
                corners.append([*p,*n,uv.x,1-uv.y])
            groups[mid].append(corners)
        counts[owner]+=len(data.loop_triangles)
        objects.append(dict(name=obj.name,owner=owner,assembly=obj['assembly'],groups=[dict(material=k,unused=0,corners=v) for k,v in sorted(groups.items())]))
    hp=[]
    for obj in scene.objects:
        if obj.type!='EMPTY' or not obj.name.startswith('Hp'):continue
        transform=C.transposed().to_4x4()@obj.matrix_world@C.to_4x4()
        hp.append(dict(name=obj.name,owner='Root',kind='Fixed',position=list(transform.translation),orientation=[list(r) for r in transform.to_3x3()]))
    return dict(objects=objects,materials=materials,triangles_by_part=dict(counts),triangles=sum(counts.values()),hardpoints=hp)


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((SOURCE/'manifest.json').read_text('utf8'));path=Path(manifest['source']['working_blend'])
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['source']['working_blend_sha256']
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);configure('ship_design')
    scene=bpy.context.scene
    STATION[:]=[o for o in scene.objects if o.type=='MESH' and o.get('assembly')]
    for mat in bpy.data.materials:
        if 'native_material_crc' in mat:native.NATIVE[int(mat['native_material_crc'])]=mat
    removed=[]
    for obj in list(STATION):
        if obj.name.startswith('Tower | cap shaped plate'):
            removed.append(obj.name);STATION.remove(obj);bpy.data.objects.remove(obj,do_unlink=True)
    window_report=windows()
    uv_report=[branch_uv(obj) for obj in STATION if obj.name.startswith('Frame | joined branches')]
    import depot_terminal_dock_geometry as docks
    dock_report=docks.build()
    bpy.context.view_layer.update()
    data=export(scene)
    data.update(source=str(path),source_sha256=manifest['source']['working_blend_sha256'],
        receivers=json.loads((SOURCE/'receiver_hardpoints.json').read_text('utf8'))['receivers'],
        repairs=dict(windows=window_report,branch_uv=uv_report,removed_roof_panels=removed),docks=dock_report)
    scene.name='DT16 CMP02 | repaired windows and branch charts'
    target=OUT/'depot_terminal_dt16_docks.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    write('geometry.json',data)
    write('source_check.json',dict(working_blend=str(target),working_blend_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        source=str(path),source_sha256=data['source_sha256'],source_unchanged=True))
    print(json.dumps(data['repairs'],indent=2),flush=True)


if __name__=='__main__':main()
