"""Fit the requested gas_miner_rear_lod1 ring and author two sliding entrances."""
import copy
import json
import math
from collections import Counter
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix,Vector
from depot_terminal_dt16_facade import skin,part,native,C,M,STATION,D

ROOT=Path(__file__).resolve().parents[2]
REF=ROOT/'out/ship_design/depot_terminal/analysis/dock_02'
CENTER=np.array([-.113816,-50.533779,193.193059])
SCALE=16.9/32.245
TRAVEL=13.0
DEPTH=27.0


def owned(obj,owner):
    obj['Native semantic owner']=owner
    return obj


def remove(obj):
    STATION.remove(obj)
    bpy.data.objects.remove(obj,do_unlink=True)


def hp(name,position,rotation):
    obj=bpy.data.objects.new(name,None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_type='ARROWS';obj.empty_display_size=2
    transform=(C@rotation@C.transposed()).to_4x4()
    transform.translation=C@Vector(position);obj.matrix_world=transform
    obj['Native semantic owner']='Root';obj['Docking control']=True


def imported(name,groups,z,n,owner,door=False):
    transformed=copy.deepcopy(groups)
    rotation=np.diag([n,1,n])
    for group in transformed:
        corners=np.asarray(group['corners'],float)
        corners[:,:,:3]=(corners[:,:,:3]-CENTER)*SCALE
        if door:
            # Leaves slide behind the existing facade, rather than across its ribs.
            corners[:,:,2]-=9.0
        else:corners[:,:,2]+=1.0
        corners[:,:,:3]=corners[:,:,:3]@rotation.T+[0,-10,z]
        corners[:,:,3:6]=corners[:,:,3:6]@rotation.T
        group['corners']=corners.tolist()
    obj=owned(part.keep(native.native_mesh(name,transformed)),owner)
    obj['Native UV retained']=True
    return obj


def opening(body,z,n):
    radius=12.5
    poly=[(radius*math.cos(math.radians(15+30*i)),
        -10+radius*math.sin(math.radians(15+30*i))) for i in range(12)]
    cutter=part.prism('Temporary dock cavity',poly,(0,0,z),(1,0,0),(0,1,0),(0,0,n),
        -DEPTH,12,M['dark_plate'])
    skin.metric_uv(cutter,16)
    part.boolean(body,cutter)
    pocket=part.prism('Temporary concealed sliding pocket',part.rect(-26,26,-23,3,.4),
        (0,0,z),(1,0,0),(0,1,0),(0,0,n),-8.0,-5.7,M['dark_plate'])
    skin.metric_uv(pocket,16)
    part.boolean(body,pocket)


def throat(label,z,n,owner,white):
    # Continue the actual twelve-sided rear boundary of the donor annulus.
    edges=Counter()
    for group in white:
        for tri in group['corners']:
            keys=[tuple(round(v,3) for v in c[:3]) for c in tri]
            for a,b in zip(keys,keys[1:]+keys[:1]):edges[tuple(sorted((a,b)))]+=1
    points={p for edge,count in edges.items() if count==1 for p in edge
        if abs(p[2]-200.488)<.01}
    assert len(points)==12
    ring=sorted(points,key=lambda p:math.atan2(p[1]-CENTER[1],p[0]-CENTER[0]))
    positions=[];faces=[]
    for depth in (1+(200.488-CENTER[2])*SCALE,-5.7,-8.0,-DEPTH+.1):
        positions.extend((n*(p[0]-CENTER[0])*SCALE,-10+(p[1]-CENTER[1])*SCALE,z+n*depth) for p in ring)
    for band in (0,2):
        for i in range(12):
            a=band*12+i;b=band*12+(i+1)%12
            faces.append((a,b,b+12,a+12))
    obj=owned(part.mesh(label+' | continuous docking throat',positions,faces,M['dark_plate']),owner)
    bm=bmesh.new();bm.from_mesh(obj.data);bm.normal_update()
    for face in bm.faces:
        center=C.transposed()@face.calc_center_median()
        inward=Vector((-center.x,-10-center.y,0))
        if (C.transposed()@face.normal).dot(inward)<0:face.normal_flip()
    bm.to_mesh(obj.data);bm.free()
    uv=obj.data.uv_layers.new(name='Metric tunnel walls')
    distance=0
    for face in obj.data.polygons:
        first,second=[Vector(positions[i]) for i in face.vertices[:2]]
        u=(second-first).normalized()
        # A continuous phase around the inner perimeter; depth uses the same scale.
        for li,vi in zip(face.loop_indices,face.vertices):
            p=Vector(positions[vi]);uv.data[li].uv=((distance+(p-first).dot(u))/16,(p.z-z)*n/16)
        distance+=(second-first).length
    return obj


def build():
    M.update(dark_plate=native.NATIVE[69749416],plate=native.NATIVE[4041179134])
    white=json.loads((REF/'white_ring.json').read_text('utf8'))
    donor=json.loads((REF/'gas_b_geometry.json').read_text('utf8'))
    body=next(o for o in STATION if o.get('assembly')=='Continuous convex hull')
    report=[]
    for label,z,n,owner,letter in [('Front',D,1,'front_face','A'),('Rear',-D-6,-1,'rear_face','B')]:
        part.GROUP=label+' | operational dock'
        remove(bpy.data.objects[label+' | closed native leaves'])
        old=bpy.data.objects[label+' | ventilation annulus']
        # Keep the accepted outer green lip, clear its smaller obsolete aperture.
        poly=[(16.65*math.cos(2*math.pi*i/48),-10+16.65*math.sin(2*math.pi*i/48)) for i in range(48)]
        cutter=part.prism('Temporary old throat removal',poly,(0,0,z),(1,0,0),(0,1,0),(0,0,n),-10,15,M['plate'])
        part.boolean(old,cutter)
        imported(label+' | white gas_miner_rear_lod1 ring',white,z,n,owner)
        opening(body,z,n)
        throat(label,z,n,owner,white)
        leaves=[]
        for side,ports in [(-1,(2,3)),(1,(1,4))]:
            groups=[g for g in donor if any(g['part'].startswith(f'door_port{i}_lod1_') for i in ports)]
            assert sum(len(g['corners']) for g in groups)==64
            name='dock_'+label.lower()+('_left' if side*n<0 else '_right')
            obj=imported(label+' | '+name,groups,z,n,name,door=True)
            delta=C@Vector((side*n*TRAVEL,0,0))
            obj.location=(0,0,0);obj.keyframe_insert(data_path='location',frame=1)
            obj.location=delta;obj.keyframe_insert(data_path='location',frame=81)
            for layer in obj.animation_data.action.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for curve in bag.fcurves:
                            for key in curve.keyframe_points:key.interpolation='LINEAR'
            leaves.append(dict(name=name,origin=[0,-10,z-7*n],axis=[side*n,0,0],travel=TRAVEL))
        orientation=Matrix.Diagonal((n,1,n))
        for suffix,depth in [('Mount'+letter,-16),('Point'+letter+'01',28),('Point'+letter+'02',85)]:
            hp('HpDock'+suffix,(0,-10,z+n*depth),orientation)
        for prefix,camera in [('HpDockCam',Vector((21,4,z+n*30))),
                ('HpLaunchCam',Vector((-24,-3,z+n*36)))]:
            target=Vector((0,-10,z))
            back=(camera-target).normalized()
            right=Vector((0,1,0)).cross(back).normalized()
            up=back.cross(right)
            camera_rotation=Matrix((right,up,back)).transposed()
            hp(prefix+letter,camera,camera_rotation)
        report.append(dict(label=label,letter=letter,origin=[0,-10,z],outward=n,leaves=leaves,
            script='Sc_open dock'+str(len(report)+1),duration=80/24,cavity_depth=DEPTH,
            clear_aperture_diameter=2*18.54*SCALE,uniform_donor_scale=SCALE))
    bpy.context.scene.render.fps=24
    bpy.context.scene.frame_start=1;bpy.context.scene.frame_end=81
    bpy.context.scene.timeline_markers.new('Doors closed',frame=1)
    bpy.context.scene.timeline_markers.new('Both docks open',frame=81)
    bpy.context.scene.frame_set(1)
    return report
