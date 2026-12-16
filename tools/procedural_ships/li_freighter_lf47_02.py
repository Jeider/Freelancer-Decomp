"""Dixie LF47/02. Static study. Trace the profile in the lower right of LF47.
u runs aft, v down, x is the actual perpendicular distance from the centreline.
All new geometry is authored once on starboard and mirrored after UV layout.
"""
from collections import defaultdict
import json
import numpy as np

import li_freighter_lf47 as lf
from li_freighter_lf47 import (X, Y, Z, GLASS, FIXED, SLIDES, ENGINES, DOORS,
                              RHINO, MAT, audit, crc, unit)

OUT = lf.OUT.parent/'lf47_02'
S = 15.55
SY = 17.7
CABIN = np.array([0, (859-831.8)/SY-2.1817143, (1041-1252)/S+11.61547565])
objects = defaultdict(list)

# Coordinates in the 1024px native images. These are functions of the
# painted detail (e.g. inspection hatch, vent, sill), independent of tint.
L = 'liberty1_256'
F = 'freighter1'
ART = {
    'deck': (L,168,524,673,804),
    'cover': (L,689,819,1000,1011),
    'hatch': (L,534,10,1004,503),
    'gasket': (L,185,822,485,1005),
    'door': (L,183,303,682,510),
    'corner': (L,178,11,483,292),
    'seam': (L,20,11,166,292),
    'flap': (L,682,522,996,801),
    'rib': (F,4,899,1020,931),
    'panel': (L,241,557,601,743),
    'port': (F,17,278,207,516),
    'sill': (F,8,556,322,775),
    'socket': (F,773,456,978,527),
    'hinge': (F,478,493,707,572),
    'slat': (L,327,366,631,452),
    'slit': (F,315,807,459,869),
    'glass': (F,32,43,207,222),
    'radial': (F,399,351,1022,721),
    'screen': ('engine_grill01',10,10,1014,1014),
}


def at(x,u,v):
    return np.array([x,(859-v)/SY,(u-1252)/S])


def side(x,outline):
    return np.array([at(x,u,v) for u,v in outline])


def chart(p, art, axis=None):
    """True-scale projection on a panel, including non-rectangular corners."""
    _,x0,y0,x1,y1 = ART[art]
    n = unit(np.cross(p[1]-p[0],p[-1]-p[0]))
    if axis is None:
        axis = p[1]-p[0]
        if art=='rib' and np.linalg.norm(p[-1]-p[0])>np.linalg.norm(axis):
            axis = p[-1]-p[0]
    a = unit(axis-n*np.dot(axis,n))
    uv = p @ np.array([a, np.cross(n,a)]).T
    span = np.maximum(np.ptp(uv,axis=0),1e-8)
    density = min((x1-x0)/span[0],(y1-y0)/span[1],112)
    return (uv-(uv.min(0)+uv.max(0))/2)*density + [(x0+x1)/2,(y0+y1)/2]


def face(key, points, art, uv=None, reverse=False, axis=None):
    p = np.array(points,float)
    if uv is None:
        uv = chart(p,art,axis)
    uv = np.array(uv)/1024
    # Keep clean loops on panels and extrusions. Split twisted facets at the
    # authored diagonal. Leave flat outlines editable as a single polygon.
    n = np.cross(p[1]-p[0],p[2]-p[0])
    assert np.linalg.norm(n)>1e-7,(key,p)
    n = unit(n)
    if len(p)>3 and max(abs((p-p[0])@n))>.015:
        for i in range(1,len(p)-1):
            ids = [0,i,i+1]
            face(key,p[ids],art,uv[ids]*1024,reverse)
        return
    corners = np.column_stack((p,np.tile(-n if reverse else n,(len(p),1)),uv))
    objects[key].append((ART[art][0],corners[::-1] if reverse else corners))


def rectangle(art):
    _,a,b,c,d = ART[art]
    return np.array([(a,b),(c,b),(c,d),(a,d)])


