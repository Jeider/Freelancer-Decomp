"""BHF20 04. Narrow sliding foreplanes, continuous shoulders and the LI socket layout."""
import numpy as np

import bh_freighter_bhf20 as first
import bh_freighter_bhf20_02 as hull
import bh_freighter_bhf20_03 as aft
from bh_freighter_bhf20_02 import (
    UP, AFT, RIGHT, LI, DRIVE, BH, CENTER, unit, octagon, paint, loft, link, recess,
    origins, objects, plots, sides,
)

OUT = first.OUT.with_name('bhf20_04')
TIP, BREAK = 7.12,6.10
TRAVEL = TIP-BREAK
RAKE = .69
plots.update({
    'cobalt': ('freighter1B',17,553,323,778,140),
    'cobalt_seam': ('freighter1B',10,292,389,794,150),
    'slit': (DRIVE,315,808,456,869,175),
    'dark': (DRIVE,10,558,321,779,156),
    'roundel': ('freighter1',59,346,193,480,182),
    'sea_seam': (BH,12,516,670,805,147),
})


def pocket(s,label):
    # Recess in the stationary cheek. Leave the leading edge and the deck continuous.
    key = ('Root',label+' foredeck')
    def ring(x,profile):
        return np.array([[s*x,y,z] for z,y in profile])
    inner = ring(1.76,[(.035,.316),(.28,.519),(2.6,.972),(4.65,1.173),(5.16,1.22),
                       (5.16,-.925),(4.83,-1.021),(.39,-.947),(.035,-.579)])
    outer = ring(3.54,[(.426,.32),(.613,.56),(2.61,.971),(4.69,1.184),(5.15,1.20),
                       (5.15,-.960),(4.83,-1.022),(.68,-.985),(.426,-.73)])
    mouth = ring(3.54,[(.565,.32),(.712,.48),(2.61,.894),(4.68,1.106),(4.88,1.031),
                       (4.88,-.741),(4.75,-.911),(.761,-.89),(.565,-.704)])
    back = mouth.copy()
    back[:,0] = s*2.345
    link(key,inner,outer,['pearl','glacier','ivory','porcelain','jade','edge','wing','edge','panel'])
    paint(key,inner,-s*RIGHT,'socket')
    for j in range(len(outer)):
        k = (j+1)%len(outer)
        paint(key,[outer[j],outer[k],mouth[k],mouth[j]],s*RIGHT,'panel',outer[k]-outer[j])
        paint(key,[mouth[j],mouth[k],back[k],back[j]],back.mean(0)-back[j],'joint',mouth[k]-mouth[j])
    paint(key,back,s*RIGHT,'dark',AFT)


def foreplane(s,label):
    # Only the panel forward of the transverse seam translates. No articulated supports.
    owner = label+'_wing_lod1'
    origins[owner] = [s*3.54,0.,4.86]
    key = (owner,label+' sliding foreplane')
    sections = []
    for x,z,h,mid,top,low,end in [
        (3.415,.625,.30,.814,1.036,-.83,4.835),
        (3.89,.868,.341,.817,1.055,-.827,4.835),
        (5.71,1.77,.412,.735,.866,-.663,4.835),
        (BREAK,1.976,.39,.69,.748,-.583,4.835),
        (6.98,2.447,.248,.466,.475,-.364,4.77),
        (TIP,2.707,.155,.361,.324,-.294,4.548)]:
        bend = max(2.61,z+.67)
        sections.append(np.array([[s*x,y,t] for y,t in [
            (h,z),(h+.102,z+.157),(mid,bend),(top,end-.153),(top-.103,end),
            (low+.11,end),(low,end-.155),(low,z+.186),(low+.108,z)]]))
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        tip = i>=3
        link(key,a,b,['pearl','','','tip','socket','edge','','edge',''],skip=(1,2,6,8))
        for j in (1,2,6):
            q = np.array([a[j],b[j],b[j+1],a[j+1]])
            n = UP if j!=6 else -UP
            if tip:
                paint(key,q,n,'tip',chart=np.column_stack(((s*q[:,0]-BREAK)*122+29,286+q[:,2]*97)))
            else:
                u = (4.86-q[:,2])*115+180
                v = (s*q[:,0]-3.4)*102+(523 if j!=6 else 15)
                paint(key,q,n,'wing',chart=np.column_stack((u,v)))
        q = np.array([a[0],b[0],b[8],a[8]])
        n = s*unit(np.cross(q[1]-q[0],q[2]-q[0]))
        if i==1:
            recess(key,q,n,'ivory','vanes',.195,.94,.71)
            hull.louvres(key,q,n)
        else:
            paint(key,q,n,'tip' if tip else 'pearl',q[1]-q[0])
    paint(key,sections[0],-s*RIGHT,'dark')
    end = sections[-1]
    recess(key,end[[1,3,6,7]],RIGHT*s,'tip','slate',.042,.90,.70)
    for ids in ([1,2,3],[3,4,5,6],[7,8,0,1]):
        paint(key,end[ids],RIGHT*s,'tip')


