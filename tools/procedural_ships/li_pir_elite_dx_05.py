"""DX37/38 revision 05. Swept engine lips, raised wing saddles and a free trailing edge."""
from collections import Counter
import math
import numpy as np

from li_pir_elite_dx import (OUT as FIRST, DOORS, TAIL, X,Y,Z, FRONT,BACK,
    HINGE,DECK,groups,paint,band,read_controls,save)
from li_pir_elite_dx_04 import (BODY,WING,TAIL_SKIN,UPPER,LOWER,panel,mapped,strip,
    cockpit,collar,side,upper_root,roof_ribs,relief,reflect)

OUT=FIRST.parent/'dx37_dx38_05'
paint.update({
    'cobalt':('liberty1_256B',476,672,85),
    'slate':('elite_256LB',490,643,95),
    'rivet':('liberty1_256LB',515,670,96),
    'silver':('elite_256',399,911,102),
    'core':('elite_256',132,454,71),
    'dusk':('freighter1B',164,653,84),
    'jet':('freighter1D',862,582,77),
    'fan':('engine_grill01',512,512,450),
})


def foredeck(key,p):
    # The long axis of the hatch uses the stepped silver panel on the
    # Defender. Both leaves have matching longitudinal seams.
    mapped(key,p,'elite_256LB',[[102+122*(z-FRONT),867+127*x] for x,y,z in p])


def deck(a,b,opening=False):
    if not opening:
        p=[a[0],b[0],b[1],a[1]]
        mapped(BODY,p,'liberty1_256LB',[[736+120*(z+2),354+120*x] for x,y,z in p])
    for i,role in [(1,'core'),(2,'rivet'),(3,'rim')]:
        p=[a[i],b[i],b[i+1],a[i+1]]
        panel(BODY,p,role)


def bay():
    # The five walls and their rim are part of the same skin as the deck.
    bottom=-.433
    xf=HINGE
    a,b=FRONT,BACK
    pts=[[0,DECK,a],[xf,DECK,a],[xf,DECK,b],[0,DECK,b]]
    floor=[[x,bottom,z] for x,y,z in pts]
    for i in range(3):
        panel(('Root','Bay walls'),[pts[i],floor[i],floor[i+1],pts[i+1]],'hold')
    panel(('Root','Bay walls'),[floor[0],floor[3],floor[2],floor[1]],'liner')
    key=DOORS[1],'Bay hatch'
    y=DECK
    lid=np.array([[.005,y,a+.007],[.005,y,b-.007],[xf-.008,y,b-.007],[xf-.008,y,a+.007]])
    foredeck(key,lid)
    inner=lid-.062*Y
    band(key,lid,inner,'shadow')
    panel(key,inner[::-1],'liner')


def distance(x):
    return ((min(x,7.237)-1.44)*math.hypot(1,.43)
            +max(0,x-7.237)*math.hypot(1,.58))


def border(a,b,z,slope):
    # Intersect a physical edge with a line in the deployed UV layout.
    first=a[2]-z-slope*distance(a[0])
    last=b[2]-z-slope*distance(b[0])
    assert first<0<last
    return a+(b-a)*first/(first-last)


WING_BREAK=2.5-.34*distance(1.857)


def cuts(a,b):
    return [a,border(a,b,WING_BREAK,.34),border(a,b,4.03,.132),b]


def top_skin(key,a,b):
    # Three coordinated fields on the flight pose. The print runs through
    # the slider joints without starting over at each stepped edge.
    for i,material in enumerate(['elite_256LB','liberty1_256LB','elite_256LB']):
        p=[a[i],a[i+1],b[i+1],b[i]]
        uv=[]
        for x,y,z in p:
            span=distance(x)
            if i==0:
                u=128+88*(.854*span+.521*(z+1.178))
                v=596+88*(.854*(z+1.178)-.521*span)
            elif i==1:
                u=138+103*(.947*span+.322*(z-WING_BREAK))
                v=592+103*(.947*(z-WING_BREAK)-.322*span)
            else:
                h=6.441-.157*span-z
                u=106+107*span+16.8*(z-4)
                v=547+107*h
            uv.append([u,v])
        mapped(key,p,material,uv)


