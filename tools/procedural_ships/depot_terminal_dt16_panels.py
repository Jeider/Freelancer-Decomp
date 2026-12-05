"""DT16/04: orderly outpost cladding, plain cargo wells and a worked underside.

Rebuild the accepted hull profile using the pinned native sources. Keep revision
03 untouched. No CMP export, deployment, material library or archive snapshot.
"""
import copy
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import depot_terminal_dt16_convex as shape
from depot_terminal_dt16_convex import part, native, C, M, STATION, W, D
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/prototypes/dt16_04'
LIMIT = 32412
ZGRID = [-D-6, -D+4, -48, -32, -16, 0, 16, 32, 48, D-4, D]
PALETTE = ['plate', 'blue', 'panel3', 'green', 'plate', 'slate', 'blue', 'warm']


def material_setup():
    shape.material_setup()
    table=json.loads((shape.REFERENCE/'materials.json').read_text('utf8'))
    for key,mid in [('green',4060150797),('slate',501136062)]:
        row=table[str(mid)]
        if mid not in native.NATIVE:
            mat=native.material(row['name'],row['colour'])
            mat['native_material_crc']=str(mid)
            mat['native_texture']=row['texture']
            mat['external_library']='solar/solar_mat_dockable02.mat'
            nodes,links=mat.node_tree.nodes,mat.node_tree.links
            tex=nodes.new('ShaderNodeTexImage')
            path=next(r['image'] for r in table.values() if r.get('image') and r['texture']==row['texture'])
            tex.image=bpy.data.images.load(path,check_existing=True);tex.image.pack()
            tint=nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1
            tint.inputs[2].default_value=(*row['colour'],1)
            links.new(tex.outputs['Color'],tint.inputs[1])
            links.new(tint.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
            native.NATIVE[mid]=mat
        M[key]=native.NATIVE[mid]


def face_axes(normal):
    """Orthonormal chart: equal physical lengths have equal UV lengths."""
    n = Vector(normal).normalized()
    seed = Vector((0, 0, 1)) if abs(n.y) > .6 or abs(n.x) > .6 else Vector((1, 0, 0))
    u = (seed - n * seed.dot(n)).normalized()
    return u, n.cross(u).normalized()


def metric_uv(obj, tile=32):
    layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name='Square texel metric')
    for face in obj.data.polygons:
        u, v = face_axes(C.transposed() @ face.normal)
        for loop in face.loop_indices:
            p = C.transposed() @ obj.data.vertices[obj.data.loops[loop].vertex_index].co
            layer.data[loop].uv = (p.dot(u)/tile, p.dot(v)/tile)
    obj['metric_uv_checked'] = True


def profile_arc(x, profile):
    lengths = [0.0]
    for a, b in zip(profile, profile[1:]):
        lengths.append(lengths[-1] + math.dist(a, b))
    return math.copysign(float(np.interp(abs(x), [p[0] for p in profile], lengths)), x)


def well_face(points, normal):
    for bay in part.PLAN['bays']:
        x0, x1 = bay['opening_x']; z0, z1 = bay['opening_z']
        if not all(x0-.001 <= p.x <= x1+.001 and z0-.001 <= p.z <= z1+.001 for p in points):
            continue
        if all(abs(p.y+18) < .001 for p in points):
            return True
        if abs(normal.x) > .999 and any(all(abs(p.x-x) < .001 for p in points) for x in (x0, x1)):
            return True
        if abs(normal.z) > .999 and any(all(abs(p.z-z) < .001 for p in points) for z in (z0, z1)):
            return True
    return False