def band(key,a,b,art,reverse=False,skip=()):
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i+1)%len(a)
        panel = [a[i],a[j],b[j],b[i]]
        role = art if isinstance(art,str) else art[i]
        face(key,panel,role,reverse=reverse)


def rail(key,rings,arts,reverse=False):
    """Unwrap by travelled length along the extrusion through all changes of rake."""
    face(key,rings[0],'sill',reverse=not reverse)
    face(key,rings[-1],'sill',reverse=reverse)
    for i,art in enumerate(arts):
        j = (i+1)%len(arts)
        _,x0,y0,x1,y1 = ART[art]
        path = np.array([(r[i]+r[j])/2 for r in rings])
        run = np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        widths = np.array([np.linalg.norm(r[i]-r[j]) for r in rings])
        density = min(115,(x1-x0)/run[-1],(y1-y0)/max(widths))
        u = (x0+x1)/2 + (run-run[-1]/2)*density
        v = (y0+y1)/2 + np.outer(widths,[-.5,.5])*density
        if key[1]=='R Shoulder return' and i==2:
            # The outside of the elbow is flat. Preserve the angle around
            # the knee instead of straightening this broad face into a strip.
            art = 'deck'
            profile = np.array([r[[i,j]] for r in rings]) @ np.array([unit(Y+Z),unit(Z-Y)]).T
            low,high = profile.min((0,1)),profile.max((0,1))
            scale = min(np.array([495,266])/(high-low))
            elbow_uv = (profile-(high+low)/2)*scale+[420,664]
        for k,(a,b) in enumerate(zip(rings,rings[1:])):
            uv = [(u[k],v[k,0]),(u[k],v[k,1]),(u[k+1],v[k+1,1]),(u[k+1],v[k+1,0])]
            if key[1]=='R Shoulder return' and i==2:
                uv = [*elbow_uv[k],*elbow_uv[k+1][::-1]]
            face(key,[a[i],a[j],b[j],b[i]],art,uv,reverse)


def inner(points,w,h):
    a,b,c,d = points
    left,right = [((a+d)/2+t*(a-d)/2,(b+c)/2+t*(b-c)/2) for t in (h,-h)]
    return np.array([(p+q)/2+t*(q-p)/2 for (p,q),t in
                     [(left,-w),(left,w),(right,w),(right,-w)]])


def inset(key,quad,w,h,depth,bed,trim='sill',blades=0,frame=.035,split_left=False):
    """Opening cut into the parent face, with a returned lip and recessed vanes."""
    a,b,c,d = quad
    n = unit(np.cross(b-d,c-a))
    # cross(b-d,c-a) points along the polygon normal.
    lip = inner(quad,w,h)
    if split_left:
        band(key,quad,lip,trim,skip=(3,))
        face(key,[lip[3],d,(d+a)/2,a,lip[0]],trim)
    else:
        band(key,quad,lip,trim)
    throat = inner(lip,.944,.965)-frame*n
    band(key,lip,throat,'rib')
    base = throat-(depth-frame)*n
    band(key,throat,base,'gasket')
    if bed=='radial':
        if blades==18:
            uv = [(1020,352),(1020,719),(399,606),(399,468)]
        else:
            # The diagonal sockets are slimmer. Fit the inner tapered panel.
            uv = [(984,415),(984,662),(467,574),(467,508)]
    elif bed=='slit' and not blades:
        uv = np.roll(rectangle(bed),1,axis=0)
    elif bed in ('socket','seam'):
        uv = chart(base,bed,b-a)
    elif bed=='glass':
        uv = [(41,101),(193,101),(193,174),(41,174)]
    else:
        uv = rectangle(bed)
    face(key,base,bed,uv)
    if not blades:
        return
    a,b,c,d = throat
    key = key[0],key[1]+' slats'
    def step(t,offset):
        x,y = a*(1-t)+d*t,b*(1-t)+c*t
        return np.array([x*.995+y*.005,y*.995+x*.005])-offset*n
    # Corrugated closed return. The stepped lower edge casts a shadow even
    # with a completely uniform material. End caps meet the sides of the well.
    deep = depth-frame-.003
    for i in range(blades):
        top = step((i+.12)/blades,deep)
        peak = step((i+.77)/blades,deep*.27)
        lip = step((i+.90)/blades,deep*.27)
        root = step((i+.90)/blades,deep)
        for e,f,art in [(top,peak,'slat'),(peak,lip,'rib'),(lip,root,'socket')]:
            face(key,[*e,*f[::-1]],art)
        face(key,[*root,*top[::-1]],'socket')
        for j in (0,1):
            face(key,[top[j],peak[j],lip[j],root[j]],'socket',reverse=bool(j))