def underside(key,p):
    uv=[]
    for x,y,z in p:
        span=distance(x)
        u=76+84*(.759*span+.651*(z+1.178))
        v=545+82*(.759*(z+1.178)-.651*span)
        uv.append([u,v])
    mapped(key,p,'elite_256LB',uv)


def edge_trim(key,top,f,r):
    # Bevel only the exposed edge. No telescoping sleeves.
    panel(key,[top[0],top[1],f],'silver')
    panel(key,[top[1],top[2],r,f],'silver')
    panel(key,[top[2],top[3],r],'silver')


def fixed_wing():
    top=[upper_root(x,z) for x,z in [(1.44,-1.178),(1.857,2.50),(2.382,6.265)]]
    bottom=[p+[-.128,-.561,.024] for p in top]
    f=upper_root(3.247,.245)
    r=upper_root(3.455,6.001)
    g=f+[-.082,-.582,.039]
    t=r+[-.082,-.582,-.044]
    s=f+.04*(top[0]-f)
    u=r+.068*(top[2]-r)
    f=f-.039*Y
    r=r-.039*Y
    joint=border(top[1],top[2],4.03,.132)
    outer=cuts(s,u)
    top_skin(WING,[top[0],top[1],joint,top[2]],outer)
    edge_trim(WING,outer,f,r)
    underside(WING,[bottom[0],g,t,bottom[1]])
    underside(WING,[bottom[1],t,bottom[2]])
    panel(WING,[top[0],s,g,bottom[0]],'dusk')
    panel(WING,[s,f,g],'dusk')
    panel(WING,[top[2],bottom[2],t,u],'body')
    panel(WING,[u,t,r],'body')
    panel(WING,[f,r,t,g],'shadow')
    return top,bottom,joint


def moving_wings():
    for idx,rows,half in [
        (2,[(3.059,.282,5.975),(4.928,1.902,5.769)],.201),
        (3,[(4.707,1.913,5.721),(7.237,4.158,5.316),(7.695,4.496,5.547)],.111)]:
        key=f'Li_star_wing{idx}_lod1','Sliding panel'
        sections=[]
        for x,lead,trail in rows:
            y=-.727-.43*(x-1.44)+max(0,x-7.237)*1.01
            sections.append(np.array([[x,y+half,lead],[x,y+half,trail],
                       [x-.055,y-half,trail-.039],[x-.055,y-half,lead+.017]]))
        a=sections[0]
        inner=cuts(a[0],a[1])
        edge_trim(key,inner[::-1],a[2],a[3])
        for a,b in zip(sections,sections[1:]):
            if b is sections[-1]:
                f=b[0]+(a[0]-b[0])*.067/(b[0,0]-a[0,0])
                t=b[1]+(a[1]-b[1])*.067/(b[1,0]-a[1,0])
                b[:2]-=.034*Y
                outer=cuts(f,t)
                edge_trim(key,outer,b[0],b[1])
                panel(key,[a[3],a[0],f,b[3]],'dusk')
                panel(key,[f,b[0],b[3]],'dusk')
                panel(key,[a[1],a[2],b[2],t],'body')
                panel(key,[t,b[2],b[1]],'body')
            else:
                outer=cuts(b[0],b[1])
                panel(key,[a[3],a[0],b[0],b[3]],'dusk')
                panel(key,[a[1],a[2],b[2],b[1]],'body')
            top_skin(key,inner,outer)
            underside(key,[a[2],a[3],b[3],b[2]])
            inner=outer
        panel(key,sections[-1],'rim')


def intake(neck,a):
    # The inlet replaces a patch of the shoulder itself. Its lips wrap
    # onto the two steps behind the glass and dive into a dark throat.
    border=np.array([neck[2],neck[1],a[4],a[5]])
    lip=np.array([[1.166,-.077,-2.631],[.916,.731,-2.853],
                  [1.124,.69,-2.197],[1.351,-.084,-2.254]])
    mouth=lip+.14*(lip.mean(0)-lip)-.053*X
    inner=mouth+.085*(mouth.mean(0)-mouth)-.171*X+.078*Z
    for ring,next_ring,roles in [(border,lip,['slate','silver','rivet','body']),
                                (lip,mouth,['body','rim','shadow','step']),
                                (mouth,inner,['core','jet','core','jet'])]:
        for i in range(4):
            j=(i+1)%4
            panel(BODY,[ring[i],ring[j],next_ring[j],next_ring[i]],roles[i])
    panel(BODY,inner,'fan')


