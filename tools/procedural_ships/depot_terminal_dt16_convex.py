"""DT16/03: continuous outpost hull, sunken wells and an inhabited control tower.

Editable offline source only. Revision 02 is preserved. Native materials remain
external identities; packed Blender images are working dependencies, not a MAT.
"""
import copy
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import depot_terminal_dt16_detail as part
from depot_terminal_dt16_detail import native, C
import bpy
import bmesh
import numpy as np
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_03'
REFERENCE=TOPIC/'analysis/convex_hull'
W,D=part.W,part.D
LIMIT=21608
TOP=[(0,8),(14,8),(25,6.7),(38,3.8),(50,0),(62,-4.4),(W,-9.2)]
BOTTOM=[(0,-27),(14,-27),(25,-26),(38,-24.5),(50,-22.5),(62,-20),(W,-17.2)]
XSTATIONS=sorted({sign*x for x,y in TOP for sign in (-1,1)})
ZPANELS=[-D-6,-D+4,-36,3,9,47.5,D-4,D]
M=part.M
STATION=part.STATION


def height(x,profile=TOP):
    return float(np.interp(abs(x),[p[0] for p in profile],[p[1] for p in profile]))


def arc(x):
    values=[0.0]
    for (a,b),(c,d) in zip(TOP,TOP[1:]):
        values.append(values[-1]+math.hypot(c-a,d-b))
    return math.copysign(float(np.interp(abs(x),[p[0] for p in TOP],values)),x)


def bisect_x(obj):
    """Split at actual hull bends before conforming a structural plate."""
    bm=bmesh.new();bm.from_mesh(obj.data)
    for x in XSTATIONS[1:-1]:
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
            plane_co=C@Vector((x,0,0)),plane_no=C@Vector((1,0,0)),dist=1e-5)
    bm.to_mesh(obj.data);bm.free()


def conform(obj):
    bisect_x(obj)
    for vertex in obj.data.vertices:
        p=C.transposed()@vertex.co
        p.y+=height(p.x)
        vertex.co=C@p
    obj.data.update()
    obj['placement']='Conforms to the continuous hull cross-section'
    return obj


def formed_frame(*args):
    obj=part.frame(*args)
    layer=obj.data.uv_layers.active
    # Recalculated face winding can rotate loop indices. Project each formed
    # strip along its real long edge rather than assigning UVs by loop order.
    for face in obj.data.polygons:
        points=[C.transposed()@obj.data.vertices[i].co for i in face.vertices]
        j=max(range(len(points)),key=lambda i:(points[(i+1)%len(points)]-points[i]).length)
        along=(points[(j+1)%len(points)]-points[j]).normalized()
        across=(C.transposed()@face.normal).cross(along).normalized()
        ss=[(p-points[j]).dot(along) for p in points]
        tt=[(p-points[j]).dot(across) for p in points]
        for loop,s,t in zip(face.loop_indices,ss,tt):
            layer.data[loop].uv=(.02+(s-min(ss))/24,.04+(t-min(tt))/24)
    return obj


