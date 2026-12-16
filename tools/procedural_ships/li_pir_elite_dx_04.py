"""DX37/38 revision 04. One continuous skin from the cockpit seam to both exhausts."""
from collections import Counter
import math
import numpy as np

from li_pir_elite_dx import (OUT as FIRST, DEFENDER,MAT,ENV,ENGINES,DOORS,TAIL,GLASS,
    X,Y,Z,FRONT,BACK,HINGE,DECK,groups,paint,audit,unit,face,band,read_controls,save)

OUT=FIRST.parent/'dx37_dx38_04'
BODY=('Root','Airframe')
WING=('Li_star_wing1_lod1','Fixed root')
TAIL_SKIN=(TAIL,'Fin')
UPPER=(ENGINES[0],'Upper drive')
LOWER=(ENGINES[1],'Lower drive')
# Crops on the shared Liberty textures. Metal03 is confined to the bay.
paint.update({
    'body':('liberty1_256LB',849,400,69),
    'shadow':('freighter1D',185,653,76),
    'cornice':('freighter1W',162,639,86),
    'reveal':('freighter1D',155,671,79),
    'step':('liberty1_256',850,404,65),
    'blue':('liberty1_256LB',335,914,68),
    'cold':('elite_256',490,654,74),
    'trim':('elite_256',457,697,101),
    'gold':('weaponplate2',787,53,83),
    'rim':('freighter1W',154,662,94),
    'glint':('elite_256',458,626,83),
})


def panel(key,q,role,along=None):
    """Vertices are ordered on the starboard half. Keep the chosen diagonal."""
    p=np.asarray(q,float)
    n=np.cross(p-p.mean(0),np.roll(p,-1,axis=0)-p.mean(0)).sum(0)
    face(key,p,n,role,along)
    mat,v=groups[key][-1]
    if len(p)==4 and abs(unit(np.cross(p[1]-p[0],p[2]-p[0]))@(p[3]-p[0]))>1.e-5:
        groups[key][-1]=(mat,v[[0,1,2]])
        groups[key].append((mat,v[[0,2,3]]))


def mapped(key,q,material,uv):
    p=np.asarray(q)
    v=np.column_stack((p,np.asarray(uv)/1024))
    if len(p)==4 and abs(unit(np.cross(p[1]-p[0],p[2]-p[0]))@(p[3]-p[0]))>1.e-5:
        groups[key].append((material,v[[0,1,2]]))
        groups[key].append((material,v[[0,2,3]]))
    else:
        groups[key].append((material,v))


def strip(key,a,b,roles):
    # The cross section runs from crown to keel, Z increases towards the tail.
    assert len(a)==len(b)==len(roles)+1
    for i,role in enumerate(roles):
        panel(key,[a[i],b[i],b[i+1],a[i+1]],role)


