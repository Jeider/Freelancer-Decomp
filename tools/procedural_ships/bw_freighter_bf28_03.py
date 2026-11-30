"""Small untextured BF28 contour study. No CMP, UV pass or animation rebuild.

The user's 617x385 marked FRONT image is the primary construction view.
Landmarks are traced manually; depth comes from explicit physical planes.
This projection is an authoring aid, not an independent accuracy measurement.
"""
import copy
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np

import bw_freighter_bf28 as base
import bw_freighter_bf28_02 as previous

ROOT = base.ROOT
OUT = base.TOPIC / 'prototypes/bf28_03'
B = base.B
P = base.P
OBJECTS = []
FEATURES = {}
# Calibrated from the long roof edge and transverse front roof edge.
U = np.array([-12.0, 0.0, 15.375])
V = np.array([-4.4, 0.0, -52.8 / 15.375])
SCALE = np.linalg.norm(U)
V[1] = -np.sqrt(SCALE**2 - V[0]**2 - V[2]**2)
ORIGIN = np.array([349.4, 188.4])


def project(points):
    points = np.asarray(points)
    return np.c_[points @ U, points @ V] + ORIGIN


def from_image(points, width):
    points = np.asarray(points, float)
    x = -np.broadcast_to(width, len(points))
    z = (points[:, 0] - ORIGIN[0] - U[0] * x) / U[2]
    y = (points[:, 1] - ORIGIN[1] - V[0] * x - V[2] * z) / V[1]
    return np.c_[x, y, z]


def add(name, builder, side=None):
    groups = builder.groups() if isinstance(builder, B) else builder
    if side == 1:
        groups = base.mirror(groups, -1)
    OBJECTS.append(dict(name=name, groups=groups))


def image_surface(b, outline, mapping, holes=(), normal=(-1, 0, 0)):
    # Split the real bends of the shared width function, so a ledge and its
    # supporting hull follow exactly the same surface between landmarks.
    cuts=[(0,[76,143,182,238,305,478,535]),(1,[185])]
    def refine(loop):
        out=[]
        for a,c in zip(np.asarray(loop,float),np.roll(np.asarray(loop,float),-1,axis=0)):
            ts=[0.]
            for axis,values in cuts:
                if abs(c[axis]-a[axis])>1e-9:
                    ts.extend((v-a[axis])/(c[axis]-a[axis]) for v in values
                              if 1e-8<(v-a[axis])/(c[axis]-a[axis])<1-1e-8)
            out.extend(a+(c-a)*t for t in sorted(set(ts)))
        return np.array(out)
    outline=refine(outline);holes=[refine(h) for h in holes]
    points, triangles, loops = base.planar_mesh(outline, holes)
    for triangle in triangles:
        pieces=[list(points[triangle])]
        for axis,values in cuts:
            for value in values:
                split=[]
                for poly in pieces:
                    if min(p[axis] for p in poly)+1e-8<value<max(p[axis] for p in poly)-1e-8:
                        split.extend([previous.clip(poly,axis,value,True),previous.clip(poly,axis,value,False)])
                    else:split.append(poly)
                pieces=[p for p in split if len(p)>=3]
        for piece in pieces:b.face(mapping(np.array(piece)), P, normal=normal)
    return loops


def image_plate(name, outline, mapping, thickness=.15, holes=(), depth=.12):
    b = B()
    loops = image_surface(b, outline, mapping, holes)
    outer = mapping(loops[0])
    back = outer + [thickness, 0, 0]
    base.bridge(b, outer, back, P)
    image_surface(b, outline, lambda p: mapping(p) + [thickness, 0, 0], normal=(1, 0, 0))
    for hole in loops[1:]:
        front = mapping(hole)
        bed = front + [depth, 0, 0]
        base.bridge(b, front, bed, P, inward=True)
        image_surface(b, hole, lambda p: mapping(p) + [depth, 0, 0])
    for side, prefix in [(-1, 'Port'), (1, 'Starboard')]:
        add(prefix + ' | ' + name, b, side)
    return loops


def native_window(data):
    # This material group is the actual complete window frame, not the former
    # long rear fairing or lower side cheeks. Glass and all 54 frame triangles
    # retain their original coordinates, normals and UVs.
    frame = next(e for e in data['objects'] if e['name'].startswith('Native cabin'))
    frame_groups = [copy.deepcopy(g) for g in frame['groups'] if g['material'] == 194699124]
    assert sum(len(g['corners']) for g in frame_groups) == 54
    glass = copy.deepcopy(next(e for e in data['objects'] if 'glazing' in e['name']))
    OBJECTS.append(dict(name='Native window frame | unchanged 54 triangles', groups=frame_groups, native=True))
    OBJECTS.append(dict(name='Native window glass | unchanged', groups=glass['groups'], native=True, glass=True))


