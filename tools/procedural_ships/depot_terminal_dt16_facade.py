"""DT16/05: broad recessed end frames from the user's red/blue scheme.

Retain the DT16/04 cargo body and working sources. Native station materials and
smallstation mast are read-only references; no game export or archive operation.
"""
import copy
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import depot_terminal_dt16_panels as skin
from depot_terminal_dt16_panels import shape, part, native, C, M, STATION, W, D
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_05'
REFERENCE=TOPIC/'analysis/facade_mast'
PREVIOUS=TOPIC/'prototypes/dt16_04/depot_terminal_dt16_panels.blend'
PREVIOUS_SHA='dac9a577697158af0dc921d677d249283cdb93379ff2f18869ae245ea4a0e9d0'
DEPTH=4.8
RADIUS=19.0
LIMIT=32412


def materials():
    skin.material_setup()
    table=json.loads((REFERENCE/'materials.json').read_text('utf8'))
    additions={'light_olive':4009334707,'dark_plate':69749416,
        'olive_tile':3814566199,'red_tile':4059408817,'olive_vents':4073089810,
        'warm_vents':3969854711,'blue_vents':3862806591,
        'olive_systems':3818602024,'mast':416614236}
    for key,mid in additions.items():
        if mid not in native.NATIVE:
            row=table[str(mid)]
            mat=native.material(row['name'],row['colour'])
            mat['native_material_crc']=str(mid)
            mat['native_texture']=row['texture']
            mat['external_library']='solar/solar_mat_dockable02.mat'
            nodes,links=mat.node_tree.nodes,mat.node_tree.links
            tex=nodes.new('ShaderNodeTexImage')
            tex.image=bpy.data.images.load(row['image'],check_existing=True);tex.image.pack()
            tint=nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1;tint.inputs[2].default_value=(*row['colour'],1)
            links.new(tex.outputs['Color'],tint.inputs[1])
            links.new(tint.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
            native.NATIVE[mid]=mat
        M[key]=native.NATIVE[mid]


def outline():
    # The profile's centre station is collinear; omit it for a physical offset.
    return [(x*.92,shape.height(x)) for x in shape.XSTATIONS if abs(x)>.01]+[
        (x*.92,shape.height(x,shape.BOTTOM)) for x in reversed(shape.XSTATIONS) if abs(x)>.01]


def opening_polygon():
    """Right pocket follows the inset perimeter and the outside of the circle."""
    inside=part.inset(outline(),3.0)
    path=[Vector((0,max(p[1] for p in inside)))]+[Vector(p) for p in inside if p[0]>=-.001]+[
        Vector((0,min(p[1] for p in inside)))]
    center=Vector((0,-10))
    contour=[]
    for a,b in zip(path,path[1:]):
        da,db=(a-center).length,(b-center).length
        if da>=RADIUS:contour.append(tuple(a))
        if (da<RADIUS)!=(db<RADIUS):
            delta=b-a;q=a-center
            roots=np.roots([delta.dot(delta),2*q.dot(delta),q.dot(q)-RADIUS**2])
            t=next(float(r.real) for r in roots if abs(r.imag)<1e-8 and -.0001<=r.real<=1.0001)
            contour.append(tuple(a+delta*t))
    top=Vector(contour[0])-center;bottom=Vector(contour[-1])-center
    a,b=math.atan2(bottom.y,bottom.x),math.atan2(top.y,top.x)
    for angle in np.linspace(a,b,13)[1:-1]:
        contour.append((RADIUS*math.cos(angle),-10+RADIUS*math.sin(angle)))
    return contour


def cut_fields(body):
    part.GROUP='End facade cuts'
    poly=opening_polygon()
    for end,z,n in [('Front',-D-6,-1),('Rear',D,1)]:
        circle=[(15.15*math.cos(2*math.pi*i/24),-10+15.15*math.sin(2*math.pi*i/24)) for i in range(24)]
        cutter=part.prism('Temporary central hatch seat',circle,
            (0,0,z),(1,0,0),(0,1,0),(0,0,n),-2.2,2,M['dark'])
        part.boolean(body,cutter)
        for side in (-1,1):
            cutter=part.prism('Temporary broad technical field',[(side*x,y) for x,y in poly],
                (0,0,z),(1,0,0),(0,1,0),(0,0,n),-DEPTH,2,M['dark'])
            part.boolean(body,cutter)


def map_fields(body):
    # Keep one real backing surface from the boolean, no duplicate cover plane.
    for key in ('olive_systems','olive_tile','blue_vents'):
        body.data.materials.append(M[key])
    slots={m.name:i for i,m in enumerate(body.data.materials)}
    uv=body.data.uv_layers.active
    backing=0
    for face in body.data.polygons:
        points=[C.transposed()@body.data.vertices[i].co for i in face.vertices]
        for z,n in [(-D-6,-1),(D,1)]:
            if all(abs(p.z-(z-n*DEPTH))<.002 for p in points):
                face.material_index=slots[M['olive_systems'].name]
                for loop,p in zip(face.loop_indices,points):uv.data[loop].uv=(p.x/22,p.y/22)
                backing+=1
            elif all(-.01<=n*(p.z-z)+DEPTH<=DEPTH+.01 for p in points):
                center=sum(points,Vector())/len(points)
                if math.hypot(center.x,center.y+10)>RADIUS-.2 and abs((C.transposed()@face.normal).z)<.98:
                    face.material_index=slots[M['olive_tile'].name]
    body['recess_backing_faces']=backing


def edge_uv(obj,tile=24):
    """Follow each actual edge, including the angled structural members."""
    skin.metric_uv(obj,tile)
    uv=obj.data.uv_layers.active
    for face in obj.data.polygons:
        p=[C.transposed()@obj.data.vertices[i].co for i in face.vertices]
        longest=max(range(len(p)),key=lambda i:(p[(i+1)%len(p)]-p[i]).length)
        u=(p[(longest+1)%len(p)]-p[longest]).normalized()
        v=(C.transposed()@face.normal).cross(u).normalized()
        for loop,point in zip(face.loop_indices,p):
            uv.data[loop].uv=((point-p[longest]).dot(u)/tile,(point-p[longest]).dot(v)/tile)


def beam_network(side,z,n):
    # Main node and six broad branches from the user's blue lines. Reflection
    # supplies the unmarked half; these are structural ribs, not blue paint.
    edges=[((29,-11),(47,-11),2.6),((29,-11),(11.5,5.7),2.9),
        ((29,-11),(14,-23.4),2.9),((47,-11),(53,-4.5),2.5),
        ((47,-11),(52,-20),2.5),((29,-11),(29,-24),2.2),
        ((23,-5.3),(34,1.3),2.5)]
    assembly=None
    for a,b,width in edges:
        a,b=Vector(a),Vector(b);direction=(b-a).normalized()
        across=Vector((-direction.y,direction.x))*width/2
        poly=[tuple(p) for p in (a-across,b-across,b+across,a+across)]
        obj=part.prism('Branch cutter union',[(side*x,y) for x,y in poly],
            (0,0,z),(1,0,0),(0,1,0),(0,0,n),-DEPTH+.12,.8,M['blue'])
        if assembly is None:assembly=obj
        else:part.boolean(assembly,obj,'UNION')
    assembly.name=f'Frame | joined branches {side} {n}'
    # Keep clean square structural members. Small bevels at the seven-way
    # junction introduce sliver faces without adding useful visible form.
    bm=bmesh.new();bm.from_mesh(assembly.data);bm.normal_update()
    warped=[f for f in bm.faces if len(f.verts)>3 and
        max(abs((v.co-f.verts[0].co).dot(f.normal)) for v in f.verts)>1e-6]
    if warped:bmesh.ops.triangulate(bm,faces=warped)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=1e-5)
    bmesh.ops.dissolve_limit(bm,angle_limit=1e-5,verts=list(bm.verts),edges=list(bm.edges),
        use_dissolve_boundaries=False)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(assembly.data);bm.free();assembly.data.update()
    assembly.data.materials.append(M['light_olive']);assembly.data.materials.append(M['dark_plate'])
    for face in assembly.data.polygons:
        normal=C.transposed()@face.normal
        face.material_index=0 if normal.z*n>.9 else (1 if normal.z*n>.2 else 2)
    edge_uv(assembly,25)
    return assembly


