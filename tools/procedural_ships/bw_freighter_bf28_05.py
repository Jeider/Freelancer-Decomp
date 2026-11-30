"""BF28 local flank-depth and faceted-lid correction on the /04 volume.

Retain the accepted direction of the common volume. Replace the single-depth
flank with three connected recessed fields; replace the broad lid planes with
foot, main slope, crown bevel and stepped lateral edge profiles.
"""
import copy
import hashlib
import json
import shutil

import numpy as np

import bw_freighter_bf28_04 as base

ROOT=base.ROOT
TOPIC=base.TOPIC
OUT=TOPIC/'prototypes/bf28_05'
B=base.B
P=base.P
OBJECTS=[]
SOURCE=TOPIC/'prototypes/bf28_04/geometry.json'
CAP_STATIONS=[(-7.65,2.55),(-6.55,3.25),(-4.00,6.65),(-3.50,6.90),
              (5.80,6.90),(6.15,6.72),(7.65,4.22),(8.50,3.90)]
DEPTHS={'common_entry':.18,'upper_field':.48,'lower_field':.76,'vent_backing':1.30}


def add(name,builder,category):
    OBJECTS.append(dict(name=name,groups=builder.groups(),category=category))


def inset(poly,distance):
    """Offset a convex region in its longitudinal/vertical construction plane."""
    poly=np.asarray(poly,float)
    area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,np.roll(poly,-1,axis=0)))
    lines=[]
    for a,b in zip(poly,np.roll(poly,-1,axis=0)):
        direction=b-a
        normal=np.array([-direction[1],direction[0]])/np.linalg.norm(direction)
        if area<0:
            normal=-normal
        lines.append((a+normal*distance,direction))
    result=[]
    for i,(p,v) in enumerate(lines):
        q,u=lines[i-1]
        t=np.linalg.solve(np.c_[v,-u],q-p)[0]
        result.append(p+v*t)
    return np.array(result)


def stepped_field(builder,poly,sign,rings):
    """Rings are (inset distance, depth). Each step has its own actual surface."""
    contours=[]
    for amount,depth in rings:
        loop=np.array(poly,float) if amount==0 else inset(poly,amount)
        loop=base.refine(loop)
        contours.append((loop,base.flank(loop,sign,depth)))
    # Refinement can introduce extra vertices at shared body stations. The ring
    # strip is triangulated in its construction plane instead of pairing indices.
    for (outer,outer3),(inner,inner3),(oa,od),(ia,idp) in zip(contours,contours[1:],rings,rings[1:]):
        if abs(ia-oa)<1e-9:
            base.mesh.bridge(builder,outer3,inner3,P,inward=True)
        else:
            points,tris,_=base.mesh.planar_mesh(outer,[inner])
            # Vertices belong to one boundary. Additional boundary refinement
            # remains on that boundary and inherits its depth.
            def edge_distance(point,loop):
                best=float('inf')
                for a,b in zip(loop,np.roll(loop,-1,axis=0)):
                    v=b-a;t=np.clip(np.dot(point-a,v)/np.dot(v,v),0,1)
                    best=min(best,np.linalg.norm(point-a-t*v))
                return best
            depths=np.array([od if edge_distance(p,outer)<edge_distance(p,inner) else idp for p in points])
            xyz=base.flank(points,sign,depths)
            for tri in tris:
                builder.face(xyz[tri],P,normal=(sign,0,0))
    last,points3=contours[-1]
    depth=rings[-1][1]
    base.surface(builder,last,lambda q:base.flank(q,sign,depth),[sign,0,0])
    return last


