"""Confederation Liberty Elite. Editable flight assembly, native X / Y up / Z aft."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import numpy as np

import style_audit as audit
from li_elite import read_tree, walk, unit, crc


TOPIC = Path(__file__).resolve().parents[2]/'out/ship_design/li_elite'
OUT = TOPIC/'prototypes/dx37_dx38_01'
LIB = audit.DATA/'ships/liberty'
DEFENDER = LIB/'li_elite/li_elite.cmp'
# The live path now contains DX06. Keep its original hulls and equipment bases.
DONOR = TOPIC/'references/li_pir_elite_original/li_pir_elite.cmp'
ANUBIS = audit.DATA/'ships/order/or_elite/or_elite.cmp'
MAT = LIB/'li_playerships.mat'
ENV = audit.DATA/'fx/envmapbasic.mat'
X,Y,Z = np.eye(3)
SIDES = (-1,1)
NOSE = -1.30
FRONT, BACK = -.48, 2.45
HINGE = .747
DECK = 1.49
DOORS = ('baydoor01_lod1','baydoor02_lod1')
ENGINES = ('Li_Engine01_lod1','Li_Engine02_lod1')
TAIL = 'Li_Spoiler_lod1'
GLASS = 'Li_glass_lod1'
groups = defaultdict(list)

# Shared Liberty finishes. Use the existing LI panel locations and physical
# lengths, independently of the colours or painted pattern of the concept art.
paint = {
    'shell': ('elite_256LB',490,770,145),
    'flat': ('elite_256',485,775,145),
    'ice': ('liberty1_256LB',418,666,148),
    'indigo': ('liberty1_256B',413,668,142),
    'silver': ('freighter1W',162,666,148),
    'edge': ('liberty1_256',830,908,162),
    'belt': ('elite_256LB',500,636,160),
    'blue': ('elite_256B',498,671,150),
    'steel': ('liberty1_256',463,675,146),
    'dark': ('freighter1D',171,655,154),
    'slot': ('freighter1D',564,574,140),
    'wing': ('elite_256LB',490,765,138),
    'screen': ('engine_grill01',512,512,440),
    'hold': ('metal03D',256,256,134),
    'liner': ('metal03',256,256,134),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def face(key, points, normal, role, along=None, origin=None):
    p = np.array(points,float)
    n = np.cross(p-p.mean(0),np.roll(p,-1,axis=0)-p.mean(0)).sum(0)
    assert np.linalg.norm(n)>1e-8 and abs(n@normal)>1e-9, (key,p,normal)
    if n@normal < 0:
        p = p[::-1]
        n = -n
    n = unit(n)
    if along is None:
        edges = np.roll(p,-1,axis=0)-p
        along = edges[np.linalg.norm(edges,axis=1).argmax()]
    u = unit(along-n*(n@along))
    v = np.cross(n,u)
    assert np.linalg.norm(v)>.999, (key,role)
    mat,x,y,density = paint[role]
    size = 512 if role in ('hold','liner') else 1024
    local = p @ np.array([u,v]).T
    if origin is None:
        local -= (local.min(0)+local.max(0))/2
    else:
        local -= np.array([origin@u,origin@v])
    # Unfold twisted transition quads about their actual mesh diagonal.
    if len(p)==4 and abs((p[3]-p[0])@unit(np.cross(p[1]-p[0],p[2]-p[0])))>1e-5:
        line = unit(p[2]-p[0])
        axis = unit(np.array([line@u,line@v]))
        perp = np.array([-axis[1],axis[0]])
        c = local[0].copy()
        local[2] = c+np.linalg.norm(p[2]-p[0])*axis
        for i,side in ((1,-1),(3,1)):
            a = p[i]-p[0]
            local[i] = c+(a@line)*axis+side*np.linalg.norm(np.cross(a,line))*perp
    uv = (local*density+[x,y])/size
    groups[key].append((mat,np.column_stack([p,uv])))


def band(key,a,b,roles,inside=False,skip=()):
    center = (a.mean(0)+b.mean(0))*.5
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i+1)%len(a)
        panel = np.array([a[i],a[j],b[j],b[i]])
        outward = panel.mean(0)-center
        role = roles if isinstance(roles,str) else roles[i]
        face(key,panel,-outward if inside else outward,role,b[i]-a[i])


def frame(key,a,b,normal,role):
    for i in range(len(a)):
        j = (i+1)%len(a)
        face(key,[a[i],a[j],b[j],b[i]],normal,role,a[j]-a[i])


def relief(key,side,outline,back,front,art,edge='edge',bevel=.12):
    # The outline is a convex polygon on a side plane, ordered in Z,Y.
    q = np.array([[side*back,y,z] for z,y in outline])
    tip = q+side*(front-back)*X
    shoulder = q+side*.68*(front-back)*X
    tip += bevel*(tip.mean(0)-tip)
    face(key,q,-side*X,'dark',Z)
    band(key,q,shoulder,'dark')
    band(key,shoulder,tip,edge)
    face(key,tip,side*X,art,Z)


def cabin():
    scene, materials, stats = audit.load(dict(model=str(DEFENDER),materials=[str(MAT),str(ENV)]))
    assert stats['sha256']==sha(DEFENDER)
    edge = []
    for group in scene:
        mat = materials[group['material']]['name']
        if mat=='L_glass':
            key = GLASS,'Defender glazing'
        elif group['part'].lower().startswith('li_elite_'):
            key = 'Root','Defender canopy and three collars'
            if mat=='metal03':
                # Cabin lining is not a cargo bay.
                mat = 'freighter1D'
                key = 'Root','Cockpit liner'
        else:
            continue
        for t in group['corners']:
            if t[:,2].max()>-1.49:
                continue
            p = t[:,[0,1,2,6,7]].copy()
            p[:,2] += NOSE
            edge.extend(p[t[:,2]>-1.53,:3])
            # Preserve the source split normals as well as native UV and topology.
            groups[key].append((mat,np.column_stack([p,t[:,3:6]])))
    assert len(groups[GLASS,'Defender glazing'])==105
    edge = np.unique(np.array(edge),axis=0)
    assert len(edge)==6
    return edge


def section(z,w,t,b,hood,ankle):
    # Closed body cross section, starboard half from crown to belly.
    return np.array([[0,t,z],[HINGE,t,z],[.76*w,t,z],[w-.06,t-.20,z],
                     [w,hood,z],[w,ankle,z],[w*.77,b+.17,z],[w*.46,b,z],[0,b,z]])


def hull(edge):
    sections = [section(*row) for row in [
        (-2.47,1.215,1.478,-1.45,.66,-.42),
        (-2.12,1.30,1.46,-1.41,.84,-.61),
        (-1.24,1.62,DECK,-1.62,1.08,-.85),
        (FRONT,1.62,DECK,-1.62,1.08,-.85),
        (BACK,1.62,DECK,-1.62,1.08,-.85),
        (4.38,1.62,DECK,-1.62,1.08,-.85),
        (5.38,1.62,1.46,-1.72,1.08,-.85),
        (5.93,1.38,1.34,-1.83,.94,-.66)]]
    skin = ['shell','shell','flat','ice','ice','indigo','steel','shell']
    for side in SIDES:
        key = 'Root','Pressure hull'
        rows = [r*[side,1,1] for r in sections]
        seam = edge[edge[:,0]*side>0]
        top,mid,base = seam[np.argsort(-seam[:,1])]
        r = rows[0]
        start = np.array([[0,top[1],top[2]],top,mid,base,[0,base[1],base[2]]])
        # Close the back of the last native collar directly onto the saddle.
        start[0] = edge[edge[:,1]>1.1].mean(0)
        start[-1] = edge[edge[:,1]<-1.1].mean(0)
        for i,(l,h) in enumerate([(0,2),(2,4),(4,6),(6,8)]):
            a,b = start[i:i+2]
            for pts in ([a,b,r[l+1]],[a,r[l+1],r[l]],[b,r[h],r[l+1]]):
                face(key,pts,np.mean(pts,axis=0)*[1,1,0],'ice')
        for k,(a,b) in enumerate(zip(rows,rows[1:])):
            for i,art in enumerate(skin):
                if i==0 and k==3:
                    continue
                q = np.array([a[i],a[i+1],b[i+1],b[i]])
                role = art
                if k==0:
                    role = 'belt'
                if i==4 and 2<=k<=5:
                    role = 'ice'
                face(key,q,q.mean(0)*[1,1,0],role,b[i]-a[i])
        last = rows[-1]
        pivot = np.array([0,0,last[0,2]])
        for i in range(len(last)-1):
            face(key,[pivot,last[i],last[i+1]],Z,'dark',X)


def hold():
    key = 'Root','Cargo bay'
    a,b = FRONT,BACK
    low = -.48
    for side in SIDES:
        x = side*HINGE
        face(key,[[x,low,a],[x,low,b],[x,DECK,b],[x,DECK,a]],-side*X,'hold',Z)
        for z in [a+.22,(a+b)*.5,b-.22]:
            rail = [[z-.045,low],[z+.045,low],[z+.045,DECK-.14],[z-.045,DECK-.14]]
            relief(key,-side,rail,-HINGE-.01,-HINGE+.045,'liner','liner')
    for z,normal in [(a,Z),(b,-Z)]:
        face(key,[[-HINGE,low,z],[HINGE,low,z],[HINGE,DECK,z],[-HINGE,DECK,z]],normal,'hold',X)
    face(key,[[-HINGE,low,a],[HINGE,low,a],[HINGE,low,b],[-HINGE,low,b]],Y,'liner',Z)


def spine_section(z,height,width,base):
    # Width and crease are common to both halves, including the moving hatch.
    bevel = min(.068,(height-base)*.32)
    return np.array([[0,height,z],[width*.64,height,z],[width*.87,height-bevel,z],
                     [width,base,z],[0,base,z]])


def spine():
    # The rising wedge and fin share a continuous contour. Above the bay
    # the complete section splits lengthwise with the two lids.
    sections = [(-2.77,1.575,.28,1.396),(-1.76,1.777,.304,1.427),
                (FRONT-.012,1.882,.315,DECK-.045),(FRONT+.012,1.884,.315,DECK-.045),
                (BACK-.012,2.102,.323,DECK-.045),(BACK+.012,2.104,.323,DECK-.045),
                (3.31,2.177,.336,1.44),(3.48,2.22,.34,1.44),(3.64,2.31,.34,1.44),
                (5.63,4.24,.31,1.42),(6.48,4.24,.30,1.18)]
    for index,s in enumerate(SIDES):
        for first,end,owner in [(0,2,'Root'),(3,4,DOORS[index]),(5,10,TAIL)]:
            key = owner,'Dorsal spine'
            rings = []
            for row in sections[first:end+1]:
                r = spine_section(*row)
                if owner in DOORS:
                    r[[0,-1],0] = .006
                r[:,0] *= s
                rings.append(r)
            face(key,rings[0],-Z,'dark',X)
            for a,b in zip(rings,rings[1:]):
                for i,(normal,role) in enumerate([(Y,'flat'),(Y+s*X,'silver'),(s*X,'ice'),(-Y,'dark'),(-s*X,'slot')]):
                    if i==4 and owner not in DOORS:
                        continue
                    j = (i+1)%5
                    face(key,[a[i],a[j],b[j],b[i]],normal,role,b[i]-a[i])
            face(key,rings[-1],Z,'belt',X)
        key = DOORS[index],'Bay lid'
        lid = np.array([[.006,DECK,FRONT+.008],[HINGE-.011,DECK,FRONT+.008],
                        [HINGE-.011,DECK,BACK-.008],[.006,DECK,BACK-.008]])*[s,1,1]
        base = lid-.095*Y
        face(key,lid,Y,'shell',Z)
        band(key,lid,base,'dark')
        face(key,base,-Y,'liner',Z)


def shoulders():
    for s in SIDES:
        key = 'Root','Shoulder buttresses'
        ribs = []
        # Two recessed valleys with a solid deck between spine and shoulders.
        for z,x,w,high,low in [(-2.37,.875,.088,1.467,1.365),(-1.69,1.055,.231,1.575,1.335),
                    (-.82,1.114,.294,1.735,1.30),(2.42,1.114,.303,1.82,1.30),
                    (4.45,1.128,.301,1.852,1.30),(4.97,1.17,.23,1.468,1.295)]:
            h = min(.07,(high-low)*.3)
            ribs.append(np.array([[x-w,low,z],[x-w*.77,high-h,z],[x-w*.52,high,z],
                                  [x+w*.48,high,z],[x+w*.83,high-h,z],[x+w,low,z]])*[s,1,1])
        face(key,ribs[0],-Z,'shell')
        for a,b in zip(ribs,ribs[1:]):
            band(key,a,b,['indigo','edge','shell','silver','ice','dark'])
        face(key,ribs[-1],Z,'steel')
        # Overhanging shelf above the low relief, swept back into the cowl.
        key = 'Root','Eaves'
        rows = []
        for z,x,y in [(-2.04,1.28,.92),(-1.18,1.675,1.15),(-.74,1.716,1.17),
                      (4.68,1.716,1.17),(5.43,1.646,1.125)]:
            rows.append(np.array([[x-.35,y+.16,z],[x-.054,y+.016,z],[x,y-.048,z],
                                  [x,y-.121,z],[x-.35,y-.126,z]])*[s,1,1])
        face(key,rows[0],-Z,'ice')
        for a,b in zip(rows,rows[1:]):
            band(key,a,b,['shell','silver','indigo','slot','dark'])
        face(key,rows[-1],Z,'dark')

def insignia():
    for s in SIDES:
        key = 'Root','Sunburst'
        z0,y0 = 1.923,-.245
        for i in range(-3,4):
            angle = math.radians(i*20)
            d = np.array([math.sin(angle),math.cos(angle)])
            tangent = np.array([d[1],-d[0]])
            length = [1.209,1.228,1.247,1.333][abs(i)]
            outline = [[z0,y0]+h*d+q*tangent
                       for h,q in ((.312,-.028),(length,-.142),(length,.142),(.312,.028))]
            relief(key,s,outline,1.608,1.708,'silver' if abs(i)==1 else 'steel','edge',.085)
        relief(key,s,[(z0-.42,-.334),(z0+.42,-.334),(z0+.556,-.139),
                      (z0+.32,-.087),(z0,-.045),(z0-.32,-.087),(z0-.556,-.139)],
               1.611,1.721,'indigo','silver',.095)
        # Five alternating ridges form a small coined star, fully backed by the plinth.
        border = []
        for i in range(10):
            t = math.pi*i/5
            size = .202 if i%2==0 else .094
            border.append(np.array([s*1.704,-.207+size*math.cos(t),z0+size*math.sin(t)]))
        for i in range(10):
            face(key,[[s*1.794,-.207,z0],border[i-1],border[i]],s*X,'silver' if i%2 else 'edge')
        for d in SIDES:
            for i,(start,end) in enumerate([(.605,2.95),(.882,2.69),(1.2,2.42)]):
                y = -.223+.167*i
                outline = [(z0+d*z,h) for z,h in [(start,y),(end,y),(end-.193,y+.071),(start+.141,y+.071)]]
                relief(key,s,outline,1.604,1.694,'silver','steel',.09)
        # Fin rub strip and the three short vertical flutes below it.
        key = TAIL,'Fin details'
        relief(key,s,[(4.30,2.543),(6.48,2.543),(6.48,2.641),(4.4,2.641)],.252,.346,'edge')
        for i in range(3):
            z = 4.415+.265*i
            relief(key,s,[(z,1.799),(z+.026,2.38),(z+.17,2.38),(z+.09,1.893)],
                   .268,.371,'steel','silver')


def motor(index,cy,length,radius):
    key = ENGINES[index],'Hexagonal drive'
    def ring(z,r):
        angle = np.deg2rad(np.arange(6)*60)
        return np.column_stack((r*np.cos(angle),cy+r*np.sin(angle),np.full(6,z)))
    rows = [ring(5.43,radius*1.085),ring(6.78,radius*1.075),ring(length-.8,radius*.959),
            ring(length-.425,radius*.931),ring(length-.36,radius*.958),
            ring(length-.317,radius),ring(length-.045,radius),ring(length,radius*.945)]
    face(key,rows[0],-Z,'dark',X)
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        roles = ['steel','ice','steel','indigo','dark','ice'] if i<3 else ['dark','edge','silver','flat'][i-3]
        band(key,a,b,roles)
    throat = ring(length,radius*.815)
    frame(key,rows[-1],throat,Z,'edge')
    neck = ring(length-.161,radius*.781)
    band(key,throat,neck,'dark',inside=True)
    inner = ring(length-.205,radius*.725)
    band(key,neck,inner,'steel',inside=True)
    face(key,inner,Z,'screen',X)


def stern():
    motor(0,.271,9.82,1.07)
    motor(1,-1.401,8.48,.698)
    for index,(y,z,w) in enumerate([(.271,8.86,1.59),(-1.401,7.61,1.06)]):
        key = 'Root','Upper cowling' if index==0 else 'Lower cowling'
        h = 1.0 if index==0 else .66
        a = 5.13 if index==0 else 5.32
        top = y+1.195*h
        bottom = y-.925*h
        if index==1:
            top = y+.975*h
        # The overhang projects past the diagonal cheek. Keep both exhausts exposed.
        rings = []
        for dz,width,drop,low in [(a,w,0,bottom),(a+.47,w+.04,.005,bottom),
                                  (z-.15,w*.64,.112*h,y+.43*h),(z,w*.556,.16*h,y+.52*h)]:
            t = top-drop
            shoulder = t-.21*h
            rings.append(np.array([[-width*.69,t,dz],[width*.69,t,dz],[width,shoulder,dz],
                                   [width,low,dz],[-width,low,dz],[-width,shoulder,dz]]))
        face(key,rings[0],-Z,'indigo')
        for j,(u,v) in enumerate(zip(rings,rings[1:])):
            band(key,u,v,['ice','edge','ice','dark','ice','edge'])
        face(key,rings[-1],Z,'belt')
        for s in SIDES:
            # Tapered, overhanging stepped cheeks. Bas-relief follows the diagonal.
            x = w+.056
            side = [(a-.16,top-.24*h),(a+.16,top-.095*h),(z-.33,top-.135*h),
                    (z-.46,top-.393*h),(a+.48,bottom)]
            relief(key,s,side,w*.528,x,'ice','steel',.085)
            for i in range(3):
                start = a+.156+.128*i
                end = z-.68-i*(.556 if index==0 else .405)
                level = top-h*(.42+.256*i)
                strip = [(start,level),(end,level),(end-.15*h,level-.084*h),(start+.102*h,level-.084*h)]
                relief(key,s,strip,x-.035,x+.093*h,'silver','edge')
            relief(key,s,[(a-.092,top-.185*h),(a+.188,top-.044*h),(a+.6,top-.058*h),
                         (a+.403,top-.161*h)],x-.065,x+.043,'blue','indigo')
    for s in SIDES:
        key = 'Root','Ventral keel fairing'
        outline = [(3.54,-1.451),(4.9,-1.472),(6.79,-1.92),(6.60,-2.066),(5.19,-2.08)]
        relief(key,s,outline,.02,.57,'steel','ice',.12)


def wings():
    # World coordinates in deployed pose. The two linked sliders have the
    # native Anubis displacements. Each successive skin nests inside a sleeve.
    def ring(s,r,i,inner=False):
        y = -.755-.43*(r-1.42)
        lead = -2.01+.972*(r-1.42)+i*.113
        trail = 5.75-.077*(r-1.42)-i*.105
        half = [.353,.227,.098][i]
        if inner:
            half -= .053
            lead += .061
            trail -= .059
        return np.array([[s*r,y+half,lead+.078],[s*r,y+half,trail-.087],
                         [s*r,y+half*.49,trail],[s*r,y-half*.49,trail],
                         [s*r,y-half,trail-.087],[s*r,y-half,lead+.078],
                         [s*r,y-half*.48,lead],[s*r,y+half*.48,lead]])

    for s in SIDES:
        prefix = 'Li_port' if s<0 else 'Li_star'
        for i,(start,end) in enumerate([(1.37,2.93),(2.701,4.611),(4.366,7.024)]):
            part = prefix+'_wing'+str(i+1)+'_lod1'
            key = part,'Wing sleeve' if i<2 else 'Outer panel'
            root = ring(s,start,i)
            cap = ring(s,end,i)
            face(key,root,-s*X,'dark',Z)
            skin = ['wing','edge','ice','edge','wing','edge','ice','edge']
            for j,role in enumerate(skin):
                k = (j+1)%len(root)
                q = np.array([root[j],root[k],cap[k],cap[j]])
                out = q.mean(0)-(root.mean(0)+cap.mean(0))*.5
                if role=='wing':
                    # Preserve a constant scale along the three sliding sheets.
                    face(key,q,out,role,Z)
                else:
                    face(key,q,out,role,cap[j]-root[j])
            if i<2:
                hole = ring(s,end,i,True)
                stop = ring(s,start+.062,i,True)
                frame(key,cap,hole,s*X,'silver')
                band(key,hole,stop,'dark',inside=True)
                face(key,stop,s*X,'slot',Z)
                # Raised tapered cuffs finish the two open ends.
                a = ring(s,end-.082,i)
                b = ring(s,end-.016,i)
                for q in (a,b):
                    q[:,1] += .019*np.sign(q[:,1]-q[:,1].mean())
                    q[:,2] += .013*np.sign(q[:,2]-q[:,2].mean())
                band(key,ring(s,end-.106,i),a,'edge')
                band(key,a,b,'silver')
                band(key,b,cap,'edge')
            else:
                face(key,cap,s*X,'steel',Z)
                tip = ring(s,end+.076,i)
                tip[:,1] += .068*np.sign(tip[:,1]-tip[:,1].mean())
                tip[:,2] += .075*np.sign(tip[:,2]-tip[:,2].mean())
                a = tip-s*.151*X
                band(key,a,tip,'silver')
                face(key,a,-s*X,'edge',Z)
                face(key,tip,s*X,'ice',Z)


def belly():
    # A shallow centre pan with two banks of recessed cooling vanes.
    key = 'Root','Belly service shoe'
    def pan(z,w,floor,top):
        return np.array([[-w,top,z],[w,top,z],[w,floor+.09,z],[w-.122,floor,z],
                         [-w+.122,floor,z],[-w,floor+.09,z]])
    rings = [pan(-2.04,.407,-1.497,-1.29),pan(-1.04,.709,-1.805,-1.498),
             pan(.24,.747,-1.84,-1.532),pan(2.98,.747,-1.84,-1.532),pan(4.99,.53,-1.904,-1.53)]
    face(key,rings[0],-Z,'indigo')
    for k,(a,b) in enumerate(zip(rings,rings[1:])):
        band(key,a,b,['dark','indigo','edge','ice' if k!=2 else 'dark','edge','indigo'])
    face(key,rings[-1],Z,'steel')
    for z in np.linspace(.395,2.76,9):
        x1,x2 = .548,.512
        face(key,[[-x1,-1.839,z],[x1,-1.839,z],[x2,-1.91,z+.159],[-x2,-1.91,z+.159]],-Y,'steel',X)
        face(key,[[-x2,-1.91,z+.159],[x2,-1.91,z+.159],[x2,-1.835,z+.159],[-x2,-1.835,z+.159]],Z,'indigo',X)
    for s in SIDES:
        relief(key,s,[(-1.14,-1.481),(.04,-1.475),(4.17,-1.51),(4.56,-1.62),
                      (3.29,-1.706),(-.176,-1.715)],.587,.91,'shell','edge')

def read_controls(out):
    assert sha(DEFENDER)=='5c25e68d6c6b34752dbb4a8683a71a46881091266c6865c1a00ee58b56736e85'
    assert sha(DONOR)=='008379cae8431b24a9b807054f58ef1b011796ef7ad763c9800444a66893d176'
    assert sha(ANUBIS)=='d477edc4c564e9bc4e9fe0e4d4a9705da6432394abdaea9669b3f6864b6a33a1'
    out.mkdir(exist_ok=True,parents=True)
    _,native = read_tree(DONOR.read_bytes())
    controls = {p:n.blob.hex() for p,n in walk(native)
                if any(k in p.lower() for k in ('/hardpoints/','/cmpnd/','/animation/'))}
    assert sum('/hardpoints/' in p.lower() and p.endswith('/Position') for p in controls)==56
    (out/'source_controls.json').write_text(json.dumps(controls,indent=2))


def prepare():
    read_controls(OUT)
    edge = cabin()
    hull(edge)
    hold()
    spine()
    shoulders()
    wings()
    stern()
    insignia()
    belly()
    save(OUT)


def save(out, smooth=None, **details):
    palette = audit.material_table([MAT,ENV])
    used = {}
    objects = []
    ratios,density = [],[]
    for (part,label),panels in groups.items():
        faces = []
        for mat,points in panels:
            if mat not in used:
                spec = palette[crc(mat)]
                assert spec['name']==mat and spec['kind']!='MISSING'
                image = spec['image']
                file = ''
                if image is not None:
                    file = Path(spec['texture']).stem+'.png'
                    image.save(out/file)
                else:
                    assert mat=='L_glass'
                used[mat] = dict(image=file,colour=spec['colour'].tolist(),texture=spec['texture'])
            if 'metal' in (mat+used[mat]['texture']).lower():
                assert 'bay' in label.lower()
            if points.shape[1]==5:
                p = points[:,:3]
                for i in range(1,len(p)-1):
                    edge = p[[i,i+1]]-p[0]
                    e = points[[i,i+1],3:5]-points[0,3:5]
                    size = 512 if mat=='L_wing_128' or mat.startswith('metal') else 1024
                    area = np.linalg.norm(np.cross(*edge))
                    assert area>1e-8 and abs(np.linalg.det(e))>1e-11, (part,label,i,points)
                    scale = np.linalg.svd(np.linalg.pinv(edge)@e*size,compute_uv=False)
                    ratios.append(float(scale[0]/scale[1]))
                    density.append(float(scale[1]))
            faces.append((mat,points.tolist()))
        if smooth:
            faces = smooth(label,faces)
        objects.append(dict(part=part,label=label,faces=faces))
    src = {str(f):sha(f) for f in [DONOR,DEFENDER,ANUBIS,MAT,ENV,DONOR.with_suffix('.sur')]}
    model = dict(objects=objects,materials=used,source=src,hinge=HINGE,deck=DECK,
                 triangles=sum(len(p)-2 for group in groups.values() for _,p in group),
                 new_uv=dict(max_ratio=max(ratios),min_density=min(density),triangles=len(ratios)))
    model.update(details)
    (out/'geometry.json').write_text(json.dumps(model))
    print(len(objects),'objects',model['triangles'],'triangles',model['new_uv'])
    print('Materials:',', '.join(used))


if __name__=='__main__':
    prepare()