def lower_body():
    # Quiet load-bearing flank below the marked continuous belt. Forebody
    # widths follow the window, while the cargo waist is wider and chamfered.
    outline = [[20,264],[76,245],[143,226],[162,234],[182,228],[194,215],
               [305,195],[330,176],[478,141],[520,146],[535,200],
               [486,247],[359,293],[310,303],[277,284],[238,252],
               [164,256],[77,266],[20,270]]
    width = lambda p: np.interp(p[:,0], [20,76,143,182,238,305,478,535],
                               [.12,.65,1.35,1.55,2.50,3.55,3.55,2.30])
    mapping = lambda p: from_image(p, width(p))
    # The image's lower silhouette belongs to a narrower keel, not a full
    # width extrusion of the flank. Keep the waist and keel as distinct volumes.
    edge=mapping(np.array(outline[:9],float))
    b=B();rings=[]
    for x,y,z in edge:
        rings.append(base.octagon(z,abs(x),y-.78,y,.08 if abs(x)>.2 else .02))
    rings.extend([base.octagon(8.7,2.8,1.0,2.7,.22),base.octagon(10.4,2.0,.9,2.5,.20)])
    base.loft(b,rings)
    add('Stepped narrow waist from nose to engine saddle',b)
    FEATURES['01 continuous stepped side belt'] = edge.tolist()

    # The belt is a real shallow ledge following the exact jogs around the
    # native glazing. It terminates into the front leg of the raised arch.
    belt = [[76,245],[143,226],[162,234],[182,228],[194,215],[305,195],
            [305,202],[195,222],[184,235],[162,241],[142,233],[76,252]]
    image_plate('Continuous nose to shoulder ledge', belt,
                lambda p: mapping(p)-[.07,0,0], .18)

    # Large lower wedge faces present on the art. No invented small cuts.
    b=B();keel=[[-5.5,.3],[7.8,.3],[7.8,-.9],[5.8,-3.05],[-2.5,-3.05]]
    cut=[[-4.55,-.05],[-2.30,-2.58],[-.35,-.05]]
    for sign in (-1,1):
        fn=lambda q,sign=sign:np.c_[sign*(2.5+.20*q[:,1]),q[:,1],q[:,0]]
        loops=base.surface(b,keel,fn,[sign,0,0],[cut])
        base.well(b,loops[1],fn,[sign,0,0],.12,P)
        if sign==-1:outer=fn(loops[0])
    opposite=outer.copy();opposite[:,0]*=-1
    base.bridge(b,outer,opposite,P)
    add('Narrow angular keel with triangular recesses',b)


def arch():
    # A three-dimensional bent arch, separated from the central frontal ramp.
    outline = [[193,214],[305,195],[337,90],[462,60],[494,123],
               [484,139],[440,157],[404,178],[329,196],[309,215]]
    opening = [[321,182],[359,116],[460,92],[477,130],[405,171]]
    width = lambda p: np.interp(p[:,0],[193,305],[1.75,3.50]) - .008 * np.maximum(185-p[:,1],0)
    mapping = lambda p: from_image(p, width(p))
    image_plate('Raised diagonal arch with deep chevron well', outline, mapping,
                thickness=.79, holes=[opening], depth=.66)
    FEATURES['02 outer diagonal arch and upper step'] = mapping(np.array(outline[:5],float)).tolist()
    FEATURES['03 inner chevron boundary'] = mapping(np.array(opening,float)).tolist()

    # This separate upper face was absent in /01 and /02. Its sloped lower
    # edge and small return create the two parallel marked upper lines.
    upper = [[337,90],[462,60],[467,70],[455,92],[359,116],[351,108]]
    image_plate('Upper arch bevel and projecting return', upper,
                lambda p: mapping(p)-[.08,0,0], .20)

    # Four-sided donor plate, set inside the well. The inner panel is also a
    # real shallow field, with the outline and diagonal end drawn by the user.
    donor = [[332,176],[397,160],[435,107],[365,118]]
    inner = [[344,161],[386,151],[419,115],[369,126]]
    donor_map = lambda p: from_image(p, np.full(len(p),3.05))
    image_plate('Four sided inset donor panel', donor, donor_map, .24,
                holes=[inner],depth=.09)
    FEATURES['04 separate quadrilateral panel'] = donor_map(np.array(donor,float)).tolist()
    FEATURES['05 inset panel field'] = donor_map(np.array(inner,float)).tolist()

    # Four actual broad louver blades in the aft part of the same well.
    for i, poly in enumerate([
        [[432,117],[463,109],[466,117],[426,127]],
        [[425,131],[469,120],[473,129],[417,143]],
        [[417,145],[473,132],[477,141],[409,158]],
        [[409,159],[473,143],[475,151],[400,170]],
    ]):
        image_plate('Aft well louver '+str(i+1), poly,
                    lambda p: from_image(p,np.full(len(p),2.98)), .34)


