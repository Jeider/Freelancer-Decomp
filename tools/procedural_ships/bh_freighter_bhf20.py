"""BHF20, first silhouette review. Native axes, station zero at the bow."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import struct
import uuid

import numpy as np
import full_ship_audit as full
import li_elite as mesh
import style_audit as audit
from depot_terminal_dt16_cmp import folder, textnode, reference
from archive_authoring_controls import extract

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/bh_family'
OUT = TOPIC / 'freighter/prototypes/bhf20_01'
SOURCE = 'ships/liberty/li_freighter/li_freighter.cmp'
LIBRARY = 'ships/liberty/li_playerships.mat'
NAME = 'bh_pir_freighter'
CENTER = np.array([0., .62, 10.8])
UP = np.array([0., 1., 0.])
AFT = np.array([0., 0., 1.])
RIGHT = np.array([1., 0., 0.])

# Atlas rectangles in 1024 units. Keep the drawn features outside plain trim.
PATCH = {
    'deck': ('liberty1_256', 184, 524, 668, 798),
    'pearl': ('liberty1_256', 703, 821, 996, 1009),
    'pale': ('freighter1', 17, 555, 323, 778),
    'steel': ('elite_256', 274, 535, 668, 793),
    'bead': ('freighter1W', 14, 891, 974, 931),
    'sea': ('elite_256LB', 277, 535, 667, 795),
    'ocean': ('elite_256LB', 697, 824, 998, 1007),
    'blue': ('liberty1_256LB', 553, 157, 753, 278),
    'navy': ('liberty1_256LB', 785, 530, 996, 790),
    'graphite': ('liberty1_256', 783, 530, 995, 788),
    'joint': ('freighter1D', 25, 557, 322, 774),
    'black': ('freighter1D', 501, 561, 708, 595),
    'vent': ('freighter1D', 318, 811, 450, 867),
    'slot': ('freighter1', 315, 810, 450, 865),
    'aqua': ('elite_256', 398, 448, 738, 498),
    'hatch': ('liberty1_256', 281, 336, 661, 469),
    'hub': ('freighter1', 54, 346, 194, 489),
    'grill': ('engine_grill01', 0, 0, 1024, 1024),
    'bay': ('metal03D', 0, 0, 1024, 1024),
    'liner': ('metal03', 0, 0, 1024, 1024),
}
# Objects remain independent in Blender. Parts in the CMP are semantic owners.
objects = defaultdict(list)
origins = {'Root': CENTER, 'glass_lod1': [0, 1, 4], 'baydoor_lod1': [0, 5.2, 19.65]}
glass_delta = np.array([0., -1.285, 15.6])


def unit(v):
    return v / np.linalg.norm(v)


def face(key, points, outward, paint, along=None):
    p = np.array(points, float)
    n = unit(np.cross(p[1] - p[0], p[2] - p[0]))
    name, x, y, x1, y1 = PATCH[paint]
    if along is None:
        edges = np.roll(p, -1, axis=0) - p
        along = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    a = unit(along - n * np.dot(n, along))
    uv = p @ np.stack([a, np.cross(n, a)]).T
    span = np.maximum(np.ptp(uv, axis=0), 1e-8)
    scale = np.array([x1-x, y1-y]) / span
    if paint not in ('vent', 'slot', 'hatch', 'hub'):
        scale[:] = min(scale[0], scale[1], 380 if paint == 'grill' else 150)
    uv = ((uv - (uv.min(0) + uv.max(0))/2) * scale + [(x+x1)/2, (y+y1)/2])/1024
    for i in range(1, len(p)-1):
        ids = [0, i, i+1]
        normal = unit(np.cross(p[i]-p[0], p[i+1]-p[0]))
        if normal @ outward < 0:
            ids.reverse()
            normal = -normal
        tri = np.column_stack((p[ids], np.tile(normal, (3,1)), uv[ids]))
        assert np.isfinite(tri).all(), (key, p)
        objects[key].append((name, tri))


def inset(key, quad, normal, rim, bed, depth, width=.84, height=.73):
    # Cut the panel out of its supporting face. U follows the first edge.
    q = np.array(quad)
    n = unit(normal)
    axis = q[1]-q[0]
    def ring(w, h):
        return np.array([np.array([(1-u)*(1-v), u*(1-v), u*v, (1-u)*v]) @ q
                         for u,v in [((1-w)/2,(1-h)/2), ((1+w)/2,(1-h)/2),
                                     ((1+w)/2,(1+h)/2), ((1-w)/2,(1+h)/2)]])
    edge = ring(width,height)
    back = ring(width*.96,height*.88) - n * depth
    for i in range(4):
        j = (i+1)%4
        face(key,[q[i],q[j],edge[j],edge[i]], n, rim, q[j]-q[i])
        face(key,[edge[i],edge[j],back[j],back[i]], n, 'joint', edge[j]-edge[i])
    face(key, back, n, bed, axis)


def octagon(z, x, w, low, high, cut):
    return np.array([(x-w+cut,high,z),(x+w-cut,high,z),(x+w,high-cut,z),
                     (x+w,low+cut,z),(x+w-cut,low,z),(x-w+cut,low,z),
                     (x-w,low+cut,z),(x-w,high-cut,z)],float)


def bridge(key, start, end, paint, skip=()):
    for i in range(len(start)):
        if i in skip:
            continue
        j = (i+1)%len(start)
        q = np.array([start[i],end[i],end[j],start[j]])
        out = q.mean(0) - (start.mean(0)+end.mean(0))/2
        color = paint if isinstance(paint,str) else paint[i]
        face(key, q, out, color, q[1]-q[0])


def body(key, rows, paint, front='steel', rear='graphite'):
    rings = [octagon(*row) for row in rows]
    for a,b in zip(rings,rings[1:]):
        bridge(key, a,b,paint)
    face(key,rings[0],-AFT,front,RIGHT)
    face(key,rings[-1],AFT,rear,RIGHT)


def cabin(scene, mats):
    # Preserve the three LI panes, their two dividers and the original surround
    # to the first full cross-section. Exclude the mast and old chin.
    for g in scene:
        mat = mats[g['material']]['name']
        if mat == 'L_glass':
            key = ('glass_lod1','LI glazing')
        elif mat in ('freighter1','freighter1_2side','liberty1_256') and g['part'].lower().startswith('li_freighter'):
            key = ('Root','LI window frame')
        else:
            continue
        for t in g['corners']:
            p = t[:,:3]
            if mat != 'L_glass' and not (p[:,2].max() < -8.45 and p[:,2].min() < -9.38
                                     and p[:,1].min() > 2.17 and p[:,1].max() < 4.13
                                     and np.abs(p[:,0]).max() < 1.24):
                continue
            tri = t.copy()
            tri[:,:3] += glass_delta
            objects[key].append((mat,tri))
    assert len(objects['glass_lod1','LI glazing']) == 120
    # The native sill sits just inside the foredeck.
    key = ('Root','Cockpit rear shell')
    ring = octagon(7.145,0,1.228,.82,2.834,.36)
    ring[2:4,0] = [1.1881,1.2276]
    ring[2,1] = 2.1774
    ring[7,0] = -1.1881
    ring[6,0] = -1.2276
    ring[7,1] = 2.1774
    last = octagon(8.06,0,1.36,.63,2.76,.39)
    bridge(key,ring,last,['pearl','steel','graphite','joint','joint','joint','graphite','steel'])
    face(key,ring,-AFT,'joint',RIGHT)
    face(key,last,AFT,'joint',RIGHT)


def prow():
    deck = ('Root','Bridge deck')
    rings = [octagon(*row) for row in [
        (0,0,1.79,-.56,.36,.15),(.47,0,1.93,-.65,.53,.18),
        (2.9,0,2.12,-.93,.89,.24),(3.85,0,2.12,-1.03,.96,.24),
        (7.2,0,2.20,-1.14,.96,.28),(9.65,0,2.38,-1.19,1.03,.36),
        (12.52,0,2.44,-1.18,1.28,.36)]]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        bridge(deck,a,b,[('steel','deck','pearl','steel','deck','deck')[i],
                         'steel','sea','joint','graphite','joint','sea','steel'])
    nose = rings[0]
    # Three deeply inset intake mouths wrap around the leading edge.
    rect = nose[[0,1,4,5]]
    inset(deck,rect,-AFT,'steel','vent',.16,.83,.57)
    for ids in ([1,2,3,4],[5,6,7,0]):
        face(deck,nose[ids],-AFT,'steel',UP)
    face(deck,rings[-1],AFT,'joint',RIGHT)
    body(('Root','Ventral keel'),[
        (.94,0,.62,-.69,-.39,.10),(3.57,0,1.12,-1.34,-.6,.15),
        (6.70,0,1.36,-1.39,-.61,.19),(8.72,0,1.13,-1.25,-.53,.17),
        (13.8,0,1.17,-1.43,-.82,.16)],
        ['joint','steel','sea','steel','pale','steel','sea','steel'])

    # Each wing cheek is a single swept section. The edge sweeps back twice.
    for side,label in [(-1,'port'),(1,'starboard')]:
        key = ('Root',label+' spade')
        stations = [
            # X, leading edge, trailing edge, top at front / crown / rear, belly
            (1.68,.22,11.43,.34,1.00,1.27,-1.02),
            (2.14,.29,11.72,.38,1.12,1.34,-1.05),
            (3.15,.84,11.47,.40,1.14,1.28,-1.01),
            (3.66,1.09,10.05,.41,1.12,1.13,-.94),
            (5.66,2.11,6.56,.38,.91,.85,-.74),
            (6.59,2.62,5.25,.33,.79,.64,-.63),
            (7.02,2.96,4.62,.24,.64,.52,-.51)]
        cross = []
        for x,s,t,h,k,u,b in stations:
            z = s+(t-s)*.36
            cross.append(np.array([[side*x,y,p] for y,p in [
                (h,s),(h+.15,s+.22),(k,z),(u,t-.32),(u-.26,t),
                (b+.26,t),(b,t-.34),(b,s+.38),(b+.22,s)]]))
        for i,(a,b) in enumerate(zip(cross,cross[1:])):
            cols = ['steel','deck','pearl','pale','graphite','sea','steel','joint','steel']
            if i in (0,2):
                cols = ['pearl','steel','steel','steel','joint','graphite','sea','steel','pearl']
            if i>=4:
                cols = ['steel','blue','blue','steel','navy','sea','graphite','sea','blue']
            bridge(key,a,b,cols,skip=(8,))
            q = np.array([a[0],b[0],b[8],a[8]])
            if i in (1,3):
                inset(key,q,unit(np.cross(q[1]-q[0],q[2]-q[1]))*side,'steel','vent',.16,.87,.70)
            else:
                face(key,q,-AFT,cols[-1])
        for ring,sense in ((cross[0],-1),(cross[-1],1)):
            face(key,ring,RIGHT*side*sense,'navy',AFT)
        # Long structural rails rising out of the cheeks, then swept side plates.
        key = ('Root',label+' cockpit shoulder')
        body(key,[(3.63,side*1.86,.24,.69,1.15,.07),
                  (5.78,side*2.00,.32,.72,1.35,.09),
                  (7.55,side*2.20,.36,.7,1.69,.13),
                  (9.94,side*2.60,.48,.62,2.40,.17),
                  (11.52,side*2.67,.43,.41,2.34,.16),
                  (12.26,side*2.45,.31,.36,1.4,.11)],
             ['steel','pearl','sea','joint','joint','joint','sea','pearl'])
        owner = label+'_wing_lod1'
        origins[owner] = [side*2.9,.45,10.4]
        key = (owner,'Swept shoulder blade')
        sections = [octagon(*row) for row in [
            (6.48,side*4.53,.63,.03,.87,.13),(8.76,side*3.86,.97,-.55,1.40,.23),
            (10.68,side*3.44,.95,-.89,1.73,.26),(12.32,side*3.28,.65,-.55,1.24,.19),
            (13.20,side*2.96,.5,-.32,.81,.13)]]
        for j,(a,b) in enumerate(zip(sections,sections[1:])):
            outer = 2 if side==1 else 6
            bridge(key,a,b,[('steel','deck','blue','steel')[j],'pearl','sea','graphite',
                            'navy','graphite','sea','pearl'],skip=(outer,))
            q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
            if j==1:
                inset(key,q,RIGHT*side,'steel','vent',.14,.74,.66)
            else:
                face(key,q,RIGHT*side,'sea')
        face(key,sections[0],-AFT,'joint')
        face(key,sections[-1],AFT,'joint')


def cargo():
    key = ('Root','Rising neck')
    rings = [octagon(*row) for row in [
        (7.94,0,1.34,.40,2.77,.39),(9.08,0,1.47,.05,2.90,.32),
        (10.02,0,1.72,-.49,3.27,.39),(11.41,0,2.19,-1.05,4.97,.45),
        (12.06,0,2.51,-1.30,5.25,.5)]]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        bridge(key,a,b,['pearl','steel','ocean','graphite','sea','graphite','ocean','steel'],skip=(0,))
        q = np.array([a[0],a[1],b[1],b[0]])
        n = unit(np.cross(q[2]-q[1],q[1]-q[0]))
        if i==2:
            inset(key,q,n,'steel','ocean', .13,.71,.79)
        else:
            face(key,q,n,'deck' if i==1 else 'pale',RIGHT)
    face(key,rings[0],-AFT,'graphite')
    face(key,rings[-1],AFT,'joint')
    for s,side in [(-1,'port'),(1,'starboard')]:
        body(('Root',side+' hold buttress'),[
            (9.27,s*1.57,.29,.39,2.03,.12),(10.42,s*1.82,.38,.04,3.41,.2),
            (11.8,s*2.08,.46,-.72,4.84,.22),(12.48,s*2.14,.42,-.8,4.76,.22)],
            ['sea','steel','ocean','joint','joint','joint','ocean','steel'])
    # Cargo shell with a clear 3.4 x 6.7 opening. Recessed walls and separate lid.
    key = ('Root','Cargo shell')
    rim = [octagon(*row) for row in [
        (12.06,0,2.51,-1.30,5.25,.50),(12.78,0,2.60,-1.34,5.40,.53),
        (15.00,0,2.60,-1.34,5.40,.53),(17.38,0,2.60,-1.34,5.40,.53),
        (19.57,0,2.60,-1.34,5.40,.53),(20.19,0,2.49,-1.25,5.16,.49),
        (20.55,0,2.22,-.95,4.68,.37)]]
    for i,(a,b) in enumerate(zip(rim,rim[1:])):
        bridge(key,a,b,['steel','sea','ocean','graphite','steel','graphite','ocean','sea'],skip=(0,2,6))
        if i in (0,4,5):
            face(key,[a[0],b[0],b[1],a[1]],UP,'steel',RIGHT)
        for side,number in [(-1,6),(1,2)]:
            if i in (1,2,3):
                x = 1.70*side
                face(key,[(x,5.40,a[0,2]),(2.07*side,5.40,a[0,2]),
                          (2.07*side,5.40,b[0,2]),(x,5.40,b[0,2])],UP,'pearl',AFT)
            tl,bl = sorted([a[number],a[number+1]],key=lambda p:-p[1])
            tr,br = sorted([b[number],b[number+1]],key=lambda p:-p[1])
            def strip(f):
                return tl*(1-f)+bl*f,tr*(1-f)+br*f
            for y0,y1,color in [(0,.12,'ocean'),(.12,.59,'sea'),(.59,.87,'ocean'),(.87,1,'navy')]:
                left,right = strip(y0)
                lower_left,lower_right = strip(y1)
                quad = np.array([left,right,lower_right,lower_left])
                if i in (1,2,3) and y0==.12:
                    inset(key,quad,RIGHT*side,'ocean','sea' if i==2 else 'ocean',.045,.93,.95)
                elif i in (1,2,3) and y0==0:
                    face(key,quad,RIGHT*side,'graphite',AFT)
                else:
                    face(key,quad,RIGHT*side,color,quad[1]-quad[0])
    # Heavy roof returns wrap the upper cargo corners.
    for s,label in [(-1,'port'),(1,'starboard')]:
        key = ('Root',label+' roof return')
        rows = [(11.61,1.53,4.88,2.19,4.15),(12.62,1.58,5.50,2.68,4.34),
                (15.14,1.73,5.50,2.68,4.44),(17.33,1.73,5.50,2.68,4.44),
                (19.61,1.68,5.50,2.68,4.37),(20.54,1.49,4.80,2.39,3.91)]
        cap = []
        for z,inner,high,x,low in rows:
            cap.append(np.array([[s*u,v,z] for u,v in [
                (inner,high),(x-.50,high),(x,high-.48),(x,low),(inner,low)]]))
        for i,(a,b) in enumerate(zip(cap,cap[1:])):
            bridge(key,a,b,['steel','pearl' if i%2 else 'deck','sea','joint','joint'])
        face(key,cap[0],-AFT,'sea')
        face(key,cap[-1],AFT,'sea')
    # Interior surfaces face into the hold. Two end walls close the nose and stern.
    key = ('Root','Cargo bay')
    a = octagon(12.78,0,1.70,-.82,5.40,.20)
    b = a.copy()
    b[:,2] = 19.57
    a[:2,0] = b[:2,0] = [-1.70,1.70]
    for ring,n in [(a,AFT),(b,-AFT)]:
        face(key,ring[[0,1,3,4,5,6]],n,'bay',RIGHT)
    for i in range(1,8):
        j = (i+1)%8
        q = np.array([a[i],b[i],b[j],a[j]])
        inward = (a.mean(0)+b.mean(0))/2-q.mean(0)
        face(key,q,inward,'liner' if i in (1,4,7) else 'bay',AFT)
    key = ('baydoor_lod1','Roof hatch')
    roof = [octagon(z,0,1.697,5.13,5.462,.063) for z in (12.78,13.55,16.20,18.86,19.57)]
    for i,(a,b) in enumerate(zip(roof,roof[1:])):
        bridge(key,a,b,['pearl','graphite','joint','bay','bay','bay','joint','graphite'],skip=(0,))
        q = np.array([a[0],a[1],b[1],b[0]])
        if i in (1,2):
            inset(key,q,UP,'steel','deck' if i==1 else 'pearl',.074,.89,.87)
        else:
            inset(key,q,UP,'steel','graphite',.066,.64,.65)
    face(key,roof[0],-AFT,'steel')
    face(key,roof[-1],AFT,'steel')
    # A closed inset stern with an octagonal pressure frame and a low vent.
    key = ('Root','Stern pressure door')
    last = rim[-1]
    frame = octagon(20.64,0,1.89,-.59,4.33,.29)
    back = octagon(20.28,0,1.68,-.46,4.10,.26)
    for i in range(8):
        j = (i+1)%8
        face(key,[last[i],last[j],frame[j],frame[i]],AFT,'sea' if i%2==0 else 'steel')
        face(key,[frame[i],frame[j],back[j],back[i]],AFT,'joint')
    face(key,back,AFT,'ocean',UP)
    body(key,[(20.22,0,1.17,-.94,.76,.32),(20.72,0,1.10,-1.04,.63,.3),
              (20.87,0,.92,-.97,.47,.21)],'steel',rear='graphite')
    body(key,[(20.85,0,.68,-.89,.25,.1),(20.95,0,.60,-.81,.17,.08)],'joint',rear='vent')
    body(key,[(20.25,0,.61,1.37,2.10,.06),(20.39,0,.56,1.42,2.05,.05)],'joint',rear='hatch')


def round_ring(x,y,z,radius,count=16):
    theta = (np.arange(count)+.5)*2*np.pi/count
    return np.column_stack((x+radius*np.sin(theta),y+radius*np.cos(theta),np.full(count,z)))


def duct(key,x,y,profile):
    # Axial section from the sleeve to the mouth, then back down the inner wall.
    rings = [round_ring(x,y,z,r) for z,r,_ in profile]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        dz = profile[i+1][0]-profile[i][0]
        dr = profile[i+1][1]-profile[i][1]
        for j in range(len(a)):
            k = (j+1)%len(a)
            radial = unit((a[j]+a[k])/2-a.mean(0))
            out = dz*radial-dr*AFT
            q = [a[j],a[k],b[k],b[j]]
            face(key,q,out,profile[i][2],a[k]-a[j])
    face(key,rings[-1],AFT,'grill',RIGHT)


def engines():
    for s,label in [(-1,'port'),(1,'starboard')]:
        x = s*3.93
        y = .64
        owner = label+'_engine_lod1'
        origins[owner] = [x,y,16.68]
        key = ('Root',label+' motor cradle')
        body(key,[(11.54,2.36*s,.42,-.27,1.81,.26),
                  (13.55,2.81*s,.70,-.88,2.12,.31),
                  (15.01,2.98*s,.91,-1.17,2.20,.34),
                  (18.71,2.95*s,.94,-1.18,2.04,.36),
                  (20.00,2.68*s,.69,-.99,1.74,.23)],
                  ['steel','sea','navy','sea','graphite','sea','navy','sea'])
        # Lower stabilizer and continuous fairing under each drive.
        body(key,[(13.76,s*3.13,.53,-1.12,-.29,.17),
                  (16.15,s*3.50,.86,-2.49,-.35,.20),
                  (17.70,s*3.53,.81,-2.49,-.35,.19),
                  (19.85,s*3.22,.59,-1.12,-.30,.16)],
                  ['joint','graphite','sea','steel','graphite','steel','sea','graphite'])
        key = (owner,'Octagonal intake and casing')
        rows = [(14.23,x,1.11,-.52,1.80,.43),(14.81,x,1.37,-.75,2.04,.45),
                (15.86,x,1.47,-.82,2.13,.46),(17.75,x,1.46,-.82,2.16,.47),
                (18.39,x,1.42,-.80,2.13,.43),(18.66,x,1.31,-.68,1.96,.4)]
        rings = [octagon(*row) for row in rows]
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            metal = ('pearl','steel','deck','pearl','joint')[i]
            outer = 2 if s==1 else 6
            bridge(key,a,b,[metal,metal,metal,'steel','graphite','steel',metal,metal],skip=(outer,))
            q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
            if i==2:
                inset(key,q,RIGHT*s,'steel','pale',.07,.88,.82)
            else:
                face(key,q,s*RIGHT,metal,q[1]-q[0])
        face(key,rings[-1],AFT,'graphite')
        edge = octagon(14.20,x,.92,-.33,1.61,.34)
        throat = octagon(14.87,x,.79,-.16,1.44,.27)
        for j in range(8):
            k = (j+1)%8
            face(key,[rings[0][j],rings[0][k],edge[k],edge[j]],-AFT,'steel')
            face(key,[edge[j],edge[k],throat[k],throat[j]],-AFT,'joint')
        face(key,throat,-AFT,'grill',RIGHT)
        # Recessed intake slats. Only the mouth crosses the front of the pod.
        for offset in (-.48,-.24,0,.24,.48):
            body(key,[(14.47,x+offset,.038,.0,1.27,.017),
                      (14.89,x+offset,.047,.0,1.27,.018)],'joint',front='graphite')
        key = (owner,'Exhaust bell')
        duct(key,x,y,[(18.54,1.30,'joint'),(18.86,1.33,'graphite'),
                      (19.03,1.36,'steel'),(19.22,1.36,'graphite'),
                      (20.42,1.29,'joint'),(20.52,1.23,'graphite'),
                      (21.34,1.14,'steel'),(21.57,1.06,'graphite'),
                      (21.57,.93,'black'),(21.39,.89,'vent'),
                      (20.65,.85,'joint'),(20.45,.75,'grill')])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name,data):
    (OUT/name).write_text(json.dumps(data,indent=2)+'\n',encoding='utf8')


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    target = OUT/(NAME+'.cmp')
    if target.exists():
        previous = json.loads((OUT/'manifest.json').read_text(encoding='utf8'))
        if sha(target) != previous['cmp_sha256']:
            raise ValueError('Edited CMP. Start a new revision and reconcile user controls.')
    scene,mats,_ = audit.load(dict(model=SOURCE,materials=[LIBRARY]))
    cabin(scene,mats)
    prow()
    cargo()
    engines()
    parts = {owner:defaultdict(list) for owner in origins}
    edit = []
    used = {}
    textures = set()
    for (owner,label),triangles in objects.items():
        local = []
        for name,t in triangles:
            material = mats[mesh.crc(name)]
            texture = material['texture']
            if 'metal' in (name+texture).lower():
                assert label in ('Cargo bay','Roof hatch')
            file = None
            if texture:
                file = Path(texture).stem+'.png'
                if file not in textures:
                    material['image'].save(OUT/file)
                    textures.add(file)
            else:
                assert name=='L_glass'
            used[name] = dict(image=file,colour=material['colour'].tolist(),texture=texture)
            corners = t.copy()
            corners[:,:3] -= origins[owner]
            parts[owner][mesh.crc(name)].append(corners)
            local.append((name,corners.astype('<f4').tolist()))
        edit.append(dict(owner=owner,label=label,triangles=local))

    salt = uuid.uuid4().hex[:12]
    lib = folder('VMeshLibrary')
    cmpnd = folder('Cmpnd')
    root = folder('\\',lib,cmpnd)
    fixed = bytearray()
    resources = {}
    expected = {}
    engines_hp = {'port_engine_lod1':'HpEngine01','starboard_engine_lod1':'HpEngine02'}
    for idx,owner in enumerate(origins):
        stem = 'bhf20_'+owner.lower()+'_'+salt
        file,vms = stem+'.3db',stem+'.vms'
        origin = np.asarray(origins[owner])-CENTER
        groups = [dict(material=mid,unused=0,corners=np.array(ts)) for mid,ts in parts[owner].items()]
        blob,vertices = mesh.pack(groups)
        count = sum(len(g['corners']) for g in groups)
        assert count<4096 and len(vertices)<16384
        lib.children.append(folder(vms,mesh.Node('VMeshData',blob)))
        ref = mesh.Node('VMeshRef',reference(vms,blob,vertices))
        lod = folder('Level0',folder('VMeshPart',ref))
        part = folder(file,folder('MultiLevel',mesh.Node('Switch2',struct.pack('<2f',0,100000)),lod))
        cmpnd.children.append(folder('Root' if idx==0 else f'Part{idx:04d}',
            textnode('File name',file),textnode('Object name',owner),mesh.Node('Index',struct.pack('<I',idx))))
        if idx:
            fixed += b'Root'.ljust(64,b'\0')+owner.encode().ljust(64,b'\0')
            fixed += np.array([*origin,*np.eye(3).flatten()],'<f4').tobytes()
        if owner in engines_hp:
            point = folder(engines_hp[owner],mesh.Node('Position',struct.pack('<3f',0,0,21.57-origins[owner][2])),
                           mesh.Node('Orientation',np.eye(3,dtype='<f4').tobytes()))
            part.children.append(folder('Hardpoints',folder('Fixed',point)))
        root.children.append(part)
        expected[owner] = groups
        resources[owner] = dict(file=file,mesh=vms,crc=mesh.crc(vms),origin=origin.tolist(),
                                vertices=len(vertices),triangles=count)
    cmpnd.children.append(folder('Cons',mesh.Node('Fix',bytes(fixed))))
    header = mesh.read_tree((audit.DATA/SOURCE).read_bytes())[0]
    target.write_bytes(mesh.write_tree(header,[root]))
    _,nodes = mesh.read_tree(target.read_bytes())
    flat = {p.lower():n.blob for p,n in mesh.walk(nodes)}
    matrices = full.matrices(full.constructs(flat))
    libs = {mesh.crc(n.name):audit.decode(mesh.child(n,'VMeshData').blob)
            for n in mesh.child(nodes[0],'VMeshLibrary').children}
    points = []
    collapsed = defaultdict(int)
    for owner,res in resources.items():
        ref = flat['/\\/'+res['file']+'/multilevel/level0/vmeshpart/vmeshref']
        groups = audit.extract(ref,libs)
        r,t = matrices.get(owner.lower(),(np.eye(3),np.zeros(3)))
        assert np.allclose(t,res['origin']) and np.array_equal(r,np.eye(3))
        assert len(expected[owner])==len(groups)
        for a,b in zip(expected[owner],groups):
            data = b['corners']
            assert a['material']==b['material'] and np.array_equal(a['corners'].astype('<f4'),data)
            points.extend(data[:,:,:3]+t)
            u,v = data[:,1]-data[:,0],data[:,2]-data[:,0]
            assert np.min(np.linalg.norm(np.cross(u[:,:3],v[:,:3]),axis=1))>1e-8
            mask = abs(u[:,6]*v[:,7]-v[:,6]*u[:,7])<1e-10
            if mask.any():
                collapsed[mats[a['material']]['name']] += int(mask.sum())
    controls = extract(target)
    assert {hp['name'] for hp in controls['hardpoints']}==set(engines_hp.values())
    write('controls.json',controls)
    model = dict(materials=used,parts=resources,objects=edit)
    (OUT/'geometry.json').write_text(json.dumps(model,separators=(',',':')),encoding='utf8')
    art = TOPIC/'concepts/round_03/bh_freighter_BHF20_sheet.png'
    report = dict(name=NAME,stage='Offline shape review 01',concept=str(art),art_sha256=sha(art),
                  cockpit_source=SOURCE,cockpit_sha256=sha(audit.DATA/SOURCE),translation=glass_delta.tolist(),
                  external_materials=LIBRARY,mat_sha256=sha(audit.DATA/LIBRARY),materials=used,
                  salt=salt,resources=resources,cmp_sha256=sha(target),triangles=len(points),
                  dimensions=np.ptp(np.array(points).reshape(-1,3),axis=0).tolist(),
                  empty_uv=dict(collapsed),exact_float32_roundtrip=True)
    write('manifest.json',report)
    print(target,len(points),report['dimensions'],dict(collapsed),report['cmp_sha256'])


if __name__=='__main__':
    build()