def mirror(start,left,right):
    for (owner,label),rows in list(objects.items()):
        if owner==right and label.startswith(start):
            for name,t in rows:
                u = t[::-1].copy()
                u[:,[0,3]] *= -1
                objects[left,label.replace('R ','L ',1)].append((name,u))


def fan():
    key = SLIDES[1],'R Fan casting'
    # Shoulder outline, outside edge, then the narrow section at the lamp.
    # In plan the broad wall turns into the fan itself. There is no gap.
    outline = [(1170,865),(1177,844),(1192,836),(1231,824),
               (1238,823),(1243,814),(1258,810),(1319,810),(1334,814),
               (1340,823),(1347,824),(1386,836),(1402,846),(1410,865),
               (1421,881),(1416,887),(1356,901),(1221,901),(1163,894),(1156,887)]
    edge = [(3.25,1179,854),(3.22,1192,845),(3.12,1200,838),(3.10,1238,829),
            (3.13,1245,829),(3.18,1253,820),(3.20,1263,815),(3.20,1314,815),
            (3.18,1324,820),(3.13,1332,829),(3.10,1339,829),(3.12,1377,838),
            (3.22,1385,845),(3.25,1398,854),(2.59,1412,880),(2.57,1408,885),
            (2.54,1356,895),(2.54,1221,895),(2.57,1167,890),(2.59,1162,885)]
    knuckle = [(1269,901),(1270,898),(1271,896),(1276,892),
               (1277,891.5),(1279,890),(1281.5,889),(1295.5,889),
               (1298,890),(1300,891.5),(1301,892),(1306,896),
               (1307,898),(1308,901),(1306,905),(1303,909),
               (1299,910),(1278,910),(1274,909),(1271,905)]
    root = side(1.82,outline)
    shoulder = np.array([at(x,u,v) for x,u,v in edge])
    rim = side(4.71,knuckle)
    face(key,root,'deck',reverse=True,axis=Z)
    band(key,root,shoulder,'sill',skip=(13,19))
    band(key,shoulder,rim,'cover',skip=(2,6,10,13,14,15,16,17,18,19))
    # Rebate under the two outer ribs. Carry the leading edge all the
    # way down the triangular return to the six-sided boss, on both flanks.
    for i,j,flip in [(19,0,False),(14,13,True)]:
        ledge = .26*shoulder[i]+.74*shoulder[j]-.25*X
        edge = .20*shoulder[i]+.80*shoulder[j]+.042*X
        face(key,[root[i],root[j],shoulder[j],edge,ledge,shoulder[i]],'sill',reverse=flip)
        face(key,[shoulder[i],ledge,rim[i]],'deck',reverse=flip)
        face(key,[ledge,edge,rim[i]],'gasket',reverse=flip)
        face(key,[edge,shoulder[j],rim[j],rim[i]],'sill',reverse=flip)
    for i,count in [(2,15),(6,18),(10,15)]:
        q = [shoulder[i],shoulder[i+1],rim[i+1],rim[i]]
        inset(key,q,.938,.964,.236,'radial','rib',count,.042)
    for i in range(14,19):
        q = [shoulder[i],shoulder[i+1],rim[i+1],rim[i]]
        if i==16:
            # A complete 3 m inspection cover in the middle, flanked by
            # plain triangular gussets. The atlas never tapers into the lamp.
            a,b,c,d = q
            panel = np.array([a*.67+b*.25+d*.08,b*.67+a*.25+c*.08,
                              c*.74+b*.22+a*.04,d*.74+a*.22+b*.04])
            band(key,q,panel,['rib','sill','gasket','sill'])
            face(key,panel,'door',rectangle('door'))
        else:
            face(key,q,'flap')
    face(key,rim,'gasket')
    # A canted hexagonal ferrule, stepped bevel, socket and recessed lamp.
    key = SLIDES[1],'R Fan lens'
    shape = np.array([(-23,0),(-15,-12),(15,-12),(23,0),(16,12),(-16,12)])
    def ring(x,w,h):
        return side(x+.30,shape*[w,h]+[1288.5,900])
    rings = [ring(4.27,1.05,1.08),ring(4.56,1,1),ring(4.69,.90,.86),
             ring(4.69,.64,.59),ring(4.64,.59,.53),ring(4.53,.59,.53),
             ring(4.53,.49,.42),ring(4.57,.442,.375),ring(4.57,.37,.295),ring(4.61,.345,.27)]
    face(key,rings[0],'gasket',reverse=True)
    for a,b,detail in zip(rings,rings[1:],('sill','rib','cover','rib','gasket','hinge','rib','socket','rib')):
        band(key,a,b,detail)
    face(key,rings[-1],'glass',shape*[3.4,2.1]+[119,135])
    mirror('R Fan',SLIDES[0],SLIDES[1])