def shoulders(s,label,landing=False):
    key = ('Root',label+' swept shoulder')
    # A shallow taper under the fixed side scoop supports the rear edges of both positions.
    sections = []
    for z,inner,outer,h,t,low in [(4.88,1.92,6.09,1.168,.711,-.837),
            (5.46,1.92,5.84,1.19,.816,-.882),(7.72,1.92,5.225,1.23,1.064,-.917),
            (9.67,1.998,4.61,1.255,1.066,-1.007),(11.74,2.027,3.825,1.211,.687,-.787),
            (12.68,2.11,3.188,1.05,.44,-.414)]:
        w = outer-inner
        sections.append(np.array([[s*x,y,z] for x,y in [
            (inner,h),(inner+.35*w,h-.045),(outer-.22,t),(outer,t-.179),
            (outer,low+.25),(outer-.19,low+.058),(inner+.36*w,low),(inner,low+.011)]]))
    for a,b in zip(sections,sections[1:]):
        link(key,a,b,['ivory','glacier','panel','slate','jade','hull','pad','jade'])
    paint(key,sections[0],-AFT,'socket',RIGHT)
    paint(key,sections[-1],AFT,'edge',RIGHT)
    aft.shoulder_duct(s,label,'Root',landing)
    aft.outer_chine(s,label,fixed=True)
    # Shoulder line follows the rise of the canopy. Its back curves down into the engine web.
    key = ('Root',label+' intake ramp')
    rows = [(5.47,2.047,.30,1.066,1.205),(6.07,2.102,.337,.86,1.403),
            (7.12,2.212,.369,.76,1.555),(8.44,2.381,.39,.51,1.772),
            (10.08,2.69,.418,.32,2.29),(11.18,2.875,.438,.23,2.543),
            (11.57,2.929,.456,.23,2.55),(11.92,2.968,.454,.23,2.366),
            (12.49,2.879,.417,.23,1.497),(12.82,2.841,.399,.22,1.112)]
    rings = []
    for z,x,w,lo,hi in rows:
        t = min(.19,(hi-lo)*.49)
        rings.append(np.array([[s*(x+u),y,z] for u,y in [
            (-w+.102,hi),(w-.102,hi),(w-.036,hi-t*.23),(w,hi-t),
            (w-.046,lo),(-w+.04,lo),(-w,hi-t),(-w+.036,hi-t*.23)]]))
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,['porcelain','pearl','panel','joint','jade','jade','panel','pearl'],
             skip=(3,) if i in (3,4) else ())
        if i in (3,4):
            q = np.array([a[3],b[3],b[4],a[4]])
            recess(key,q,s*RIGHT,'edge','slit' if i==3 else 'slate',.092,.86,.62)
    paint(key,rings[0],-AFT,'pearl',RIGHT)
    paint(key,rings[-1],AFT,'hull',RIGHT)