def facade_frames():
    part.GROUP='Broad end perimeter and branching ribs'
    poly=outline()
    # Author one mesh and reflect it. Repeating boolean operations on mirrored
    # coordinates needlessly changes tessellation at identical intersections.
    prototype=beam_network(1,-D-6,-1)
    for end,z,n in [('Front',-D-6,-1),('Rear',D,1)]:
        rim=part.frame(end+' | continuous outer rim',[(poly,.0),(part.inset(poly,.65),.9),
            (part.inset(poly,2.4),.9),(part.inset(poly,3.0),-.35)],
            (0,0,z),(1,0,0),(0,1,0),(0,0,n),[M['pale'],M['plate'],M['blue']])
        edge_uv(rim,24)
        for side in (-1,1):
            if not (side==1 and n==-1):
                obj=prototype.copy();obj.data=prototype.data.copy()
                obj.name=f'Frame | joined branches {side} {n}'
                scene=bpy.context.scene;scene.collection.objects.link(obj);part.keep(obj)
                transform=(C@Matrix.Diagonal((side,1,-n))@C.transposed()).to_4x4()
                transform.translation=C@Vector((0,0,z-n*(D+6)))
                obj.matrix_world=transform
            # One large inhabited block in each field, sunk behind the main frame.
            block=part.loft(f'{end} | window housing {side}',[
                part.plane_points(part.rect(-5,5,-2.1,2.1,.6),(side*40,-5.5,z),
                    (1,0,0),(0,1,0),(0,0,n),d) for d in (-DEPTH+.1,-1.7)],M['green'])
            edge_uv(block,24)
            shape.window_strip(f'{end} | field windows {side}',
                (side*40-4.3,0,z+n*(-1.6)),(side*40+4.3,0,z+n*(-1.6)),
                -6.4,1.8,(0,0,n),M['windows'])


