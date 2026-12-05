"""DT16 revision 02: native depot forms, real recesses, closed cargo wells.

Offline authoring only. The rejected first prototype remains untouched.
Primitive/native import helpers are shared with that prototype; its layout,
channel builder, animation and exporter are deliberately not invoked.
"""
import copy
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import depot_terminal_dt16_blender as native
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/depot_terminal'
OUT = TOPIC / 'prototypes/dt16_02'
C = native.C
INPUT = native.INPUT
PLAN = copy.deepcopy(INPUT['plan'])
LENGTH = PLAN['cargo']['visual_size_station'][0] + 1.6
WIDTH = PLAN['cargo']['visual_size_station'][2] + 1.0
CORE = 35.0
W = CORE / 2 + LENGTH + 24
D = PLAN['body']['depth'] / 2
GROUP = 'Hull'
M = {}
STATION = []


def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def keep(obj):
    obj['assembly'] = GROUP
    STATION.append(obj)
    return obj


def mesh(name, points, faces, mat):
    return keep(native.mesh(name, points, faces, mat))


def loft(name, loops, mat):
    return keep(native.loft(name, loops, mat))


def box(name, low, high, mat):
    return keep(native.box(name, low, high, mat))


def octagon(x0, x1, z0, z1, bevel, y):
    return native.octagon(x0, x1, z0, z1, bevel, y)


def rect(x0, x1, y0, y1, corner=.8):
    return [(x0+corner,y0),(x1-corner,y0),(x1,y0+corner),(x1,y1-corner),
            (x1-corner,y1),(x0+corner,y1),(x0,y1-corner),(x0,y0+corner)]


def inset(poly, distance):
    """Constant physical offset of the ordered convex panel contour."""
    points = np.array(poly, dtype=float)
    signed = sum(points[(i+1)%len(points),0]*points[i,1] -
                 points[(i+1)%len(points),1]*points[i,0] for i in range(len(points)))
    orient = -1 if signed > 0 else 1
    edges = np.roll(points, -1, axis=0) - points
    normals = np.column_stack((-edges[:,1], edges[:,0]))
    normals *= orient / np.linalg.norm(normals, axis=1)[:,None]
    result = []
    for i, point in enumerate(points):
        delta = np.linalg.solve(np.array([normals[i-1], normals[i]]), [distance,distance])
        result.append(tuple(point + delta))
    return result


def plane_points(poly, origin, u, v, normal, depth=0):
    o, a, b, n = map(Vector, (origin, u, v, normal))
    return [o + a*x + b*y + n*depth for x,y in poly]


def fitted_uv(obj, origin, u, v, crop=(0,0,1,1)):
    """One deliberate native atlas patch, following the surface's own axes."""
    a, b, o = Vector(u).normalized(), Vector(v).normalized(), Vector(origin)
    coords = [(C.transposed() @ p.co - o) for p in obj.data.vertices]
    xx = [p.dot(a) for p in coords]
    yy = [p.dot(b) for p in coords]
    x0, y0 = min(xx), min(yy)
    dx, dy = max(max(xx)-x0, .001), max(max(yy)-y0, .001)
    layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name='Native panel crop')
    for face in obj.data.polygons:
        for loop in face.loop_indices:
            index = obj.data.loops[loop].vertex_index
            layer.data[loop].uv = (crop[0]+(xx[index]-x0)/dx*(crop[2]-crop[0]),
                                   1-crop[1]-(yy[index]-y0)/dy*(crop[3]-crop[1]))
        uv = [layer.data[loop].uv.copy() for loop in face.loop_indices]
        area = abs(sum(uv[j].x*uv[(j+1)%len(uv)].y-uv[(j+1)%len(uv)].x*uv[j].y
                       for j in range(len(uv))))
        if area < 1e-8:
            # Extruded return walls need their own edge-following chart, not a collapsed crop.
            corners = [C.transposed()@obj.data.vertices[i].co for i in face.vertices]
            longest = max(range(len(corners)),key=lambda j:(corners[(j+1)%len(corners)]-corners[j]).length)
            edge=(corners[(longest+1)%len(corners)]-corners[longest]).normalized()
            normal=C.transposed()@face.normal
            across=normal.cross(edge).normalized()
            ss=[(p-corners[longest]).dot(edge) for p in corners]
            tt=[(p-corners[longest]).dot(across) for p in corners]
            for loop,s,t in zip(face.loop_indices,ss,tt):
                layer.data[loop].uv=(.02+(s-min(ss))/max(max(ss)-min(ss),.001)*.28,
                                    .96-(t-min(tt))/max(max(tt)-min(tt),.001)*.04)