def map_body(body):
    # Grid cuts only delimit native material fields; they are not counted as relief.
    bm = bmesh.new(); bm.from_mesh(body.data)
    for z in ZGRID[1:-1]:
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
            plane_co=C@Vector((0, 0, z)), plane_no=C@Vector((0, 0, 1)), dist=1e-5)
    bm.to_mesh(body.data); bm.free(); body.data.update()
    keys = ['pale', 'plate', 'blue', 'panel3', 'warm', 'dark', 'vents', 'green', 'slate']
    body.data.materials.clear()
    for key in keys:
        body.data.materials.append(M[key])
    metric_uv(body)
    layer = body.data.uv_layers.active
    well_count = 0
    for face in body.data.polygons:
        points = [C.transposed()@body.data.vertices[i].co for i in face.vertices]
        center = sum(points, Vector())/len(points)
        n = C.transposed()@face.normal
        if well_face(points, n):
            face.material_index = 0
            u, v = face_axes(n)
            for loop, p in zip(face.loop_indices, points):
                layer.data[loop].uv = (p.dot(u)/14, p.dot(v)/14)
            well_count += 1
            continue
        ix = int(np.searchsorted(shape.XSTATIONS, center.x))
        iz = int(np.searchsorted(ZGRID, center.z))
        choice = PALETTE[(ix*3 + iz*5 + (2 if center.y < -15 else 0)) % len(PALETTE)]
        face.material_index = keys.index(choice)
        profile = shape.TOP if n.y > 0 else shape.BOTTOM
        if abs(n.y) > .65 and all(abs(p.y-shape.height(p.x, profile)) < .002 for p in points):
            for loop, p in zip(face.loop_indices, points):
                # Unfold the slopes by arc length. The pattern remains square
                # and keeps its direction across every bend in the shell.
                layer.data[loop].uv = (profile_arc(p.x, profile)/32, p.z/32)
        elif abs(n.x) > .99 and abs(center.x) > W-1:
            face.material_index = keys.index('vents')
            for loop, p in zip(face.loop_indices, points):
                layer.data[loop].uv = (p.z/16, .5+(p.y+13.2)/16)
    body['well_surface_faces'] = well_count
    body['well_lining'] = 'One layer: actual hull wall/floor faces, STADTLS2_128G only'


def mouths():
    part.GROUP = 'Single cargo mouth bevels'
    for bay in part.PLAN['bays']:
        x0, x1 = bay['opening_x']; z0, z1 = bay['opening_z']
        inner = [(x0,z0), (x1,z0), (x1,z1), (x0,z1)]
        outer = [(x0-.32,z0-.25), (x1+.32,z0-.25), (x1+.32,z1+.25), (x0-.32,z1+.25)]
        rim = part.frame(bay['id']+' | single mouth bevel', [(outer,.015), (inner,.18)],
            (0,0,0), (1,0,0), (0,0,1), (0,1,0), [M['pale']])
        shape.conform(rim)
        metric_uv(rim, 16)


def block(name, x, z, width, length, rise, material, crop, underside=False, bevel=.65):
    """A simple rectangular cap with four broad bevels, fitted to one hull facet.

    The cap dimensions derive from the native crop's aspect ratio. Its side
    faces have separate metric charts; a face is never squeezed into an atlas.
    """
    profile = shape.BOTTOM if underside else shape.TOP
    sign = -1 if underside else 1
    slope = (shape.height(x+.01, profile)-shape.height(x-.01, profile))/.02
    u = Vector((1,slope,0)).normalized(); v = Vector((0,0,1))
    n = Vector((-slope,1,0)).normalized()*sign
    origin = Vector((x,shape.height(x,profile),z))
    a, b, c, d = crop
    # Select a crop at its real proportions. The requested box is an envelope.
    scale = min((width-2*bevel)/(c-a), (length-2*bevel)/(d-b))
    w, h = (c-a)*scale, (d-b)*scale
    cap = [(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)]
    # Expand the base; its inward bottom stays seated in the main shell.
    base = [(a+math.copysign(bevel,a), b+math.copysign(bevel,b)) for a,b in cap]
    foot = part.plane_points(base,origin,u,v,n,-.20)
    for point in foot:
        point.y = shape.height(point.x,profile)-sign*.25
    obj = part.loft(name, [foot,
        part.plane_points(base,origin,u,v,n,max(.05,rise*.28)),
        part.plane_points(cap,origin,u,v,n,rise)], M['pale'])
    obj.data.materials.append(material)
    metric_uv(obj, 24)
    layer = obj.data.uv_layers.active
    for face in obj.data.polygons:
        fn = C.transposed()@face.normal
        if fn.dot(n) > .999:
            face.material_index = 1
            for loop in face.loop_indices:
                p = C.transposed()@obj.data.vertices[obj.data.loops[loop].vertex_index].co-origin
                layer.data[loop].uv = (a+(p.dot(u)+w/2)/scale, 1-d+(p.dot(v)+h/2)/scale)
    obj['detail_reason'] = 'Broad raised outpost housing: square texels and substantial bevelled volume'
    obj['cap_crop'] = list(crop)
    obj['cap_dimensions'] = [w,h]
    return obj