def flanks(adjust_height=None,emit=add):
    envelope=[[r[0],r[4]] for r in base.SECTIONS[6:]]
    envelope+=[[r[0],r[5]] for r in base.SECTIONS[6:][::-1]]
    outer=np.array([[-6.80,.90],[-6.80,1.42],[-3.15,5.10],
                    [4.50,5.10],[7.60,1.00],[.60,.90]])
    # The three regions tile this inner boundary. There is no common hidden
    # shallow backing left under them, and no raised box pasted onto a well.
    a=np.array([-6.60,1.10]);b=np.array([-6.60,1.48])
    c=np.array([-3.08,4.92]);d=np.array([4.40,4.92])
    e=np.array([7.32,1.18]);f=np.array([.72,1.10])
    if adjust_height is not None:
        envelope=np.array(envelope,float)
        envelope[:,1]=adjust_height(envelope[:,1])
        outer[:,1]=adjust_height(outer[:,1])
        for point in (a,b,c,d,e,f):
            point[1]=adjust_height(point[1])
    g=b+(c-b)*((2.48-b[1])/(c[1]-b[1]))
    h=np.array([2.30,c[1]]);p=np.array([-.65,2.48])
    inner=np.array([a,b,c,d,e,f])
    regions={'Upper bevel frame and recessed quadrilateral':np.array([g,c,h,p]),
             'Lower inset wall beneath the upper return':np.array([a,b,g,p,f]),
             'Deep aft ventilation chamber':np.array([p,h,d,e,f])}
    profiles=[[(0,.18),(.16,.18),(.34,.48)],
              [(0,.18),(.12,.36),(.20,.76)],
              [(0,.18),(.10,.34),(.22,.34),(.22,1.30)]]
    for sign,label in [(-1,'Port'),(1,'Starboard')]:
        builder=B()
        loops=base.surface(builder,envelope,lambda q:base.flank(q,sign),[sign,0,0],[outer])
        # Entry chamfer from the hull skin to the common shallow ledge.
        po,tris,_=base.mesh.planar_mesh(base.refine(outer),[base.refine(inner)])
        def boundary_distance(point,loop):
            return min(np.linalg.norm(point-(a+np.clip(np.dot(point-a,b-a)/np.dot(b-a,b-a),0,1)*(b-a)))
                       for a,b in zip(loop,np.roll(loop,-1,axis=0)))
        depths=np.array([0 if boundary_distance(v,outer)<boundary_distance(v,inner) else .18 for v in po])
        xyz=base.flank(po,sign,depths)
        for tri in tris:
            builder.face(xyz[tri],P,normal=(sign,0,0))
        emit(label+' | Continuous shell and stepped recess entry',builder,'Cargo flank')
        for (name,poly),profile in zip(regions.items(),profiles):
            builder=B()
            bed=stepped_field(builder,poly,sign,profile)
            emit(label+' | '+name,builder,'Cargo flank')
            if name.startswith('Deep'):
                vent=bed

        builder=B()
        for y in [1.53,2.30,3.07,3.84]:
            ends=[]
            for a,b in zip(vent,np.roll(vent,-1,axis=0)):
                if min(a[1],b[1])<=y<=max(a[1],b[1]) and abs(b[1]-a[1])>1e-8:
                    ends.append(a[0]+(b[0]-a[0])*(y-a[1])/(b[1]-a[1]))
            z0,z1=min(ends)+.09,max(ends)-.09
            shape=base.refine([[z0,y-.06],[z1,y-.06],[z1-.12,y+.10],[z0+.12,y+.10]])
            back=base.flank(shape,sign,1.31)
            front=base.flank(shape,sign,.60)
            front[:,1]-=.10
            base.mesh.bridge(builder,back,front,P)
            base.surface(builder,shape,lambda q:base.flank(q,sign,.60)-[0,.10,0],[sign,0,0])
        emit(label+' | Louvers on the deep chamber backing',builder,'Cargo flank')


def cap_half_profile(z,height):
    roof=base.at(z,1)
    shoulder=base.at(z,4)
    width=base.at(z,3)-base.SIDE_SLOPE*(shoulder-base.at(z,5))
    delta=height-shoulder
    # Flat crown, narrow top chamfer, broad shoulder, steep lower edge bevel.
    profile=np.array([[roof-.14,height,z],
                      [roof+.06,height-min(.10,delta*.18),z],
                      [width-.18,shoulder+min(.32,delta*.38),z],
                      [width,shoulder,z]])
    if z in (CAP_STATIONS[0][0],CAP_STATIONS[-1][0]):
        # Join the retained fore/aft skin along its exact section edge. The
        # added bevels emerge inside the lid, not as open wedges at its ends.
        profile[0,0]=roof
        profile[:,1]=height+(profile[:,0]-roof)*(shoulder-height)/(width-roof)
    return profile


def clipped_rectangle(x0,x1,z0,z1,cut):
    return [[x0+cut,z0],[x1-cut,z0],[x1,z0+cut],[x1,z1-cut],
            [x1-cut,z1],[x0+cut,z1],[x0,z1-cut],[x0,z0+cut]]