def material_setup():
    native.native_materials()
    table=json.loads((REFERENCE/'materials.json').read_text('utf8'))
    for mid in (3914067869,66826125,3835719265,4230472974,521499313,3864918483):
        if mid in native.NATIVE:
            continue
        row=table[str(mid)]
        mat=native.material(row['name'],row['colour'])
        mat['native_material_crc']=str(mid)
        mat['native_texture']=row['texture']
        mat['external_library']='solar/solar_mat_dockable02.mat'
        nodes,links=mat.node_tree.nodes,mat.node_tree.links
        tex=nodes.new('ShaderNodeTexImage')
        tex.image=bpy.data.images.load(row['image'],check_existing=True)
        tex.image.pack()
        tint=nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1
        tint.inputs[2].default_value=(*row['colour'],1)
        links.new(tex.outputs['Color'],tint.inputs[1])
        links.new(tint.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
        native.NATIVE[mid]=mat
    M.update(pale=native.NATIVE[4222307982],plate=native.NATIVE[4041179134],
        dark=native.NATIVE[518699347],systems=native.NATIVE[3860481032],
        windows=native.NATIVE[3831080023],blue=native.NATIVE[3914067869],
        warm=native.NATIVE[66826125],panel3=native.NATIVE[3835719265],
        vents=native.NATIVE[4230472974],windows2=native.NATIVE[521499313],
        bronze=native.NATIVE[3864918483])


def hull():
    part.GROUP='Continuous convex hull'
    profile=[(x,height(x)) for x in XSTATIONS]
    profile += [(x,height(x,BOTTOM)) for x in reversed(XSTATIONS)]
    loops=[]
    for z,scale in [(-D-6,.92),(-D+4,1),(D-4,1),(D,.92)]:
        loops.append([(x*scale,y,z) for x,y in profile])
    body=part.loft('Hull | one convex volume, full length',loops,M['pale'])
    for bay in part.PLAN['bays']:
        sign=bay['side'];cx=sign*(part.CORE/2+part.LENGTH/2);z=bay['z_center']
        x0,x1=cx-part.LENGTH/2,cx+part.LENGTH/2
        z0,z1=z-part.WIDTH/2,z+part.WIDTH/2
        bay.update(opening_x=[x0,x1],opening_z=[z0,z1],mouth_center=[cx,14,z],seated_center=[cx,-12.9,z])
        for key in ('hidden_center','hidden_envelope_x'):
            bay.pop(key,None)
        cut=part.box('Temporary vertical well',(x0,-18,z0),(x1,20,z1),M['dark'])
        part.boolean(body,cut)
    return body


def berths():
    part.GROUP='Wells cut through the convex shell'
    for bay in part.PLAN['bays']:
        x0,x1=bay['opening_x'];z0,z1=bay['opening_z'];name=bay['id']
        # All four rim bands share stations: long edges follow the shell, not a flat tray.
        inner=part.rect(x0,x1,z0,z1,.05)
        outer=part.rect(x0-.6,x1+.6,z0-.38,z1+.38,.65)
        frame=formed_frame(name+' | sloping integral rim',
            [(outer,.03),(part.inset(outer,.15),.25),(inner,.25),(inner,-.8),(inner,-1.7)],
            (0,0,0),(1,0,0),(0,0,1),(0,1,0),[M['pale'],M['plate'],M['pale'],M['dark']])
        conform(frame)
        for side,z in enumerate((z0+.015,z1-.015)):
            xs=[x0]+[x for x in XSTATIONS if x0<x<x1]+[x1]
            points=[(x,y,z) for x in xs for y in (height(x)-1.65,-17.95)]
            faces=[(i*2,i*2+1,i*2+3,i*2+2) for i in range(len(xs)-1)]
            lining=part.mesh(name+f' | formed long wall {side}',points,faces,M['systems'])
            # One field along the full wall; no UV reset at cross-section bends.
            layer=lining.data.uv_layers.new(name='Continuous well lining')
            for loop in lining.data.loops:
                p=C.transposed()@lining.data.vertices[loop.vertex_index].co
                layer.data[loop.index].uv=((p.x-x0)/18,(p.y+18)/18)
        for side,x in enumerate((x0+.015,x1-.015)):
            pts=[(x,height(x)-1.65,z0),(x,height(x)-1.65,z1),(x,-17.95,z1),(x,-17.95,z0)]
            ob=part.mesh(name+f' | solid end wall {side}',pts,[(0,1,2,3)],M['systems'])
            part.fitted_uv(ob,pts[0],(0,0,1),(0,-1,0))
        floor=part.rect(x0+.08,x1-.08,z0+.08,z1-.08,.3)
        part.plate(name+' | landing bed',floor,(0,-17.99,0),(1,0,0),(0,0,1),(0,1,0),
            (.02,.02,.98,.98),M['dark'],.05)
        sign=bay['side']
        part.native_panel(name+' | solid receiving wall','waisted',(sign*(part.CORE/2+.02),-16,bay['z_center']),
            (0,0,1),(0,1,0),(sign,0,0),6.8,11.4,.28)
    for sign in (-1,1):
        for index,z in enumerate((-39.5,6,51.5)):
            ob=part.native_panel(f'Bank cross plate {sign} {index}','waisted',
                (sign*33,.12,z-2.2),(1,0,0),(0,0,1),(0,1,0),29,4.4,.32)
            conform(ob)


def end_and_side_detail(body):
    part.GROUP='Integrated facade and longitudinal recesses'
    for sign in (-1,1):
        poly=[(21,3.6),(59,-5.1),(63,-9.6),(58,-16.2),(21,-22.8)]
        part.pocket(f'Front {sign} | integrated cheek',body,poly,(0,0,-D-6),
            (sign,0,0),(0,1,0),(0,0,-1),1.6,2.4)
        poly=[(20,3.5),(58,-5.2),(62,-10),(58,-16),(20,-23)]
        part.pocket(f'Aft {sign} | continuous hull end',body,poly,(0,0,D),
            (sign,0,0),(0,1,0),(0,0,1),1.6,2.4)
        for j,(za,zb) in enumerate(((-42,-9),(10,43))):
            poly=part.rect(za,zb,-16.1,-10.1,.9)
            part.pocket(f'Long side {sign} {j}',body,poly,(sign*W,0,0),
                (0,0,1),(0,1,0),(sign,0,0),.9,1.3)
            # A broad angled technical field is seated exactly on one roof facet.
            slope=(TOP[5][1]-TOP[4][1])/(TOP[5][0]-TOP[4][0])
            poly=[(52,za),(60.5,za+3),(60.5,zb-1),(56,zb),(52,zb-4)]
            origin=(0,-50*slope,0)
            part.pocket(f'Roof shoulder {sign} {j}',body,poly,origin,
                (sign,slope,0),(0,0,1),(-sign*slope,1,0),.95,1.2)
        for j,z in enumerate((-44,6,46.8)):
            # Formed ribs continue over the curved shoulder and the straight side.
            xs=[50,62,W]
            upper=[(sign*x,height(x)+.4,zz) for zz in (z-.9,z+.9) for x in xs]
            ob=part.mesh(f'Shoulder band {sign} {j}',upper,[(0,1,4,3),(1,2,5,4)],M['plate'])
            native.project_uv(ob,15)
    # Native large-station treatment: framed dark field alternating with plate ribs.
    for sign in (-1,1):
        for j,(za,zb) in enumerate(((-42,-11),(11,43))):
            poly=part.rect(21,49,za,zb,4)
            frame=formed_frame(f'Belly {sign} {j} | structural field',
                [(poly,.1),(part.inset(poly,.4),.65),(part.inset(poly,1.5),.65),(part.inset(poly,2),.1)],
                (0,0,0),(sign,0,0),(0,0,1),(0,-1,0),[M['pale'],M['blue'],M['pale']])
            bisect_x(frame)
            for v in frame.data.vertices:
                p=C.transposed()@v.co;p.y+=height(p.x,BOTTOM);v.co=C@p
            backing=part.mesh(f'Belly {sign} {j} | machinery',
                [(sign*x,height(x,BOTTOM)-.04,z) for x,z in part.inset(poly,2)],
                [list(range(8))],M['systems'])
            part.fitted_uv(backing,(0,0,0),(sign,0,0),(0,0,1))


def roof_panels():
    part.GROUP='Outpost shaped roof plates'
    for sign in (-1,1):
        # A continuous raised center skin is split into authored native plate silhouettes.
        for j,(za,zb) in enumerate(((-53,-32),(-30,-9),(-7,14),(16,34))):
            poly=part.rect(.65,13.4,za,zb,1.3)
            ob=part.plate(f'Core {sign} {j} | native plate',poly,(0,.07,0),(sign,0,0),(0,0,1),(0,1,0),
                [(.02,.73,.30,.97),(.52,.03,.97,.41),(.02,.15,.29,.26),(.35,.03,.49,.42)][j],
                [M['blue'],M['plate'],M['warm'],M['plate']][j],.22)
            conform(ob)
        # Roof at both ends is part of the same volume; polygonal panels follow its slope.
        for j,z in enumerate((-55.5,53.0)):
            ob=part.native_panel(f'End roof {sign} {j} | diagonal plate','step',
                (sign*34,.09,z-6),(sign,0,0),(0,0,1),(0,1,0),28,11,.25)
            conform(ob)
        for j,z in enumerate((-24,27)):
            # Outer sloping shoulder rim, native angular shapes; no flat outboard tray.
            ob=part.native_panel(f'Outer roof {sign} {j} | edge plate','long',
                (sign*66,.08,z-15),(sign,0,0),(0,0,1),(0,1,0),4,29,.28)
            conform(ob)


def map_hull(body):
    """Continuous arc-length charts, with native outpost panel families per field."""
    bm=bmesh.new();bm.from_mesh(body.data)
    # These are UV field boundaries, not geometric detail or artificial budget padding.
    for z in ZPANELS[1:-1]:
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
            plane_co=C@Vector((0,0,z)),plane_no=C@Vector((0,0,1)),dist=1e-5)
    bm.to_mesh(body.data);bm.free();body.data.update()
    for key in ('blue','warm','panel3','plate','dark','systems'):
        body.data.materials.append(M[key])
    layer=body.data.uv_layers.active or body.data.uv_layers.new(name='Native outpost fields')
    crops=[(.015,.015,.29,.145),(.52,.015,.98,.43),(.015,.51,.31,.71),(.015,.73,.30,.98)]
    for face in body.data.polygons:
        points=[C.transposed()@body.data.vertices[i].co for i in face.vertices]
        center=sum(points,Vector())/len(points);normal=C.transposed()@face.normal
        roof=normal.y>.65 and all(abs(p.y-height(p.x))<.02 for p in points)
        if roof:
            ix=max(0,min(len(XSTATIONS)-2,int(np.searchsorted(XSTATIONS,center.x)-1)))
            iz=max(0,min(len(ZPANELS)-2,int(np.searchsorted(ZPANELS,center.z)-1)))
            crop=crops[(ix+iz*3)%len(crops)]
            # Calm pale and restrained blue / warm panels, matching the native outpost.
            face.material_index=[4,1,4,2,3][(ix+iz)%5]
            a,b=arc(XSTATIONS[ix]),arc(XSTATIONS[ix+1])
            z0,z1=ZPANELS[iz:iz+2]
            for loop,p in zip(face.loop_indices,points):
                layer.data[loop].uv=(crop[0]+(arc(p.x)-a)/(b-a)*(crop[2]-crop[0]),
                    1-crop[1]-(p.z-z0)/(z1-z0)*(crop[3]-crop[1]))
        else:
            # End faces and recessed walls keep an aligned panel field, no collapsed strips.
            axis=max(range(3),key=lambda k:abs(normal[k]))
            axes=[k for k in range(3) if k!=axis]
            face.material_index=0 if abs(normal.y)<.8 else 1
            for loop,p in zip(face.loop_indices,points):
                layer.data[loop].uv=(p[axes[0]]/24,p[axes[1]]/24)