def elbow():
    key = FIXED[1],'R Shoulder return'
    # A deep cast lip sweeps round the bend. Its inner edge buries into the
    # cheek at the toe and becomes the long overhang above the radiators.
    rows = [
        (1139,884,1156,892,2.52),(1137,879,1161,890,2.70),
        (1154,828,1177,840,2.70),(1161,818,1183,833,2.70),
        (1176,810,1193,828,2.70),(1188,807,1200,825,2.70),
        (1218,805,1219,822,2.70),(1222,805,1223,819,2.58),
        (1263,805,1263,818,2.58),(1332,805,1332,818,2.58),
        (1382,805,1382,818,2.54),(1404,806,1404,817,2.43),
        (1410,808,1410,816,2.29)]
    rings = []
    for u,v,r,t,w in rows:
        a,b = at(1.86,u,v),at(1.86,r,t)
        e = (w-1.86)*X
        rings.append(np.array([a,a+e-X*.14,a+.175*(b-a)+e,b+.175*(a-b)+e,b+e-X*.14,b]))
    rail(key,rings[:7],['sill','rib','sill','rib','gasket','gasket'],True)
    # The upper run is a narrower extrusion. Use its own longitudinal atlas strip.
    rail((FIXED[1],'R Shoulder sill'),rings[6:],['rib','rib','sill','rib','gasket','gasket'],True)
    mirror('R Shoulder',FIXED[0],FIXED[1])


