"""BF28/01: art-led editable BW freighter shape prototype; strictly offline.

Coordinates: Freelancer X right, Y up, -Z forward. Preserve native cabin
triangles verbatim. New silhouette/recesses are authored here, not borrowed
from the fighter. The existing BW serializer is reused only as a file codec.
"""
import copy
import hashlib
import json
from pathlib import Path
import secrets
import shutil
import struct

import numpy as np

import bw_elite_b04 as codec
import bw_freighter_art_refs as reference
from rh_freighter_q13 import B as PolygonBuilder, planar_mesh
from rh_fighter_f14_detail import fix_tjunctions

f = codec.f
ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/bw_family/freighter'
OUT = TOPIC / 'prototypes/bf28_01'
SOURCE = Path('D:/Games/FL_MOD/DATA/ships/border_world/bw_pir_freighter/bw_pir_freighter.cmp')
MAT = SOURCE.parent.parent / 'bw_pir_ships.mat'
ENV = SOURCE.parents[3] / 'fx/envmapbasic.mat'
P, D, PANEL, ACCENT, GRILL = [f.mesh.crc(n) for n in (
    'pir_bw_panel_128', 'pir_bw_panel_256D', 'pir_bw_panel_256',
    'b04_review_ochre', 'engine_grill01')]
CALM = (.025, .25, .51, .475)
FIELD = (.235, .17, .67, .49)
STRIP = (.02, .70, .97, .835)
VENT = (.815, .135, .975, .352)
OBJECTS = []
BODY_WIDTH_SCALE = 1.22  # BF28 top/rear views; the native cabin is never scaled.


def dump(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2,
        default=lambda a: a.tolist() if isinstance(a, np.ndarray) else float(a))+'\n', encoding='utf8')


class B(PolygonBuilder):
    def face(self, points, material=P, uvbox=None, normal=None, uv=None):
        if uvbox is None:
            uvbox = CALM if material == P else FIELD
        return super().face(points, material, uvbox, normal, uv)


def add(name, b, owner='Root', category='New BF28 hull', colour=None):
    groups = b.groups() if isinstance(b, B) else b
    if category not in ('Immutable native cabin', 'Native rig helpers'):
        groups, _ = fix_tjunctions(groups)
    if category not in ('Immutable native cabin', 'Native rig helpers', 'New BF28 forebody'):
        for g in groups:
            g['corners'][...,0] *= BODY_WIDTH_SCALE
            g['corners'][...,3] /= BODY_WIDTH_SCALE
            n=g['corners'][...,3:6]
            n /= np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-12)
    OBJECTS.append(dict(name=name, owner=owner, category=category,
                        groups=groups, review_colour=colour))


def mirror(groups, side):
    return codec.mirror(groups, side)


def surface(b, outline, mapping, normal, holes=(), material=P, box=None):
    pts, tris, loops = planar_mesh(outline, holes)
    uv = (pts-pts.min(0))/np.maximum(np.ptp(pts, axis=0), 1e-8)
    for ids in tris:
        b.face(mapping(pts[ids]), material, box, normal, uv[ids])
    return loops


def bridge(b, a, c, material=P, inward=False, normal=None, box=None, face_materials=None):
    a, c = np.array(a, float), np.array(c, float)
    area = np.sum(np.cross(a, np.roll(a, -1, axis=0)), axis=0)
    travel = (c-a).mean(0)
    sign = 1 if np.dot(area, travel) > 0 else -1
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.roll(a, -1, axis=0)-a, axis=1))]
    for i in range(len(a)):
        j = (i+1) % len(a)
        q = np.array([a[i], a[j], c[j], c[i]])
        n = np.cross(a[j]-a[i], travel)*sign
        if inward: n = -n
        if normal is not None: n = normal
        b.face(q, (face_materials or {}).get(i,material), box, n,
               [[arc[i]/arc[-1], 0], [arc[i+1]/arc[-1], 0],
                [arc[i+1]/arc[-1], 1], [arc[i]/arc[-1], 1]])


def loft(b, rings, material=P, caps=True, omit=()):
    for a, c in zip(rings, rings[1:]):
        a, c = np.array(a), np.array(c)
        center = (a.mean(0)+c.mean(0))/2
        for i in range(len(a)):
            if i in omit: continue
            j = (i+1) % len(a)
            q = np.array([a[i], a[j], c[j], c[i]])
            # Radial normal projected perpendicular to the loft axis.
            axis = f.mesh.unit(c.mean(0)-a.mean(0))
            n = q.mean(0)-center; n -= axis*np.dot(axis, n)
            b.face(q, material, normal=n)
    if caps:
        axis = np.array(rings[-1]).mean(0)-np.array(rings[0]).mean(0)
        b.face(rings[0], material, normal=-axis)
        b.face(rings[-1], material, normal=axis)