def neck(belt=False):
    key = ('Root','Continuous dorsal fairing')
    # The roof has the same crown as the cockpit, with a shallower waist aft of the glass.
    rings = []
    for z,w,h,c,lo in [(7.61,1.311,2.737,.41,.42),(8.092,1.381,2.716,.433,-.05),
            (8.54,1.454,2.733,.466,-.26),(8.983,1.525,2.822,.503,-.52),
            (9.391,1.61,2.998,.532,-.705),(9.804,1.708,3.291,.567,-.868),
            (10.182,1.823,3.691,.616,-.971),(10.746,2.015,4.307,.698,-1.102),
            (11.111,2.16,4.608,.758,-1.157),(11.509,2.311,4.836,.899,-1.187),
            (11.923,2.443,4.962,.972,-1.209),(aft.START,2.50,5.016,.983,-1.22)]:
        pts = [(w-c,h),(w-.64*c,h-.055*c),(w-.327*c,h-.235*c),
               (w-.105*c,h-.568*c),(w,h-.96*c),(w,lo+.35),(w-.35,lo)]
        if belt and z==aft.START:
            pts[5:] = [(2.445,lo+.53),(2.445-.53,lo)]
        rings.append(np.array([[-x,y,z] for x,y in pts[:1]]+
                              [[x,y,z] for x,y in pts]+[[-x,y,z] for x,y in pts[:0:-1]]))
    # Carry the paint over the curved slope by distance along the spine.
    arc = 0.
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        rise = np.linalg.norm((b[0]+b[1]-a[0]-a[1])*.5)
        link(key,a,b,['pearl','ivory','porcelain','jade','jade','hull','edge',
                      'pad','edge','hull','jade','jade','porcelain','ivory'],skip=(0,5,9))
        q = np.array([a[0],a[1],b[1],b[0]])
        n = unit(np.cross(q[2]-q[1],q[1]-q[0]))
        if i==6:
            recess(key,q,n,'porcelain','latch',.111,.73,.75)
        elif belt and i>=7:
            length = np.array([arc,arc,arc+rise,arc+rise])-top_start
            uv = np.column_stack((q[:,0]*99+336,823+length*96))
            paint(key,q,n,'wing',chart=uv)
        else:
            uv = np.column_stack((q[:,0]*130+422,np.array([arc,arc,arc+rise,arc+rise])*130+308))
            paint(key,q,n,'wing',chart=uv)
        for s,j in [(-1,9),(1,5)]:
            q = np.array([a[j],b[j],b[j+1],a[j+1]])
            if belt and i>=8:
                left,right = sorted([q[[0,3]],q[[1,2]]],key=lambda pair:pair[0,2])
                top0,low0 = sorted(left,key=lambda v:-v[1])
                top1,low1 = sorted(right,key=lambda v:-v[1])
                cut0 = top0.copy()
                cut1 = top1.copy()
                cut0[1] = 3.84
                cut1[1] = 3.84
                strip = np.array([top0,top1,cut1,cut0])
                paint(key,strip,s*RIGHT,'edge',chart=belt_uv(strip))
                wall = np.array([cut0,cut1,low1,low0])
                uv = np.column_stack((wall[:,1]*103+145,(wall[:,2]-7.61)*99+528))
                paint(key,wall,s*RIGHT,'hull',chart=uv)
            elif i==5:
                recess(key,q,RIGHT*s,'edge','dark',.059,.71,.45)
            else:
                uv = np.column_stack((q[:,1]*103+145,(q[:,2]-7.61)*99+528))
                paint(key,q,s*RIGHT,'hull',chart=uv)
        arc += rise
        if i==6:
            top_start = arc
    paint(key,rings[0],-AFT,'panel',RIGHT)
    # Leave the inside wall clear of the closing cap.
    cap = rings[-1].copy()
    cap[:,:2] *= .99
    cap[:,2] -= .015
    for j in range(len(cap)):
        k = (j+1)%len(cap)
        paint(key,[rings[-1][j],rings[-1][k],cap[k],cap[j]],AFT,'socket',cap[k]-cap[j])
    paint(key,cap,AFT,'socket',RIGHT)


def belt_uv(q):
    return np.column_stack((20+(19.56-q[:,2])*116,995-(q[:,1]-3.84)*116))