def window_strip(name,a,b,y,height_value,normal,material):
    direction=Vector(b)-Vector(a);length=direction.length
    u=direction.normalized();v=Vector((0,1,0));n=Vector(normal).normalized()
    origin=Vector((a[0],y,a[2]))+n*.08
    points=[origin,origin+u*length,origin+u*length+v*height_value,origin+v*height_value]
    obj=part.mesh(name,points,[(0,1,2,3)],material)
    uv=obj.data.uv_layers.new(name='Native complete window row')
    # mesh() recalculates winding. Bind UVs to physical axes, never the loop order.
    span=max(1,round(length/2.5))/4
    for loop in obj.data.loops:
        p=C.transposed()@obj.data.vertices[loop.vertex_index].co-origin
        uv.data[loop.index].uv=(p.dot(u)/length*span,1-.80+p.dot(v)/height_value*.21)
    obj['detail_reason']='Habitable floor, actual native window-row UV, visible from all sides'
    obj['native_window_strip']=True
    poly=part.rect(-.12,length+.12,-.12,height_value+.12,.14)
    formed_frame(name+' | recessed surround',[(poly,.04),(part.inset(poly,.08),.18),
        (part.inset(poly,.18),.18),(part.inset(poly,.22),0)],
        origin,u,v,n,[M['pale'],M['plate'],M['dark']])
    return obj