def bow():
    # A single mirrored shell. Trace the upper sill outwards from the
    # centreline, over the shoulder, then back under the recessed headlight.
    key = 'Root','R Forecastle'
    prow = np.array([at(0,1029,844),at(1.09,1029,844),at(1.35,1029,844),
                     at(1.77,1036,844),at(2.12,1049,847),at(2.12,1052.6,877),
                     at(1.77,1040.68,883),at(1.35,1033.68,883),at(.91,1040,882)])
    a,b,c,d,e,f,g,h,i = prow
    p,q = at(0,1032,869),at(.904,1032,869)
    r = at(.902,1036,870)
    face(key,[a,b,q,p],'panel',[(414,558),(588,558),(558,735),(414,735)])
    face(key,[b,c,h,q],'sill')
    face(key,[c,d,g,h],'sill')
    face(key,[d,e,f,g],'cover')
    face(key,[q,h,i,r],'gasket')
    face(('Root','Headlight'),[r,q,p,q*[-1,1,1],r*[-1,1,1]],'socket',reverse=True)
    lamp = np.array([r*[-1,1,1],r,i,i*[-1,1,1]])
    bezel = inner(lamp,.56,.73)
    normal = unit(np.cross(lamp[1]-lamp[0],lamp[3]-lamp[0]))
    lip = inner(bezel,.947,.92)+.062*normal
    band(('Root','Headlight'),lamp,bezel,'hinge')
    band(('Root','Headlight'),bezel,lip,'rib')
    inset(('Root','Headlight'),lip,.86,.81,.062,'glass','socket',frame=.026)
    sections = [prow]
    for u,x,inside,w,v,bottom in [
            (1037,1.00,1.35,2.12,831,887),(1056,1.16,1.46,2.13,830,892),
            (1076,1.33,1.60,2.18,823,892),(1108,1.39,1.61,2.18,823,892),
            (1133,1.41,1.64,2.18,823,886),(1156,1.45,1.68,2.18,823,885),
            (1174,1.45,1.68,2.18,823,885)]:
        rake = max(0,(1076-u)/39)
        sections.append(np.array([at(0,u,831),at(x,u,831),at(inside,u,v),
            at(w-.28,u+9*rake,v),at(w,u+18*rake,v+5.4),
            at(w,u+22*rake,bottom-6),at(w-.28,u+15*rake,bottom),
            at(1.36,u+8*rake,bottom),at(.91,u+8*rake,bottom)]))
    for index,(a,b) in enumerate(zip(sections,sections[1:])):
        band(key,a,b,['sill','rib','sill','rib','deck','sill','gasket','cover','gasket'],
             True,skip=(4,8))
        flank = [a[4],b[4],b[5],a[5]]
        if index==4:
            inset(key,flank,.24,.372,.080,'slit','sill',frame=.019,split_left=True)
        elif index==3:
            # The shallow rectangular service door visible below the side light.
            a1,b1,c1,d1 = flank
            l,r = (a1+d1)/2,(b1+c1)/2
            face(key,[a1,b1,r,l],'sill')
            inset(key,[l,r,c1,d1],.86,.755,.062,'cover','sill',frame=.024)
        else:
            if index==2:
                flank.insert(2,(b[4]+b[5])/2)
            face(key,flank,'sill' if index<3 else 'deck')
    face(key,[*sections[-1],at(0,1174,885)],'cover',reverse=True)
    for j,(a,b) in enumerate(zip(sections,sections[1:])):
        bottom = [a[8],b[8],b[8]*[-1,1,1],a[8]*[-1,1,1]]
        if j==len(sections)-2:
            bottom.insert(2,at(0,1174,885))
        face(('Root','Lower jaw'),bottom,'flap')
    mirror('R Forecastle','Root','Root')

    # Two distinct pads below the cheeks, with the recessed central keel between them.
    key = 'Root','R Chine'
    rings = []
    for u,v,b,x,w in [(1044,880,889,.61,1.09),(1057,881,898,.65,1.34),
                       (1100,882,898,.72,1.48),(1134,879,892,.75,1.57)]:
        rings.append(np.array([at(x,u,v),at(w,u,v),at(w-.07,u,b-2.6),
                               at(w-.23,u,b),at(x+.12,u,b)]))
    rail(key,rings,['deck','sill','rib','seam','gasket'],True)
    mirror('R Chine','Root','Root')


