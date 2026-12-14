"""BHF20, working study 03. Positions use the side drawing's nose-to-nozzle stations."""
import numpy as np

import bh_freighter_bhf20 as first
import bh_freighter_bhf20_02 as previous
from bh_freighter_bhf20_02 import (
    UP, AFT, RIGHT, LI, DRIVE, BH, unit, octagon, round_ring, paint, loft, link, recess,
    origins, objects, plots, sides,
)

OUT = first.OUT.with_name('bhf20_03')
plots.update({
    'tip': ('freighter1B',18,550,338,778,112),
    # Keep one continuous chart per panel, including both halves of a swept quad.
    'wing_hull': ('freighter1B',18,290,380,790,146),
    'wing_socket': ('freighter1B',21,552,318,779,151),
    'wing_jade': ('freighter1B',456,410,980,694,156),
    'wing_edge': ('freighter1B',15,886,970,944,180),
    'wing_stripe': ('freighter1B',250,801,651,875,160),
    'glacier': (LI,186,547,661,798,136),
    'smoke': (BH,276,518,658,801,155),
    'flank': (BH,13,531,621,794,128),
    'porcelain': ('freighter1',21,552,318,779,162),
    'slash': ('freighter1',10,292,389,794,154),
    'silver': ('freighter1',236,804,657,876,178),
    'indigo': ('freighter1',397,353,1013,716,181),
    'inlet': (DRIVE,684,808,919,869,218),
    'hatch': (LI,182,302,685,500,162),
    'beacon': (LI,831,99,866,134,92),
})

# The roof falls towards the cockpit. Both hinge pins lie in the roof plane.
SLOPE = .044
START, END = 12.35, 18.46
AXIS = 1.41


def roof(z):
    return 4.77+(z-12)*SLOPE


def spine():
    # The shoulder accelerates into the steep windshield, then flattens under the visor.
    key = ('Root','Swans neck')
    rows = [(7.21,1.30,.42,2.77,.25),(8.64,1.41,-.32,2.61,.26),
            (9.89,1.60,-.81,3.015,.27),(10.88,1.81,-1.07,4.145,.30),
            (11.48,2.13,-1.17,4.66,.35),(12.04,2.35,-1.22,roof(12.04),.48),
            (START,2.445,-1.22,roof(START),.53)]
    rings = [octagon(z,0,w,low,high,c) for z,w,low,high,c in rows]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,['ivory','porcelain','jade','edge','pad','edge','jade','porcelain'],
             skip=(0,2,6))
        for s,j in [(-1,6),(1,2)]:
            q = np.array([a[j],b[j],b[j+1],a[j+1]])
            if i==1:
                recess(key,q,s*RIGHT,'jade','drive',.08,.72,.56)
            else:
                paint(key,q,s*RIGHT,'hull',UP)
        q = np.array([a[0],a[1],b[1],b[0]])
        n = unit(np.cross(q[2]-q[1],q[1]-q[0]))
        if i==2:
            recess(key,q,n,'porcelain','latch',.205,.74,.87)
        elif i==3:
            recess(key,q,n,'ivory','slash',.052,.41,.69)
        else:
            paint(key,q,n,['panel','porcelain','','','glacier','porcelain'][i],RIGHT)
    paint(key,rings[0],-AFT,'panel',RIGHT)
    for s,label in sides:
        key = ('Root',label+' flying buttress')
        # A long return under the lip, swept aft to a narrow foot beside the engine.
        rows = [(8.58,1.27,1.50,2.76,1.92),(9.91,1.42,1.83,3.12,2.30),
                (10.91,1.56,2.06,4.235,3.42),(11.49,1.60,2.33,4.78,3.92),
                (12.02,1.49,2.49,4.995,3.87),(START,1.51,2.50,5.01,3.84)]
        ribs = []
        for z,inner,x,h,y in rows:
            w = x-inner
            ribs.append(np.array([[s*u,v,z] for u,v in [
                (inner,h),(inner+.50*w,h),(inner+.78*w,h-.18),(x,h-.52),
                (x,y),(inner,y)]]))
        for a,b in zip(ribs,ribs[1:]):
            link(key,a,b,['ivory','porcelain','smoke','jade','joint','joint'])
        paint(key,ribs[0],-AFT,'porcelain',RIGHT)
        paint(key,ribs[-1],AFT,'edge',RIGHT)
        # Recessed material in the valley between this rail and the cockpit.
        loft(key,[(8.55,s*1.41,.10,.55,2.43,.05),(10.12,s*1.67,.24,.14,2.76,.10),
                  (11.35,s*1.95,.38,-.55,3.94,.16),(12.35,s*2.15,.33,-.65,4.15,.14)],
             ['joint','edge','jade','panel','hull','panel','jade','edge'],front='jade')
    return rings[-1]