def cockpit():
    # Keep the actual Defender glass and frame, including the seam vertices.
    scene,mats,_=audit.load(dict(model=str(DEFENDER),materials=[str(MAT),str(ENV)]))
    angle=math.radians(3.35)
    c,s=math.cos(angle),math.sin(angle)
    rot=np.array([[1,0,0],[0,c,s],[0,-s,c]])
    pivot=np.array([0,0,-4.40])
    move=np.array([0,-.496,-1.23])
    edge=[]
    for group in scene:
        material=mats[group['material']]['name']
        if material=='L_glass':
            key=GLASS,'Defender glazing'
        elif group['part'].lower().startswith('li_elite_'):
            key='Root','Cockpit liner' if material=='metal03' else 'Defender frame'
        else:
            continue
        for t in group['corners']:
            if t[:,2].max()>(-2.40 if key[1]=='Cockpit liner' else -2.65):
                continue
            p=(t[:,:3]-pivot)@rot.T+pivot+move
            n=t[:,3:6]@rot.T
            uv=t[:,6:8]
            if key[1]=='Defender frame':
                if material=='elite_256':
                    edge.extend(p[t[:,2]>-2.68])
                # Slim metal mullions frame the glazing. The larger planes
                # take the same dark grain as the stepped shoulder behind.
                if material=='elite_256LB':
                    finish='freighter1W'
                    uv=([56,562]+uv*[202,187])/1024
                elif material=='weaponplate2' and np.ptp(uv[:,0])>.41 and np.ptp(uv[:,1])>.41:
                    finish=material
                else:
                    finish='liberty1_256LB'
                    uv=([711,323]+uv*[238,137])/1024
            else:
                finish='freighter1D' if material=='metal03' else material
            groups[key].append((finish,np.column_stack((p,uv,n))))
    assert len(groups[GLASS,'Defender glazing'])==105
    edge=np.unique(edge,axis=0)
    assert len(edge)==8
    # The symmetric skin has a centre vertex on the roof and the keel.
    # Split the two crossing native edges without shifting the originals.
    mid=[]
    frame=groups['Root','Defender frame']
    for i,(mat,triangle) in enumerate(list(frame)):
        for j in range(3):
            a,b,c=np.roll(triangle,-j,axis=0)
            if a[2]>-4 and b[2]>-4 and a[0]*b[0]<0:
                v=a+(b-a)*(-a[0]/(b[0]-a[0]))
                v[0]=0
                v[5:]=unit(v[5:])
                frame[i]=(mat,np.array([a,v,c]))
                frame.append((mat,np.array([v,b,c])))
                mid.append(v[:3])
    assert len(mid)==2
    return edge,sorted(mid,key=lambda v:-v[1])


def collar(edge,mid):
    a=edge[edge[:,0]>0]
    a=a[np.argsort(-a[:,1])]
    start=np.array([mid[0],*a,mid[1]])
    # Two short interlocking steps. The side knuckle sweeps much further
    # aft than the top, then the keel turns forward again.
    for z,w,h,foot,lean,role in [
        (-3.848,.995,.834,-1.481,.19,'step'),(-3.798,1.04,.873,-1.519,.218,'trim'),
        (-3.562,1.063,.904,-1.522,.232,'body'),(-3.494,1.002,.86,-1.448,.241,'reveal'),
        (-3.391,1.045,.893,-1.462,.26,'shadow'),(-3.32,1.127,.954,-1.541,.271,'cornice'),
        (-3.067,1.162,.987,-1.516,.277,'body'),(-3.011,1.102,.928,-1.451,.279,'shadow')]:
        end=np.array([[0,h,z],[w*.605,h,z],[w,-.193,z+lean],[w*.716,foot+.22,z+.133],
                      [w*.538,foot,z+.086],[0,foot,z+.086]])
        strip(BODY,start,end,[role]*5)
        start=end
    return start


def side(z,y):
    # This plane receives the hand-built frieze.
    return np.array([1.252+.014*(z+1)-.165*(y+.17),y,z])


def roof(p):
    # One continuous panel across the bay and foredeck.
    mapped(BODY,p,'liberty1_256LB',[[317+59*z,856+59*x] for x,y,z in p])


def deck(a,b,opening=False):
    # Separate outer shoulder crease, broad bevel and narrow lower ledge.
    if not opening:
        roof([a[0],b[0],b[1],a[1]])
    for i,role in enumerate(['body','step','rim'],1):
        p=[a[i],b[i],b[i+1],a[i+1]]
        if i==3:
            mapped(BODY,p,'freighter1W',[[47+58*(z+2.013),566+59*(y-.094*z)] for x,y,z in p])
        elif i==2:
            mapped(BODY,p,'liberty1_256',[[714+60*(z+2.01),404+43*(x-y)] for x,y,z in p])
        else:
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
    mapped(key,lid,'liberty1_256LB',[[317+59*z,856+59*x] for x,y,z in lid])
    inner=lid-.062*Y
    band(key,lid,inner,'shadow')
    panel(key,inner[::-1],'liner')


def wing_uv(r,z):
    # Keep one physical projection across all deployed sections and
    # unfold the little upturned tip along its actual chord.
    along=(min(r,7.237)-1.44)*math.hypot(1,.43)
    along+=max(0,r-7.237)*math.hypot(1,.58)
    fore=z+1.35
    return [730+38.5*along,91+38.5*fore]