def insignia(a,b,c,d):
    # The eagle is printed straight onto the port and starboard side
    # panels. Cut the surround to its outline on the Defender sheet.
    frame=[a[4],b[4],c[4],d,c[5],b[5],a[5]]
    field=[side(-1.831,.771),side(-.575,1.076),side(2.361,1.132),
           side(3.043,.121),side(2.362,-.005),side(-.48,-.039),side(-1.67,-.05)]
    for i,role in enumerate(['body','core','blue','body','rim','rim','cobalt']):
        j=(i+1)%7
        panel(BODY,[frame[i],frame[j],field[j],field[i]],role)
    top=[side(-1.677,.733),side(-.56,1.01),side(2.202,1.067),
         side(2.9,.158),side(2.327,.055),side(-.48,.024),side(-1.589,.025)]
    # The complete fan on elite_256 is reflected at its centre line.
    # Split the paint here as well as the frame to avoid a T junction.
    centre=.602
    def split(a,b):
        return a+(b-a)*((centre-a[2])/(b[2]-a[2]))
    left=split(top[1],top[2])
    right=split(top[5],top[4])
    for i in range(7):
        j=(i+1)%7
        role='rim' if i<3 else 'shadow'
        if i==1 or i==4:
            mid=left if i==1 else right
            panel(BODY,[field[i],field[j],mid],role)
            panel(BODY,[field[j],top[j],mid],role)
            panel(BODY,[mid,top[i],field[i]],role)
        else:
            panel(BODY,[field[i],field[j],top[j],top[i]],role)
    for p in ([top[0],top[1],top[5],top[6]],[top[1],left,right,top[5]],
              [left,top[2],top[4],right],[top[2],top[3],top[4]]):
        mapped(BODY,p,'elite_256',[[379-161*abs(z-centre),21+184*y] for x,y,z in p])


def torso(neck):
    # The edge of the bay and the shoulder fold have separate outlines.
    def row(z,h,w,t):
        return np.array([[0,h,z],[HINGE,h,z],[w,h-.055,z],
                 side(z,t+.056),side(z,t),side(z,-.196+.017*z)])
    a=row(-2.01,1.089,.823,.792)
    b=row(FRONT,DECK,.882,1.138)
    b[5]=side(-1.051,-.213)
    c=row(BACK,DECK,.948,1.288)
    a=np.vstack([a,[1.011,-.836,-1.986],[.513,-1.305,-2.02],[0,-1.305,-2.02]])
    strip(BODY,neck[:2],a[:2],['body'])
    panel(BODY,[neck[1],a[1],a[2]],'blue')
    panel(BODY,[neck[1],a[2],a[3]],'body')
    panel(BODY,[neck[1],a[3],a[4]],'rim')
    intake(neck,a)
    strip(BODY,neck[2:],a[5:],['body','slate','shadow'])
    deck(a,b)
    deck(b,c,True)
    bay()
    d=side(5.325,-.207)
    insignia(a,b,c,d)
    return a,b,c,d