def well(b, loop, mapping, normal, depth, material=D, box=FIELD):
    n = f.mesh.unit(np.array(normal, float))
    front = mapping(np.array(loop)); back = front-n*depth
    bridge(b, front, back, D, True)
    b.face(back, material, box, normal)


def slab(b, outline, mapping, normal, thickness=.15, material=P, holes=(), box=None):
    n = f.mesh.unit(np.array(normal, float))
    loops = surface(b, outline, mapping, normal, holes, material, box)
    top = mapping(loops[0]); bottom = top-n*thickness
    bridge(b, top, bottom, material)
    b.face(bottom, material, box, -n)
    for hole in loops[1:]: well(b, hole, mapping, normal, thickness*.55)
    return loops


def octagon(z, w, bottom, top, cut=.35):
    return codec.octagon(z, w, bottom, top, cut)


def native_cabin(scene, names, mats):
    by = {}
    for g in scene: by.setdefault(names[g['part'].lower()], []).append(g)
    keep = {}; shell = []
    for g in by['Root']:
        name = mats[g['material']]['name']
        if name == 'pir_bw_panel2sideD':
            ids = list(range(54))
        elif name == 'pir_bw_panel_256D':
            ids = list(range(6, 30))+list(range(100, 108))
        elif name in ('pir_bw_panel_128', 'pir_bw_panel_256'):
            # Whole native forebody shell, including the long rear fairing and
            # lower exterior cheeks. The old downward fin is not the cabin.
            ids = [i for i, t in enumerate(g['corners'])
                   if t[:, 2].min() >= -15.66 and t[:, 2].max() <= -9.18
                   and t[:, 1].min() >= -.50]
        else: ids = []
        if ids:
            keep[name] = ids
            shell.append(dict(g, corners=g['corners'][ids].copy()))
    add('Native cabin - shell frame interior floor', shell,
        category='Immutable native cabin')
    add('Native three glazing panes', copy.deepcopy(by['bw_glass_lod1']),
        'bw_glass_lod1', 'Immutable native cabin')
    return keep, by


def forebody():
    b = B()
    # Terminate against the actual native forebody at z=-15.6559. The original
    # thin tip is replaced, but the complete cockpit shell is copied unchanged.
    rings = [octagon(z, w, lo, hi, min(.16, w*.30)) for z, w, lo, hi in (
        (-23.2, .12, .08, .33), (-21.0, .40, -.015, .55),
        (-18.7, .62, -.12, .80), (-16.7, .80, -.25, 1.06),
        (-15.656, .868, -.36, 1.27))]
    loft(b, rings, omit=(0,))
    for index, (a, c) in enumerate(zip(rings, rings[1:])):
        z0, z1 = a[0, 2], c[0, 2]
        x0, x1, y0, y1 = a[1, 0], c[1, 0], a[0, 1], c[0, 1]
        outline = [[-x0, z0], [x0, z0], [x1, z1], [-x1, z1]]
        mapping = lambda q: np.c_[q[:, 0], y0+(q[:, 1]-z0)*(y1-y0)/(z1-z0), q[:, 1]]
        normal = [0, 1, -(y1-y0)/(z1-z0)]
        holes = []
        if index in (1, 2):
            holes = [[[-x0*.54, z0+.20], [x0*.54, z0+.20],
                      [x1*.64, z1-.22], [-x1*.64, z1-.22]]]
        loops = surface(b, outline, mapping, normal, holes)
        for h in loops[1:]: well(b, h, mapping, normal, .065, PANEL, (.04,.39,.20,.65))
    add('Long tapered prow with shallow service panels', b,category='New BF28 forebody')
    # New integrated shallow belly closes the former fin socket, below the
    # unchanged cabin floor. Fit the native lower contour, not its glazing box.
    b = B()
    loft(b, [octagon(-14.55, .97, -.49, .30, .12),
             octagon(-12.43, 1.07, -.68, .22, .14),
             octagon(-9.186, 1.70, -.68, .16, .18)])
    add('Closed belly beneath immutable cabin', b,category='New BF28 forebody')
    # Single substantial forward fin, matching the concept's low silhouette.
    b = B(); prof = np.array([[-17.7, -.10], [-14.8, -.38], [-15.95, -2.35], [-16.8, -2.35]])
    mapping = lambda q: np.c_[np.full(len(q), .22), q[:,1], q[:,0]]
    slab(b, prof, mapping, [1,0,0], .44, P,
         [[[-17.05,-.52],[-15.53,-.62],[-16.13,-1.91],[-16.56,-1.91]]])
    # The negative side also receives a recess, not a bland underside copy.
    add('Forward keel fin', b,category='New BF28 forebody')