def front_ramp_and_roof():
    # Main frontal ramp starts at a real horizontal shelf behind the window.
    # It does not start at the apex of the obsolete native rear fairing.
    start_z, end_z = -7.0, -2.76
    start_y, end_y = 2.65, 6.36
    def ramp(p):
        return np.c_[p[:,0],start_y+(p[:,1]-start_z)*(end_y-start_y)/(end_z-start_z),p[:,1]]
    outline=[[-1.8,start_z],[1.8,start_z],[2.5,end_z],[-2.5,end_z]]
    holes=[ [[-1.56,-6.73],[1.56,-6.73],[1.91,-4.84],[-1.91,-4.84]],
            [[-1.96,-4.65],[1.96,-4.65],[2.23,-3.04],[-2.23,-3.04]] ]
    b=B();base.slab(b,outline,ramp,[0,1,-.875],.22,P,holes)
    add('Frontal ramp | two large recessed panels',b)
    FEATURES['06 independent frontal slope'] = ramp(np.array(outline)).tolist()
    # Narrow returns and side channels connect the separate ramp to the arch.
    for sign in (-1,1):
        b=B()
        a=np.array([[sign*1.80,2.65,-7.0],[sign*2.50,6.36,-2.76],
                    [sign*2.75,6.24,-2.76],[sign*2.15,2.38,-7.0]])
        base.loft(b,[a,a-[0,.15,0]],caps=True)
        add(('Port' if sign<0 else 'Starboard')+' | Front ramp outer rail',b)
        b=B()
        shoulder=from_image(np.array([[305,195],[337,90]],float),[3.5,2.74])
        shoulder[:,0]=abs(shoulder[:,0])*sign
        b.face([[sign*1.8,2.65,-7.0],[sign*2.5,6.36,-2.76],shoulder[1],shoulder[0]],P,normal=(sign,.1,-.2))
        add(('Port' if sign<0 else 'Starboard')+' | Closed ramp side transition',b)

    # Deck, then a small raised service block, both visible in the supplied art.
    b=B()
    base.slab(b,[[-1.55,-10.3],[1.55,-10.3],[1.80,-7.0],[-1.80,-7.0]],
              lambda p:np.c_[p[:,0],2.46+(p[:,1]+10.3)*.058,p[:,1]], [0,1,-.058],1.25)
    front=np.array([[-.27,2.48,-12.03],[.27,2.48,-12.03],[1.33,1.34,-12.03],
                    [1.33,.72,-12.03],[-1.33,.72,-12.03],[-1.33,1.34,-12.03]])
    back=np.array([[-1.55,2.46,-10.3],[1.55,2.46,-10.3],[1.75,1.34,-10.3],
                   [1.75,.72,-10.3],[-1.75,.72,-10.3],[-1.75,1.34,-10.3]])
    base.loft(b,[front,back])
    base.loft(b,[base.octagon(-14.58,1.30,.04,1.35,.12),base.octagon(-12.03,1.33,.04,1.34,.12)])
    # Closed rear wall of the new glazing surround, behind the native frame.
    b.face([[-1.33,1.34,-12.03],[1.33,1.34,-12.03],[.27,2.48,-12.03],[-.28,2.48,-12.03]],P,normal=(0,0,1))
    add('Short cabin rear deck and complete rear bulkhead',b)
    b=B()
    base.slab(b,[[-.65,-8.98],[.65,-8.98],[.72,-7.91],[-.72,-7.91]],
              lambda p:np.c_[p[:,0],np.full(len(p),2.92),p[:,1]],[0,1,0],.30)
    add('Ramp foot service block from art',b)

    b=B()
    roof=[[-2.5,-2.76],[2.5,-2.76],[2.5,5.36],[-2.5,5.36]]
    roofmap=lambda p:np.c_[p[:,0],np.full(len(p),6.36),p[:,1]]
    panels=[ [[-2.25,-2.49],[-.08,-2.49],[-.08,5.08],[-2.25,5.08]],
             [[.08,-2.49],[2.25,-2.49],[2.25,5.08],[.08,5.08]] ]
    base.slab(b,roof,roofmap,[0,1,0],.25,P,panels)
    add('Flat roof with two large fields and perimeter seam',b)
    b=B()
    base.loft(b,[np.array([[-2.5,6.36,5.36],[2.5,6.36,5.36],[2.5,5.98,5.36],[-2.5,5.98,5.36]]),
                 np.array([[-2.8,3.10,8.70],[2.8,3.10,8.70],[2.8,2.72,8.70],[-2.8,2.72,8.70]])])
    add('Aft downward cargo shoulder',b)