def flare(a,b,c,d,e,lower):
    (p,m,q),(l,v,w),joint=fixed_wing()
    # The six structural corners and one UV split meet the saddle.
    tip=np.array([1.585,-.252,-1.07])
    mid=np.array([1.978,-.281,2.434])
    aft=np.array([2.371,-.493,5.386])
    # Reuse the tapered entry painted on elite_256. Defender and
    # Anubis share the forward anchors, including the join at U=353.
    # The high edge follows the sill. The bottom line meets the console.
    panel(BODY,[a[5],b[5],tip,p],'silver')
    mapped(BODY,[b[5],c[5],mid,tip],'elite_256',[[752,443],[372,383],[361,469],[748,483]])
    mapped(BODY,[p,tip,mid,m],'elite_256',[[759,508],[748,483],[361,469],[353,506]])
    mapped(BODY,[c[5],d,aft,mid],'elite_256',[[372,383],[115,375],[99,479],[361,469]])
    mapped(BODY,[d,e[4],q,aft],'elite_256',[[115,375],[9,339],[19,501],[99,479]])
    seam=np.array([353,506])+np.array([-334,-5])*((joint[2]-m[2])/(q[2]-m[2]))
    mapped(BODY,[m,mid,aft,joint],'elite_256',[[353,506],[361,469],[99,479],seam])
    mapped(BODY,[joint,aft,q],'elite_256',[seam,[99,479],[19,501]])
    panel(BODY,[a[5],p,l,a[6]],'step')
    panel(BODY,[q,e[4],e[5]],'body')
    panel(BODY,[q,e[5],e[6],w],'dusk')
    # Give the underside its own chine, terminating on the smaller bell.
    j=np.array([.468,-1.24,-1.131])
    k=np.array([.452,-1.327,2.5])
    u=np.array([.512,-1.761,5.81])
    low=np.array([1.363,-1.458,2.787])
    panel(BODY,[a[6],l,j,a[7]],'blue')
    panel(BODY,[l,v,low],'dusk')
    panel(BODY,[v,w,low],'step')
    panel(BODY,[l,low,k,j],'body')
    panel(BODY,[low,w,u,k],'rivet')
    panel(BODY,[w,e[6],lower[1]],'core')
    panel(BODY,[w,lower[1],u],'blue')
    panel(BODY,[u,lower[1],lower[2]],'body')
    keel=[a[7],j,k,u,lower[2]]
    for x,y in zip(keel,keel[1:]):
        p=[x,y,y*[0,1,1],x*[0,1,1]]
        mapped(BODY,p,'liberty1_256LB',[[320+64*z,625+64*x] for x,y,z in p])


def nozzle(key,end,cy):
    # Bevel follows the swept lip. Grill remains recessed and transverse.
    rim=end.copy()
    rim[:,:2]=[0,cy]+(end[:,:2]-[0,cy])*.912
    rim[:,2]+=.047
    wall=rim.copy()
    wall[:,:2]=[0,cy]+(rim[:,:2]-[0,cy])*.905
    wall[:,2]-=.065
    inner=wall.copy()
    inner[:,:2]=[0,cy]+(wall[:,:2]-[0,cy])*.962
    inner[:,2]=end[:,2].min()-.161
    strip(key,end,rim,['rim']*4)
    strip(key,rim,wall,['core']*4)
    strip(key,wall,inner,['jet']*4)
    mapped(key,inner[::-1],'engine_grill01',[[512+667*x,512+667*(y-cy)] for x,y,z in inner[::-1]])


def chine(key,root,neck):
    # The inlet lip turns back into the engine side as a low arrow.
    # This replaces the side face between the two profiles.
    a,b=root
    c,d=neck
    top=.87*a+.13*b+.047*Z
    knee=.17*a+.83*b+.061*Z
    tip=.81*c+.19*d-.079*Z
    shoulder=.29*c+.71*d
    heel=.55*knee+.45*shoulder-.083*Z
    outline=np.array([top,tip,heel,knee])
    outside=outline+[.119,-.042,0]
    panel(key,[a,c,tip,top],'dusk')
    panel(key,[c,d,tip],'core')
    panel(key,[d,heel,tip],'blue')
    panel(key,[d,b,knee,heel],'body')
    panel(key,[b,a,top,knee],'rivet')
    for i,role in enumerate(['silver','step','core','rim']):
        j=(i+1)%4
        panel(key,[outline[i],outline[j],outside[j],outside[i]],role)
    panel(key,outside,'rivet')


def drives(b,g,top):
    # Broad root, inset neck, then the arris sweeps aft of both corners.
    # The upper and lower flats break at different longitudinal stations.
    strip(UPPER,b[4:],g[4:],['dusk','body','core'])
    neck=np.array([[0,.823,8.981],[.389,.823,8.981],[.843,.159,9.273],
                   [.437,-.564,8.739],[0,-.564,8.739]])
    end=np.array([[0,.922,10.116],[.454,.922,10.116],[.932,.115,10.617],
                  [.437,-.657,9.864],[0,-.657,9.864]])
    panel(UPPER,[top[0],neck[0],neck[1],top[1]],'rivet')
    panel(UPPER,[top[1],neck[1],g[4]],'rivet')
    panel(UPPER,[g[4],neck[1],neck[2],g[5]],'dusk')
    chine(UPPER,g[5:7],neck[2:4])
    strip(UPPER,g[6:],neck[3:],['body'])
    strip(UPPER,neck,end,['dusk','slate','body','core'])
    nozzle(UPPER,end,.124)

    lower=np.array([b[6],[.782,-1.323,6.604],[.393,-2.047,6.604],[0,-2.047,6.604]])
    foot=np.vstack([b[7],lower])
    waist=np.array([[0,-.819,7.862],[.326,-.819,7.862],[.549,-1.341,7.533],
                    [.273,-1.813,7.284],[0,-1.813,7.284]])
    end=np.array([[0,-.841,8.723],[.307,-.841,8.723],[.663,-1.356,9.16],
                  [.35,-1.928,8.556],[0,-1.928,8.556]])
    strip(LOWER,foot[:3],waist[:3],['jet','dusk'])
    chine(LOWER,foot[2:4],waist[2:4])
    strip(LOWER,foot[3:],waist[3:],['rivet'])
    strip(LOWER,waist,end,['shadow','slate','body','core'])
    nozzle(LOWER,end,-1.372)
    return lower