# The side rim is one continuous contour. A closed chevron well is cut in it.
SIDE = np.array([[-8.90,2.60],[-4.75,5.05],[3.70,5.05],[6.20,2.20],
                 [8.20,2.20],[8.20,-1.80],[5.30,-4.00],[-3.75,-4.00],
                 [-7.65,-.90],[-8.90,-.35]])
CROWN = np.array([[-8.90,3.038],[-4.30,5.85],[3.30,5.85],[6.45,3.20],
                  [8.20,3.20],[8.20,-1.90],[5.30,-4.40],[-3.75,-4.40],
                  [-7.65,-1.30],[-8.90,-.55]])
CHEVRON = np.array([[-7.65,1.20],[-4.20,4.48],[3.28,4.48],
                    [5.80,1.26],[1.0,1.26],[-.20,1.76],[-2.0,1.04],[-6.0,.78]])
FRONT_FIELD = np.array([[-7.13,1.33],[-3.99,4.12],[.84,4.12],
                       [-1.55,1.72],[-5.83,1.20]])
LOWER_FIELD = np.array([[-6.65,-1.08],[-3.45,-3.48],[4.85,-3.48],
                       [6.9,-1.64],[6.9,-.60],[-5.90,-.60]])
SLOT = np.array([[-.32,.035],[7.0,.035],[7.0,.83],[-.32,.83]])


def side_mapping(q):
    # Large forward cheek tapers into the narrow neck. Main rear side is planar.
    def width(q):
        return 3.42-.075*q[:,1]-np.maximum(-6.8-q[:,0],0)*.53-np.maximum(-.5-q[:,1],0)*.58
    x=width(q)
    # A refined boundary point must stay on the existing straight hull edge,
    # even where the interior mapping has a taper break. Otherwise the plate
    # and the neighboring bevel disagree along their shared rim.
    for a,c in zip(SIDE,np.roll(SIDE,-1,axis=0)):
        v=c-a;t=(q-a)@v/np.dot(v,v)
        mask=(t>=-1e-7)&(t<=1+1e-7)&(np.linalg.norm(q-(a+t[:,None]*v),axis=1)<1e-7)
        wa,wc=width(np.array([a,c]));x[mask]=wa+t[mask]*(wc-wa)
    return np.c_[x, q[:,1], q[:,0]]


def hull_side(side):
    b = B(); n = [1,.075,0]
    loops = surface(b, SIDE, side_mapping, n, [CHEVRON, LOWER_FIELD, SLOT])
    well(b, loops[1], side_mapping, n, .48)
    well(b, loops[2], side_mapping, n, .22)
    # Sliding mouth has a deep rear wall and roof/floor under the cargo deck.
    # Its swept volume is below the hold floor; the wing does not enter cargo.
    front = side_mapping(loops[3]); back = front.copy(); back[:,0] = .005
    bridge(b, front, back, D, True)
    b.face(back, D, normal=n)
    add(('Port' if side<0 else 'Starboard')+' chevron closed side and wing receiver',
        mirror(b.groups(), side))
    # Broad calm donor panel in the front half of the recess. Slanted end is
    # the visual chevron, surrounded by a dark real shadow gap.
    b = B()
    slab(b, FRONT_FIELD, lambda q: side_mapping(q)-[.18,0,0], n, .31, P)
    add(('Port' if side<0 else 'Starboard')+' inset chevron front plate',
        mirror(b.groups(),side))
    # Four thick horizontal louvers sit entirely within the aft half of the well.
    b = B()
    for y in [1.63,2.30,2.97,3.64]:
        z0 = -1.10+(y-1.63)*.93
        z1 = 5.25-(y-1.63)*.79
        poly = np.array([[z0,y-.12],[z1,y-.12],[z1-.09,y+.11],[z0+.15,y+.11]])
        slab(b, poly, lambda q: side_mapping(q)-[.14,0,0], n, .37, PANEL,
             box=(.02,.72,.97,.81))
    add(('Port' if side<0 else 'Starboard')+' four structural louvers',
        mirror(b.groups(),side), colour=(.34,.33,.28,1))
    # Lower inset contains two large armor fields, leaving dark joints visible.
    b = B()
    for poly in ([[-6.25,-1.12],[-3.30,-3.16],[-1.10,-3.16],[-2.53,-.90],[-5.80,-.90]],
                 [[-2.16,-.91],[-.72,-3.17],[4.70,-3.17],[6.52,-1.55],[6.52,-.91]]):
        slab(b, poly, lambda q: side_mapping(q)-[.12,0,0], n, .12, P)
    add(('Port' if side<0 else 'Starboard')+' lower flanking armor fields',mirror(b.groups(),side))