def wing_skin(key,p,top):
    uv=[wing_uv(x,z) for x,y,z in p]
    if not top:
        uv=[[u-18,v+59] for u,v in uv]
    mapped(key,p,'liberty1_256LB',uv)


def upper_root(x,z):
    return np.array([x,-.422-.43*(x-1.44),z])


def fixed_wing():
    # The sloping inner join is shared with the fuselage at all six
    # points, like the three stations on the Anubis. No wall at the join.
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
    wing_skin(WING,[top[0],top[1],u,s],True)
    wing_skin(WING,[top[1],top[2],u],True)
    panel(WING,[s,u,r,f],'glint')
    wing_skin(WING,[bottom[0],g,t,bottom[1]],False)
    wing_skin(WING,[bottom[1],t,bottom[2]],False)
    panel(WING,[top[0],s,g,bottom[0]],'step')
    panel(WING,[s,f,g],'step')
    panel(WING,[top[2],bottom[2],t,u],'body')
    panel(WING,[u,t,r],'body')
    panel(WING,[f,r,t,g],'shadow')
    return top,bottom


def moving_wings():
    for idx,rows,half in [
        (2,[(3.059,.282,5.975),(4.928,1.902,5.769)],.201),
        (3,[(4.707,1.913,5.721),(7.237,4.158,5.316),(7.654,4.614,5.389)],.111)]:
        key=f'Li_star_wing{idx}_lod1','Sliding panel'
        sections=[]
        for x,lead,trail in rows:
            y=-.727-.43*(x-1.44)+max(0,x-7.237)*1.01
            sections.append(np.array([[x,y+half,lead],[x,y+half,trail],
                       [x-.055,y-half,trail-.039],[x-.055,y-half,lead+.017]]))
        panel(key,sections[0][::-1],'shadow')
        for a,b in zip(sections,sections[1:]):
            if idx==2 or b is sections[-1]:
                f=b[0]+(a[0]-b[0])*.067/(b[0,0]-a[0,0])
                t=b[1]+(a[1]-b[1])*.067/(b[1,0]-a[1,0])
                b[:2]-=.034*Y
                wing_skin(key,[a[0],a[1],t,f],True)
                panel(key,[f,t,b[1],b[0]],'glint')
                panel(key,[a[3],a[0],f,b[3]],'step')
                panel(key,[f,b[0],b[3]],'step')
                panel(key,[a[1],a[2],b[2],t],'body')
                panel(key,[t,b[2],b[1]],'body')
            else:
                wing_skin(key,[a[0],a[1],b[1],b[0]],True)
                panel(key,[a[3],a[0],b[0],b[3]],'step')
                panel(key,[a[1],a[2],b[2],b[1]],'body')
            wing_skin(key,[a[2],a[3],b[3],b[2]],False)
        panel(key,sections[-1],'rim')


def torso(neck):
    # The edge of the bay and the shoulder fold have separate outlines.
    def row(z,h,w,t):
        return np.array([[0,h,z],[HINGE,h,z],[w,h-.055,z],
                 side(z,t+.056),side(z,t),side(z,-.196+.017*z)])
    a=row(-2.01,1.089,.823,.792)
    b=row(FRONT,DECK,.882,1.138)
    c=row(BACK,DECK,.948,1.288)
    a=np.vstack([a,[1.011,-.836,-1.986],[.513,-1.305,-2.02],[0,-1.305,-2.02]])
    strip(BODY,neck[:2],a[:2],['body'])
    panel(BODY,[neck[1],a[1],a[2]],'blue')
    panel(BODY,[neck[1],a[2],a[3]],'body')
    panel(BODY,[neck[1],a[3],a[4]],'rim')
    panel(BODY,[neck[1],a[4],neck[2]],'step')
    panel(BODY,[neck[2],a[4],a[5]],'body')
    strip(BODY,neck[2:],a[5:],['body','step','shadow'])
    deck(a,b)
    deck(b,c,True)
    bay()
    d=side(5.325,-.207)
    # A quiet, uninterrupted dark field behind the emblem. Keep the end
    # of the panel well away from printed grilles and painted atlas seams.
    for p,start in [([a[4],b[4],b[5],a[5]],-2.01),([b[4],c[4],c[5],b[5]],FRONT),
                    ([c[4],d,c[5]],BACK)]:
        mapped(BODY,p,'liberty1_256LB',[[718+89*(z-start),458-90*y] for x,y,z in p])
    return a,b,c,d