def cargo_body(belt=False):
    key = ('Root','Cargo body')
    body = []
    for z,w,bottom,top,cut in [(aft.START,2.445,-1.22,aft.roof(aft.START),.53),
            (13.16,2.48,-1.21,aft.roof(13.16),.565),(15.64,2.46,-1.20,aft.roof(15.64),.545),
            (16.15,2.455,-1.19,aft.roof(16.15),.54),(17.43,2.42,-.97,aft.roof(17.43),.505),
            (aft.END,2.36,-.59,aft.roof(aft.END),.445),(18.99,2.32,-.44,4.94,.43),
            (19.27,2.14,-.27,4.34,.34)]:
        body.append(octagon(z,0,w,bottom,top,cut))
    for i,(a,b) in enumerate(zip(body,body[1:])):
        link(key,a,b,['ivory','jade','jade','hull','wing','hull','jade','jade'],skip=(0,2,6))
        if i>=5:
            paint(key,[a[0],b[0],b[1],a[1]],UP,'porcelain',RIGHT)
        for s,j in [(-1,6),(1,2)]:
            if i<5:
                q = np.array([a[1],b[1],b[1],a[1]])
                q[:,0] = s*np.array([1.51,1.51,b[1,0],a[1,0]])
                paint(key,q,UP,'joint')
            at,ab = sorted(a[j:j+2],key=lambda v:-v[1])
            bt,bb = sorted(b[j:j+2],key=lambda v:-v[1])
            # Angled ribs between the inset grilles and violet steel access covers.
            shear = [0,.16,.135,.138,.093,0,0,0]
            for k,(top,bottom) in enumerate([(None,3.84),(3.84,2.573),(2.573,.24),(.24,None)]):
                q = np.array([at,bt,bb,ab])
                if top is not None:
                    q[:2,1] = top
                if bottom is not None:
                    q[2:,1] = bottom
                if k==1:
                    q[2:,2] -= shear[i:i+2][::-1]
                if k==2:
                    q[:2,2] -= shear[i:i+2]
                if belt and k==1 and i>=5:
                    u = (q[:,2]-aft.END)*174+203
                    v = (3.84-q[:,1])*174+563
                    paint(key,q,s*RIGHT,'tip',chart=np.column_stack((u,v)))
                elif k==1 and i<=4:
                    border = ['panel','porcelain','edge','glacier','panel'][i]
                    well = ['dark','cobalt_seam','slit','slate','slot'][i]
                    depth = [.079,.149,.063,.137,.1][i]
                    n = unit(np.cross(q[1]-q[0],q[3]-q[0]))*s
                    recess(key,q,n,border,well,depth,.89 if i in (1,3) else .72,.83)
                else:
                    paint(key,q,s*RIGHT,('socket','flank','jade','hull')[k],AFT)
    aft.lining()
    if belt:
        return body[-1]
    aft.transom(body[-1])


def coaming_sections(s):
    rails = []
    # Tangent changes are spread over the sweep and across the roof's return.
    for z,h,w,y,inner in [
        (12.35,5.016,2.50,3.82,1.605),(12.98,5.08,2.532,3.782,1.63),
        (14.84,5.16,2.524,3.792,1.63),(15.41,5.187,2.514,3.82,1.63),
        (15.96,5.27,2.508,3.839,1.63),(17.89,5.385,2.493,3.892,1.63),
        (18.46,5.375,2.454,3.891,1.63),(18.79,5.319,2.435,3.865,1.49),
        (19.04,5.215,2.4,3.84,1.49),(19.26,5.034,2.362,3.83,1.49),
        (19.45,4.746,2.303,3.834,1.49),(19.557,4.379,2.226,3.844,1.49)]:
        c = w-inner
        r = min(.91,(h-y)*.83)
        rails.append(np.array([[s*u,v,z] for u,v in [
            (inner,h),(w-.64*c,h-.055*r),(w-.327*c,h-.235*r),
            (w-.105*c,h-.568*r),(w,h-.96*r),(w,y),(inner,y)]]))
    return rails