def main_body_and_hold():
    b = B()
    # Connect the side rim to the central roof/keel. This makes the main volume,
    # including sloping fore/aft shoulders, instead of isolated decorative ribs.
    for side in [-1,1]:
        outer=side_mapping(SIDE); outer[:,0]*=side
        inner_width=np.array([1.72,2.20,2.20,2.20,2.20,2.10,1.15,1.15,1.72,1.72])
        inner=np.c_[inner_width*side,CROWN[:,1],CROWN[:,0]]
        # Native cabin rear neck needs a narrow end, broadening into main hump.
        inner[[0,9],0]=side*1.72
        bridge(b,outer,inner,P,face_materials={0:ACCENT,2:ACCENT})
    # Perimeter through center. The sole roof segment is handled as a hatch rim.
    for i,(a,c) in enumerate(zip(CROWN,np.roll(CROWN,-1,axis=0))):
        if i==1: continue
        wa=inner_width[i]
        j=(i+1)%len(CROWN);wc=inner_width[j]
        q=np.array([[-wa,a[1],a[0]],[wa,a[1],a[0]],[wc,c[1],c[0]],[-wc,c[1],c[0]]])
        n=np.cross([0,c[1]-a[1],c[0]-a[0]],[1,0,0])
        if i==0:
            outline=[[-wa,a[0]],[wa,a[0]],[wc,c[0]],[-wc,c[0]]]
            mapping=lambda ps:np.c_[ps[:,0],a[1]+(ps[:,1]-a[0])*(c[1]-a[1])/(c[0]-a[0]),ps[:,1]]
            holes=[]
            for sign in [-1,1]:
                holes.append([[sign*.17,-8.18],[sign*1.32,-8.18],[sign*1.73,-4.78],[sign*.17,-4.78]])
            loops=surface(b,outline,mapping,n,holes)
            for h in loops[1:]:well(b,h,mapping,n,.07,P)
        elif i==6:
            outline=[[-wa,a[0]],[wa,a[0]],[wc,c[0]],[-wc,c[0]]]
            mapping=lambda ps:np.c_[ps[:,0],np.full(len(ps),-4.4),ps[:,1]]
            holes=[[[-.84,-2.95],[.84,-2.95],[.84,-.05],[-.84,-.05]],
                   [[-.84,.55],[.84,.55],[.84,4.48],[-.84,4.48]]]
            loops=surface(b,outline,mapping,n,holes)
            for h in loops[1:]:well(b,h,mapping,n,.15,D,VENT)
        else:b.face(q,P,normal=n)
    # Need a complete throat behind the native long fairing. Its top joins
    # the front incline; no background-visible seam beside the cockpit.
    native_end=octagon(-9.186,1.704,-.68,3.038,.30);native_end[:,0]/=BODY_WIDTH_SCALE
    loft(b,[native_end,octagon(-8.86,1.74,-.63,3.038,.30)])
    roof=[[-2.2,-4.30],[2.2,-4.30],[2.2,3.30],[-2.2,3.30]]
    opening=[[-2.065,-3.80],[2.065,-3.80],[2.065,2.87],[-2.065,2.87]]
    mapping=lambda q:np.c_[q[:,0],np.full(len(q),5.85),q[:,1]]
    ls=surface(b,roof,mapping,[0,1,0],[opening])
    # Cargo interior, deliberately plain and closed; exterior never uses metal.
    well(b,ls[1],mapping,[0,1,0],4.72,D,(.235,.18,.68,.48))
    add('Connected roof shoulders keel and complete cargo hold',b)
    for sign,name in [(1,'baydoor01_lod1'),(-1,'baydoor02_lod1')]:
        b=B();x0=.012 if sign==1 else -1.943; x1=1.941 if sign==1 else -.012
        slab(b,[[x0,-3.79],[x1,-3.79],[x1,2.86],[x0,2.86]],
             lambda q:np.c_[q[:,0],np.full(len(q),5.84),q[:,1]],[0,1,0],.11,P)
        add(name+' flat roof leaf',b,name,'Moving cargo roof')