def flare(a,b,c,d,e,lower):
    # Root crease, upper side and keel all terminate on the two exhausts.
    (p,m,q),(l,v,w)=fixed_wing()
    for poly in ([a[5],b[5],p],[p,b[5],m],[b[5],c[5],m],[m,c[5],d,q],[d,e[4],q]):
        uv=[]
        for x,y,z in poly:
            # Rotate the upper fillet into the wing's plane about the
            # seam. Both formulas coincide exactly at the three stations.
            r=x-.796*(y+.422+.43*(x-1.44))
            uv.append(wing_uv(r,z))
        mapped(BODY,poly,'liberty1_256LB',uv)
    panel(BODY,[a[5],p,l,a[6]],'step')
    panel(BODY,[q,e[4],e[5]],'body')
    panel(BODY,[q,e[5],e[6],w],'body')
    # There is no independent lower cowling. This is the return of
    # the actual wing and keel onto the lower engine's shoulder.
    j=np.array([.468,-1.24,-1.131])
    k=np.array([.452,-1.327,2.50])
    u=np.array([.512,-1.761,5.81])
    panel(BODY,[a[6],l,j,a[7]],'blue')
    panel(BODY,[l,v,k,j],'body')
    panel(BODY,[v,w,u,k],'body')
    panel(BODY,[w,e[6],lower[1]],'body')
    panel(BODY,[w,lower[1],u],'blue')
    panel(BODY,[u,lower[1],lower[2]],'body')
    keel=[a[7],j,k,u,lower[2]]
    for x,y in zip(keel,keel[1:]):
        p=[x,y,y*[0,1,1],x*[0,1,1]]
        mapped(BODY,p,'liberty1_256LB',[[320+64*z,625+64*x] for x,y,z in p])


def wedge(z,y):
    # The rear facet and all three ribs have the same rake.
    return np.array([side(5.325,-.207)[0]+.095-.193*(z-5.325)-.087*(y+.207),y,z])


def wedge_uv(p):
    mapped(BODY,p,'liberty1_256LB',[[710+60*(z-5.325),460-59*y] for x,y,z in p])


def blade(z,y):
    return np.array([.204-.043*(y-1.565),y,z])