def frame(name, contours, origin, u, v, normal, mats):
    """A formed border: outer bevel, broad rim, inner bevel and return wall."""
    loops = [plane_points(poly, origin, u, v, normal, depth) for poly,depth in contours]
    count = len(loops[0])
    faces = []
    for k in range(len(loops)-1):
        for j in range(count):
            faces.append((k*count+j,k*count+(j+1)%count,(k+1)*count+(j+1)%count,(k+1)*count+j))
    obj = mesh(name, [p for loop in loops for p in loop], faces, mats[0])
    for mat in mats[1:]:
        obj.data.materials.append(mat)
    layer = obj.data.uv_layers.new(name='Border follows contour')
    for face in obj.data.polygons:
        band, segment = divmod(face.index, count)
        face.material_index = min(band, len(mats)-1)
        a = loops[band][segment]
        b = loops[band][(segment+1)%count]
        length = (Vector(b)-a).length
        # A calm narrow native panel field follows the edge, including diagonal edges.
        span = min(1.0, length/22)
        for loop, uv in zip(face.loop_indices, ((.02,.04),(.02+span*.94,.04),(.02+span*.94,.23),(.02,.23))):
            layer.data[loop].uv = uv
    return obj


def prism(name, poly, origin, u, v, normal, back, front, mat):
    return loft(name, [plane_points(poly,origin,u,v,normal,back),
                      plane_points(poly,origin,u,v,normal,front)], mat)


