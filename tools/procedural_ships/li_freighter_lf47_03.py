"""LF47/03, changes to the working LF47/02 Blender. Only offline meshes and UV."""
from pathlib import Path
import hashlib
import json

import numpy as np
from li_freighter_lf47_02 import (OUT as SOURCE, X, Y, Z, at, side, band, face, inner,
    mirror, section, objects, unit, ART, rectangle, audit, crc, MAT, SLIDES, S, SY)

OUT = SOURCE.parent/'lf47_03'
CAP = MAT.parent/'li_capships.mat'
BLEND = 'li_pir_freighter.blend'
WORK = 'li_pir_freighter_03.blend'
SHA = 'dba91ab36a432d17ec631a92409a8bcc6e553e58300e83932414669d17774975'
F = 'freighter1'
L = 'liberty1_256'
C = 'liberty3_256'
D = 'liberty2_256'
E = 'elite_256'
# Each entry names a real material. The B/R variants of liberty1_256 in the
# two libraries have different Dc. Bind player materials first, never mix them.
ART.update({
    'indigo': (L+'B',190,529,670,801),
    'cobalt': (E+'B',293,536,663,740),
    'blue': (F+'B',9,552,310,778),
    'sky': (L+'LB',177,530,672,799),
    'steel': (E+'LB',690,825,995,1003),
    'race': (E+'R',284,540,657,724),
    'band': (L+'R',703,830,986,1001),
    'porcelain': (D,259,627,769,662),
    'cream': (F+'W',8,551,311,780),
    'onyx': (F+'D',478,549,710,593),
    'cast': (F+'D',13,559,325,783),
    'plates': (C,42,824,986,1003),
    'under': (C+'D',30,815,1000,1017),
    'service': (C,23,10,485,292),
    'ram': (C,387,331,646,516),
    'shield': (C,36,320,331,529),
    'porthole': (C,48,566,257,675),
    'cooler': (C,278,568,741,786),
    'hazard': (C,783,138,983,281),
    'redslot': (C,692,80,775,282),
    'locks': (C,782,14,992,125),
    'louvers': (C,553,34,642,249),
    'rotor': (D,20,13,229,278),
    'external': (D,691,15,993,289),
    'vault': (D+'D',32,632,226,858),
    'windows': (F,22,32,1001,230),
    'light': (F+'W',632,57,779,211),
    'pair': (F,23,36,416,230),
    'bearing': (L,806,27,989,212),
    'honeycomb': ('engine_grill01',104,272,920,752),
    'vent': (F+'W',246,804,516,872),
    'foil': (E,395,428,742,500),
    'edge': (E+'LB',286,536,651,742),
})


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pad(key,quad,role,rotate=0,reverse=False):
    uv = np.roll(rectangle(role),rotate,axis=0)
    face(key,quad,role,uv,reverse)


def socket(key,outer,opening,depth,frame,bed,rotate=0,bevel=.05,lip='cream'):
    """An actual stepped opening. Grille lines are entirely in the DDS."""
    p = np.array(opening)
    n = unit(np.cross(p[1]-p[3],p[2]-p[0]))
    band(key,outer,p,frame)
    throat = inner(p,.938,.927)-bevel*n
    floor = throat-(depth-bevel)*n
    band(key,p,throat,lip)
    band(key,throat,floor,'cast')
    if bed=='louvers':
        # The slats in liberty3 run along V. Keep their pitch constant and
        # expose just the centre of each line at the narrow end of the fan.
        across=unit(floor[1]-floor[0])
        down=unit(np.cross(n,across))
        st=floor@np.array([down,across]).T
        scale=min(87/np.ptp(st[:,0]),207/np.ptp(st[:,1]))
        uv=(st-(st.min(0)+st.max(0))/2)*scale+[598,141]
        face(key,floor,bed,uv)
    else:
        pad(key,floor,bed,rotate)