def roof_blocks():
    part.GROUP = 'Outpost rectangular roof relief'
    # Native STADTL2's upper-left vent block: same crop as the source outpost,
    # but the new physical cap is exactly proportional to it (no shear).
    vent = (.0105,0,.5039,.4036)
    wide = (.33,.015,.495,.12)
    # Broad central volumes replace the thin paired overlays from revision 03.
    for i,z in enumerate((-51,-27,-3,21)):
        block(f'Roof central housing {i}',0,z,27,21,[2.8,1.8,4.0,2.4][i],
            M['vents'] if i in (0,3) else M[['blue','green'][i%2]],
            vent if i in (0,3) else (0,0,.5,.5),bevel=1.5)
    for side in (-1,1):
        # One row of substantial housings, with broad inclined returns. These
        # use most of the shoulder width instead of scattering tiny decals.
        for i,z in enumerate((-45,-16,13,42)):
            key = ['blue','green','slate','panel3'][(i+(side>0))%4]
            block(f'Roof shoulder housing {side} {i}',side*60.8,z,20,23,
                [3.7,2.0,4.8,2.6][(i+(side>0))%4],
                M['vents'] if i==1 else M[key],vent if i==1 else (0,0,.5,.5),bevel=1.5)
        for i,z in enumerate((-49,53)):
            block(f'Roof end housing {side} {i}',side*33,z,29,14 if i==0 else 10,
                2.8 if i==0 else 1.8,M['blue'] if i==0 else M['green'],wide,bevel=1.3)
        # The three bridges remain low and wholly outside cargo clearance.
        for i,z in enumerate((-39.7,6,49.5)):
            if i==2:continue
            for j,x in enumerate((23,38)):
                block(f'Bank bridge {side} {i} {j}',side*x,z,12,2.8,.65,
                    M['blue'] if (i+j)%3==0 else M['plate'],wide,bevel=.35)


def belly_blocks():
    part.GROUP = 'Outpost underside panels and steps'
    for side in (-1,1):
        for column,(x,width) in enumerate(((27,23),(56.5,24))):
            for i,z in enumerate((-45,-15,15,45)):
                key = ['blue','green','panel3','slate','plate','green'][(i+column*2+(side>0))%6]
                vent = (i+column)%4 == 0
                crop = (.0105,0,.5039,.4036) if vent else (0,0,.5,.5)
                block(f'Belly structural housing {side} {column} {i}',side*x,z,width,24,
                    [3.0,5.0,2.4,4.0][(i+column)%4],M['vents'] if vent else M[key],crop,True,1.8)
        # A few broad stepped utility pods break the tile field like outpost's
        # small lower housings. These are simple caps, not clusters of equipment.
    for i,z in enumerate((-43,43)):
        block(f'Belly central utility {i}',0,z,25,24,5.5,M['green'],
            (0,0,.5,.5),True,2)