def tower():
    part.GROUP='Control tower | inhabited decks'
    rear=D-7;front=rear-17;base=8
    stem=part.loft('Tower | tapered occupied stem',[
        part.octagon(-8,8,front,rear,1.8,base),
        part.octagon(-7,7,front+1,rear-1,1.6,base+21)],M['pale'])
    native.project_uv(stem,18)
    part.pocket('Tower | recessed front structure',stem,part.rect(-5.4,5.4,base+1,base+19,.8),
        (0,0,front),(1,0,0),(0,1,0),(0,0,-1),.7,1.3)
    for sign in (-1,1):
        for j,y in enumerate((base+5,base+10,base+15)):
            x=sign*(8-(y-base)/21)
            window_strip(f'Tower | accommodation {sign} {j}',(x,0,front+3),(x,0,rear-3),
                y,1.65,(sign,0,0),M['windows'])
        # Long outpost panels on the sloping structural members around inhabited floors.
        part.native_panel(f'Tower | load bearing spine {sign}','long',
            (sign*5.7,base+1,front-.05),(1,0,0),(0,1,0),(0,0,-1),2.1,18,.3)
    waist=part.loft('Tower | undercut cantilever',[
        part.octagon(-6.5,6.5,front+4,rear-2,1.6,base+19),
        part.octagon(-8,8,front-6,rear,1.8,base+29)],M['systems'])
    native.project_uv(waist,14)
    for sign in (-1,1):
        xa,xb=sorted((sign*4.5,sign*12))
        cheek=part.loft(f'Tower | service collar {sign}',[
            part.octagon(xa+.5,xb-.5,front-3,rear,1,base+18),
            part.octagon(xa,xb,front-4,rear+1,1.2,base+19),
            part.octagon(xa,xb,front-4,rear+1,1.2,base+23),
            part.octagon(xa+.5,xb-.5,front-3.5,rear+.5,1.2,base+24)],M['plate'])
        native.project_uv(cheek,18)
        window_strip(f'Tower | collar front {sign}',(xa+.5,0,front-4),(xb-.5,0,front-4),
            base+20,2,(0,0,-1),M['windows2'])
        window_strip(f'Tower | collar outside {sign}',(sign*12,0,front-2),(sign*12,0,rear-1),
            base+20,2,(sign,0,0),M['windows'])
    for x in (-5.8,0,5.8):
        profile=[(front-.4,base+2),(front-.4,base+20),(front-9,base+29),
                 (front-9,base+31),(front-7.5,base+31),(front+1.1,base+20),(front+1.1,base+2)]
        rib=part.loft('Tower | sloping structural rib',[
            [(xx,y,z) for z,y in profile] for xx in (x-.6,x+.6)],M['pale'])
        native.project_uv(rib,12)
    head_poly=part.octagon(-12,12,front-11,rear+2,3,0)
    head=part.loft('Tower | two occupied command decks',[
        [(x*.94,base+29,z+.7) for x,y,z in head_poly],
        [(x,base+30,z) for x,y,z in head_poly],
        [(x,base+36,z) for x,y,z in head_poly],
        [(x*.76,base+41,(z-(front-3))*.75+front-3) for x,y,z in head_poly]],M['pale'])
    native.project_uv(head,18)
    # Window rows wrap every head face and chamfer, as on large_station_a's control deck.
    for j,a in enumerate(head_poly):
        b=head_poly[(j+1)%len(head_poly)]
        u=(Vector(b)-Vector(a)).normalized();n=Vector((u.z,0,-u.x))
        if n.dot((Vector(a)+Vector(b))/2-Vector((0,0,front-3)))<0:n=-n
        for row,y in enumerate((base+30.4,base+33.5)):
            window_strip(f'Tower | command row {row} face {j}',a,b,y,2.05,n,
                M['windows2'] if row==0 else M['windows'])
        # Structural sill separates floors and makes the window band physically readable.
        for k,y in enumerate((base+30,base+33,base+35.7)):
            p=part.rect(0,(Vector(b)-Vector(a)).length,0,.24,.08)
            part.prism(f'Tower | continuous sill {j} {k}',p,(a[0],y,a[2]),u,(0,1,0),n,-.02,.16,M['plate'])
    # Low cap and short aerial: large-station language without copying its entire mast.
    cap=part.loft('Tower | tiered crown',[
        part.octagon(-4,4,front-1,front+8,1,base+40.8),
        part.octagon(-3.2,3.2,front,front+7,1,base+43)],M['plate'])
    native.project_uv(cap,12)
    antenna=part.loft('Tower | short communications blade',[
        part.octagon(-.7,.7,front+2.7,front+4.3,.3,base+42.8),
        part.octagon(-.18,.18,front+3.3,front+3.7,.08,base+49)],M['dark'])
    native.project_uv(antenna,6)
    # Large-station plate vocabulary on the sloped cap and rear spine.
    for sign in (-1,1):
        part.native_panel(f'Tower | cap shaped plate {sign}','waisted',
            (sign*4.8,base+41.03,front-2),(1,0,0),(0,0,1),(0,1,0),7.8,12,.25)
        part.native_panel(f'Tower | aft structural plate {sign}','step',
            (sign*4.1,base+4,rear-.16),(sign,0,0),(0,1,0),(0,0,1),3.7,12,.3)
    # Readable access panel under the first accommodation floor.
    door=part.plate('Tower | service access',part.rect(-1.3,1.3,base+.1,base+3.8,.3),
        (0,0,rear-.1),(1,0,0),(0,1,0),(0,0,1),(.73,.03,.98,.39),M['panel3'],.25)