def belly():
    # One uninterrupted surface across X. Every tooth and every throat is a
    # station of this same section. Silhouette and pitch follow LF47/02.
    key = 'Root','Transverse belly'
    trace = [(1170,907),(1182,916)]
    for u in range(1190,1354,24):
        trace.extend([(u,916),(u+3,907),(u+13,907),(u+15,916)])
    trace.extend([(1361,916),(1376,906),(1395,894)])
    # First section follows the raked back of the forefoot. The top four
    # corners land on its existing perimeter, the lower four on the slope.
    seam=np.array([at(-1.71,1180,889),at(1.71,1180,889),at(1.865,1177,897),
                   at(1.68,1177-8*38/49,905),at(1.55,1177-10*38/49,907),
                   at(-1.55,1177-10*38/49,907),at(-1.68,1177-8*38/49,905),
                   at(-1.865,1177,897)])
    stations=[seam]
    for u,b in trace[1:]:
        t = 879 if b<=894 else 887
        w = 1.68 if b>894 else 1.52
        stations.append(np.array([at(-w+.18,u,t),at(w-.18,u,t),at(w,u,t+5),
            at(w,u,b-2),at(w-.13,u,b),at(-w+.13,u,b),at(-w,u,b-2),at(-w,u,t+5)]))
    for j,(a,b) in enumerate(zip(stations,stations[1:])):
        p,q=trace[j][1],trace[j+1][1]
        role='indigo' if min(p,q)>910 else 'cast'
        if j==0:
            # Use the same physical diagonal on both sides of the raked
            # return. The opposite diagonal produces a sliver on the left.
            face(key,[a[0],b[0],b[1],a[1]],'under')
            for i,art in [(1,'steel'),(2,role),(3,'edge')]:
                points=np.array([a[i],a[i+1],b[i+1],b[i]])
                uv=None
                if i==2:
                    uv=(points[:,[2,1]]-points[:,[2,1]].mean(0))*[106,-106]+[167,670]
                face(key,points,art,uv,reverse=True)
                face(key,points*[-1,1,1],art,uv)
        else:
            band(key,a,b,['under','steel',role,'edge','under','edge',role,'steel'],
                 True,skip=(4,))
        bottom = [a[4],b[4],b[5],a[5]]
        if p==q==916:
            pad(key,bottom,'plates',1)
        elif p==q==907:
            face(key,bottom,'cast',axis=X)
        else:
            face(key,bottom,'blue' if q>p else 'onyx',axis=X)
    face(key,stations[-1],'cast',reverse=True)

    # Fill in the former pair of runners. Two matching raked recesses remain
    # on each outside wall, with a solid chamfered sole between them.
    rings=[]
    for f,r,v,w in [(1115,1180,889,1.88),(1119,1177,897,2.035),
                    (1101,1139,946,1.525),(1104,1135,951,1.39)]:
        c=(r+f)/2
        rings.append(np.array([at(-w+.17,f,v),at(w-.17,f,v),at(w,f+2.6,v),
            at(w,c,v),at(w,r-2.6,v),at(w-.17,r,v),at(-w+.17,r,v),
            at(-w,r-2.6,v),at(-w,c,v),at(-w,f+2.6,v)]))
    face(key,rings[0],'cast',reverse=True)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        if i==0:
            band(key,a,b,'cream',skip=(5,))
            continue
        if i==2:
            band(key,a,b,'cast')
            continue
        band(key,a,b,['blue','cream','blue','blue','edge','cast','edge','blue','blue','cream'],
             skip=(0,2,3,5,7,8))
        face(key,[a[5],seam[3],seam[4],b[5]],'blue')
        face(key,[seam[4],seam[5],b[6],b[5]],'cast')
        face(key,[seam[5],seam[6],a[6],b[6]],'blue')
        for j in (2,3,7,8):
            panel = np.array([a[j],a[j+1],b[j+1],b[j]])
            mouth=inner(panel,.68,.78)
            n=unit(np.cross(panel[1]-panel[3],panel[2]-panel[0]))
            base=mouth-.17*n
            band(key,panel,mouth,'indigo')
            band(key,mouth,base,'cast')
            face(key,base,'vault',axis=Z)
        pad(key,[a[0],a[1],b[1],b[0]],'external')
    face(key,rings[-1],'under',axis=X)