def cabin():
    scene,mats,_ = audit.load(dict(model=str(RHINO),materials=[str(MAT)]))
    lf.objects.clear()
    lf.canopy(scene,mats)
    for key in [(GLASS,'Rhino glazing'),('Root','Rhino frame'),('Root','Window liner')]:
        for name,tri in lf.objects[key]:
            v = tri.astype(float)
            v[:,:3] += CABIN - lf.CABIN_MOVE
            objects[key].append((name,v))
    key = 'Root','Cabin fairing'
    # Match the entire last ring of the Rhino, including the almost vertical
    # lower edge and the two different slopes on either side of the glass.
    rings = []
    for u,t,w,v,m,h,b in [(1089.9,.864,1.227,797.55,809.12,819.77,834),
                           (1095,.75,1.25,799.1,810,821,834),
                           (1110,.50,1.46,809,817,824,834),
                           (1126,.18,1.62,820,824,827,834)]:
        rings.append(np.array([at(-t,u,v),at(t,u,v),at(w-.04,u,m),at(w,u,h),
            at(w,u,b),at(-w,u,b),at(-w,u,h),at(-w+.04,u,m)]))
    face(key,rings[0],'flap')
    for a,b in zip(rings,rings[1:]):
        band(key,a,b,['rib','sill','cover','gasket','deck','gasket','cover','sill'],True)
    face(key,rings[-1],'gasket',reverse=True)


def section(u,w,v,b,corner=.28,lower=.4):
    return np.array([at(-w+corner,u,v),at(w-corner,u,v),at(w,u,v+corner*S),
                     at(w,u,b-lower*S),at(w-lower,u,b),at(-w+lower,u,b),
                     at(-w,u,b-lower*S),at(-w,u,v+corner*S)])


def spine():
    key = 'Root','Main pressure hull'
    rows = [(1101,1.18,815,878),(1110,1.58,810,890),(1137,1.75,810,896),
            (1146,2.05,803,893),(1179,2.27,803,900),(1222,2.29,803,902),
            (1265,2.29,803,902),(1312,2.29,803,902),(1363,2.29,803,902),
            (1398,2.29,803,897),(1414,2.24,803,891),(1420,2.21,808,885),
            (1441,2.16,810,873)]
    rings = [section(*r) for r in rows]
    face(key,rings[0],'corner')
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        role = 'cover' if i in (0,1,6,9,10,12,13) else 'deck'
        band(key,a,b,['deck','rib',role,'sill','deck','sill',role,'rib'],True)
    exhaust(rings[-1])
    # Continuous raised coaming behind the canopy. Narrow crest converges into
    # the centre of the roof. Each break in rake has a transverse shoulder.
    key = 'Root','Visor'
    rings = [section(*row) for row in [
        (1086,.32,797.1,807,.10,.08),(1096,.47,796.9,813,.09,.12),
        (1127,.47,796.7,815,.10,.13),(1132,.36,799,815,.1,.1)]]
    rail(key,rings,['sill','rib','seam','rib','cover','rib','seam','rib'],True)
    key = 'Root','Dorsal step'
    rings = [section(*r) for r in [(1130,1.32,798,821),(1135,1.54,794,821),
                                   (1143,1.54,794,821),(1147,1.45,797,814),
                                   (1180,1.45,797,813),(1190,1.33,800,814)]]
    rail(key,rings,['deck','rib','sill','rib','cover','rib','sill','rib'],True)