def hold():
    start = spine()
    key = ('Root','Flared cargo body')
    body = [start]
    for z,w,bottom,top,cut in [(13.16,2.48,-1.21,roof(13.16),.565),
            (15.64,2.46,-1.20,roof(15.64),.545),(16.15,2.455,-1.19,roof(16.15),.54),
            (17.43,2.42,-.97,roof(17.43),.505),(END,2.36,-.59,roof(END),.445),
            (18.99,2.32,-.44,4.94,.43),(19.27,2.14,-.27,4.34,.34)]:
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
            # Follow an actual crease all the way around the aft haunch, including the keel.
            for k,(top,bottom) in enumerate([(None,3.88),(3.88,2.1),(2.1,.24),(.24,None)]):
                q = np.array([at,bt,bb,ab])
                if top is not None:
                    q[:2,1] = top
                if bottom is not None:
                    q[2:,1] = bottom
                if k==1 and i in (0,2,4):
                    recess(key,q,s*RIGHT,'edge','smoke' if i!=2 else 'socket',.061,.78,.95)
                elif k==1 and i==1:
                    # Side panel drawn in one piece, with the inset access socket set into it.
                    recess(key,q,s*RIGHT,'jade','flank',.034,.94,.935)
                else:
                    paint(key,q,s*RIGHT,('socket','flank','jade','hull')[k],AFT)
    lining()
    return body[-1]


def lining():
    # Interior, with a matching rise and a lifted aft floor to clear the fairing.
    key = ('Root','Cargo bay')
    section = []
    for z,y in [(START,-.78),(16.66,-.78),(END,-.24)]:
        ring = octagon(z,0,1.51,y,roof(z),.18)
        ring[:2,0] = [-1.51,1.51]
        section.append(ring)
    for ring,n in [(section[0],AFT),(section[-1],-AFT)]:
        paint(key,ring[[0,1,3,4,5,6]],n,'bay',RIGHT)
    for a,b in zip(section,section[1:]):
        for i in range(1,8):
            j = (i+1)%8
            q = np.array([a[i],b[i],b[j],a[j]])
            inward = (a.mean(0)+b.mean(0))/2-q.mean(0)
            paint(key,q,inward,'floor' if i in (1,4,7) else 'bay',AFT)
    for s,label in sides:
        for z in [12.94,15.53,17.69]:
            loft(key,[(t,s*1.468,.137,-.5 if z<17 else -.065,roof(t)-.44,.095)
                      for t in (z-.108,z+.108)],
                 ['bay','bay','floor','bay','bay','bay','floor','bay'],front='bay',back='bay')


def roof_returns():
    for s,label in sides:
        key = ('Root',label+' stepped canopy rail')
        rails = []
        # z, height above the roof, outer shoulder radius, lower lip, inboard edge
        for z,r,w,y,inner in [
            (START,.225,2.50,3.84,1.51),(12.48,.21,2.51,3.81,1.63),
            (12.78,.21,2.535,3.81,1.63),(12.93,.305,2.545,3.83,1.63),
            (14.91,.305,2.53,3.95,1.63),(15.04,.24,2.525,3.955,1.63),
            (15.66,.24,2.514,3.98,1.63),(15.90,.395,2.515,4.0,1.63),
            (17.96,.395,2.48,4.08,1.63),(END,.38,2.47,4.11,1.63),
            (18.71,.335,2.46,4.08,1.49),(18.87,.195,2.45,4.05,1.49),
            (19.16,.145,2.41,3.98,1.49),(19.56,-.63,2.26,3.84,1.49)]:
            high = roof(z)+r
            rails.append(np.array([[s*u,v,z] for u,v in [
                (inner,high),(inner+.43*(w-inner),high),(w-.30,high-.225),(w,high-.515),
                (w,y),(inner,y)]]))
        for i,(a,b) in enumerate(zip(rails,rails[1:])):
            styles = ['porcelain','ivory','smoke','jade','joint','joint']
            if i in (0,1,6,9,10,11,12):
                styles[0] = 'slate' if i in (1,6,11) else 'pearl'
            link(key,a,b,styles,skip=(2,3) if i in (3,7) else ())
            if i in (3,7):
                q = [a[2],b[2],b[3],a[3]]
                recess(key,q,s*RIGHT+UP,'edge','slot' if i==3 else 'inlet',.072,.70,.67)
                paint(key,[a[3],b[3],b[4],a[4]],s*RIGHT,'flank',AFT)
        paint(key,rails[0],-AFT,'jade',UP)
        paint(key,rails[-1],AFT,'edge',RIGHT)
        # Exposed pivot saddles bookend the rotating sections of the hinge.
        for z0,z1 in [(12.413,12.644),(15.236,15.544),(18.116,18.38)]:
            loft(key,[(t,s*1.599,.109,roof(t)+.045,roof(t)+.161,.031)
                      for t in (z0,z1)],'edge',front='jade')
    key = ('Root','Cantilevered stern visor')
    loft(key,[(18.47,0,1.665,4.68,5.245,.085),(18.74,0,1.674,4.60,5.265,.08),
              (19.18,0,1.70,4.16,5.18,.11),(19.53,0,1.65,4.09,4.52,.07)],
         ['porcelain','panel','hull','hull','joint','joint','hull','panel'],back='edge')