def saddle(c,d):
    # The rising break along the side connects the shoulder directly to
    # the engine flank. No covers, disconnected rails or hidden cylinders.
    f=np.array([blade(BACK,1.565),[.763,1.552,BACK],c[2],c[3],c[4]])
    a=np.array([blade(5.325,1.749),[.776,1.736,5.325],[1.1,1.703,5.325],
            wedge(5.325,1.59),wedge(5.325,-.156)])
    b=np.array([blade(6.604,1.782),[.691,1.771,6.604],[.873,1.748,6.604],
            wedge(6.604,1.659),wedge(6.604,.318),
            [1.009,.12,6.604],[.436,-.727,6.604],[0,-.727,6.604]])
    g=np.array([blade(7.49,1.807),[.572,1.797,7.49],[.695,1.78,7.49],
            wedge(7.49,1.716),wedge(7.49,.732),
            [1.001,.12,7.49],[.481,-.727,7.49],[0,-.727,7.49]])
    h=np.array([[.173,1.824,8.138],[.474,1.816,8.138],[.57,1.806,8.138],
            wedge(8.138,1.759),wedge(8.138,.983),
            [.995,.12,8.138],[.497,-.739,8.138],[0,-.739,8.138]])
    for r,t in ((f,a),(a,b),(b,g),(g,h)):
        for i in range(4):
            p=[r[i],t[i],t[i+1],r[i+1]]
            if i==3:
                if r is f:
                    mapped(BODY,p,'liberty1_256LB',[[215+84*(z-BACK),977-84*y] for x,y,z in p])
                else:
                    wedge_uv(p)
            elif i==2:
                mapped(BODY,p,'freighter1W',[[46+46*(z-2.45),617+33*(x-y+.88)] for x,y,z in p])
            else:
                mapped(BODY,p,'liberty1_256LB',[[719+46*(z-2.45),341+46*x] for x,y,z in p])
    # At the front a sloped transverse step ties the deck to the rising spine.
    panel(BODY,[c[1],f[1],c[2]],'step')
    panel(BODY,[c[0],f[0]*[0,1,1],f[0]],'body')
    panel(BODY,[c[0],f[0],f[1],c[1]],'body')
    # A single centre plane continues under the trailing edge of the fin.
    gc=g[0]*[0,1,1]
    hc=h[0]*[0,1,1]
    panel(BODY,[gc,hc,h[0],g[0]],'body')
    # One sharp peak at the tail. Fold the back face onto the real top
    # edge of the upper drive, leaving its subsequent lip unobstructed.
    tip=np.array([0,1.884,9.948])
    peak=wedge(9.9,1.855)
    panel(BODY,[hc,tip,peak,h[0]],'body')
    panel(BODY,[h[0],peak,h[1]],'body')
    panel(BODY,[h[1],peak,h[2]],'blue')
    panel(BODY,[h[2],peak,h[3]],'rim')
    wedge_uv([h[3],peak,h[4]])
    end=np.array([[.478,.951,10.031],[.959,.12,10.031],[.478,-.71,10.031],[0,-.71,10.031]])
    mid=end[0]*[0,1,1]
    panel(BODY,[tip,mid,end[0],peak],'body')
    # Wind the V-shaped return back onto the frieze, the fixed root and
    # both drive shoulders. Its bottom edge belongs to the actual motor.
    panel(BODY,[c[4],a[4],d],'cold')
    foot=d
    for front,rear in ((a,b),(b,g),(g,h)):
        edge=rear[4]-.095*X-.047*Y
        panel(BODY,[front[4],rear[4],edge,foot],'cold')
        front[4]=foot
        foot=edge
    panel(BODY,[h[4],peak,foot],'cold')
    h[4]=foot
    panel(BODY,[peak,end[0],h[4]],'body')
    for start,finish in ((b[4:],g[4:]),(g[4:],h[4:]),(h[4:],end)):
        strip(UPPER,start,finish,['step','blue','body'])
    lower=np.array([b[6],[.737,-1.329,6.604],[.39,-1.938,6.604],[0,-1.938,6.604]])
    lower_end=np.array([[.319,-.786,8.67],[.641,-1.334,8.67],[.319,-1.887,8.67],[0,-1.887,8.67]])
    strip(LOWER,lower,lower_end,['body','blue','body'])
    panel(LOWER,[b[7],lower_end[0]*[0,1,1],lower_end[0],b[6]],'shadow')
    nozzle(UPPER,end,.12,10.113)
    nozzle(LOWER,lower_end,-1.334,8.739)
    fin(f[0],a[0],b[0],g[0])
    return b,lower


def nozzle(key,profile,cy,z):
    outer=np.vstack([profile[0]*[0,1,1],profile])
    origin=np.array([0,cy,0])
    rim=origin+(outer-origin)*[.918,.918,0]+z*Z
    wall=origin+(rim-origin)*[.914,.914,1]-.074*Z
    inner=origin+(wall-origin)*[.984,.984,1]-.234*Z
    strip(key,outer,rim,['rim']*4)
    strip(key,rim,wall,['step']*4)
    strip(key,wall,inner,['shadow']*4)
    mapped(key,inner[::-1],'engine_grill01',[[512+621*x,512+621*(y-cy)] for x,y,_ in inner[::-1]])