def wing(side):
    # A short, swept trapezoid with a clipped tip, not a copy of B04's blades.
    b=B()
    outline=np.array([[2.55,-.20],[4.05,-.12],[7.60,3.12],[7.85,4.63],
                      [7.24,4.90],[5.10,4.90],[4.10,5.60],[2.55,5.60]])
    inset=np.array([[3.30,.32],[3.90,.34],[7.11,3.35],[7.26,4.23],
                    [6.95,4.40],[4.89,4.40],[3.94,5.02],[3.30,5.02]])
    mapping=lambda q:np.c_[q[:,0],.55-.035*(q[:,0]-2.55),q[:,1]]
    n=[.035,1,0]
    ls=surface(b,outline,mapping,n,[inset])
    top=mapping(ls[0]);bottom=top-[0,.27,0];bridge(b,top,bottom,P)
    well(b,ls[1],mapping,n,.075,D)
    under=lambda q:mapping(q)-[0,.27,0]
    uls=surface(b,outline,under,[-.035,-1,0],[inset])
    well(b,uls[1],under,[-.035,-1,0],.06,D)
    # Two coherent armor sections within the wing field, separated by one seam.
    for poly in ([[3.48,.75],[3.80,.75],[5.18,2.03],[4.47,2.25],[3.48,2.25]],
                 [[3.48,2.51],[4.62,2.51],[5.41,2.25],[6.92,3.63],[7.01,4.15],
                  [4.81,4.15],[3.82,4.80],[3.48,4.80]]):
        slab(b,poly,lambda q:mapping(q)-[0,.025,0],n,.04,P)
    owner=f'bw_{"port" if side<0 else "star"}_wing2_lod1'
    add(('Port' if side<0 else 'Starboard')+' short swept sliding wing',mirror(b.groups(),side),owner,'Sliding wings')


def support(side):
    b=B()
    # Full deep support follows the lower chevron into the pod, below the wing
    # pocket. Its rearward slope is structural and attached at both ends.
    poly=np.array([[1.90,-.36],[6.60,-.36],[7.26,-1.14],[6.15,-2.38],[3.42,-2.38]])
    mapping=lambda q:np.c_[np.full(len(q),4.18),q[:,1],q[:,0]]
    slab(b,poly,mapping,[1,0,0],1.50,P,
         [[[2.80,-.72],[6.30,-.72],[6.68,-1.14],[5.82,-1.97],[3.65,-1.97]]])
    add(('Port' if side<0 else 'Starboard')+' solid pod saddle below wing track',mirror(b.groups(),side))


def engine(side=0):
    b=B()
    if side==0:
        cx,cy,sz,z0,w,h=0,.95,1.,7.60,2.25,2.38
        owner='Root';name='Central high engine'
    else:
        cx,cy,sz,z0,w,h=4.12*side,-2.28,.61,3.90,1.24,1.31
        owner=f'bw_{"port" if side<0 else "star"}_eng_lod1';name=('Port' if side<0 else 'Starboard')+' lower engine'
    # Same connected section family at both scales; no stretched native donor
    # triangles hanging outside a new hull envelope.
    stations=[(z0,.76),(z0+.52,1.0),(z0+1.62,1.0),(z0+2.17,1.0),(z0+2.95,1.0),(z0+3.24,.94),
              (z0+3.54,.94),(z0+4.05,.85),(z0+4.47,.82)]
    if side:stations=[(z0, .80),(z0+.55,1.),(z0+2.05,1.),(z0+2.70,1.),(z0+3.85,1.),(z0+4.10,.96),
                      (z0+4.35,.96),(z0+4.78,.88),(z0+5.04,.85)]
    rings=[]
    for z,scale in stations:
        q=octagon(z,w*scale,cy-h*scale,cy+h*scale,min(w,h)*.58*scale);q[:,0]+=cx;rings.append(q)
    for i,(a,c) in enumerate(zip(rings,rings[1:])):loft(b,[a,c],ACCENT if i==2 else P,caps=False)
    b.face(rings[0],P,normal=[0,0,-1])
    last=rings[-1];center=last.mean(0)
    lip=center+(last-center)*.79
    bridge(b,last,lip,P,normal=[0,0,1])
    inner=lip.copy();inner[:,2]-=.70 if side==0 else .46
    bridge(b,lip,inner,D,True)
    b.face(inner,GRILL,(0,0,1,1),[0,0,1])
    # Recessed exhaust blades are sparse meaningful geometry, not rivets.
    if side==0:
        for x in np.linspace(cx-w*.52,cx+w*.52,9):
            lo,hi=cy-h*.53,cy+h*.53
            a=np.array([[x-.033,lo,inner[0,2]+.08],[x+.033,lo,inner[0,2]+.08],
                        [x+.033,hi,inner[0,2]+.08],[x-.033,hi,inner[0,2]+.08]])
            loft(b,[a,a+[0,0,.29]],PANEL)
    else:
        for y in np.linspace(cy-h*.50,cy+h*.50,5):
            a=np.array([[cx-w*.54,y-.045,inner[0,2]+.04],[cx+w*.54,y-.045,inner[0,2]+.04],
                        [cx+w*.54,y+.045,inner[0,2]+.04],[cx-w*.54,y+.045,inner[0,2]+.04]])
            loft(b,[a,a+[0,0,.23]],PANEL)
    add(name+' integrated housing collar and deep nozzle',b,owner,'Three engine assembly')