def fan():
    key=SLIDES[1],'R Fan casting'
    # Dimensions from the user's marks. The aft tip is at Z=6.56 and
    # the bottom of the projecting boss at Y=-1.69, in engine space.
    outline=[(1183,845),(1190,832),(1198,828),(1225,822),
             (1230,821),(1234,816),(1242,813),(1290,813),(1298,816),
             (1302,821),(1307,822),(1334,828),(1342,832),(1349,845),
             (1354,871),(1350,880),(1311,885),(1221,885),(1182,880),(1178,871)]
    edge=[(3.08,1191,845),(3.10,1199,838),(3.07,1204,834),(3.07,1230,828),
          (3.13,1235,828),(3.16,1240,822),(3.18,1247,818),(3.18,1285,818),
          (3.16,1292,822),(3.13,1297,828),(3.07,1302,828),(3.07,1328,834),
          (3.10,1333,838),(3.08,1341,845),(2.57,1349,870),(2.53,1346,875),
          (2.49,1312,881),(2.49,1220,881),(2.53,1186,875),(2.57,1183,870)]
    end=[(1249,879),(1250,876),(1251,874),(1256,870),(1257,869),(1259,868),
         (1260,867),(1272,867),(1273,868),(1275,869),(1276,870),(1281,874),
         (1282,876),(1283,879),(1281,882),(1279,884),(1275,886),(1257,886),
         (1253,884),(1251,882)]
    root=side(1.95,outline)
    crest=np.array([at(*p) for p in edge])
    rim=side(4.20,end)
    face(key,root,'cast',reverse=True,axis=Z)
    band(key,root,crest,['blue','cream','sky','sky','cream','blue','indigo','blue',
                         'cream','sky','sky','cream','blue','cast','edge','steel',
                         'under','steel','edge','cast'],skip=(13,19))
    # Three tapered intakes set into the thick shell.
    band(key,crest,rim,['cream','blue','cast','blue','cream','indigo','cast','indigo',
                        'cream','blue','cast','blue','cream','cast','edge','steel',
                        'under','steel','edge','cast'],skip=(2,6,10,13,16,19))
    for i in (2,6,10):
        q=[crest[i],crest[i+1],rim[i+1],rim[i]]
        socket(key,q,inner(q,.924,.941),.186,'indigo','louvers',bevel=.035,lip='edge')
    for i,j,flip in [(19,0,False),(14,13,True)]:
        ledge=.25*crest[i]+.75*crest[j]-.21*X
        edge=.21*crest[i]+.79*crest[j]+.06*X
        face(key,[root[i],root[j],crest[j],edge,ledge,crest[i]],'blue',reverse=flip)
        face(key,[crest[i],ledge,rim[i]],'sky',reverse=flip)
        face(key,[ledge,edge,rim[i]],'onyx',reverse=flip)
        face(key,[edge,crest[j],rim[j],rim[i]],'band',reverse=flip)
    q=[crest[16],crest[17],rim[17],rim[16]]
    a,b,c,d=q
    plate=[a*.67+b*.25+d*.08,b*.67+a*.25+c*.08,c*.74+b*.22+a*.04,d*.74+a*.22+b*.04]
    band(key,q,plate,'cast')
    pad(key,plate,'door')
    face(key,rim,'cast')

    key=SLIDES[1],'R Fan lens'
    shape=np.array([(-19,0),(-13,-10.8),(13,-10.8),(19,0),(13,10.8),(-13,10.8)])
    rings=[side(x,shape*[w,h]+[1266,877]) for x,w,h in [
        (4.11,1.08,1.1),(4.36,1,1),(4.47,.90,.86),(4.47,.65,.63),
        (4.42,.59,.56),(4.31,.59,.56),(4.31,.46,.39),(4.37,.415,.32)]]
    face(key,rings[0],'cast',reverse=True)
    for a,b,detail in zip(rings,rings[1:],('blue','cream','race','cream','cast','onyx','cream')):
        band(key,a,b,detail)
    face(key,rings[-1],'light',shape*[3.7,2.7]+[706,134])
    mirror('R Fan',SLIDES[0],SLIDES[1])


def paired(key):
    original=objects[key]
    for name,t in original.copy():
        other=t[::-1].copy()
        other[:,[0,3]]*=-1
        original.append((name,other))