def keel():
    # A single serrated longeron under each side of the hold. The gaps are
    # cut into the bottom profile, with an uninterrupted chamfer above them.
    key = 'Root','R Keel rail'
    trace = [(1102,894),(1116,905),(1150,912)]
    for u in range(1162,1355,25):
        trace.extend([(u,916),(u+3,907),(u+13,907),(u+15,916)])
    trace.extend([(1363,914),(1382,905),(1395,895)])
    rings = []
    for u,b in trace:
        v = 881 if b<900 else 889
        rings.append(np.array([at(.82,u,v),at(1.48,u,v),at(1.66,u,894 if v==889 else 888),
            at(1.66,u,b-2),at(1.53,u,b),at(.91,u,b),at(.82,u,b-1.6)]))
    face(key,rings[0],'gasket')
    for a,b in zip(rings,rings[1:]):
        band(key,a,b,['cover','rib','sill','rib','gasket','rib','sill'],True)
    face(key,rings[-1],'corner',reverse=True)
    key = 'Root','R Ventral skeg'
    rows = [(1115,1180,890,1.42,1.88),(1119,1177,897,1.34,2.035),
            (1101,1139,946,.90,1.525),(1104,1135,951,.92,1.39)]
    # Divide the outboard surface into two matching swept sockets.
    rings = []
    for f,r,v,x,w in rows:
        c = (r-f)*.5+f
        rings.append(np.array([at(x,f+2,v),at(x+.10,f,v),at(w-.13,f,v),
            at(w,f+2.6,v),at(w,c,v),at(w,r-2.6,v),at(w-.13,r,v),
            at(x+.09,r,v),at(x,r-2,v)]))
    face(key,rings[0],'gasket',reverse=True)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        band(key,a,b,['rib','sill','rib','cover','cover','rib','sill','rib','flap'],
             skip=(3,4) if i==1 else ())
        if i==1:
            for j in (3,4):
                inset(key,[a[j],a[j+1],b[j+1],b[j]],.61,.71,.152,'seam','sill')
    face(key,rings[-1],'sill')
    mirror('R Keel','Root','Root')
    mirror('R Ventral','Root','Root')


def roof():
    key = 'Root','Power house'
    def plan(f,r,w,v,c):
        return np.array([at(-w+c,f,v),at(w-c,f,v),at(w,f+c*S,v),at(w,r-c*S,v),
                         at(w-c,r,v),at(-w+c,r,v),at(-w,r-c*S,v),at(-w,f+c*S,v)])
    foot = plan(1265,1421,2.035,812,.26)
    base = plan(1272,1415,2.035,803,.26)
    eave = plan(1310,1393,1.80,757,.19)
    roofline = plan(1318,1386,1.58,751,.17)
    face(key,foot,'flap')
    band(key,foot,base,'sill',True)
    band(key,base,eave,['deck','sill','deck','sill','deck','sill','deck','sill'],True,skip=(2,4,6))
    for j in (2,4,6):
        outer = np.array([eave[j],eave[j+1],base[j+1],base[j]])
        inset(key,outer,.737 if j!=4 else .80,.673,.18,'socket','deck',7,.048)
    band(key,eave,roofline,'sill',True)
    # The long axis of the upper grille runs fore and aft.
    lid = np.array([roofline[7],roofline[6],roofline[3],roofline[2]])
    for idx in [(0,7,2,1),(3,6,5,4)]:
        face(key,roofline[list(idx)],'rib')
    inset(key,lid,.83,.68,.122,'slit','cover',9,.03)

    # Under the three longerons there is a sloping, load-bearing roof. It
    # runs into the cowl, including the two channels between the ridges.
    key = 'Root','Turtleback'
    rings = [section(*r) for r in [(1160,1.68,800,812,.18,.11),(1190,1.71,796,811,.17,.1),
                                    (1238,1.71,784,811,.17,.1),(1282,1.71,773,811,.17,.1),
                                    (1310,1.71,767,810,.17,.1),(1330,1.49,766,810,.17,.1)]]
    face(key,rings[0],'gasket')
    for a,b in zip(rings,rings[1:]):
        band(key,a,b,['door','rib','corner','rib','deck','rib','corner','rib'],True)
    face(key,rings[-1],'flap',reverse=True)
    for i,axis in enumerate([0,1.535]):
        key = ('Root','Centre roof spine') if not i else (DOORS[1],'R Roof spine')
        rings = []
        for u,w,v,b in [(1146,.10,795,806),(1162,.304,790,805),
                        (1189,.304,784,798),(1245,.304,770,784),
                        (1280,.304,761,775),(1308,.304,758,772),(1315,.20,762,773)]:
            # The centre ridge runs ahead of the other two.
            if i:
                u -= 4
                v += 6.5
                b += 8
            rings.append(section(u,w,v,b,min(.08,w*.45),min(.067,w*.4))+axis*X)
        rail(key,rings,['rib','rib','sill','rib','gasket','rib','sill','rib'],True)
    mirror('R Roof',DOORS[0],DOORS[1])