def long_side_belts():
    part.GROUP = 'Native repeating side belts'
    # Native outpost-like upper/lower vent rows around a simple service band.
    # Each strip's width is derived from its height and source crop aspect.
    for side in (-1,1):
        for row,(y0,y1,crop) in enumerate((
            (-11.6,-9.6,(0,.24,1,.49)),
            (-14.6,-11.6,(0,.53,1,.91)),
            (-17,-14.9,(0,.24,1,.49)))):
            a,b,c,d=crop; scale=(y1-y0)/(d-b)
            z=-D+4
            i=0
            while z < D-4-.001:
                end=min(D-4,z+(c-a)*scale)
                n=(side,0,0)
                obj=part.prism(f'Side belt {side} {row} {i}',[(z,y0),(end,y0),(end,y1),(z,y1)],
                    (side*W,0,0),(0,0,1),(0,1,0),n,-.15,.12 if row==1 else .38,M['pale'])
                obj.data.materials.append(M['vents'])
                metric_uv(obj,24)
                uv=obj.data.uv_layers.active
                for face in obj.data.polygons:
                    if (C.transposed()@face.normal).dot(Vector(n)) > .999:
                        face.material_index=1
                        for loop in face.loop_indices:
                            p=C.transposed()@obj.data.vertices[obj.data.loops[loop].vertex_index].co
                            uv.data[loop].uv=(a+(p.z-z)/scale,1-d+(p.y-y0)/scale)
                i+=1;z=end


def end_panels():
    part.GROUP = 'Simple end panel fields'
    for end,z in [('Front',-D-6),('Rear',D)]:
        n=Vector((0,0,-1 if end=='Front' else 1))
        for side in (-1,1):
            for j,x in enumerate((26,38,50)):
                y=-10
                obj=part.prism(f'{end} cheek tile {side} {j}',[(-5,-5),(5,-5),(5,5),(-5,5)],
                    (side*x,y,z),(1,0,0),(0,1,0),n,-.15,.55,
                    M[['blue','warm','panel3'][(j+(side>0))%3]])
                metric_uv(obj,24)


def rear_circle():
    # A proper rotation preserves winding/UVs. The end planes lie at -D-6 and D.
    bpy.context.view_layer.update()
    transform=(C@Matrix.Diagonal((-1,1,-1))@C.transposed()).to_4x4()
    transform.translation=C@Vector((0,0,-6))
    part.GROUP='Rear circular service face'
    for source in list(STATION):
        if source.get('assembly')!='Circular service face':
            continue
        obj=source.copy();obj.data=source.data.copy()
        obj.name=source.name.replace('Front','Rear',1)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world=transform@source.matrix_world
        part.keep(obj)
    bpy.context.view_layer.update()
    # Check every copied world vertex, including the native rim's scale/rotation.
    for source in [o for o in STATION if o.get('assembly')=='Circular service face']:
        target=bpy.data.objects[source.name.replace('Front','Rear',1)]
        error=max((transform@(source.matrix_world@a.co)-target.matrix_world@b.co).length
            for a,b in zip(source.data.vertices,target.data.vertices))
        assert error<1e-4,(source.name,error)


def uv_checks():
    """Verify square texels on newly authored cladding, not legacy donor UVs."""
    worst=1.;count=0;bad=[]
    for obj in STATION:
        if not obj.get('metric_uv_checked'):
            continue
        mesh=obj.data;mesh.calc_loop_triangles();uv=mesh.uv_layers.active
        for tri in mesh.loop_triangles:
            p=np.array([mesh.vertices[i].co[:] for i in tri.vertices],dtype=float)
            t=np.array([uv.data[i].uv[:] for i in tri.loops],dtype=float)
            edge=p[1:]-p[0];chart=t[1:]-t[0]
            length=np.linalg.norm(edge[0])
            if length<1e-7:continue
            x=np.dot(edge[1],edge[0])/length
            y=math.sqrt(max(0,np.dot(edge[1],edge[1])-x*x))
            if y<1e-6:continue
            jacobian=np.linalg.solve(np.array([[length,0],[x,y]]),chart)
            values=np.linalg.svd(jacobian,compute_uv=False)
            ratio=float(values[0]/max(values[1],1e-12))
            worst=max(worst,ratio);count+=1
            if ratio>1.015:bad.append([obj.name,tri.polygon_index,ratio])
    assert not bad,bad[:12]
    return dict(triangles=count,max_anisotropy=worst,limit=1.015,
        scope='New hull, cargo mouths, roof/belly/end panels and side belts; native lower/tower/circles retained separately')