def wedge(z,y):
    # The side of the spoiler and its stepped mouldings share a plane.
    return np.array([1.49-.118*(z-5.325)-.091*(y+.156),y,z])


def blade(z,y):
    return np.array([.204-.043*(y-1.565),y,z])


def saddle(c,d):
    f=np.array([blade(BACK,1.565),[.763,1.552,BACK],c[2],c[3],c[4]])
    a=np.array([blade(5.325,1.749),[.776,1.736,5.325],[1.218,1.7,5.325],
            wedge(5.325,1.59),wedge(5.325,-.156)])
    b=np.array([blade(6.604,1.782),[.691,1.771,6.604],[1.088,1.748,6.604],
            wedge(6.604,1.659),wedge(6.604,.29),
            [1.01,.035,6.604],[.436,-.727,6.604],[0,-.727,6.604]])
    g=np.array([blade(7.49,1.841),[.582,1.819,7.49],[.963,1.765,7.49],
            wedge(7.49,1.688),wedge(7.49,.781),
            [1.107,.145,7.49],[.528,-.719,7.49],[0,-.719,7.49]])
    h=np.array([[.187,1.891,8.493],[.451,1.82,8.64],[.879,1.809,8.429],
            wedge(8.501,1.73),wedge(8.54,1.291)])
    k=np.array([[.159,1.938,9.973],[.374,1.872,9.74],[.714,1.872,9.465],
            wedge(9.616,1.784),wedge(9.609,1.631)])
    for r,t in ((f,a),(a,b),(b,g),(g,h),(h,k)):
        for i in range(4):
            p=[r[i],t[i],t[i+1],r[i+1]]
            if i==3:
                if r is f:
                    mapped(BODY,p,'liberty1_256LB',[[711+95*(z-BACK),452-96*y] for x,y,z in p])
                elif r is a or r is b:
                    mapped(BODY,p,'liberty1_256LB',[[725+105*(z-5.325),469-89*y] for x,y,z in p])
                else:
                    mapped(BODY,p,'liberty1_256LB',[[232+101*(z-7.49),1016-103*y] for x,y,z in p])
            elif i==2:
                panel(BODY,p,'rim')
            elif i==1:
                panel(BODY,p,'dusk' if r is f else 'rivet')
            else:
                panel(BODY,p,'slate' if r is f else 'body')
    panel(BODY,[c[1],f[1],c[2]],'step')
    panel(BODY,[c[0],f[0]*[0,1,1],f[0]],'body')
    panel(BODY,[c[0],f[0],f[1],c[1]],'body')
    fin(f[0],a[0],b[0],g[0])
    # Thin return along the red V. Only the front half bears on the
    # engine. Behind G the crease wraps below the free trailing blade.
    panel(BODY,[c[4],a[4],d],'silver')
    foot=d
    for front,rear in ((a,b),(b,g),(g,h),(h,k)):
        edge=rear[4]-.095*X-.054*Y
        panel(BODY,[front[4],rear[4],edge,foot],'rim')
        front[4]=foot
        foot=edge
    # Complete the lower skin with two swept facets on either side.
    top=np.array([[0,1.021,7.749],[.556,1.021,7.749],g[4]])
    under=np.array([[0,1.275,8.586],[.435,1.285,8.62],h[4]])
    rear=np.array([[0,1.512,9.975],[.358,1.536,9.71],foot])
    strip(BODY,top[::-1],under[::-1],['core','jet'])
    strip(BODY,under[::-1],rear[::-1],['dusk','core'])
    gc=g[0]*[0,1,1]
    hc=np.array([0,1.923,8.641])
    kc=np.array([0,1.951,10.101])
    strip(BODY,[gc,g[0]],[hc,h[0]],['step'])
    strip(BODY,[hc,h[0]],[kc,k[0]],['rivet'])
    # An arrow in plan view. A narrow edge remains visible from behind.
    peak=np.array([0,1.852,10.758])
    lower_tip=np.array([0,1.719,10.712])
    contour=[kc,*k,foot]
    for i,role in enumerate(['silver','rivet','rivet','slate','silver','rim']):
        panel(BODY,[contour[i],peak,contour[i+1]],role)
    panel(BODY,[foot,peak,lower_tip],'step')
    panel(BODY,[foot,lower_tip,rear[1]],'core')
    panel(BODY,[rear[1],lower_tip,rear[0]],'body')
    return b,drives(b,g,top)