def circle_lid():
    # Remove the old crossbar and loose plates. Preserve only the native ring.
    for obj in list(STATION):
        if obj.get('assembly')=='Circular service face' and obj.name!='Front | native depot rim':
            STATION.remove(obj);bpy.data.objects.remove(obj,do_unlink=True)
    part.GROUP='Circular service face'
    z=-D-6
    circle=[(15.05*math.cos(2*math.pi*i/24),15.05*math.sin(2*math.pi*i/24)) for i in range(24)]
    seat=part.frame('Front | deep circular seat',[(circle,.1),(part.inset(circle,.6),-.7),
        (part.inset(circle,1.6),-1.6)],(0,-10,z),(1,0,0),(0,1,0),(0,0,-1),[M['olive_tile'],M['dark']])
    edge_uv(seat,24)
    # A single broad eight-sided closed hatch, with an uninterrupted native panel.
    cap=part.rect(-12.5,12.5,-12.5,12.5,4.0)
    lid=part.loft('Front | single octagonal service hatch',[
        part.plane_points(cap,(0,-10,z),(1,0,0),(0,1,0),(0,0,-1),-1.65),
        part.plane_points(part.inset(cap,.8),(0,-10,z),(1,0,0),(0,1,0),(0,0,-1),-.8)],M['green'])
    lid.data.materials.append(M['panel3']);edge_uv(lid,24)
    uv=lid.data.uv_layers.active
    for face in lid.data.polygons:
        if (C.transposed()@face.normal).z<-.99:
            face.material_index=1
            for loop in face.loop_indices:
                p=C.transposed()@lid.data.vertices[lid.data.loops[loop].vertex_index].co
                uv.data[loop].uv=(.75+(p.x+12.5)/100,1-(.0+(12.5-(p.y+10))/100))
    # Closed backing behind the circular seat is part of the hull already.