def main():
    assert shutil.disk_usage(ROOT).free>6*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    part.OUT=OUT;part.PLAN=copy.deepcopy(part.INPUT['plan'])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    native.configure('ship_design');material_setup()
    scene=bpy.context.scene
    scene.name='DT16 04 | outpost panel cladding'
    body=shape.hull()
    map_body(body);mouths();roof_blocks();belly_blocks();long_side_belts();end_panels()
    lower=part.lower_and_facade();lower.location+=C@Vector((0,-7,0))
    rear_circle();shape.tower();part.cargo_and_controls()
    report=part.checks(body,lower)
    report.pop('requested_triangle_target')
    report.update(triangle_limit=LIMIT,previous_limit=shape.LIMIT,uv_metric=uv_checks(),
        well_material='STADTLS2_128G',well_faces=int(body['well_surface_faces']),
        extra_wall_linings=0,roof_technical_pockets=0,circular_ends=2,
        geometry_sources=part.INPUT['sources'],reference_sources=json.loads((shape.REFERENCE/'sources.json').read_text('utf8')))
    assert report['station_triangles']<=LIMIT
    print(json.dumps({k:v for k,v in report.items() if k not in ('geometry_sources','reference_sources')},indent=2),flush=True)
    report['gpu']=native.setup(scene)
    scene.cycles.samples=32
    scene.render.resolution_x=1700;scene.render.resolution_y=1250
    for name in sorted({o['assembly'] for o in STATION}):
        collection=bpy.data.collections.new('Station | '+name)
        scene.collection.children.link(collection)
        for obj in [o for o in STATION if o['assembly']==name]:
            for old in list(obj.users_collection):old.objects.unlink(obj)
            collection.objects.link(obj)
    text=bpy.data.texts.new('AUTHORING | DT16 04 source and verification')
    text.write(json.dumps(report,ensure_ascii=False,indent=2))
    native.aim(scene,(1,.85,-1.5),(0,-10,0),215)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_distance=180
            area.spaces.active.region_3d.view_location=C@Vector((0,0,0))
            area.spaces.active.shading.type='MATERIAL'
    path=OUT/'depot_terminal_dt16_panels.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    native.configure('ship_design')
    assert not bpy.data.actions
    assert all(i.packed_file for i in bpy.data.images if i.source=='FILE')
    report.update(reopened=True,packed_textures=True,blend_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    part.write('validation.json',report)
    if '--no-render' in sys.argv:return
    scene=bpy.context.scene;native.configure_cycles_gpu(scene)
    for name,direction,center,width in [
        ('front_native',(1,.85,-1.5),(0,-10,0),215),
        ('roof_detail',(-.4,1,-.6),(-24,0,-17),110),
        ('well_detail',(-.6,.9,-.35),(-33,-7,-13),65),
        ('side_detail',(1,.13,-.08),(W,-12,-6),140),
        ('rear_native',(-1,.6,1.5),(0,-10,0),215),
        ('top_native',(0,1,.00001),(0,0,0),175),
        ('belly_native',(.35,-1,-.25),(0,-20,0),190),
        ('belly_detail',(.4,-1,-.3),(30,-25,-25),105)]:
        part.render(scene,name,direction,center,width)
    scene.view_layers[0].material_override=native.material('Review clay',(.47,.52,.52))
    part.render(scene,'front_clay',(1,.85,-1.5),(0,-10,0),215)
    part.render(scene,'belly_clay',(.35,-1,-.25),(0,-20,0),190)
    print('DT16 revision 04 ready',flush=True)


if __name__=='__main__':
    main()