def fin(f,a,b,g):
    # A raked cut in the trailing edge separates the upper tip from
    # the projection below it. All edge returns reach the centre plane.
    outline=[blade(z,y) for z,y in [
        (2.45,1.903),(4.161,2.167),(4.946,2.513),(6.794,4.484),
        (7.808,4.572),(8.221,4.345),(8.031,3.796),(7.452,3.672),
        (7.228,3.224),(7.96,3.305),(7.862,2.972)]]
    x,y,r,s,t,u,v,w,i,j,k=outline
    elbow=blade(6.065,2.665)
    def fill(p,material,origin,density):
        offset,level,z0,y0=origin
        uv=[[offset+density*(z-z0),level-density*(y-y0)] for x,y,z in p]
        mapped(TAIL_SKIN,p,material,uv)

    for p in ([x,y,a,f],[y,r,elbow,a]):
        fill(p,'liberty1_256LB',(200,982,2.45,1.565),78)
    fill([r,s,w,elbow],'liberty1_256LB',(285,773,4.946,2.513),111)
    for p in ([s,t,u,w],[w,u,v]):
        uv=[[833+119*(z-6.794),248+137*(4.572-y)] for x,y,z in p]
        mapped(TAIL_SKIN,p,'elite_256LB',uv)
    for p in ([elbow,w,i],[elbow,i,k],[i,j,k]):
        fill(p,'elite_256',(209,988,6.065,2.665),117)
    for p in ([a,elbow,b],[elbow,k,g,b]):
        fill(p,'liberty1_256LB',(719,478,5.325,1.749),99)
    line=[f,*outline,g]
    for m,n,role in zip(line,line[1:],['core','silver','rim','silver','slate','silver',
                                           'body','rim','core','rivet','rim','dusk']):
        strip(TAIL_SKIN,[m*[0,1,1],m],[n*[0,1,1],n],[role])
    key=(TAIL,'Fin relief')
    relief(key,blade,[(5.075,2.49),(5.186,2.622),(7.842,2.931),(7.792,2.823)],.057,'cold')
    for n,z in enumerate([5.41,5.789,6.168]):
        relief(key,blade,[(z,1.947),(z+.071,2.384+.045*n),
                          (z+.283,2.409+.045*n),(z+.071,1.966)],.054,'rim')


def flutes():
    for i,(start,end,y,h) in enumerate([(5.342,9.102,1.371,.125),
                                       (5.551,8.209,1.064,.142),
                                       (5.851,7.303,.716,.139)]):
        p=[(start+.113,y),(start,y+h),(end,y+h+.128),(end-.17,y+.081)]
        relief(('Root','Shoulder flutes'),wedge,p,.073,'cold' if i else 'rim')


def build():
    read_controls(OUT)
    edge,mid=cockpit()
    neck=collar(edge,mid)
    a,b,c,d=torso(neck)
    e,lower=saddle(c,d)
    flare(a,b,c,d,e,lower)
    moving_wings()
    roof_ribs()
    flutes()
    reflect(edge)
    counts=Counter()
    for (owner,label),rows in groups.items():
        counts[label]+=sum(len(p)-2 for _,p in rows)
    save(OUT,revision=5,by_surface=counts)


if __name__=='__main__':
    build()