def main():
    assert shutil.disk_usage(ROOT).free>6*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    part.OUT=OUT
    part.PLAN=copy.deepcopy(part.INPUT['plan'])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    native.configure('ship_design')
    material_setup()
    scene=bpy.context.scene
    scene.name='DT16 03 | continuous convex outpost hull'
    body=hull()
    berths()
    end_and_side_detail(body)
    roof_panels()
    lower=part.lower_and_facade()
    lower.location+=C@Vector((0,-7,0))
    tower()
    map_hull(body)
    part.cargo_and_controls()
    report=part.checks(body,lower)
    report.pop('requested_triangle_target')
    report.update(triangle_limit=LIMIT,continuous_hull_profile=TOP,
        full_length_profile=True,window_faces=sum(bool(o.get('native_window_strip')) for o in STATION),
        additional_sources=json.loads((REFERENCE/'sources.json').read_text('utf8')))
    assert report['station_triangles']<=LIMIT,report['station_triangles']
    for source in report['additional_sources'].values():
        assert hashlib.sha256(Path(source['path']).read_bytes()).hexdigest()==source['sha256']
    print(json.dumps({k:v for k,v in report.items() if k!='additional_sources'},indent=2),flush=True)
    report['gpu']=native.setup(scene)
    scene.cycles.samples=32
    scene.render.resolution_x=1700;scene.render.resolution_y=1250
    for name in sorted({o['assembly'] for o in STATION}):
        collection=bpy.data.collections.new('Station | '+name)
        scene.collection.children.link(collection)
        for obj in [o for o in STATION if o['assembly']==name]:
            for old in list(obj.users_collection):old.objects.unlink(obj)
            collection.objects.link(obj)
    note=bpy.data.texts.new('AUTHORING | DT16 03 sources and decisions')
    note.write(json.dumps(dict(sources=part.INPUT['sources'],report=report,policy=[
        'One convex hull along the full length, cargo wells cut down through it.',
        'No real cargo animation or hidden transport channels.',
        'Twice the previous polygon ceiling, not a target to inflate.',
        'Working model only. No installation or archive snapshot.']),ensure_ascii=False,indent=2))
    native.aim(scene,(1,.7,-1.6),(0,-10,0),215)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=180
            area.spaces.active.region_3d.view_location=C@Vector((0,0,0))
            area.spaces.active.shading.type='MATERIAL'
    path=OUT/'depot_terminal_dt16_convex.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    native.configure('ship_design')
    assert not bpy.data.actions
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report.update(reopened=True,packed_textures=True,blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    part.write('validation.json',report)
    if '--no-render' in sys.argv:return
    scene=bpy.context.scene
    native.configure_cycles_gpu(scene)
    for name,direction,center,width in [
        ('front_native',(1,.7,-1.6),(0,-10,0),215),
        ('front_detail',(.4,.26,-1),(0,-7,-D+6),155),
        ('tower_detail',(1,.45,-1.3),(0,32,D-20),85),
        ('rear_native',(-1,.35,1.5),(0,-10,0),215),
        ('top_native',(0,1,.00001),(0,0,0),180),
        ('front_profile',(0,.04,-1),(0,-3,0),165),
        ('side_native',(1,.15,0),(0,-8,0),185)]:
        part.render(scene,name,direction,center,width)
    clay=native.material('Review clay',(.47,.52,.52))
    scene.view_layers[0].material_override=clay
    part.render(scene,'front_clay',(1,.7,-1.6),(0,-10,0),215)
    part.render(scene,'front_detail_clay',(.4,.26,-1),(0,-7,-D+6),155)
    print('DT16 revision 03 ready',flush=True)


if __name__=='__main__':
    main()