def boolean(body, cutter, operation='DIFFERENCE'):
    bpy.context.view_layer.objects.active = body
    mod = body.modifiers.new('Authored service opening', 'BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    STATION.remove(cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)


def pocket(name, body, poly, origin, u, v, normal, border=1.1, depth=1.5):
    inside = inset(poly, border)
    cutter = prism('Temporary recess', inside, origin,u,v,normal, -depth-.1, 2, M['dark'])
    boolean(body, cutter)
    frame(name+' | bevelled frame', [(poly,.12),(inset(poly,.25),.42),
          (inset(poly,border-.3),.42),(inside,-.22),(inside,-depth)],
          origin,u,v,normal,[M['pale'],M['plate'],M['pale'],M['dark']])
    backing = mesh(name+' | technical inset', plane_points(inside,origin,u,v,normal,-depth),
                   [list(range(len(inside)))], M['systems'])
    fitted_uv(backing,origin,u,v)
    return backing


def plate(name, poly, origin, u, v, normal, crop=(.01,.01,.3,.13), mat=None, thickness=.4):
    obj = loft(name,[plane_points(poly,origin,u,v,normal,0),
                    plane_points(inset(poly,.22),origin,u,v,normal,thickness)],mat or M['plate'])
    fitted_uv(obj,origin,u,v,crop)
    return obj


def native_panel(name, motif, origin, u, v, normal, width, height, thickness=.45):
    """Physical outline traced from the native STADTL1 painted plate, in 256 units."""
    outlines = {
        'waisted': [(5,187),(18,187),(25.5,193),(54,193),(59,187),(74,187),
                    (74,207),(69,207),(69,230),(74,230),(74,251),(59,251),
                    (53,245),(26,245),(18.5,251),(5,251),(5,231),(10,231),(10,207),(5,207)],
        'step': [(135,39),(153,39),(191,6),(251,6),(251,30),(243,30),(158,105),(135,105)],
        'diagonal': [(5,39),(72,39),(41,66),(5,66)],
        'long': [(110,39),(126,39),(126,61),(121,61),(121,84),(126,84),(126,105),
                 (110,105),(110,84),(115,84),(115,61),(110,61)],
    }
    art = outlines[motif]
    x0,x1 = min(p[0] for p in art),max(p[0] for p in art)
    y0,y1 = min(p[1] for p in art),max(p[1] for p in art)
    poly = [((x-x0)/(x1-x0)*width-width/2,(y1-y)/(y1-y0)*height) for x,y in art]
    obj = loft(name,[plane_points(poly,origin,u,v,normal,0),
                     plane_points(inset(poly,.12),origin,u,v,normal,thickness)],M['plate'])
    fitted_uv(obj,origin,u,v,(x0/256,y0/256,x1/256,y1/256))
    obj['native_motif'] = motif
    obj['detail_reason'] = 'Native plate contour, thickness and bevel; no flat subdivisions'
    return obj


def light_row(name, origin, u, v, normal, length, height=.7):
    poly = rect(-length/2,length/2,-height/2,height/2,min(.12,height/3))
    obj = prism(name,poly,origin,u,v,normal,0,.08,M['windows'])
    # Native four-port row, no new texture or lamp spheres.
    fitted_uv(obj,origin,u,v,(0,.27,1,.47))
    return obj


def build_hull():
    body = loft('Hull | connected faceted cargo body', [
        octagon(-W+7,W-7,-D+7,D-7,12,0),
        octagon(-W,W,-D,D,17,-4.5),
        octagon(-W,W,-D,D,17,-13.5),
        octagon(-W+7,W-7,-D+7,D-7,12,-20)],M['pale'])
    # The depot's broad sloping front cheeks surround the round service face.
    # Each cheek cap is planar. A single cap across both slopes would make a
    # non-planar ngon and produce long triangular slivers when cutting the recesses.
    profile = [(0,6),(12,6),(21,4),(W-10,-5),(W-3,-9),(W-10,-15),
               (21,-24),(12,-26),(0,-26)]
    for sign in (-1,1):
        bow_front = [(sign*x,y,-D-6+x*.04) for x,y in profile]
        bow_rear = [(sign*x,y,-D+17) for x,y in profile]
        bow = loft('Temporary unified depot cheek',[bow_front,bow_rear],M['pale'])
        boolean(body,bow,'UNION')
    for bay in PLAN['bays']:
        sign = bay['side']
        cx = sign*(CORE/2+LENGTH/2)
        z = bay['z_center']
        x0,x1 = cx-LENGTH/2,cx+LENGTH/2
        z0,z1 = z-WIDTH/2,z+WIDTH/2
        bay['opening_x'],bay['opening_z'] = [x0,x1],[z0,z1]
        bay['mouth_center'] = [cx,5.1,z]
        bay['seated_center'] = [cx,-12.9,z]
        for obsolete in ('hidden_center','hidden_envelope_x'):
            bay.pop(obsolete,None)
        cutter = box('Temporary cargo well',(x0,-18,z0),(x1,2,z1),M['dark'])
        boolean(body,cutter)
    return body


def cargo_berths(body):
    global GROUP
    GROUP = 'Cargo berths'
    for bay in PLAN['bays']:
        name = bay['id']
        x0,x1 = bay['opening_x']
        z0,z1 = bay['opening_z']
        # Rectangular clearance stays unobstructed; the outline bevel lies outside it.
        inner = rect(x0,x1,z0,z1,.05)
        outer = rect(x0-.65,x1+.65,z0-.4,z1+.4,.7)
        frame(name+' | formed mouth',[(outer,0),(inset(outer,.16),.32),
              (inner,.32),(inner,-.8),(inner,-1.7)],
              (0,0,0),(1,0,0),(0,0,1),(0,1,0),[M['pale'],M['plate'],M['pale'],M['dark']])
        # Closed well walls: large pipe texture fields, no modeled pipe clutter.
        for face,(a,b,c,d) in enumerate([
            ((x0+.01,-1.7,z0),(x0+.01,-1.7,z1),(x0+.01,-17.9,z1),(x0+.01,-17.9,z0)),
            ((x1-.01,-1.7,z1),(x1-.01,-1.7,z0),(x1-.01,-17.9,z0),(x1-.01,-17.9,z1)),
            ((x0,-1.7,z0+.01),(x1,-1.7,z0+.01),(x1,-17.9,z0+.01),(x0,-17.9,z0+.01)),
            ((x1,-1.7,z1-.01),(x0,-1.7,z1-.01),(x0,-17.9,z1-.01),(x1,-17.9,z1-.01))]):
            lining = mesh(name+f' | closed wall {face}',[a,b,c,d],[(0,1,2,3)],M['systems'])
            fitted_uv(lining,a,Vector(b)-Vector(a),Vector(d)-Vector(a))
        # Landing bed and shallow edge returns provide depth without a side tunnel.
        floor = rect(x0+.08,x1-.08,z0+.08,z1-.08,.3)
        plate(name+' | landing floor',floor,(0,-17.99,0),(1,0,0),(0,0,1),(0,1,0),
              (.02,.02,.98,.98),M['dark'],.05)
        for zz in (z0-.42,z1+.42):
            light_row(name+' | guidance ports',((x0+x1)/2,-1.1,zz),(1,0,0),(0,1,0),(0,0,1),6,.55)
        # Broad guides recess into each wall; they never occupy cargo clearance.
        for x in (x0-1.0,x1+1.0):
            poly = rect(x-.35,x+.35,z0+.7,z1-.7,.18)
            plate(name+' | edge guide',poly,(0,.02,0),(1,0,0),(0,0,1),(0,1,0),
                  (.88,.05,.97,.4),M['plate'],.45)
        # Formed end plate identifies the solid receiving wall. Its relief stays
        # within the newly added clearance; it is static hull structure, not machinery.
        sign=bay['side']
        native_panel(name+' | receiving wall armour','waisted',
                     (sign*(CORE/2+.02),-16,bay['z_center']),
                     (0,0,1),(0,1,0),(sign,0,0),6.8,11.4,.28)
    # Each trio reads as one engineered bay, with two broad service bridges per side.
    for sign in (-1,1):
        xa,xb = sorted((sign*(CORE/2-2),sign*(CORE/2+LENGTH+3)))
        for j,(za,zb) in enumerate(((-44,-36.0),(3.0,9.0),(49,54))):
            poly = rect(xa,xb,za,zb,1.3)
            plate(f'Berth bank {sign} | bridge {j}',poly,(0,.1,0),(1,0,0),(0,0,1),(0,1,0),
                  (.02,.73,.32,.88),M['pale'],.65)


def external_recesses(body):
    global GROUP
    GROUP = 'Framed service fields'
    for sign in (-1,1):
        # Front trapezoids reproduce the user's marked native depot end structure.
        cheek = [(22,2.1),(W-14,-4.0),(W-10,-8.7),(W-14,-13.6),(22,-20.4)]
        pocket(f'Depot cheek {sign}',body,cheek,(0,0,-D-6),(sign,0,.04),(0,1,0),
               (sign*.04,0,-1),1.6,2.8)
        light_row(f'Cheek {sign} | native ports',(sign*40,-9,-D-2.0),
                  (sign,0,.04),(0,1,0),(sign*.04,0,-1),11,.9)
        # The upper and lower long facets wrap into side architecture, never a flat rim.
        for j,(za,zb) in enumerate(((-41,-10),(10,41))):
            outer = [(za,-4.9),(zb-3,-4.9),(zb,-7.2),(zb,-11.8),(zb-3,-14),
                     (za+2,-14),(za,-11.5)]
            pocket(f'Flank {sign} {j}',body,outer,(sign*W,0,0),(0,0,1),(0,1,0),
                   (sign,0,0),1.1,2.2)
            light_row(f'Flank {sign} {j} | port row',(sign*(W-1.7),-8.5,(za+zb)/2),
                      (0,0,1),(0,1,0),(sign,0,0),12,.85)
            # Shoulder pockets are angular in plan and really recessed below the deck.
            xa,xb = sorted((sign*(W-21),sign*(W-9)))
            poly = [(xa,za+1),(xb-2,za+1),(xb,za+4),(xb,zb-1),(xa+4,zb-1),(xa,zb-7)]
            pocket(f'Upper shoulder {sign} {j}',body,poly,(0,0,0),(1,0,0),(0,0,1),(0,1,0),1.3,1.8)
        # Aft service fields flank the tower and echo the native diagonal framed panels.
        aft = [(19,-4.8),(W-18,-4.8),(W-13,-8),(W-19,-13.2),(19,-13.2)]
        pocket(f'Aft cheek {sign}',body,aft,(0,0,D),(sign,0,0),(0,1,0),(0,0,1),1.0,2.3)
    native.project_uv(body,24)


def armour():
    global GROUP
    GROUP = 'Structural armour'
    for sign in (-1,1):
        # Continuous bands change depth across top, vertical side and lower return.
        for index,z in enumerate((-45,-4,6,46)):
            profile = [(W-24,.3),(W-8,.3),(W+1,-4.4),(W+1,-13.6),(W-7,-20.8),
                       (W-21,-20.8),(W-21,-19.8),(W-7.5,-19.8),(W-.1,-13.3),
                       (W-.1,-4.8),(W-8.4,-.6),(W-24,-.6)]
            obj = loft(f'Wraparound armour {sign} {index}',
                       [[(sign*x,y,zz) for x,y in profile] for zz in (z-1.8,z+1.8)],M['pale'])
            native.project_uv(obj,18)
        # Triangular planar skins, not a row of detached rectangular boxes.
        for index,(za,zb) in enumerate(((-42,-9),(10,43))):
            xa,xb=sorted((sign*(W-22),sign*(W-8)))
            poly=[(xa,za),(xb-2,za+3),(xb,zb-4),(xa+3,zb),(xa,zb-5)]
            # Narrow borders of the already recessed shoulder remain visible.
            frame(f'Shoulder armour {sign} {index}',[(poly,.1),(inset(poly,.4),.65),
                  (inset(poly,1.0),.65),(inset(poly,1.4),.15)],
                  (0,0,0),(1,0,0),(0,0,1),(0,1,0),[M['pale'],M['plate'],M['pale']])
        # Pale panels on the closed core, with clipped corners and native geometric crops.
        for index,(za,zb) in enumerate(((-38,-19),(-17,2),(4,23),(25,40))):
            xa,xb=sorted((sign*1.1,sign*15.3))
            poly=rect(xa,xb,za,zb,2)
            plate(f'Core deck {sign} {index}',poly,(0,.05,0),(1,0,0),(0,0,1),(0,1,0),
                  ((.02,.02,.30,.13),(.36,.02,.49,.39),(.53,.04,.96,.41),(.42,.64,.68,.96))[index],
                  M['plate'],.35)
        # Underside ribs/frame fields are visible from normal flight approaches.
        for index,(za,zb) in enumerate(((-43,-9),(10,43))):
            xa,xb=sorted((sign*21,sign*(W-16)))
            poly=rect(xa,xb,za,zb,5)
            frame(f'Belly panel frame {sign} {index}',[(poly,.1),(inset(poly,.5),1),
                  (inset(poly,2),1),(inset(poly,2.6),.2)],
                  (0,-20,0),(1,0,0),(0,0,1),(0,-1,0),[M['pale'],M['plate'],M['pale']])
            backing=mesh(f'Belly field {sign} {index}',plane_points(inset(poly,2.6),(0,-20.2,0),
                         (1,0,0),(0,0,1),(0,-1,0)),[list(range(8))],M['systems'])
            fitted_uv(backing,(0,0,0),(1,0,0),(0,0,1))


def lower_and_facade():
    global GROUP
    GROUP='Native lower module'
    lower=keep(native.native_mesh('Lower module | exact trading_outpost',INPUT['donors']['lower']))
    bounds=INPUT['native_checks']['lower']['bounds']
    scale=26/bounds['dimensions'][0]
    centre=[(bounds['min'][i]+bounds['max'][i])/2 for i in range(3)]
    lower.scale=(scale,scale,scale)
    lower.location=C@Vector((-centre[0]*scale,-19.9-bounds['max'][1]*scale,-centre[2]*scale))
    GROUP='Circular service face'
    ring=keep(native.native_mesh('Front | native depot rim',INPUT['donors']['front_ring']))
    bounds=INPUT['native_checks']['front_ring']['bounds']
    factor=36/bounds['dimensions'][1]
    ring.matrix_world=(C@native.TURN@C.transposed()).to_4x4()
    ring.scale=(factor,factor,factor)
    ring.location=C@Vector((-factor*(bounds['min'][2]+bounds['max'][2])/2,
                           -10-factor*(bounds['min'][1]+bounds['max'][1])/2,
                           -D-4+factor*bounds['min'][0]))
    circular=[(15.15*math.cos(2*math.pi*i/24),15.15*math.sin(2*math.pi*i/24)) for i in range(24)]
    disk=prism('Front | closed service bulkhead',circular,(0,-10,-D-6),(1,0,0),(0,1,0),
               (0,0,-1),-.7,0,M['dark'])
    fitted_uv(disk,(0,-10,0),(1,0,0),(0,1,0))
    frame('Front | inner stepped seat',[(circular,.08),(inset(circular,.4),.55),
          (inset(circular,1.2),.55),(inset(circular,1.7),0)],
          (0,-10,-D-6),(1,0,0),(0,1,0),(0,0,-1),[M['pale'],M['plate'],M['pale']])
    for sign in (-1,1):
        poly=[(sign*x,y) for x,y in ((1.2,-11),(8,-10),(12,-4),(12,4),(8,10),(1.2,11))]
        plate(f'Front | service panel {sign}',poly,(0,-10,-D-6.2),(1,0,0),(0,1,0),(0,0,-1),
              (.52,.05,.96,.40),M['plate'],.3)
    plate('Front | transverse service cover',rect(-8,8,-2,2,.8),
          (0,-10,-D-6.7),(1,0,0),(0,1,0),(0,0,-1),(.02,.73,.3,.88),M['pale'],.4)
    light_row('Front | low service ports',(0,-16,-D-6.7),(1,0,0),(0,1,0),(0,0,-1),5,.75)
    return lower


def tower():
    global GROUP
    GROUP='Command tower'
    rear=D-7
    stem=loft('Tower | chamfered equipment stem',[
        octagon(-8,8,rear-17,rear,1.8,0),octagon(-8,8,rear-17,rear,1.8,19.5)],M['pale'])
    native.project_uv(stem,16)
    front=rear-17
    poly=rect(-6.3,6.3,1.2,18.3,1)
    pocket('Tower | lower front equipment field',stem,poly,(0,0,front),
           (1,0,0),(0,1,0),(0,0,-1),.85,.9)
    # Long native T/stepped plates surround a technical recess instead of a plain column.
    for sign in (-1,1):
        poly=[(-6.2,1.1),(5.5,1.1),(5.5,5),(3.4,6.6),(3.4,12.6),(5.5,14),
              (5.5,18),( -6.2,18),(-6.2,14),(-3.5,12.6),(-3.5,6.6),(-6.2,5)]
        plate(f'Tower | stepped side armour {sign}',poly,(sign*8.01,0,rear-8.5),
              (0,0,1),(0,1,0),(sign,0,0),(.03,.73,.31,.96),M['plate'],.6)
    # Partial projecting collar leaves the central diagonal support visible.
    for sign in (-1,1):
        xa,xb=sorted((sign*4.4,sign*12.2))
        obj=loft(f'Tower | collar cheek {sign}',[
            octagon(xa+.5,xb-.5,rear-20,rear+.2,1.3,18),
            octagon(xa,xb,rear-21,rear+1,1.4,19.5),
            octagon(xa,xb,rear-21,rear+1,1.4,23),
            octagon(xa+.6,xb-.6,rear-20.4,rear+.4,1.3,24)],M['pale'])
        native.project_uv(obj,16)
        light_row(f'Tower | collar ports {sign}',((xa+xb)/2,21.1,rear-21.02),
                  (1,0,0),(0,1,0),(0,0,-1),5.2,.9)
    # Recessed waist and continuous swept front ribs create the command cantilever.
    waist=loft('Tower | swept waist',[
        octagon(-6.3,6.3,rear-13,rear-1,1.5,22),
        octagon(-7.3,7.3,rear-23,rear-1,1.5,31)],M['systems'])
    native.project_uv(waist,14)
    for x in (-5.5,0,5.5):
        profile=[(front-.5,3),(front-.5,19),(rear-25,30.5),(rear-25,32.2),
                 (rear-23,32.2),(front+1.4,19.8),(front+1.4,3)]
        rib=loft('Tower | continuous diagonal rib',[
            [(xx,y,z) for z,y in profile] for xx in (x-.7,x+.7)],M['plate'])
        native.project_uv(rib,12)
    head=loft('Tower | angular command head',[
        octagon(-10.2,10.2,rear-26,rear+1,2.2,30),
        octagon(-11.2,11.2,rear-28,rear+1.5,2.5,32),
        octagon(-11.2,11.2,rear-28,rear+1.5,2.5,34.2),
        octagon(-8.2,8.2,rear-21,rear-.5,2.5,40)],M['pale'])
    native.project_uv(head,20)
    light_row('Tower | command windows',(0,33,rear-28.03),(1,0,0),(0,1,0),(0,0,-1),17,1.0)
    # Native panel shapes on the roof ramp; real shallow rims, not dense equipment.
    slope=Vector((0,5.8,7)).normalized()
    normal=Vector((0,7,-5.8)).normalized()
    for sign in (-1,1):
        xa,xb=sorted((sign*.65,sign*7.5))
        poly=rect(xa,xb,.7,7.3,1)
        plate(f'Tower | roof ramp panel {sign}',poly,(0,34.3,rear-28),
              (1,0,0),slope,normal,(.35,.02,.48,.4),M['plate'],.25)
    # Rear equipment opening and native stepped plate silhouettes resolve the whole tower.
    pocket('Tower | aft recessed field',stem,rect(-6,6,2,17,.8),(0,0,rear),
           (1,0,0),(0,1,0),(0,0,1),.8,1)
    for sign in (-1,1):
        native_panel(f'Tower | native upper side {sign}','step',(sign*11.15,34.2,rear-13),
                     (0,0,1),(-sign*3/5.8,1,0),(sign,.52,0),14,4.6,.25)
        native_panel(f'Tower | native collar armour {sign}','waisted',(sign*12.23,19.5,rear-10),
                     (0,0,1),(0,1,0),(sign,0,0),15,3.4,.28)
    native_panel('Tower | aft head plate','waisted',(0,31.5,rear+1.5),
                 (1,0,0),(0,1,0),(0,0,1),14,3.8,.3)


def native_hull_detail(body):
    """Additional large native shapes are exposed structure, not modeled machinery."""
    global GROUP
    GROUP='Native shaped armour and secondary recesses'
    for sign in (-1,1):
        # Two actual stepped native panel silhouettes flank each loading bank.
        for index,z in enumerate((-25,26)):
            native_panel(f'Flank brace {sign} {index}','long',(sign*(W+.1),-13.6,z),
                         (0,0,1),(0,1,0),(sign,0,0),3.7,9,.5)
        # Small raised service bridges use the native waisted shape, not painted rectangles.
        for index,z in enumerate((-40,6,51.5)):
            native_panel(f'Bank cross plate {sign} {index}','waisted',
                         (sign*(CORE/2+LENGTH/2),.9,z-2.1),(1,0,0),(0,0,1),(0,1,0),
                         19,4.2,.35)
        # The front roof facets gain the same framed technical recesses as the native end.
        slope = -9/(W-10-21)
        poly = [(0,1),(15,4),(15,13),(0,13)]
        pocket(f'Raised front diagonal {sign}',body,poly,
               (sign*22,4+slope,-D-1),(sign,slope,0),(0,0,1),(-sign*slope,1,0),1.0,1.3)
        poly = [(42,-D+9),(W-16,-D+13),(W-16,-D+22),(38,-D+22)]
        pocket(f'Front shoulder deck {sign}',body,poly,(0,0,0),
               (sign,0,0),(0,0,1),(0,1,0),1.1,1.4)
        # Broad aft sloping face and underside each have a visible formed frame.
        poly=rect(21,W-23,47.6,D-9,1.3)
        pocket(f'Aft deck technical recess {sign}',body,poly,(0,0,0),
               (sign,0,0),(0,0,1),(0,1,0),1.2,1.4)
        poly=rect(22,W-22,-7,7,2.4)
        pocket(f'Belly central technical recess {sign}',body,poly,(0,-20,0),
               (sign,0,0),(0,0,1),(0,-1,0),1.4,1.3)
        # Native step/waist plates have their actual concave contour modeled.
        for index,z in enumerate((-30,21)):
            native_panel(f'Belly structural plate {sign} {index}','step',
                         (sign*10,-20.3,z),(sign,0,0),(0,0,1),(0,-1,0),13,17,.4)
        # Narrow side returns divide large service fields with a formed native I plate.
        for index,z in enumerate((-45,-4,6,46)):
            native_panel(f'Armour band {sign} {index} | patterned return','waisted',
                         (sign*(W+1.05),-13,z),(0,0,1),(0,1,0),(sign,0,0),3.3,8.0,.4)
    # A closed rear service node balances the front without adding a second docking face.
    pocket('Aft | central service panel',body,rect(-10,10,-13.1,-4.8,1),
           (0,0,D),(1,0,0),(0,1,0),(0,0,1),1.0,2)
    native_panel('Aft | central shaped cover','waisted',(0,-12.1,D-1.6),
                 (1,0,0),(0,1,0),(0,0,1),13,6.1,.35)
    # Each long outer lower bevel receives a native angular plate, seated on its plane.
    for sign in (-1,1):
        for index,z in enumerate((-24,26)):
            native_panel(f'Lower angled shoulder {sign} {index}','step',
                         (sign*(W-.15),-13.6,z-13),(0,0,1),(-sign*7/6.5,-1,0),
                         (sign,-1.08,0),25,5.4,.35)
    native.project_uv(body,24)


def cargo_and_controls():
    global GROUP
    GROUP='Cargo reference (not station geometry)'
    cargo_collection=bpy.data.collections.new('Cargo | static scale references, no animation')
    bpy.context.scene.collection.children.link(cargo_collection)
    source=native.native_mesh('Temporary native cargo',INPUT['donors']['cargo'])
    rotation=(C@native.TURN@C.transposed()).to_4x4()
    offset=native.TURN@Vector(PLAN['cargo']['native_visual_center'])
    controls=[]
    for bay in PLAN['bays']:
        for stage in ('mouth','seated'):
            hp=bpy.data.objects.new('HpCargo'+('In' if bay['side']<0 else 'Out')+f"{bay['index']:02d}"+
                                    ('' if stage=='mouth' else '_bottom'),None)
            bpy.context.scene.collection.objects.link(hp)
            hp.matrix_world=rotation
            hp.location=C@(Vector(bay[stage+'_center'])-offset)
            hp.empty_display_type='ARROWS'
            hp.empty_display_size=1
            hp['status']='Draft placement only; no native animation or runtime integration'
        if bay['side']>0:
            obj=source.copy()
            obj.data=source.data
            obj.name='Scale cargo '+bay['id']
            cargo_collection.objects.link(obj)
            obj.matrix_world=rotation
            centre=Vector(bay['mouth_center'])
            centre.y=-1.5
            obj.location=C@(centre-offset)
        controls.append(dict(id=bay['id'],opening_x=bay['opening_x'],opening_z=bay['opening_z'],
                            mouth=bay['mouth_center'],bottom=bay['seated_center']))
    bpy.data.objects.remove(source,do_unlink=True)
    write('cargo_places.json',dict(container_scale=1,core_width=CORE,opening_size=[LENGTH,WIDTH],
          mechanism='External cargo moves down, enters opaque wall and is removed by runtime, as authorized. No internal transport cavity.',
          real_animation=False,runtime_implemented=False,places=controls))
    return cargo_collection


def checks(body,lower):
    report={'source_triangles':5402,'requested_triangle_target':10804,'core_width':CORE,
            'body_width':2*W,'body_depth':2*D,'opening_size':[LENGTH,WIDTH],
            'original_cargo_size':PLAN['cargo']['visual_size_station'],
            'closed_bottom_wells':12,'hidden_channels':0,'animations':0,'installed':False}
    counts={}
    for obj in STATION:
        obj.data.calc_loop_triangles()
        counts[obj['assembly']]=counts.get(obj['assembly'],0)+len(obj.data.loop_triangles)
    report['station_triangles_by_assembly']=counts
    report['station_triangles']=sum(counts.values())
    bm=bmesh.new();bm.from_mesh(body.data)
    report['hull_nonmanifold_edges']=sum(not e.is_manifold for e in bm.edges)
    bm.free()
    assert report['hull_nonmanifold_edges']==0,report
    assert len(lower.data.polygons)==1012
    source=[tri for group in INPUT['donors']['lower'] for tri in group['corners']]
    vertex_error=uv_error=0
    for face,tri in zip(lower.data.polygons,source):
        for loop,corner in zip(face.loop_indices,tri):
            p=C.transposed()@lower.data.vertices[lower.data.loops[loop].vertex_index].co
            vertex_error=max(vertex_error,(p-Vector(corner[:3])).length)
            uv_error=max(uv_error,(lower.data.uv_layers.active.data[loop].uv-Vector((corner[6],1-corner[7]))).length)
    assert vertex_error<1e-5 and uv_error<1e-6
    report['lower_native_triangles']=1012
    report['lower_native_uv_unchanged']=True
    report['lower_native_vertex_error']=vertex_error
    report['lower_native_uv_error']=uv_error
    for value in INPUT['sources'].values():
        assert hashlib.sha256(Path(value['path']).read_bytes()).hexdigest()==value['sha256']
    # Only the permitted vertical drop is a geometric clearance requirement now.
    bpy.context.view_layer.update()
    triangles=[]
    for obj in STATION:
        points=np.array([list(C.transposed()@(obj.matrix_world@v.co)) for v in obj.data.vertices])
        triangles.extend(points[np.array([list(t.vertices) for t in obj.data.loop_triangles])])
    triangles=np.array(triangles)
    half=np.array(PLAN['cargo']['visual_size_station'])/2
    for bay in PLAN['bays']:
        a,b=[np.array(bay[k+'_center']) for k in ('mouth','seated')]
        for t in np.linspace(0,1,41):
            centre=a+(b-a)*t
            if native.tri_box_overlap(triangles,centre-half,centre+half):
                names=[]
                for obj in STATION:
                    pts=np.array([list(C.transposed()@(obj.matrix_world@v.co)) for v in obj.data.vertices])
                    tris=pts[np.array([list(face.vertices) for face in obj.data.loop_triangles])]
                    if native.tri_box_overlap(tris,centre-half,centre+half):
                        names.append(obj.name)
                raise AssertionError((bay['id'],centre.tolist(),names))
    report['vertical_clearance_samples']=12*41
    report['vertical_station_intersections']=0
    report['triangle_ratio_to_native']=report['station_triangles']/5402
    return report


def render(scene,name,direction,centre=(0,-12,0),width=210):
    native.aim(scene,direction,centre,width)
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def main():
    assert shutil.disk_usage(ROOT).free>6*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    native.configure('ship_design')
    native.native_materials()
    M.update(pale=native.NATIVE[4222307982],plate=native.NATIVE[4041179134],
             dark=native.NATIVE[518699347],systems=native.NATIVE[3860481032],
             windows=native.NATIVE[3831080023])
    scene=bpy.context.scene
    scene.name='DT16 02 | native station detail, static geometry'
    body=build_hull()
    cargo_berths(body)
    external_recesses(body)
    armour()
    lower=lower_and_facade()
    tower()
    native_hull_detail(body)
    cargo=cargo_and_controls()
    report=checks(body,lower)
    print(json.dumps(report,indent=2),flush=True)
    report['gpu']=native.setup(scene)
    scene.cycles.samples=32
    scene.render.resolution_x=1700
    scene.render.resolution_y=1250
    for name in sorted({obj['assembly'] for obj in STATION}):
        collection=bpy.data.collections.new('Station | '+name)
        scene.collection.children.link(collection)
        for obj in STATION:
            if obj['assembly']==name:
                for parent in list(obj.users_collection):
                    parent.objects.unlink(obj)
                collection.objects.link(obj)
    # Keep controls legible but hidden from renders. Sources stay in the working file.
    note=bpy.data.texts.new('AUTHORING | user constraints and provenance')
    note.write(json.dumps(dict(sources=INPUT['sources'],latest_policy=[
        'Native depot/outpost shapes govern design; artwork governs general arrangement.',
        'Approx. twice outpost LOD0, genuine structural detail rather than subdivisions.',
        'Native pipe textures supply equipment; do not model gratuitous pipe clusters.',
        'Slightly larger rectangular cargo wells; central core halved to 35m.',
        'No hidden channels and no real animations. Runtime may move cargo through wall.'],
        report=report),ensure_ascii=False,indent=2))
    native.aim(scene,(1,.7,-1.6),(0,-12,0),210)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=180
            area.spaces.active.region_3d.view_location=C@Vector((0,-5,0))
            area.spaces.active.shading.type='MATERIAL'
    path=OUT/'depot_terminal_dt16_detail.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    native.configure('ship_design')
    scene=bpy.context.scene
    assert not bpy.data.actions
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report.update(reopened=True,packed_textures=True,blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    write('validation.json',report)
    if '--no-render' in sys.argv:
        return
    native.configure_cycles_gpu(scene)
    render(scene,'front_native',(1,.7,-1.6))
    render(scene,'front_detail',(.5,.2,-1),(0,-8,-D+4),150)
    render(scene,'tower_detail',(1,.5,-1.5),(0,22,D-17),66)
    render(scene,'rear_native',(-1,-.38,1.5),(0,-14,0),210)
    render(scene,'top_native',(0,1,.00001),(0,0,0),177)
    render(scene,'side_native',(1,.03,0),(0,-14,0),175)
    clay=native.material('Review clay',(.47,.52,.52))
    scene.view_layers[0].material_override=clay
    render(scene,'front_clay',(1,.7,-1.6))
    render(scene,'front_detail_clay',(.5,.2,-1),(0,-8,-D+4),150)
    print('DT16 revision 02 ready',flush=True)


if __name__=='__main__':
    main()