def source_controls(nodes):
    sem={k.lower():v for k,v in f.component_map(nodes).items()}
    hp={};an={}
    for p,n in f.mesh.walk(nodes):
        if n.blob is None:continue
        low=p.lower()
        if '/hardpoints/' in low:
            hp[sem[p.split('/')[2].lower()]+'/'+low.split('/hardpoints/')[1]]=hashlib.sha256(n.blob).hexdigest()
        if '/animation/' in low:an[low.split('/animation/')[1]]=hashlib.sha256(n.blob).hexdigest()
    return hp,an


def adapt_roof_hinges(nodes):
    changed=[]
    cons=f.mesh.child(f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    rev=f.mesh.child(cons,'Rev');raw=bytearray(rev.blob)
    for off in range(0,len(raw),208):
        name=f.mesh.string(raw[off+64:off+128])
        if name not in ('baydoor01_lod1','baydoor02_lod1'):continue
        old=struct.unpack_from('<3f',raw,off+128)
        struct.pack_into('<f',raw,off+128,old[0]*BODY_WIDTH_SCALE)
        struct.pack_into('<f',raw,off+132,5.78)
        changed.append(dict(object=name,old_origin=old,new_origin=(old[0]*BODY_WIDTH_SCALE,5.78,old[2]),
                            reason='Flat BF28 roof; retain parent, axis, rest rotation, limits and all script keys'))
    rev.blob=bytes(raw);assert len(changed)==2
    return changed


def native_patch_uv(groups):
    """Physical-scale native atlas patches, with UV-only cuts in broad faces.

    A provisional unwrap still must not stretch a quarter-atlas over an entire
    roof. Chart axes follow the longitudinal direction projected on each real
    plane; mirrored flanks keep the same forward/backward phase. These cuts do
    not alter any silhouette, crease, cavity depth or native cabin triangle.
    """
    result=[]
    recipes={P:(CALM,3.35,3.35*(CALM[3]-CALM[1])/(CALM[2]-CALM[0])),
             D:((.025,.135,.975,.675),5.50,5.50*.540/.950),
             PANEL:(STRIP,4.6,4.6*(STRIP[3]-STRIP[1])/(STRIP[2]-STRIP[0])),
             ACCENT:((.275,.425,.353,.663),.85,.85*.238/.078)}
    def clip(poly,axis,value,lower):
        out=[]
        for a,c in zip(poly,poly[1:]+poly[:1]):
            da=a[axis]-value;dc=c[axis]-value
            ia=da>=-1e-10 if lower else da<=1e-10
            ic=dc>=-1e-10 if lower else dc<=1e-10
            if ia:out.append(a)
            if ia!=ic:out.append(a+(c-a)*da/(da-dc))
        return out
    for g in groups:
        if g['material'] not in recipes:
            result.append(g);continue
        box,du,dv=recipes[g['material']];output=[]
        for tri in g['corners']:
            p=tri[:,:3];n=f.mesh.unit(np.cross(p[1]-p[0],p[2]-p[0]))
            longitudinal=np.array([0.,0.,1.]);u=longitudinal-n*np.dot(n,longitudinal)
            if np.linalg.norm(u)<.05:
                u=np.array([1.,0.,0.])-n*n[0]
            u=f.mesh.unit(u);v=f.mesh.unit(np.cross(n,u))
            if v[np.argmax(abs(v))]<0:v=-v
            chart=np.c_[tri,p@u/du,p@v/dv]
            lo=np.floor(chart[:,-2:].min(0)+1e-9).astype(int)
            hi=np.floor(chart[:,-2:].max(0)-1e-9).astype(int)
            for iu in range(lo[0],max(lo[0],hi[0])+1):
                for iv in range(lo[1],max(lo[1],hi[1])+1):
                    poly=list(chart)
                    for ax,bound,lower in [(8,iu,True),(8,iu+1,False),(9,iv,True),(9,iv+1,False)]:
                        if len(poly)<3:break
                        poly=clip(poly,ax,bound,lower)
                    if len(poly)<3:continue
                    q=np.array(poly);q[:,6]=box[0]+(q[:,8]-iu)*(box[2]-box[0])
                    q[:,7]=box[1]+(q[:,9]-iv)*(box[3]-box[1])
                    for j in range(1,len(q)-1):
                        t=q[[0,j,j+1],:8].copy()
                        if np.linalg.norm(np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]))>1e-8:output.append(t)
        result.append(dict(g,corners=np.array(output)))
    return result