def hatches(hinges=True):
    del origins['baydoor_lod1']
    mid = (START+END)/2
    for i,(s,label) in enumerate(sides,1):
        owner = 'baydoor0'+str(i)+'_lod1'
        origins[owner] = [s*AXIS,roof(mid)+.065,mid]
        key = (owner,'Roof hatch')
        # Flush split seam, flared outer knuckle and a bevel on the hold side.
        rings = []
        for z in [12.38,12.715,13.07,15.20,15.60,17.90,18.43]:
            rings.append(np.array([[s*x,roof(z)+h,z] for x,h in [
                (.064,.132),(1.267,.132),(1.455,.081),(1.455,.014),
                (1.29,-.082),(.118,-.082),(.013,.012),(.013,.092)]]))
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            link(key,a,b,['ivory','pearl','joint','joint','bay','bay','joint','panel'],skip=(0,))
            q = np.array([a[0],b[0],b[1],a[1]])
            if i in (2,4):
                recess(key,q,UP-SLOPE*AFT,'glacier','ivory' if i==2 else 'hatch',.063,.927,.88)
            elif i in (1,5):
                recess(key,q,UP-SLOPE*AFT,'panel','inlet',.058,.64,.78)
            else:
                paint(key,q,UP,'pearl' if i==0 else 'slate',RIGHT)
        paint(key,rings[0],-AFT,'panel',RIGHT)
        paint(key,rings[-1],AFT,'panel',RIGHT)
        if not hinges:
            continue
        for z0,z1 in [(12.65,13.38),(14.72,15.23),(15.55,16.04),(17.40,18.11)]:
            a,b = [round_ring(s*AXIS,roof(z)+.065,z,.101,8) for z in [z0,z1]]
            link(key,a,b,'joint')
            paint(key,a,-AFT,'slate',RIGHT)
            paint(key,b,AFT,'slate',RIGHT)


def transom(last):
    key = ('Root','Stepped stern')
    # The upper surround covers the inset back wall and overhangs its shadow line.
    outer = octagon(19.34,0,1.90,-.23,4.21,.22)
    inner = octagon(19.10,0,1.72,-.16,4.035,.18)
    for i in range(8):
        j = (i+1)%8
        paint(key,[last[i],last[j],outer[j],outer[i]],AFT,'hull' if i%2==0 else 'jade')
        paint(key,[outer[i],outer[j],inner[j],inner[i]],AFT,'joint')
    paint(key,inner,AFT,'smoke',UP)
    for s,label in sides:
        loft(key,[(19.08,1.345*s,.358,-.20,4.14,.11),(19.26,1.345*s,.291,-.14,4.06,.08)],
             'edge',back='jade')
    loft(key,[(19.07,0,.96,1.08,4.1,.08),(19.25,0,.88,1.15,4.06,.065)],
         'joint',back='flank')
    loft(key,[(19.24,0,.64,1.57,2.08,.04),(19.31,0,.60,1.60,2.05,.03)],
         'joint',back='silver')
    loft(key,[(19.04,0,1.19,-.45,1.35,.31),(19.44,0,1.12,-.38,1.25,.28)],
         'porcelain',back='ivory')
    loft(key,[(19.42,0,.87,-.395,.96,.16),(19.52,0,.8,-.35,.87,.15)],
         'joint',back='edge')
    loft(key,[(19.50,0,.56,-.24,.70,.085),(19.56,0,.53,-.2,.64,.07)],
         'depth',back='drive')
    for y in (-.063,.133,.329,.525):
        loft(key,[(19.55,0,.45,y-.074,y+.074,.02),(19.61,0,.44,y-.068,y+.068,.019)],
             'depth',back='slot')