def fin(start,a,b,end):
    # The foot and the shoulder panels share the full length of this seam.
    base=[start,a,b,end]
    edge=np.array([blade(2.45,1.903),blade(4.185,2.108),
                   blade(6.635,4.506),blade(7.79,4.594)])
    for i in range(3):
        p=[edge[i],edge[i+1],base[i+1],base[i]]
        mapped(TAIL_SKIN,p,'liberty1_256LB',[[715+50*(z-2.45),480-50*(y-1.565)] for x,y,z in p])
        strip(TAIL_SKIN,[edge[i]*[0,1,1],edge[i]],[edge[i+1]*[0,1,1],edge[i+1]],['step'])
    panel(TAIL_SKIN,[start*[0,1,1],edge[0]*[0,1,1],edge[0],start],'step')
    panel(TAIL_SKIN,[edge[3]*[0,1,1],end*[0,1,1],end,edge[3]],'step')


def roof_ribs():
    # The centre ridge travels with the two leaves. Leave the leading
    # and trailing seams and the full swept volume of each hinge clear.
    def beam(key,profiles,centre=False):
        rows=[]
        for z,x,w,base,top in profiles:
            left=x if centre else x-w*.61
            foot=x if centre else x-w
            rows.append(np.array([[left,top,z],[x+w*.61,top,z],
                                  [x+w,base,z],[foot,base,z]]))
        panel(key,rows[0],'step')
        for a,b in zip(rows,rows[1:]):
            strip(key,a,b,['cold','body','shadow'])
            if not centre or key[0]!='Root':
                panel(key,[a[3],b[3],b[0],a[0]],'step')
        panel(key,rows[-1][::-1],'body')

    beam(('Root','Prow ridge'),[
        (-2.97,0,.196,.888,.966),(-2.01,0,.211,1.05,1.275),
        (FRONT-.012,0,.204,1.455,1.663)],True)
    beam((DOORS[1],'Dorsal ridge'),[
        (FRONT+.012,.005,.196,DECK-.023,1.666),
        (BACK-.012,.005,.196,DECK-.023,1.903)],True)
    beam(('Root','Shoulder rib'),[
        (-1.92,.796,.054,1.017,1.108),(FRONT,.834,.075,1.422,1.585),
        (BACK,.883,.097,1.408,1.647),(3.68,.928,.088,1.497,1.611)])


def relief(key,plane,shape,height,finish,base=-.018,fold=False):
    # A shallow casting. The two sides of each ray meet along a raised
    # longitudinal arris. A short bevel catches light on the other bars.
    foot=np.array([plane(z,y) for z,y in shape])
    top=foot+.085*(foot.mean(0)-foot)+X*height
    foot+=X*base
    assert np.cross(foot[1]-foot[0],foot[2]-foot[0])[0]>0
    panel(key,foot[::-1],'shadow')
    if fold:
        peak=(top[0]+top[3])*.5+.013*X
        crest=(top[1]+top[2])*.5+.055*X
        panel(key,[top[0],top[1],crest,peak],finish)
        panel(key,[peak,crest,top[2],top[3]],'rim' if finish!='gold' else finish)
        panel(key,[top[0],peak,top[3]],'step')
        panel(key,[top[1],top[2],crest],'cold')
    else:
        panel(key,top,finish)
    for i in range(len(foot)):
        j=(i+1)%len(foot)
        panel(key,[foot[i],foot[j],top[j],top[i]],'glint' if i==1 else 'shadow')