def exhaust(aft):
    # A shared waist fits between both outlets. The two hexagons are flat
    # across their tops, so their inner lips sit close at the centre.
    centre = 844.5
    key = 'Root','Main pressure hull'
    def yoke(u,w,h,d):
        return sideview(u,[(0,-h),(.57*w,-h),(w,-h*.55),(d,0),(w,h*.55),
                   (.57*w,h),(0,h),(-.57*w,h),(-w,h*.55),(-d,0),(-w,-h*.55),(-.57*w,-h)])
    def sideview(u,offsets):
        return np.array([at(x,u,centre+v) for x,v in offsets])
    rings = [yoke(1455,1.56,29,1.51),yoke(1463,1.25,28.8,1.03),yoke(1469,1.11,28.6,.785)]
    # Transition from the eight corners of the pressure hull to the twelve
    # of the paired shroud. Both rings share actual edges with the hull.
    r = rings[0]
    bridge = [11,1,2,4,5,7,8,10]
    for i,j in enumerate(bridge):
        k = (i+1)%8
        count = (bridge[k]-j)%12
        face(key,[aft[i],*[r[(j+n)%12] for n in range(count+1)],aft[k]],'cover')
    for indices in [[3,9,10,11,0,1,2],[9,3,4,5,6,7,8]]:
        face(key,rings[-1][indices],'flap',reverse=True)
    for a,b in zip(rings,rings[1:]):
        band(key,a,b,'corner',True)
    for i,owner in enumerate(ENGINES):
        key = owner,'Hex outlet '+str(i+1)
        theta = np.arange(6)*np.pi/3
        offsets = np.column_stack((np.cos(theta),np.sin(theta)))
        def nozzle(u,r):
            return sideview(u,offsets*[r,r*SY]+[0,(2*i-1)*14.31])
        rings = [nozzle(1467,.924),nozzle(1469,.928),nozzle(1474,.882),
                 nozzle(1476,.807),nozzle(1476,.672),nozzle(1474,.613),
                 nozzle(1471,.579),nozzle(1470,.512)]
        face(key,rings[0],'gasket')
        for a,b,detail in zip(rings,rings[1:],('sill','corner','rib','sill','rib','gasket','hinge')):
            band(key,a,b,detail,True)
        face(key,rings[-1],'screen',512+offsets*486,True)


def geometry():
    objects.clear()
    bow()
    cabin()
    spine()
    keel()
    elbow()
    fan()
    roof()
    for label in ('R Forecastle','Headlight','Lower jaw','L Forecastle'):
        objects['Root','Forecastle'].extend(objects.pop(('Root',label)))
    return objects


def prepare():
    if (OUT/'li_pir_freighter.blend').exists():
        raise FileExistsError('Keep the working Blender. Check manual edits before the next revision.')
    objects = geometry()
    materials = audit.material_table([MAT])
    used,groups = {},[]
    (OUT/'textures').mkdir(exist_ok=True)
    for (owner,label),rows in objects.items():
        faces = []
        for name,t in rows:
            if name not in used:
                m = materials[crc(name)]
                assert 'metal' not in (name+m['texture']).lower()
                file = None
                if m['texture']:
                    file = 'textures/'+m['texture'].split('.')[0]+'.png'
                    m['image'].save(OUT/file)
                used[name]=dict(image=file,texture=m['texture'],colour=m['colour'].tolist())
            faces.append((name,t.astype('<f4').tolist()))
        groups.append(dict(owner=owner,label=label,faces=faces))
    (OUT/'geometry.json').write_text(json.dumps(dict(objects=groups,materials=used)))
    print(len(groups),sum(map(len,objects.values())))


if __name__=='__main__':
    prepare()