def folding_shoulder(s,label):
    owner = label+'_wing_lod1'
    x,y = s*3.44,-1.177
    origins[owner] = [x,y,5.86]
    shoulder_duct(s,label,owner)
    hinge(s,label,owner,x,y)


def shoulder_duct(s,label,owner,landing=False):
    key = (owner,label+' chine duct')
    rows = [(6.13,s*4.85,.45,-.35,1.08,.14),(7.22,s*4.46,.86,-.91,1.18,.19),
            (8.82,s*4.35,.86,-1.08,1.3,.24),(10.67,s*4.18,.69,-1.09,1.24,.23),
            (11.52,s*3.97,.48,-.88,1.06,.17),(12.18,s*3.82,.33,-.41,.84,.13)]
    rings = [octagon(*row) for row in rows]
    outer = 2 if s==1 else 6
    if landing:
        rings[3][:,2] -= .085
        rings[4][:,2] += .11
    for ring in rings:
        ring[:,2] += (ring[:,1]-.3)*.255
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,['ivory','pearl','jade','edge','pad','edge','jade','pearl'],skip=(0,outer))
        q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
        if i==2:
            recess(key,q,s*RIGHT,'pearl','slot',.22,.81,.82)
        elif i==3 and landing:
            pad = np.array([[s*4.68,y,z] for y,z in
                            [(.321,10.711),(.321,11.349),(-.321,11.349),(-.321,10.711)]])
            if s<0:
                pad = pad[[3,2,1,0]]
            for j in range(4):
                k = (j+1)%4
                paint(key,[q[j],q[k],pad[k],pad[j]],s*RIGHT,'socket',q[k]-q[j])
            paint(key,pad,RIGHT*s,'edge')
        elif i==3:
            recess(key,q,s*RIGHT,'edge','inlet',.097,.53,.58)
        else:
            paint(key,q,RIGHT*s,'hull' if i!=1 else 'glacier',q[1]-q[0])
        q = [a[0],b[0],b[1],a[1]]
        if i==2:
            recess(key,q,UP,'ivory','latch',.052,.74,.72)
        else:
            paint(key,q,UP,'pearl' if i%2 else 'hull')
    paint(key,rings[0],-AFT,'jade')
    paint(key,rings[-1],AFT,'panel')


def hinge(s,label,owner,x,y):
    # The moving knuckles travel .72 aft along the fixed pin, with room between saddles.
    key = ('Root',label+' slide pin')
    a,b = [round_ring(x,y,z,.063,8) for z in (.85,9.83)]
    link(key,a,b,'drive')
    paint(key,a,-AFT,'joint',RIGHT)
    paint(key,b,AFT,'joint',RIGHT)
    for z0,z1 in [(.79,1.26),(3.22,3.69),(6.86,7.36),(9.46,9.90)]:
        loft(key,[(z,s*3.222,.217,-1.302,-.80,.081) for z in (z0,z1)],
             ['joint','panel','panel','jade','jade','edge','joint','joint'],front='jade')
    key = (owner,label+' travelling hinge')
    for z0,z1 in [(1.31,2.44),(7.43,8.68)]:
        for r in (.131,.083):
            a,b = [round_ring(x,y,z,r,8) for z in (z0,z1)]
            if r>.1:
                link(key,a,b,'edge')
                front,rear = a,b
            else:
                for j in range(8):
                    k = (j+1)%8
                    paint(key,[a[j],a[k],b[k],b[j]],a.mean(0)-a[j],'joint')
                    paint(key,[front[j],front[k],a[k],a[j]],-AFT,'pearl',RIGHT)
                    paint(key,[rear[j],rear[k],b[k],b[j]],AFT,'pearl',RIGHT)
        loft(key,[(z,s*3.725,.207,-1.25,-.71,.062) for z in (z0+.05,z1-.05)],
             'edge',front='jade')