def cap():
    profiles=[cap_half_profile(z,height) for z,height in CAP_STATIONS]
    for sign,label in [(-1,'Port'),(1,'Starboard')]:
        builder=B()
        for a,b in zip(profiles,profiles[1:]):
            a=a.copy();b=b.copy();a[:,0]*=sign;b[:,0]*=sign
            for i in range(len(a)-1):
                builder.face([a[i],a[i+1],b[i+1],b[i]],P,normal=(sign,.6,0))
        add(label+' | Crown chamfer broad shoulder and lower bevel',builder,'Faceted lid')

    for i,((z0,y0),(z1,y1)) in enumerate(zip(CAP_STATIONS,CAP_STATIONS[1:])):
        w0,w1=profiles[i][0,0],profiles[i+1][0,0]
        outline=[[-w0,z0],[w0,z0],[w1,z1],[-w1,z1]]
        fn=lambda q,z0=z0,z1=z1,y0=y0,y1=y1:np.c_[q[:,0],np.interp(q[:,1],[z0,z1],[y0,y1]),q[:,1]]
        normal=np.array([0,1,-(y1-y0)/(z1-z0)]);normal/=np.linalg.norm(normal)
        holes=[]
        if i==3:
            # Two large real roof fields, with clipped corners rather than the
            # single rectangular tray of /04. Only meaningful seams are kept.
            for xa,xb in [(-w0+.22,-.08),(.08,w0-.22)]:
                holes.append(clipped_rectangle(xa,xb,z0+.22,z1-.22,.16))
        elif i in (1,5):
            za,zb=z0+.16,z1-.16
            wa,wb=np.interp([za,zb],[z0,z1],[w0,w1])-.18
            holes=[[[ -wa,za],[wa,za],[wb,zb],[-wb,zb]]]
        elif i==6:
            # The narrow return/slot under the aft lid is visible in REAR 3/4.
            holes=[[[-1.70,z0+.20],[1.70,z0+.20],[1.70,z1-.18],[-1.70,z1-.18]]]
        builder=B()
        loops=base.mesh.surface(builder,outline,fn,normal,holes)
        for loop in loops[1:]:
            base.mesh.well(builder,loop,fn,normal,.09 if i!=6 else .18,P)
        names=['Front foot return','Main front slope','Front crown bevel','Clipped roof leaves',
               'Rear crown bevel','Main rear slope','Aft lower return']
        add('Lid | '+names[i],builder,'Faceted lid')


def rebuilt_primary():
    builder=B();rings=[base.section(row) for row in base.SECTIONS]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        omit=(2,8,4,6) if i>=6 else ()
        if i in (6,7,8):
            omit+=(0,1,9)
        base.mesh.loft(builder,[a,b],caps=False,omit=omit)
    builder.face(rings[0],P,normal=(0,0,-1))
    builder.face(rings[-1],P,normal=(0,0,1))
    add('Continuous forebody waist and keel | revised cap boundary',builder,'Primary hull')


def main():
    assert shutil.disk_usage(ROOT).free>2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=json.loads(SOURCE.read_text('utf8'))
    old_cap={'Continuous forebody shoulders waist and keel','Frontal cargo ramp | fitted panel fields',
             'Cargo roof | fitted panel fields','Aft cargo descent | fitted panel fields'}
    kept=[]
    for entry in data['objects']:
        if entry['category']=='Cargo flank' or entry['name'] in old_cap:
            continue
        OBJECTS.append(copy.deepcopy(entry));kept.append(entry['name'])
    rebuilt_primary();flanks();cap()
    for entry in OBJECTS:
        for group in entry['groups']:
            group['corners']=np.asarray(group['corners'])
    count=sum(len(g['corners']) for e in OBJECTS for g in e['groups'])
    data.pop('section_rings',None)  # /04 construction rings do not describe the revised lid.
    data.update(objects=OBJECTS,triangles=count,scope='Local multilevel flank and faceted lid correction; untextured review only.',
                source_geometry_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                unchanged_objects=kept,depths=DEPTHS,cap_stations=CAP_STATIONS,
                analysis=(OUT/'README.md').as_posix())
    base.mesh.dump(OUT/'geometry.json',data)
    shutil.copyfile(SOURCE.parent/'authoring_controls.json',OUT/'authoring_controls.json')
    print(json.dumps(dict(output=str(OUT),triangles=count,unchanged_objects=len(kept))))


if __name__=='__main__':
    main()