def salt_private(nodes):
    salt=secrets.token_hex(6);mapping={}
    for i,n in enumerate(f.mesh.child(nodes[0],'VMeshLibrary').children):
        old=n.name;n.name=f'bf28_01_{i:02}_{salt}.vms';mapping[old]=n.name
    crcs={f.mesh.crc(a):f.mesh.crc(c) for a,c in mapping.items()}
    for path,n in f.mesh.walk(nodes):
        if path.lower().endswith('/vmeshref'):
            raw=bytearray(n.blob);old=struct.unpack_from('<I',raw,4)[0]
            struct.pack_into('<I',raw,4,crcs[old]);n.blob=bytes(raw)
    for e in f.mesh.child(nodes[0],'Cmpnd').children:
        if e.name=='Cons':continue
        ref=f.mesh.child(e,'File name');old=f.mesh.string(ref.blob)
        semantic=f.mesh.string(f.mesh.child(e,'Object name').blob)
        new=f'bf28_{semantic}_{salt}.3db';assert len(new)<64
        f.mesh.child(nodes[0],old).name=new;ref.blob=new.encode()+b'\0';mapping[old]=new
    return salt,mapping


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    sel=json.loads((TOPIC/'selection.json').read_text(encoding='utf8'))
    assert f.digest(SOURCE)==sel['source_sha256']
    assert f.digest(Path(sel['art']))==sel['art_sha256']
    # Resolve the current active archetype; never silently model a stale path.
    src=reference.a.source;active={}
    for _,vals in src.sections(src.GAME/'bin/freelancer.ini'):
        for ini in vals.get('ships',[]):
            for kind,v in src.sections(src.DATA/ini):
                if kind=='ship':active[v['nickname'][0].lower()]=v
    row=active['bw_freighter_pir']
    assert (src.DATA/row['da_archetype'][0]).resolve()==SOURCE.resolve()
    spec=dict(model=row['da_archetype'][0],materials=row['material_library'])
    scene,mats,stats=src.load(spec,pose=('Sc_extend wing',0))
    header,native=f.mesh.read_tree(SOURCE.read_bytes());nodes=copy.deepcopy(native)
    names={k.lower():v for k,v in f.component_map(nodes).items()}
    original_dir=TOPIC/'source';original_dir.mkdir(exist_ok=True)
    pin=original_dir/'bw_pir_freighter_original.cmp'
    if pin.exists():assert f.digest(pin)==sel['source_sha256']
    else:shutil.copyfile(SOURCE,pin)
    files=[SOURCE,MAT,ENV,src.DATA/row['cockpit'][0],Path(sel['art'])]
    sources={p.as_posix():f.digest(p) for p in files}
    OBJECTS.clear();kept,by=native_cabin(scene,names,mats)
    forebody();main_body_and_hold()
    for side in (-1,1):hull_side(side);wing(side);support(side);engine(side)
    engine()
    # Native fixed wing collision owners and dormant board owner remain in rig,
    # but their placeholder meshes sit inside opaque core rather than in space.
    for semantic in ('bw_port_wing_lod1','bw_star_wing_lod1','bw_boards_lod1'):
        b=B();b.face([[-.04,-2,0],[.04,-2,0],[0,-1.96,.04]],D,normal=[0,0,1])
        add(semantic+' hidden semantic carrier',b,semantic,'Native rig helpers')
    for e in OBJECTS:
        if e['category'] not in ('Immutable native cabin','Native rig helpers'):
            e['groups']=native_patch_uv(e['groups'])
    changes=adapt_roof_hinges(nodes)
    world={}
    for e in OBJECTS:world.setdefault(e['owner'],[]).extend(e['groups'])
    world={name:f.merge(gs) for name,gs in world.items()}
    assert set(world)==set(names.values()),set(world)^set(names.values())
    used={g['material'] for gs in world.values() for g in gs};assert used<=mats.keys()
    assert not any('metal' in (mats[m]['texture']+' '+mats[m]['name']).lower() for m in used)
    texdir=OUT/'native_texture_references';texdir.mkdir(exist_ok=True)
    material_info={}
    for m in used:
        entry=mats[m];path=None
        if entry['image']:
            p=texdir/(entry['texture'].replace('.tga','.png'));entry['image'].save(p);path=p.as_posix()
        material_info[m]={k:v for k,v in entry.items() if k!='image'};material_info[m]['image_path']=path
    codec.private_salt=salt_private
    exports=[]
    for name,animated in [('bw_pir_freighter_bf28_review_open.cmp',False),('bw_pir_freighter_bf28_animated.cmp',True)]:
        exports.append(codec.export(header,nodes,world,('Sc_extend wing',0),OUT/name,animated))
    _,written=f.mesh.read_tree((OUT/'bw_pir_freighter_bf28_animated.cmp').read_bytes())
    assert source_controls(native)==source_controls(written)
    flight,_=f.audit.transforms(nodes,('Sc_extend wing',0));folded,_=f.audit.transforms(nodes,('Sc_extend wing',1))
    door,_=f.audit.transforms(nodes,('Sc_open baydoor',1));motion={}
    for file,name in f.component_map(nodes).items():
        r,t=flight[file.lower()]
        for target,kind in [(folded,'wing'),(door,'cargo')]:
            if (kind=='cargo')!=name.startswith('baydoor'):continue
            rr,tt=target[file.lower()];dr=rr@r.T;dt=tt-dr@t
            if np.max(abs(dr-np.eye(3)))>1e-6 or np.max(abs(dt))>1e-6:
                motion[name]=dict(kind=kind,rotation=dr,translation=dt,
                    pivot=np.linalg.lstsq(np.eye(3)-dr,dt,rcond=1e-5)[0] if kind=='cargo' else np.zeros(3))
    flat={p.lower():n.blob for p,n in f.mesh.walk(written)}
    joints=reference.a.full.constructs(flat);channels=reference.a.full.channels(flat,joints)
    assert all(c['native_size_valid'] and c['bound_joint'] and not c.get('parent_mismatch') for c in channels)
    positions=np.concatenate([g['corners'][...,:3].reshape(-1,3) for gs in world.values() for g in gs])
    manifest=dict(stage='Offline BF28/01 shape prototype, not artistically approved',concept='BF28',
        sources=sources,pinned_original=pin.as_posix(),cockpit_copied_indices=kept,
        native_hardpoints_preserved=55,native_animation_leaves_identical=True,roof_hinge_adjustments=changes,
        dimensions=np.ptp(positions,axis=0),bounds=[positions.min(0),positions.max(0)],
        total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),exports=exports,
        material_libraries=[MAT.as_posix(),ENV.as_posix()],new_material_libraries=False,
        uv_status='Initial physical-scale native atlas patches, UV-only subdivisions. Artistic UV pass remains provisional. Cabin UV exact.',
        equipment_status='Native HP retained as reference. New engine/external equipment positions require later user review.',
        implementation_notes=['BF28 side/top proportions reconciled to the immutable native cabin.',
            'Closed chevron recesses with front fields and four actual broad aft louvers.',
            'Three engine triangle: center high/aft, side pods lower/forward with fixed solid saddles.',
            'Native wing translation unchanged; new shallow receivers below the cargo floor.',
            'Roof leaves flatten the original high V. Hinge height/width fit the BF28 roof; native 45-degree motion remains.',
            'No final damage, SUR, distant LODs, HUD wire or deployment at this artistic review stage.'])
    dump(OUT/'manifest.json',manifest)
    dump(OUT/'geometry.json',dict(sources=sources,objects=OBJECTS,materials=material_info,motion=motion,
        cargo_ray_probes=[([0,5.60,0],[0,-1,0]),([0,3,0],[1,0,0]),([0,3,0],[-1,0,0]),
                          ([0,3,0],[0,0,1]),([0,3,0],[0,0,-1])],
        cabin_ray_probes=[([0,1.10,-13],[0,-1,0]),([0,1.10,-13],[1,0,0]),([0,1.10,-13],[-1,0,0]),
                          ([0,1.10,-13],[0,0,1]),([0,1.10,-13],[0,0,-1])]))
    # Preserve authoritative controls in the editable Blender as a text datablock.
    import archive_authoring_controls as controls
    dump(OUT/'authoring_controls.json',controls.extract(OUT/'bw_pir_freighter_bf28_animated.cmp'))
    print(json.dumps(dict(output=OUT.as_posix(),triangles=manifest['total_triangles'],dimensions=manifest['dimensions'].tolist())))


if __name__=='__main__':main()