def wings_and_engines():
    # Broad wing plane traced from the art, rather than the prior narrow blade.
    outline=np.array([[390,156],[488,132],[590,163],[600,178],[568,186],[411,174]])
    height=2.18
    matrix=np.array([[U[0],U[2]],[V[0],V[2]]])
    xz=(outline-ORIGIN-np.array([0,V[1]*height]))@np.linalg.inv(matrix).T
    b=B()
    base.slab(b,xz,lambda p:np.c_[p[:,0],np.full(len(p),height),p[:,1]],[0,1,0],.28)
    for side,prefix in [(-1,'Port'),(1,'Starboard')]:add(prefix+' | Art trapezoid wing',b,side)
    # Retain the earlier basic engine construction as secondary context only;
    # placement is now taken from the primary FRONT illustration.
    previous.base.OBJECTS.clear();previous.base.BODY_WIDTH_SCALE=1
    for side in [-1,1]:previous.engine(side)
    previous.engine()
    for e in previous.base.OBJECTS:
        groups=copy.deepcopy(e['groups'])
        side='Central' not in e['name']
        for g in groups:
            p=g['corners'][...,:3]
            if side:
                g['corners']=g['corners'][~np.all(abs(p[...,2]-3.22)<1e-5,axis=1)]
                p=g['corners'][...,:3]
                p[...,0]+=np.sign(p[...,0])*1.62
                p[...,1]+=1.59;p[...,2]-=5.5
            else:p[...,1]+=1.0;p[...,2]+=3.5
        add(e['name']+' | placement context',groups)
    for sign in (-1,1):
        b=B();outer=previous.ring(-2.28,sign*6.8,-.65,1.04,1.13,.30)
        mid=outer.mean(0);mouth=mid+(outer-mid)*.78;back=mouth+[0,0,.35]
        base.bridge(b,outer,mouth,P,normal=(0,0,-1))
        base.bridge(b,mouth,back,P,inward=True);b.face(back,P,normal=(0,0,-1))
        for y in [-1.20,-.85,-.50,-.15]:
            q=np.array([[sign*6.8-.65,y,-2.03],[sign*6.8+.65,y,-2.03],
                        [sign*6.8+.65,y+.09,-2.03],[sign*6.8-.65,y+.09,-2.03]])
            base.loft(b,[q,q+[0,0,.15]])
        add(('Port' if sign<0 else 'Starboard')+' | Front pod louver well',b)
    # Visible pod saddle, with the diagonal load path in the art.
    b=B();poly=np.array([[-3.4,1.90,-.4],[-7.0,1.90,-.4],[-7.30,-.25,-1.85],[-5.15,-.30,-1.85]])
    base.loft(b,[poly,poly+[0,0,3.6]],caps=True)
    for side,prefix in [(-1,'Port'),(1,'Starboard')]:add(prefix+' | Sloping pod saddle',b,side)
    # The native single low fore-fin silhouette remains concept-level geometry.
    b=B();profile=[[-19.3,-.25],[-16.3,-.25],[-17.0,-2.72],[-18.3,-2.72]]
    base.slab(b,profile,lambda p:np.c_[np.full(len(p),.18),p[:,1],p[:,0]],[1,0,0],.36)
    add('Single forward lower fin',b)


def main():
    assert shutil.disk_usage(ROOT).free > 2*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    source=base.TOPIC/'prototypes/bf28_02/geometry.json'
    data=json.loads(source.read_text('utf8'))
    marked=Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-AOIEQb.png')
    ref=base.TOPIC/'references/bf28_user_contours.png';ref.parent.mkdir(exist_ok=True)
    if not ref.exists():shutil.copyfile(marked,ref)
    native_window(data);lower_body();arch();front_ramp_and_roof();wings_and_engines()
    for e in OBJECTS:
        for g in e['groups']:g['corners']=np.asarray(g['corners'])
    count=sum(len(g['corners']) for e in OBJECTS for g in e['groups'])
    result=dict(objects=OBJECTS,features=FEATURES,projection=dict(u=U,v=V,origin=ORIGIN,scale=SCALE,size=[617,385]),
                art=next(p for p in data['sources'] if p.endswith('BF28_sheet.png')),marked_art=ref.as_posix(),
                source_geometry_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),triangles=count,
                scope='Untextured primary-shape decision only; no UV/CMP/animation/LOD/SUR/damage pass.',
                cockpit_policy='Only original window glazing and frame are immutable. Old rear fairing and lower shell removed.')
    base.dump(OUT/'geometry.json',result)
    shutil.copyfile(base.TOPIC/'prototypes/bf28_02/authoring_controls.json',OUT/'authoring_controls.json')
    print(json.dumps(dict(output=OUT.as_posix(),triangles=count,features=len(FEATURES))))


if __name__=='__main__':main()