def frieze():
    key=('Root','Sunburst')
    z0=1.069
    # Build the fan one ray at a time. Angle measured from the crest.
    for i in range(-3,4):
        t=math.radians(18.5*i)
        length=(1.174,1.227,1.265,1.342)[abs(i)]
        def corner(distance,width):
            return (z0+math.sin(t)*distance+math.cos(t)*width,
                    -.053+math.cos(t)*distance-math.sin(t)*width)
        relief(key,side,[corner(.301,-.037),corner(length-.045,-.144),
                         corner(length+.018,.144),corner(.301,.037)],
               .057,'gold' if abs(i)==1 else 'glint',fold=True)
    for sign in (-1,1):
        for start,end,y,h in [(.5,2.88,.085,.065),(.685,2.604,.25,.081),(1.046,2.247,.424,.134)]:
            p=[(z0+sign*start,y),(z0+sign*(start+.171),y+h),
               (z0+sign*(end-.151),y+h),(z0+sign*end,y)]
            relief(('Root','Frieze'),side,p if sign==1 else p[::-1],.046,'cold')
    relief(key,side,[(z0-.35,-.109),(z0-.478,.176),(z0,.245),
                     (z0+.478,.176),(z0+.35,-.109)],.105,'step')
    # Ten individually cut facets on the face of the star.
    centre=side(z0,.068)
    badge=[]
    for i in range(10):
        angle=i*math.pi/5
        r=.209 if i%2==0 else .094
        badge.append(side(z0+r*math.sin(angle),.068+r*math.cos(angle)))
    for i,b in enumerate(badge):
        a=badge[i-1]
        panel(key,[a+.075*X,centre+.075*X,b+.075*X],'shadow')
        panel(key,[a+.075*X,b+.075*X,b+.137*X,a+.137*X],'shadow')
        panel(key,[a+.137*X,b+.137*X,centre+.235*X],'rim' if i%2 else 'glint')


def flutes():
    # The deep diagonal of the structural web is defined by the positions
    # of the three steps, with the longer edge following the dorsal bevel.
    for i,(start,end,y,h) in enumerate([(5.34,9.082,1.378,.121),
                                       (5.568,8.314,1.033,.132),
                                       (5.865,7.429,.693,.136)]):
        p=[(start+.111,y),(start,y+h),(end,y+h+.105),(end-.17,y+.081)]
        relief(('Root','Shoulder flutes'),wedge,p,.069,'cold' if i else 'rim')
    key=(TAIL,'Fin relief')
    relief(key,blade,[(4.919,2.651),(5.037,2.78),(7.569,2.833),(7.556,2.706)],.055,'cold')
    for z in (5.194,5.571,5.948):
        relief(key,blade,[(z,1.953),(z+.045,2.516),(z+.264,2.531),(z+.072,1.964)],.051,'rim')
    def flank(z,y):
        return np.array([.436-.507*(y+.727)-.05*(z-6.604),y,z])
    for i,(y,end) in enumerate([(-.906,8.365),(-1.093,8.019),(-1.278,7.579)]):
        relief((ENGINES[1],'Drive flutes'),flank,[(6.654,y),(6.678,y+.079),
               (end,y+.061),(end-.127,y-.033)],.061,'cold',-.042)


def reflect(edge):
    # The retail join is a fraction of a millimetre asymmetric. Meet each
    # native corner exactly rather than replacing it with a rounded copy.
    port=edge[edge[:,0]<0]
    star=edge[edge[:,0]>0]
    join={tuple(v):port[np.argmin(abs(port[:,1]-v[1]))] for v in star}
    for (owner,label),rows in list(groups.items()):
        if label.startswith(('Defender','Cockpit')):
            continue
        target=owner.replace('Li_star','Li_port').replace('baydoor02','baydoor01')
        for mat,p in list(rows):
            q=p[::-1].copy()
            for v in q:
                if tuple(v[:3]) in join:
                    v[:3]=join[tuple(v[:3])]
                else:
                    v[0]*=-1
            groups[target,label].append((mat,q))


def build():
    read_controls(OUT)
    edge,mid=cockpit()
    neck=collar(edge,mid)
    a,b,c,d=torso(neck)
    e,lower=saddle(c,d)
    flare(a,b,c,d,e,lower)
    moving_wings()
    roof_ribs()
    frieze()
    flutes()
    reflect(edge)
    counts=Counter()
    for (owner,label),rows in groups.items():
        counts[label]+=sum(len(p)-2 for _,p in rows)
    save(OUT,revision=4,by_surface=counts)


if __name__=='__main__':
    build()