def bow(src):
    # This numbering is the editable /02 Forecastle, checked by Blend and
    # geometry hashes. The left forequarter is the mirror of faces 0..98.
    key='Root','Forecastle'
    for i,(name,vertices) in enumerate(src[:99]):
        t=np.array(vertices)
        p=t[:,:3]
        if i==98:
            objects[key].append((name,t))
        elif i==0:
            socket(key,p,inner(p,.742,.735),.18,'blue','louvers',lip='cream')
        elif i==48:
            # Splayed air intake cut through the high cheek. The dark
            # jamb and bright return continue around all four corners.
            intake=side(2.18,[(1078,833),(1105,833),(1101,853),(1078,853)])
            socket(key,p,intake,.183,'indigo','pair',lip='steel')
        elif i==49:
            # Below the intake, a low service panel and its real fold.
            shell=[np.array(src[j][1][0][:3]) for j in (49,50,51,52)]
            hatch=side(2.18,[(1078,859),(1101,859),(1106,882),(1078,882)])
            socket(key,shell,hatch,.086,'indigo','bearing',lip='edge')
        elif 50<=i<=61:
            continue
        elif i==81:
            pad(key,p,'redslot')
        elif 69<=i<=80:
            face(key,p,'blue' if i<=72 else ('cream' if i<=76 else 'cast'))
        elif i in (1,7,18,19,32,42,63,83,91):
            face(key,p,'cream')
        elif i in (3,16,28,39):
            face(key,p,'sky',axis=Y)
        elif i in (89,97):
            face(key,p,'sky',axis=Z)
        else:
            n=t[0,3:6]
            if n[1]<-.84:
                face(key,p,'cast',axis=Z)
            elif n[1]<-.1:
                face(key,p,'blue')
            elif n[1]>.8:
                face(key,p,'indigo' if i>16 else 'blue')
            else:
                face(key,p,'steel')
    paired(key)
    for i,(name,vertices) in enumerate(src[99:128],99):
        t=np.array(vertices)
        if i==99:
            objects[key].append((name,t))
        elif i==120:
            objects[key].append((F+'W',t))
        elif i<121:
            face(key,t[:,:3],'cast' if i<104 or i>=116 else 'cream')
        else:
            face(key,t[:,:3],'under',axis=X)

    # Short tusks at the outer corners. Their chamfers line up with the
    # shoulders of the prow. Both are solid, with a hooded circular port.
    key='Root','R Prow guard'
    rings=[]
    for u,x,w,v,b,ch in [
        (1017.8,1.52,.392,855,883,.103),(1021,1.56,.471,850,888,.135),
        (1026,1.62,.49,845,889,.14),(1039,1.78,.53,837,891,.164),
        (1055,1.87,.48,836,889,.156),(1062,1.86,.41,838,888,.13),
        (1071,1.82,.33,846,883,.12)]:
        row=section(u,w,v,b,ch,ch)+x*X
        row[:,2]+=(row[:,1]-row[:,1].min())*.11
        rings.append(row)
    q=rings[0]
    ring=q.mean(0)+(q-q.mean(0))*[.77,.84,.77]
    band(key,q,ring,'cream')
    inner_ring=ring+.134*Z
    band(key,ring,inner_ring,'cast')
    uv=np.column_stack(((inner_ring[:,1]-inner_ring[:,1].mean())*121+153,
                        (inner_ring[:,0]-inner_ring[:,0].mean())*151+621))
    face(key,inner_ring,'porthole',uv)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        roles=['cream','steel','indigo','edge','cast','cast','blue','steel']
        if i==1:
            roles=['race','race','race','race','band','band','band','race']
        elif i==4:
            roles=['cream','edge','sky','steel','cast','cast','cast','cream']
        band(key,a,b,roles,True,skip=(2,) if i==3 else ())
        if i==3:
            socket(key,[a[2],b[2],b[3],a[3]],inner([a[2],b[2],b[3],a[3]],.71,.69),
                   .083,'blue','vent',1,bevel=.024,lip='steel')
    face(key,rings[-1],'cast',reverse=True)
    mirror('R Prow','Root','Root')


def pressure_hull(src):
    key='Root','Main pressure hull'
    for i,(name,vertices) in enumerate(src):
        t=np.array(vertices)
        p=t[:,:3]
        n=t[0,3:6]
        if len(p)>4:
            objects[key].append((name,t))
        elif i in (67,71):
            # Service bay in the newly exposed space behind the shortened
            # wing. An upper rotary lock and a lower battery of instruments.
            q=p[[3,0,1,2]] if i==67 else p[[1,2,3,0]]
            s=1 if i==67 else -1
            shape=side(s*2.29,[(1366,824),(1395,824),(1395,872),(1366,881)])
            if s<0:
                shape=shape[[1,0,3,2]]
            band(key,q,shape,['sky','blue','cast','blue'])
            lip=inner(shape,.90,.937)-s*.077*X
            band(key,shape,lip,'cream')
            floor=lip-s*.175*X
            band(key,lip,floor,'cast',skip=(1,3))
            a,b,c,d=floor
            left=a*.35+d*.65
            right=b*.35+c*.65
            face(key,[lip[1],lip[2],c,right,b],'cast')
            face(key,[lip[3],lip[0],a,left,d],'cast')
            pad(key,[a,b,right,left],'rotor')
            pad(key,[left,right,c,d],'locks')
        elif i in (75,79):
            face(key,p,'indigo')
        elif i in (91,95):
            face(key,p,'sky')
        elif i>=97:
            if n[1]>.48:
                face(key,p,'blue')
            elif n[1]<-.4:
                face(key,p,'cast')
            else:
                face(key,p,'steel' if i<115 else 'cast')
        elif n[1]<-.92:
            face(key,p,'under',axis=X)
        elif n[1]<-.15:
            face(key,p,'sky',axis=Z)
        elif n[1]>.92:
            face(key,p,'blue',axis=Z)
        elif n[1]>.28:
            face(key,p,'cream',axis=Z)
        else:
            face(key,p,'sky' if i<26 else 'blue',axis=Z)