def palette(body):
    # Apply native hues to whole major fields and substantial return surfaces,
    # not just tiny caps; this is the readable variation used by the outpost.
    for key in ('light_olive','dark_plate','red_tile','warm_vents','olive_vents'):
        body.data.materials.append(M[key])
    for face in body.data.polygons:
        points=[C.transposed()@body.data.vertices[i].co for i in face.vertices]
        n=C.transposed()@face.normal
        if skin.well_face(points,n):continue
        center=sum(points,Vector())/len(points)
        if abs(n.y)>.65 and -D+5<center.z<D-5:
            ix=int(np.searchsorted(shape.XSTATIONS,center.x));iz=int(np.searchsorted(skin.ZGRID,center.z))
            keys=['plate','light_olive','blue','dark_plate','green','panel3','blue','light_olive']
            mat=M[keys[(ix*2+iz*3)%len(keys)]]
            face.material_index=next(i for i,m in enumerate(body.data.materials) if m==mat)
    groups=('Outpost rectangular roof relief','Outpost underside panels and steps')
    for i,obj in enumerate(o for o in STATION if o.get('assembly') in groups):
        obj.data.materials[0]=M[['light_olive','blue','dark_plate','green','pale'][i%5]]
        if len(obj.data.materials)>1 and obj.data.materials[1]==M['vents']:
            obj.data.materials[1]=M[['olive_vents','warm_vents','blue_vents'][i%3]]


def mast():
    # The native mast is a coherent assembly with secondary needles and two
    # crossed crowns. Reuse its exact geometry and UVs at a uniform scale.
    for obj in list(STATION):
        if obj.name.startswith(('Tower | short communications blade','Tower | tiered crown')):
            STATION.remove(obj);bpy.data.objects.remove(obj,do_unlink=True)
    source=json.loads((REFERENCE/'small_a_mast_geometry.json').read_text('utf8'))
    groups=[g for g in source if g['material']==416614236]
    points=np.concatenate([np.array(g['corners'])[:,:,:3].reshape(-1,3) for g in groups])
    low,high=points.min(axis=0),points.max(axis=0)
    scale=27/(high[1]-low[1])
    part.GROUP='Smallstation communications mast'
    obj=part.keep(native.native_mesh('Mast | native smallstation spires and crossarms',groups))
    obj.scale=(scale,scale,scale)
    # The old roof crown sat at Y=49..51. Broad base now seats at the roof.
    z=D-7-17+3.5
    obj.location=C@Vector((-(low[0]+high[0])/2*scale,51-low[1]*scale,
        z-(low[2]+high[2])/2*scale))
    base=part.loft('Mast | broad stepped mounting base',[
        part.octagon(-4,4,z-4,z+4,1,48.8),
        part.octagon(-4,4,z-4,z+4,1,50),
        part.octagon(-2.2,2.2,z-2.2,z+2.2,.6,51.25)],M['dark_plate'])
    skin.metric_uv(base,20)
    return dict(native_triangles=sum(len(g['corners']) for g in groups),uniform_scale=scale,
        height=27,source='station_small_a_lod.cmp / cntrl_twr_lod1021120115321.3db',native_uv_unchanged=True)