def crown():
    for s,label in sides:
        key = ('Root',label+' rolled coaming')
        rails = coaming_sections(s)
        for i,(a,b) in enumerate(zip(rails,rails[1:])):
            styles = ['ivory','porcelain','sea_seam','jade','edge','joint','joint']
            if i in (2,3,6,7):
                styles[1:4] = ['panel','cobalt','cobalt_seam']
            if i in (1,4):
                link(key,a,b,styles,skip=(3,))
                q = np.array([a[3],b[3],b[4],a[4]])
                recess(key,q,s*RIGHT+.28*UP,'panel','slit' if i==1 else 'inlet',.079,.8,.67)
            else:
                link(key,a,b,styles)
        paint(key,rails[0],-AFT,'jade',UP)
        paint(key,rails[-1],AFT,'edge',RIGHT)
    key = ('Root','Stern eyebrow')
    loft(key,[(18.47,0,1.657,4.67,5.27,.086),(18.782,0,1.67,4.54,5.252,.102),
              (19.035,0,1.68,4.18,5.154,.114),(19.264,0,1.682,4.111,4.97,.115),
              (19.448,0,1.666,4.07,4.70,.088),(19.545,0,1.632,4.063,4.373,.062)],
         ['porcelain','ivory','hull','hull','joint','joint','hull','panel'],back='edge')


def stations():
    # The six active locations on the LI freighter. Only layout markers for review.
    sockets = []
    def seat(name,center,normal,radius,depth):
        key = ('Root',name+' seat')
        center = np.array(center)
        across = RIGHT if normal[0]==0 else UP
        local = octagon(0,0,radius,-radius,radius,radius*.58)[:,:2]
        rim = local[:,:1]*across + local[:,1:]*AFT
        foot = center+rim*1.25-depth*normal
        shoulder = center+rim*1.08-.102*normal
        top = center+rim
        link(key,foot,shoulder,'edge')
        link(key,shoulder,top,'panel')
        paint(key,foot,-normal,'joint',across)
        paint(key,top,normal,'roundel',chart=local*66/radius+[126,413])
        x,y,_ = normal
        orientation = [y,x,0,-x,y,0,0,0,1]
        sockets.append(dict(owner='Root',name=name,values=dict(Position=(center-CENTER).tolist(),
                            Orientation=orientation)))

    seat('HpWeapon01',[0,-1.12,2.7],-UP,.40,.48)
    seat('HpTurret01',[0,5.16,11.739],UP,.474,.58)
    for i,(s,label) in enumerate(sides,2):
        seat('HpWeapon0'+str(i),[s*1.946,1.406,4.35],UP,.345,.31)
        seat('HpTurret0'+str(i),[s*4.97,0.,11.33],s*RIGHT,.445,.876)
    return sockets


def soften():
    # Angle-weight only shallow changes in slope. Keep the edges of openings hard.
    limit = np.cos(np.radians(48))
    for (owner,label),faces in objects.items():
        if label in ('LI glazing','LI window frame','Cargo bay','Roof hatch') or label.endswith(' seat'):
            continue
        tris = np.array([t for m,t in faces])
        pos = tris[:,:,:3]
        a = np.roll(pos,1,axis=1)-pos
        b = np.roll(pos,-1,axis=1)-pos
        angle = np.arctan2(np.linalg.norm(np.cross(a,b),axis=2),(a*b).sum(axis=2))
        corners = {}
        for i,tri in enumerate(pos.round(5)):
            for j,p in enumerate(tri):
                corners.setdefault(tuple(p),[]).append((i,j))
        for group in corners.values():
            i,j = np.array(group).T
            ns = tris[i,j,3:6]
            blended = (ns @ ns.T > limit) @ (ns*angle[i,j,None])
            blended /= np.linalg.norm(blended,axis=1)[:,None]
            for (index,corner),normal in zip(group,blended):
                faces[index][1][corner,3:6] = normal


def build():
    hull.cockpit([0.,-.07,.79],rake=RAKE)
    origins['glass_lod1'] = [0,1.03,3.22]
    hull.bow(folding=True,center_only=True)
    neck()
    cargo_body()
    crown()
    aft.hatches(hinges=False)
    for s,label in sides:
        pocket(s,label)
        foreplane(s,label)
        shoulders(s,label)
        aft.drive_fairing(s,label,plates=False)
    hull.engines(faired=True)
    sockets = stations()
    soften()
    total = sum(map(len,objects.values()))
    print('Triangles',total)
    assert total<=8000
    hull.write_study(OUT,'04',first.LIBRARY,translation=[0,-1.255,15.51],
                     sockets=sockets,motion=dict(travel=TRAVEL,rake=RAKE))


if __name__=='__main__':
    build()