def power_house():
    key='Root','Power house'
    def plan(f,r,w,v,c):
        return np.array([at(-w+c,f,v),at(w-c,f,v),at(w,f+c*S,v),at(w,r-c*S,v),
                         at(w-c,r,v),at(-w+c,r,v),at(-w,r-c*S,v),at(-w,f+c*S,v)])
    foot=plan(1265,1421,2.035,812,.26)
    base=plan(1272,1415,2.035,803,.26)
    eave=plan(1310,1393,1.8,757,.19)
    roof=plan(1318,1386,1.58,751,.17)
    face(key,foot,'cast')
    band(key,foot,base,'indigo',True)
    band(key,base,eave,['blue','cream','blue','cream','blue','cream','blue','cream'],True,
         skip=(2,4,6))
    for j in (2,6):
        outer=np.array([eave[j],eave[j+1],base[j+1],base[j]])
        recess=inner(outer,.86,.744)
        band(key,outer,recess,'blue')
        a,b,c,d=inner(recess,.949,.91)
        # One substantial raked mullion, two distinct openings. No slat mesh.
        f=.712 if j==2 else .288
        top=a*(1-f)+b*f
        bottom=d*(1-f)+c*f
        t1,t2=top+.036*(a-b),top+.036*(b-a)
        b1,b2=bottom+.026*(d-c),bottom+.026*(c-d)
        face(key,[recess[0],recess[1],b,t2,t1,a],'cream')
        face(key,[recess[2],recess[3],d,b1,b2,c],'cream')
        face(key,[recess[1],recess[2],c,b],'cream')
        face(key,[recess[3],recess[0],a,d],'cream')
        face(key,[t1,t2,b2,b1],'indigo')
        for k,q in enumerate(([a,t1,b1,d],[t2,b,c,b2])):
            bed='cooler' if (j==2)==(k==0) else 'hazard'
            socket(key,q,inner(q,.94,.923),.205,'indigo',bed,
                   1 if bed=='hazard' else 0,lip='cast')
    stern=[eave[4],eave[5],base[5],base[4]]
    border=inner(stern,.821,.714)
    band(key,stern,border,'blue',skip=(1,3))
    a,b,c,d=border
    left=a*.325+d*.675
    right=b*.325+c*.675
    face(key,[stern[1],stern[2],c,right,b],'blue')
    face(key,[stern[3],stern[0],a,left,d],'blue')
    # A shallow marker bank above the main exhaust. The five lights are
    # the complete original strip from the Rhino texture.
    top=[a,b,right,left]
    lower=[left,right,c,d]
    socket(key,top,inner(top,.975,.932),.213,'steel','honeycomb',lip='cast')
    socket(key,lower,inner(lower,.955,.826),.109,'indigo','windows',lip='cream')
    band(key,eave,roof,'cream',True)
    lid=roof[[7,6,3,2]]
    for indices in [(0,7,2,1),(3,6,5,4)]:
        face(key,roof[list(indices)],'blue')
    socket(key,lid,inner(lid,.81,.76),.12,'indigo','service',bevel=.043,lip='steel')