def outer_chine(s,label,fixed=False):
    owner = 'Root' if fixed else label+'_wing_lod1'
    key = (owner,label+' swept cutwater')
    # Leaning front and trailing faces. The long undercut dies into the side intake.
    sections = []
    front = (5.11,5.63,.47,.77,-.49) if fixed else (4.49,5.90,.43,.70,-.47)
    for z,x,w,top,low in [front,(5.49,5.55,.65,.90,-.59),
                          (7.95,5.00,.58,1.23,-.88),(8.50,4.88,.42,1.28,-.92)]:
        ring = octagon(z,s*x,w,low,top,.122)
        ring[:,2] += .23*ring[:,1]
        sections.append(ring)
    outer = 2 if s==1 else 6
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        link(key,a,b,['ivory','panel','edge','jade','panel','jade','edge','panel'],skip=(outer,))
        q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
        if i==1:
            recess(key,q,s*RIGHT+.26*AFT,'ivory','slate',.139,.91,.85)
        else:
            paint(key,q,s*RIGHT,'pearl',q[1]-q[0])
    paint(key,sections[0],-AFT,'pearl')
    paint(key,sections[-1],AFT,'socket')


def drive_fairing(s,label,plates=True):
    key = ('Root',label+' inlet web')
    # The collar blends into the inner bottom corner, leaving the vanes exposed.
    loft(key,[(12.84,s*3.03,.30,-.24,.86,.075),(13.23,s*3.28,.395,-.32,1.08,.12),
              (13.81,s*3.38,.432,-.29,1.17,.105),(14.24,s*3.4,.375,-.26,1.23,.1)],
         ['drive','socket','joint','joint','edge','joint','joint','socket'],front='jade')
    # The keel under each pod has a short raised shoe with an arched leading edge.
    key = ('Root',label+' keel shoe')
    loft(key,[(14.79,s*3.91,.356,-.69,-.32,.081),(15.52,s*3.86,.42,-1.255,-.38,.135),
              (16.71,s*3.86,.41,-1.24,-.36,.135),(17.12,s*3.85,.335,-.72,-.34,.09)],
         ['drive','edge','jade','panel','slate','panel','jade','edge'],front='jade')
    key = ('Root',label+' rising engine strake')
    loft(key,[(12.83,s*2.83,.24,1.42,1.85,.072),(13.56,s*2.9,.295,1.87,2.52,.092),
              (14.80,s*2.98,.33,1.98,2.54,.103),(16.12,s*3.12,.34,1.89,2.685,.088),
              (17.02,s*3.07,.27,1.75,2.67,.102),(17.46,s*3.04,.23,1.22,2.04,.064)],
         ['indigo','panel','drive','edge','jade','edge','drive','panel'],front='slate')
    if not plates:
        return
    for z in (13.51,16.35):
        x = 2.505 if z<15 else 2.48
        plate = np.array([[s*(x+.035),2.71,z],[s*(x+.035),2.71,z+.84],
                          [s*(x+.035),3.08,z+.84],[s*(x+.035),3.08,z]])
        base = plate-[s*.139,0,0]
        link(key,base,plate,'joint')
        recess(key,plate,s*RIGHT,'porcelain','silver' if z<15 else 'inlet',.027,.87,.72)


def maintenance(s,label):
    # Access marks on the same staggered lines as the front and plan drawings.
    wing = label+'_wing_lod1'
    for parent,x,y,z,dx,dz,w,h,style in [
            ('Root',2.63,.634,1.08,.006,.178,.207,.28,'beacon'),
            (wing,3.98,.91,2.44,-.088,.151,.30,.156,'beacon'),
            (wing,4.15,1.089,4.78,-.15,0,.172,.181,'beacon'),
            ('Root',2.85,2.51,10.94,0,.25,.193,.385,'silver')]:
        key = (parent,label+' service keys')
        q = np.array([[s*(x+u),y+dx*u+dz*v+.064,z+v] for u,v in [(-w,-h),(w,-h),(w,h),(-w,h)]])
        outer = q+(q-q.mean(0))*.14-.123*UP
        link(key,outer,q,'panel')
        recess(key,q,UP,'slate',style,.023,.8,.72)


def build():
    previous.cockpit([0.,-.07,.79])
    origins['glass_lod1'] = [0,1.03,3.91]
    previous.bow(folding=True)
    transom(hold())
    roof_returns()
    hatches()
    for s,label in sides:
        folding_shoulder(s,label)
        outer_chine(s,label)
        drive_fairing(s,label)
        maintenance(s,label)
    previous.engines(faired=True)
    for k,tris in objects.items():
        print(k,len(tris))
    assert sum(map(len,objects.values()))<=8000
    previous.write_study(OUT,'03',first.LIBRARY,translation=[0,-1.255,15.51])


if __name__=='__main__':
    build()