def main():
    assert shutil.disk_usage(ROOT).free>6*1024**3
    assert hashlib.sha256(PREVIOUS.read_bytes()).hexdigest()==PREVIOUS_SHA
    OUT.mkdir(parents=True,exist_ok=True)
    part.OUT=OUT;part.PLAN=copy.deepcopy(part.INPUT['plan'])
    bpy.ops.wm.read_factory_settings(use_empty=True);native.configure('ship_design');materials()
    scene=bpy.context.scene;scene.name='DT16 05 | recessed frame and smallstation mast'
    body=shape.hull();cut_fields(body);skin.map_body(body);map_fields(body)
    skin.mouths();skin.roof_blocks();skin.belly_blocks();skin.long_side_belts()
    lower=part.lower_and_facade();lower.location+=C@Vector((0,-7,0))
    circle_lid();skin.rear_circle();facade_frames();shape.tower();mast_report=mast()
    palette(body);part.cargo_and_controls()
    report=part.checks(body,lower);report.pop('requested_triangle_target')
    report.update(triangle_limit=LIMIT,uv_metric=skin.uv_checks(),mast=mast_report,
        front_recess_depth=DEPTH,end_recesses=4,unified_branch_frames=4,
        previous_blend_sha256=PREVIOUS_SHA,reference_sources=json.loads((REFERENCE/'sources.json').read_text('utf8')),
        geometry_sources=part.INPUT['sources'],scheme='Red perimeter, broad blue branching members, remaining field recessed. Unmarked half mirrored.')
    report['uv_metric']['scope']='New hull, pockets, rim, branching ribs, hatch, cargo mouths, roof/belly blocks, side belts and mast base; native donor UVs retained separately.'
    report['mirrored_frame_object_transforms']=True
    assert report['station_triangles']<=LIMIT
    for item in report['reference_sources'].values():assert hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()==item['sha256']
    print(json.dumps({k:v for k,v in report.items() if k not in ('reference_sources','geometry_sources')},indent=2),flush=True)
    report['gpu']=native.setup(scene);scene.cycles.samples=32
    scene.render.resolution_x=1700;scene.render.resolution_y=1250
    for name in sorted({o['assembly'] for o in STATION}):
        collection=bpy.data.collections.new('Station | '+name);scene.collection.children.link(collection)
        for obj in [o for o in STATION if o['assembly']==name]:
            for old in list(obj.users_collection):old.objects.unlink(obj)
            collection.objects.link(obj)
    note=bpy.data.texts.new('AUTHORING | DT16 05 sources and decisions')
    note.write(json.dumps(report,ensure_ascii=False,indent=2))
    native.aim(scene,(1,.65,-1.6),(0,-2,0),260)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=180
            area.spaces.active.region_3d.view_location=C@Vector((0,0,0))
            area.spaces.active.shading.type='MATERIAL'
    path=OUT/'depot_terminal_dt16_facade.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False);native.configure('ship_design')
    assert not bpy.data.actions
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report.update(reopened=True,packed_textures=True,blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    part.write('validation.json',report)
    if '--no-render' in sys.argv:return
    scene=bpy.context.scene;native.configure_cycles_gpu(scene)
    for name,direction,center,width in [
        ('front_native',(1,.65,-1.6),(0,-2,0),260),
        ('front_scheme',(0,0,-1),(0,-9,-D-6),155),
        ('front_detail',(-.3,.16,-1),(-32,-9,-D-6),86),
        ('circle_detail',(.1,.06,-1),(0,-10,-D-6),44),
        ('mast_detail',(1,.15,-1.3),(0,59,D-20),65),
        ('rear_native',(-1,.6,1.5),(0,-2,0),225),
        ('top_native',(0,1,.00001),(0,0,0),200),
        ('belly_native',(.35,-1,-.25),(0,-20,0),190)]:
        part.render(scene,name,direction,center,width)
    scene.view_layers[0].material_override=native.material('Review clay',(.47,.52,.52))
    part.render(scene,'front_clay',(0,.04,-1),(0,-9,-D-6),155)
    part.render(scene,'front_detail_clay',(-.3,.16,-1),(-32,-9,-D-6),86)
    print('DT16 revision 05 ready',flush=True)


if __name__=='__main__':main()