def finish_existing(label,rows):
    # Reuse the artist's geometry and follow the existing continuous UV runs
    # on the raised rails. Select material by the cross section, not triangle.
    key='Root',label
    for i,(name,vertices) in enumerate(rows):
        t=np.array(vertices)
        p=t[:,:3]
        x,y,z=t[0,3:6]
        if label in ('Rhino frame','Rhino glazing','Window liner'):
            objects[key].append((name,t))
        elif label.endswith('Roof spine') or label=='Centre roof spine':
            if 2<=i<=7:
                art='race' if label.startswith('Centre') else 'porcelain'
                uv=t[:,6:]*1024
                if art=='race':
                    uv=(uv-[512,915])*.417+[473,621]
                else:
                    uv=(uv-[512,915])*.589+[511,645]
                face(key,p,art,uv)
            else:
                objects[key].append((F+'B' if abs(x)>.9 else F+'W',t))
        elif label=='Turtleback':
            if y>.91:
                pad(key,p,{9:'external',17:'ram'}.get(i,'door'))
            elif abs(x)>.9:
                face(key,p,'indigo',axis=Z)
            else:
                face(key,p,'cast')
        elif label.endswith('Shoulder return'):
            if abs(x)>.99 and abs(p[:,0].mean())<2.1:
                face(key,p,'cast',axis=Z)
            elif abs(x)>.99:
                objects[key].append((L+'LB',t))
            elif .65<abs(x)<.99:
                objects[key].append((F+'W',t))
            else:
                objects[key].append((F+'B' if y>0 or z<-.3 else F+'D',t))
        elif label.endswith('Shoulder sill'):
            if abs(x)>.99 and abs(p[:,0].mean())>2.1:
                # The two lengths meet at the joint over the intake.
                u0=1222 if i<=18 else 1332
                uv=np.column_stack(((p[:,2]-(u0-1252)/S)*63+271,
                                    (p[:,1]-(859-811.5)/SY)*63+644))
                face(key,p,'porcelain',uv)
            elif abs(x)>.99:
                face(key,p,'cast',axis=Z)
            else:
                objects[key].append((F+'B' if y>0 else F+'D',t))
        elif label.startswith('Hex outlet'):
            if name=='engine_grill01':
                objects[key].append((name,t))
            elif i<13:
                face(key,p,'cast')
            elif i<19:
                face(key,p,'band')
            elif i<25:
                face(key,p,'cream')
            else:
                face(key,p,'cast')
        elif label.endswith('Chine'):
            face(key,p,'blue' if abs(x)>.91 else 'cast')
        elif label in ('Visor','Dorsal step','Cabin fairing'):
            if y>.94:
                face(key,p,'sky' if label!='Visor' else 'indigo',axis=Z)
            elif y>.27:
                face(key,p,'cream')
            else:
                face(key,p,'blue' if y>-.4 else 'cast')
        else:
            raise ValueError(label)


def prepare():
    if (OUT/WORK).exists():
        raise FileExistsError('Keep the working Blend. Check for manual edits before another revision.')
    assert sha(SOURCE/BLEND)==SHA
    src=SOURCE/'geometry.json'
    assert sha(src)=='4cf2037d5ebe8f5d6f1007267197e53333604ba2db447f865bef932a06611011'
    data=json.loads(src.read_text())
    old={r['label']:r for r in data['objects']}
    objects.clear()
    belly()
    fan()
    bow(old['Forecastle']['faces'])
    pressure_hull(old['Main pressure hull']['faces'])
    power_house()
    for label,row in old.items():
        if label in ('Main pressure hull','Forecastle','Power house') or label.endswith(
                (' slats','Keel rail','Ventral skeg','Fan casting','Fan lens')):
            continue
        finish_existing(label,row['faces'])

    library=audit.material_table([MAT])
    capital=audit.material_table([CAP])
    (OUT/'textures').mkdir(exist_ok=True,parents=True)
    mats,parts={},[]
    for (owner,label),rows in objects.items():
        polygons=[]
        for name,t in rows:
            if name not in mats:
                from_player=crc(name) in library
                material=(library if from_player else capital)[crc(name)]
                assert material['name']==name
                texture=material['texture']
                assert 'metal' not in (texture+name).lower()
                path=None
                if texture:
                    path='textures/'+Path(texture).stem+'.png'
                    material['image'].save(OUT/path)
                mats[name]=dict(texture=texture,image=path,colour=material['colour'].tolist(),
                    library=(MAT if from_player else CAP).name)
            polygons.append((name,t.astype('<f4').tolist()))
        if label in old:
            owner=old[label]['owner']
        parts.append(dict(label=label,owner=owner,faces=polygons))
    assert len(set(r['label'] for r in parts))==len(parts)
    doc=dict(objects=parts,materials=mats,source=SHA,sources={str(f):sha(f) for f in (MAT,CAP)})
    (OUT/'geometry_03.json').write_text(json.dumps(doc))
    print(len(parts),len(mats),sum(len(group) for group in objects.values()))


if __name__=='__main__':
    prepare()
