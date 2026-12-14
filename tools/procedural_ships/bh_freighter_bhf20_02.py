"""BHF20, second Blender study. Native axes, nose at station zero. No CMP export."""
from collections import Counter, defaultdict
import json

import numpy as np
from bh_freighter_bhf20 import AFT, RIGHT, UP, octagon, round_ring, unit, sha
import bh_freighter_bhf20 as first
import style_audit as audit
import li_elite as mesh

OUT = first.OUT.with_name('bhf20_02')
MAT = 'ships/bounty_hunter/li_playerships.mat'
CENTER = np.array([0., .62, 10.36])
objects = defaultdict(list)
origins = {'Root':CENTER, 'glass_lod1':[0,1.10,3.12], 'baydoor_lod1':[0,5.36,19.41]}
sides = [(-1,'port'),(1,'starboard')]
LI = 'liberty1_256'
BH = 'elite_256LB'
DRIVE = 'freighter1D'

# Native texel densities for BH wings, turtleback and drives, in atlas pixels.
# The LI sheet tiles. Keep the eagle in the upper half of the elite sheet off the hull.
plots = {
    'wing':    (LI, 0,0,1024,1024,125),
    'ivory':   (LI, 165,510,677,813,136),
    'pearl':   (LI, 690,814,1010,1018,146),
    'slate':   (LI, 165,3,501,304,137),
    'panel':   (LI, 175,813,499,1021,145),
    'latch':   (LI, 164,297,694,510,190),
    'pad':     (LI, 0,510,1024,1024,130),
    'hull':    (BH, 0,516,1024,1022,148),
    'edge':    (BH, 0,810,1024,1023,145),
    'jade':    (BH, 154,512,680,813,146),
    'stripe':  (BH, 10,516,172,817,160),
    'socket':  (BH, 675,510,1015,816,150),
    'drive':   (DRIVE, 0,265,1017,798,181),
    'joint':   (DRIVE, 5,537,378,801,176),
    'depth':   (DRIVE, 769,461,977,524,198),
    'vanes':   (DRIVE, 315,804,456,872,245),
    'slot':    (DRIVE, 240,794,534,885,210),
    'grille':  ('engine_grill01', 0,0,1024,1024,352),
    'bay':     ('metal03D', 0,0,1024,1024,200),
    'floor':   ('metal03', 0,0,1024,1024,200),
}


def paint(key, points, out, style, axis=AFT, chart=None):
    """Align the chart to the panel, preserving aspect even on thin bevels."""
    p = np.array(points,float)
    if key[0].endswith('_wing_lod1') and 'wing_'+style in plots:
        style = 'wing_'+style
    m,x,y,r,b,ppm = plots[style]
    if chart is None:
        normal = unit(np.cross(p[1]-p[0],p[-1]-p[0]))
        basis = axis - normal*np.dot(axis,normal)
        if np.linalg.norm(basis)<.01:
            basis = p[1]-p[0]
        u = unit(basis)
        uv = p @ np.array([u,np.cross(normal,u)]).T
        span = np.maximum(np.ptp(uv,axis=0),.0001)
        if style in ('wing','bay','floor'):
            scale = ppm
        else:
            scale = min(ppm,(r-x)/span[0],(b-y)/span[1])
        chart = (uv - (uv.min(0)+uv.max(0))/2)*scale+[(x+r)/2,(y+b)/2]
    for i in range(1,len(p)-1):
        ids = [0,i,i+1]
        normal = unit(np.cross(p[i]-p[0],p[i+1]-p[0]))
        if normal @ out<0:
            normal = -normal
            ids.reverse()
        tri = np.column_stack((p[ids],np.tile(normal,(3,1)),np.array(chart)[ids]/1024))
        assert np.isfinite(tri).all(), (key,p)
        objects[key].append((m,tri))


def link(key,a,b,styles,skip=()):
    for i in range(len(a)):
        if i in skip:
            continue
        j = (i+1)%len(a)
        q = np.array([a[i],b[i],b[j],a[j]])
        out = q.mean(0)-(a.mean(0)+b.mean(0))/2
        style = styles if isinstance(styles,str) else styles[i]
        paint(key,q,out,style,q[1]-q[0])


def loft(key,rows,styles,front='panel',back='joint'):
    rings = [octagon(*row) for row in rows]
    for a,b in zip(rings,rings[1:]):
        link(key,a,b,styles)
    paint(key,rings[0],-AFT,front,RIGHT)
    paint(key,rings[-1],AFT,back,RIGHT)


def recess(key,q,out,border,bed,depth,w=.8,h=.72):
    q = np.array(q)
    n = unit(out)
    def inner(width,height):
        return np.array([np.array([(1-u)*(1-v),u*(1-v),u*v,(1-u)*v]) @ q
                         for u,v in [((1-width)/2,(1-height)/2),((1+width)/2,(1-height)/2),
                                     ((1+width)/2,(1+height)/2),((1-width)/2,(1+height)/2)]])
    edge = inner(w,h)
    back = inner(w*.96,h*.90)-n*depth
    for i in range(4):
        j = (i+1)%4
        axis = q[j]-q[i]
        paint(key,[q[i],q[j],edge[j],edge[i]],n,border,axis)
        paint(key,[edge[i],edge[j],back[j],back[i]],n,'depth',axis)
    if bed in ('vanes','slot'):
        width = np.linalg.norm(back[0]-back[1])
        banks = max(1,round(width/.89)) if bed=='vanes' else 1
        for i in range(banks):
            first_edge = back[[0,3]]+(back[[1,2]]-back[[0,3]])*i/banks
            second_edge = back[[0,3]]+(back[[1,2]]-back[[0,3]])*(i+1)/banks
            vals = [first_edge[0],second_edge[0],second_edge[1],first_edge[1]]
            if bed=='slot':
                # The vent is taller than a bank of slats. Break it into three rows.
                for row in range(3):
                    left = np.array(vals[:2])
                    rise = np.array(vals[3:1:-1])-left
                    p = left+rise*row/3
                    r = left+rise*(row+1)/3
                    paint(key,[p[0],p[1],r[1],r[0]],n,bed,q[1]-q[0])
            else:
                paint(key,vals,n,bed,q[1]-q[0])
    else:
        paint(key,back,n,bed,q[1]-q[0])


def cockpit(delta=None,rake=0.):
    scene,mats,_ = audit.load(dict(model=first.SOURCE,materials=[MAT]))
    first.cabin(scene,mats)
    shift = np.array([0.,.10,-.88])
    if delta is not None:
        shift += delta
    for key in [('glass_lod1','LI glazing'),('Root','LI window frame')]:
        for m,t in first.objects[key]:
            tri = t.copy()
            tri[:,:3] += shift
            if rake:
                # Bend the LI mullions and their glazing together, keeping the aft rim fixed.
                for v in tri:
                    u = np.clip((7.055-v[2])/3.15,0.,1.)
                    h = np.clip((2.89-v[1])/1.84,0.,1.)
                    v[2] -= rake*u*h
                    v[5] /= 1+rake*h/3.15
                    v[4] -= v[5]*rake*u/1.84
                    v[3:6] = unit(v[3:6])
            objects[key].append((m,tri))
    key = ('Root','Canopy saddle')
    seat = [(2.68,0,1.05,.48,.96,.10),(3.10,0,1.27,.55,1.04,.10),
            (4.38,0,1.44,.68,1.12,.15),(6.37,0,1.45,.64,1.10,.14)]
    if delta is not None:
        seat = [(3.14,0,.98,.69,1.016,.08),(3.91,0,1.29,.62,1.064,.10),
                (5.27,0,1.42,.65,1.078,.12),(7.16,0,1.45,.56,1.080,.14)]
    if rake:
        seat = [(2.72,0,.72,.69,.937,.075),(3.16,0,1.14,.62,1.051,.095),
                (3.85,0,1.32,.63,1.068,.12),(5.27,0,1.42,.65,1.078,.12),
                (7.16,0,1.45,.56,1.080,.14)]
    loft(key,seat,
         ['hull','edge','jade','joint','joint','joint','jade','edge'],front='jade')
    a = octagon(6.265,0,1.228,.86,2.934,.36)
    a[2:4,0] = [1.1881,1.2276]
    a[2,1] = a[7,1] = 2.2774
    a[7,0],a[6,0] = -1.1881,-1.2276
    b = octagon(7.46,0,1.34,.64,2.85,.35)
    if delta is not None:
        a += delta
        b = octagon(7.74,0,1.35,.65,2.74,.35)
    link(key,a,b,['panel','ivory','jade','edge','joint','edge','jade','ivory'])
    paint(key,a,-AFT,'joint',RIGHT)
    paint(key,b,AFT,'joint',RIGHT)


def hinge_face(key,ring,out):
    # Keep an armoured face on both sides when the whole chine drops.
    paint(key,ring[[0,1,7,8]],out,'edge',UP)
    paint(key,ring[[3,4,5,6]],out,'edge',UP)
    q = np.array([ring[1],ring[3],ring[6],ring[7]])
    top = ring[2]
    bottom = ring[7]+(ring[6]-ring[7])*(top[2]-ring[7,2])/(ring[6,2]-ring[7,2])
    for left,right,style in [(q[[0,3]],[top,bottom],'slot'),([top,bottom],q[[1,2]],'hull')]:
        quad = np.array([left[0],right[0],right[1],left[1]])
        recess(key,quad,out,'socket',style,.055,.88,.58)


def louvres(key,quad,n):
    # Three blades set into the original mouth. Each follows the sweep of its intake.
    a,b,c,d = np.array(quad)
    for f in (.35,.5,.65):
        left,right = a+(d-a)*f,b+(c-b)*f
        width = right-left
        ends = []
        for p in (left+.041*width,right-.041*width):
            ends.append(np.array([p-.049*n+.033*UP,p-.056*n-.019*UP,
                                  p-.181*n-.062*UP,p-.181*n-.022*UP]))
        link(key,ends[0],ends[1],['drive','joint','joint','slate'])
        paint(key,ends[0],-width,'joint')
        paint(key,ends[1],width,'joint')


def bow(folding=False,center_only=False):
    key = ('Root','Centre intake')
    rows = [(0,0,1.58,-.50,.27,.11),(.52,0,1.66,-.62,.49,.14),
            (2.68,0,1.75,-.78,.91,.16),(4.5,0,1.78,-.91,1.015,.15),
            (6.34,0,1.95,-1.04,1.02,.24),(9.90,0,2.22,-1.09,1.13,.31),
            (12.50,0,2.25,-1.17,1.45,.34)]
    if folding:
        rows[-1] = (12.27,0,2.25,-1.17,1.45,.34)
    rings = [octagon(*row) for row in rows]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,[('pearl','ivory','hull','jade','hull','ivory')[i],
                      'edge','hull','jade','wing','jade','hull','edge'],skip=(0,) if folding and i in (1,2) else ())
        if folding and i in (1,2):
            q = [a[0],a[1],b[1],b[0]]
            if i==1:
                recess(key,q,UP,'porcelain','glacier',.068,.83,.83)
            else:
                paint(key,q,UP,'porcelain',RIGHT)
    a = rings[0]
    recess(key,a[[0,1,4,5]],-AFT,'edge','vanes',.20,.95,.73)
    if folding:
        louvres(key,a[[0,1,4,5]],-AFT)
    for ids in ([1,2,3,4],[5,6,7,0]):
        paint(key,a[ids],-AFT,'edge',UP)
    paint(key,rings[-1],AFT,'joint')
    loft(('Root','Ventral keel'),[
        (1.34,0,.62,-.61,-.39,.085),(4.56,0,1.12,-1.14,-.76,.11),
        (5.57,0,1.26,-1.48,-.62,.16),(7.81,0,1.25,-1.48,-.74,.19),
        (8.58,0,1.13,-1.19,-.80,.14),(12.48,0,1.12,-1.22,-1.,.07)],
        ['joint','edge','socket','jade','panel','jade','socket','edge'])
    for s,label in sides:
        key = ('Root',label+' brow')
        loft(key,[(-.09,s*1.77,.35,-.61,.39,.096),(.44,s*1.78,.39,-.66,.59,.12),
                  (2.61,s*1.86,.46,-.84,1.04,.12),(3.77,s*1.90,.47,-.92,1.19,.13),
                  (5.16,s*1.96,.41,-.89,1.18,.13),(6.6,s*2.08,.38,-.88,1.34,.11)],
            ['pearl','ivory','hull','socket','stripe','socket','hull','ivory'],front='jade')
        if center_only:
            continue
        key = ('Root',label+' swept cheek')
        cross = []
        for x,z,t,h,crown,tail,low in [
            (1.51,.19,11.63,.32,1.015,1.29,-.92),
            (2.30,.10,11.74,.38,1.12,1.40,-1.015),
            (2.79,.16,11.65,.39,1.16,1.33,-1.03),
            (3.41,.48,10.96,.43,1.19,1.29,-1.04),
            (5.63,1.64,6.91,.45,.93,.87,-.71),
            (6.10,1.92,6.39,.38,.72,.69,-.61),
            (7.00,2.48,4.96,.24,.46,.44,-.38),
            (7.12,2.68,4.58,.18,.36,.33,-.29)]:
            k = z+(t-z)*.34
            cross.append(np.array([[s*x,y,p] for y,p in [
                (h,z),(h+.115,z+.19),(crown,k),(tail,t-.29),(tail-.20,t),
                (low+.19,t),(low,t-.22),(low,z+.26),(low+.17,z)]]))
        if folding:
            cross[3][:,0] = s*3.42
            cross[4][:,2] += [0,0,.08,-.96,-.96,-.96,-.96,0,0]
            cross[5][:,2] += [0,0,.10,-1.27,-1.27,-1.27,-1.27,0,0]
            cross[6][:,2] += [0,0,0,.14,.14,.14,.14,0,0]
            cross[7][:,2] += [0,0,0,.29,.29,.29,.29,0,0]
            paint(key,cross[0],-s*RIGHT,'socket')
            hinge_face(key,cross[3],s*RIGHT)
        for i,(a,b) in enumerate(zip(cross,cross[1:])):
            if folding and i==3:
                key = (label+'_wing_lod1',label+' swept outer wing')
                a = a.copy()
                a[:,0] = s*3.46
                hinge_face(key,a,-s*RIGHT)
            # One mirrored chart per side across the swept cuts.
            for j in (1,2,6):
                q = np.array([a[j],b[j],b[j+1],a[j+1]])
                n = UP if j!=6 else -UP
                if folding and i==3 and j==1:
                    sill = q[:2]+(q[3:1:-1]-q[:2])*np.array([[.37],[.18]])
                    ridge = sill+UP*.11+AFT*.14
                    paint(key,[q[0],q[1],sill[1],sill[0]],n,'glacier',sill[1]-sill[0])
                    paint(key,[sill[0],sill[1],ridge[1],ridge[0]],-AFT,'slate',sill[1]-sill[0])
                    paint(key,[ridge[0],ridge[1],q[2],q[3]],n,'ivory',RIGHT)
                    for j0,sense in [(0,-s),(1,s)]:
                        foot = sill[j0]
                        paint(key,[foot,ridge[j0],q[3-j0]],sense*RIGHT,'edge',AFT)
                elif folding and i in (1,2) and j==1:
                    paint(key,q,n,'porcelain',AFT)
                elif folding and i==3 and j==2:
                    paint(key,q,n,'ivory',AFT)
                elif folding and i>=5 and j!=6:
                    paint(key,q,n,'tip',RIGHT)
                elif i>=5:
                    paint(key,q,n,'socket',AFT)
                else:
                    uv = np.column_stack(((s*q[:,0]-1.51)*125+84, q[:,2]*125+430))
                    if j==6:
                        uv[:,1] += 286
                    paint(key,q,n,'wing',chart=uv)
            link(key,a,b,['pearl','','','jade','','socket','','edge',''],skip=(1,2,4,6,8))
            rear = np.array([a[4],b[4],b[5],a[5]])
            front = np.array([a[0],b[0],b[8],a[8]])
            if folding and i==6:
                paint(key,rear,AFT,'tip',rear[1]-rear[0])
            elif i in (3,4):
                recess(key,rear,unit(np.cross(rear[1]-rear[0],rear[2]-rear[0]))*-s,
                       'edge','panel',.14,.91,.76)
            else:
                paint(key,rear,AFT,'hull',rear[1]-rear[0])
            if i==3:
                n = unit(np.cross(front[1]-front[0],front[2]-front[0]))*s
                recess(key,front,n,'pearl','vanes',.19,.91,.68)
                if folding:
                    louvres(key,front,n)
            else:
                paint(key,front,-AFT,'jade' if i in (0,1,5,6) else 'pearl',front[1]-front[0])
        if folding:
            end = cross[-1]
            recess(key,end[[1,3,6,7]],RIGHT*s,'tip','slate',.042,.90,.70)
            for ids in ([1,2,3],[3,4,5,6],[7,8,0,1]):
                paint(key,end[ids],RIGHT*s,'tip',AFT)
        else:
            for ring,sense in ((cross[0],-1),(cross[-1],1)):
                paint(key,ring,RIGHT*s*sense,'socket',AFT)
        key = ('Root',label+' cockpit shoulder')
        loft(key,[(5.96,s*2.08,.30,.75,1.49,.07),(7.80,s*2.24,.32,.61,1.62,.07),
                  (9.74,s*2.60,.39,.34,2.12,.095),(11.58,s*2.95,.49,.05,2.58,.12),
                  (12.82,s*2.84,.40,.25,1.05,.095)],
             ['joint','edge','joint','jade','joint','jade','joint','edge'])
        loft(key,[(5.65,s*2.05,.34,1.05,1.50,.054),(7.5,s*2.15,.355,1.25,1.66,.075),
                  (9.47,s*2.56,.36,1.71,2.15,.08),(11.49,s*2.93,.36,2.18,2.65,.075),
                  (12.25,s*2.98,.32,1.38,1.83,.08)],
            ['pearl','ivory','ivory','stripe','joint','stripe','ivory','ivory'],front='pearl')
        if not folding:
            blade(s,label)


def blade(s,label):
    owner = label+'_wing_lod1'
    origins[owner] = [s*2.9,.45,10.4]
    key = (owner,'Shoulder intake')
    rows = [(6.33,s*4.82,.48,-.36,1.13,.14),(7.36,s*4.39,.90,-.88,1.34,.18),
            (8.94,s*4.06,.99,-1.08,1.44,.23),(10.61,s*3.86,.84,-1.09,1.53,.22),
            (11.52,s*3.57,.80,-.82,1.30,.19),(12.71,s*3.16,.52,-.30,.86,.14)]
    rings = [octagon(*row) for row in rows]
    outer = 2 if s==1 else 6
    for ring in rings:
        ring[:,2] += (ring[:,1]-.3)*.255
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,[('hull','ivory','pearl','jade','panel')[i],'pearl','jade','edge',
                      'pad','edge','jade','pearl'],skip=(outer,))
        q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
        if i==2:
            recess(key,q,s*RIGHT,'pearl','slot',.18,.83,.77)
        else:
            paint(key,q,RIGHT*s,'hull' if i!=1 else 'slate',q[1]-q[0])
    paint(key,rings[0],-AFT,'jade')
    paint(key,rings[-1],AFT,'panel')


def cargo():
    key = ('Root','Rising neck')
    rings = [octagon(*row) for row in [
        (7.19,0,1.31,.45,2.77,.30),(9.13,0,1.63,-.52,3.04,.27),
        (10.32,0,1.82,-.89,3.41,.30),(11.64,0,2.10,-1.12,5.08,.34),
        (12.48,0,2.42,-1.19,5.47,.38)]]
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        link(key,a,b,['pearl','ivory','jade','panel','hull','panel','jade','ivory'],skip=(0,))
        q = np.array([a[0],a[1],b[1],b[0]])
        n = unit(np.cross(q[2]-q[1],q[1]-q[0]))
        if i==2:
            recess(key,q,n,'ivory','latch',.19,.67,.87)
        else:
            paint(key,q,n,'pad' if i==1 else 'wing',RIGHT)
    paint(key,rings[0],-AFT,'panel')
    paint(key,rings[-1],AFT,'joint')
    for s,side in [(-1,'port'),(1,'starboard')]:
        loft(('Root',side+' hold buttress'),[
            (9.27,s*1.57,.29,.39,2.03,.12),(10.42,s*1.82,.38,.04,3.41,.2),
            (11.8,s*2.08,.46,-.72,4.84,.22),(12.48,s*2.14,.42,-.8,4.76,.22)],
            ['hull','ivory','jade','joint','joint','joint','jade','ivory'])
        loft(key,[(9.52,s*1.19,.18,2.74,3.21,.06),(10.32,s*1.34,.19,3.03,3.55,.07),
                  (11.68,s*1.57,.22,4.70,5.20,.07),(12.7,s*1.78,.21,5.09,5.61,.075)],
             ['pearl','ivory','stripe','jade','joint','jade','stripe','ivory'],front='pearl')
    # Cargo shell and separate lid.
    key = ('Root','Cargo shell')
    rim = [octagon(*row) for row in [
        (12.48,0,2.42,-1.19,5.47,.380),(12.91,0,2.49,-1.21,5.49,.47),
        (15.00,0,2.49,-1.21,5.49,.47),(17.38,0,2.49,-1.21,5.49,.47),
        (19.41,0,2.49,-1.21,5.49,.47),(19.87,0,2.38,-1.17,5.43,.44),
        (20.29,0,2.14,-.94,4.87,.34)]]
    for i,(a,b) in enumerate(zip(rim,rim[1:])):
        link(key,a,b,['ivory','hull','jade','panel','ivory','panel','jade','hull'],skip=(0,2,6))
        if i in (0,4,5):
            paint(key,[a[0],b[0],b[1],a[1]],UP,'ivory',RIGHT)
        for side,number in [(-1,6),(1,2)]:
            if i in (1,2,3):
                x = 1.52*side
                paint(key,[(x,5.49,a[0,2]),(2.02*side,5.49,a[0,2]),
                          (2.02*side,5.49,b[0,2]),(x,5.49,b[0,2])],UP,'pearl',AFT)
            tl,bl = sorted([a[number],a[number+1]],key=lambda p:-p[1])
            tr,br = sorted([b[number],b[number+1]],key=lambda p:-p[1])
            def strip(f):
                return tl*(1-f)+bl*f,tr*(1-f)+br*f
            for y0,y1,color in [(0,.12,'jade'),(.12,.59,'hull'),(.59,.87,'jade'),(.87,1,'pad')]:
                left,right = strip(y0)
                lower_left,lower_right = strip(y1)
                quad = np.array([left,right,lower_right,lower_left])
                if i in (1,2,3) and y0==.12:
                    recess(key,quad,RIGHT*side,'edge',('socket','slate','jade')[i-1],.078,.94,.96)
                elif i in (1,2,3) and y0==0:
                    paint(key,quad,RIGHT*side,'panel',AFT)
                else:
                    paint(key,quad,RIGHT*side,color,quad[1]-quad[0])
    # Heavy roof returns wrap the upper cargo corners.
    for s,label in [(-1,'port'),(1,'starboard')]:
        key = ('Root',label+' roof return')
        rows = [(11.88,1.44,5.22,2.18,4.54),(12.71,1.53,5.68,2.54,4.42),
                (15.13,1.53,5.68,2.54,4.42),(17.24,1.53,5.68,2.54,4.42),
                (19.73,1.53,5.68,2.54,4.42),(20.36,1.49,4.98,2.29,4.18)]
        cap = []
        for z,inner,high,x,low in rows:
            cap.append(np.array([[s*u,v,z] for u,v in [
                (inner,high),(x-.50,high),(x,high-.64),(x,low),(inner,low)]]))
        for i,(a,b) in enumerate(zip(cap,cap[1:])):
            link(key,a,b,['ivory','pearl' if i%2 else 'wing','hull','joint','joint'])
        paint(key,cap[0],-AFT,'hull')
        paint(key,cap[-1],AFT,'hull')
    # Interior surfaces face into the hold. Two end walls close the nose and stern.
    key = ('Root','Cargo bay')
    a = octagon(12.91,0,1.52,-.82,5.49,.20)
    b = a.copy()
    b[:,2] = 19.41
    a[:2,0] = b[:2,0] = [-1.52,1.52]
    for ring,n in [(a,AFT),(b,-AFT)]:
        paint(key,ring[[0,1,3,4,5,6]],n,'bay',RIGHT)
    for i in range(1,8):
        j = (i+1)%8
        q = np.array([a[i],b[i],b[j],a[j]])
        inward = (a.mean(0)+b.mean(0))/2-q.mean(0)
        paint(key,q,inward,'floor' if i in (1,4,7) else 'bay',AFT)
    key = ('baydoor_lod1','Roof hatch')
    roof = [octagon(z,0,1.514,5.24,5.56,.063) for z in (12.91,13.55,16.20,18.86,19.41)]
    for i,(a,b) in enumerate(zip(roof,roof[1:])):
        link(key,a,b,['pearl','panel','joint','bay','bay','bay','joint','panel'],skip=(0,))
        q = np.array([a[0],a[1],b[1],b[0]])
        if i in (1,2):
            recess(key,q,UP,'ivory','slate' if i==1 else 'wing',.074,.89,.87)
        else:
            recess(key,q,UP,'pearl','edge',.066,.64,.65)
    paint(key,roof[0],-AFT,'ivory')
    paint(key,roof[-1],AFT,'ivory')
    stern(rim[-1])


def stern(last):
    # A closed inset stern with an octagonal pressure frame and a low vent.
    key = ('Root','Stern pressure door')
    frame = octagon(20.37,0,1.86,-.80,4.53,.22)
    back = octagon(20.16,0,1.71,-.68,4.40,.23)
    for i in range(8):
        j = (i+1)%8
        paint(key,[last[i],last[j],frame[j],frame[i]],AFT,'hull' if i%2==0 else 'ivory')
        paint(key,[frame[i],frame[j],back[j],back[i]],AFT,'joint')
    paint(key,back,AFT,'pad',UP)
    for s,label in sides:
        loft(key,[(20.11,1.38*s,.33,-.74,4.32,.08),(20.32,1.38*s,.275,-.67,4.27,.065)],
             'edge',back='hull')
    loft(key,[(20.13,0,.92,.75,4.33,.075),(20.27,0,.87,.82,4.26,.06)],
         'joint',back='jade')
    loft(key,[(20.24,0,.61,1.44,2.03,.04),(20.33,0,.58,1.47,2,.028)],
         'joint',back='latch')
    loft(key,[(20.11,0,1.21,-1.07,1.16,.33),(20.54,0,1.15,-1.16,1.07,.32)],
         'ivory',back='pearl')
    loft(key,[(20.52,0,.85,-1.165,.66,.17),(20.59,0,.80,-1.15,.59,.15)],
         'joint',back='panel')
    loft(key,[(20.57,0,.57,-.99,.25,.09),(20.68,0,.50,-.92,.17,.08)],
         'joint',back='panel')
    for y in (-.70,-.47,-.24,-.01):
        loft(key,[(20.67,0,.45,y-.074,y+.074,.024),(20.72,0,.44,y-.068,y+.068,.019)],
             'depth',back='slot')


def engines(faired=False):
    for s,label in sides:
        x = s*3.79
        y = .91
        owner = label+'_engine_lod1'
        origins[owner] = [x,y,16.0]
        key = ('Root',label+' drive pylon')
        loft(key,[(11.52,s*2.39,.35,.04,1.03,.22),(12.64,s*2.75,.57,-.61,1.43,.25),
                  (14.63,s*2.88,.75,-.93,2.01,.22),(17.92,s*2.87,.69,-1.02,1.91,.26),
                  ((19.15,s*2.53,.50,-.43,1.46,.21) if faired else (19.87,s*2.53,.50,-.93,1.46,.21))],
             ['slate','jade','joint','edge','pad','edge','joint','jade'])
        loft(key,[(12.85,s*2.71,.39,1.15,1.86,.13),(13.44,s*2.84,.5,1.22,2.43,.15),
                  (16.71,s*2.85,.51,1.60,2.46,.16),(17.31,s*2.89,.43,1.53,1.93,.11)],
            ['panel','pearl','socket','stripe','joint','stripe','socket','pearl'],front='jade')
        key = ('Root',label+' ventral fin')
        fin = []
        stations = [(13.57,.14,-.96,.79,.43),(14.59,.12,-1.28,1.06,.53),
                    (16.46,.04,-2.46,1.07,.26),(17.72,.04,-2.46,1.06,.26),
                    (18.71,.04,-1.40,.89,.54),(19.75,-.12,-.98,.61,.41)]
        if faired:
            stations = [(13.30,.55,-1.10,.62,.48),(14.42,.09,-1.68,.99,.42),
                        (15.64,.04,-2.46,1.13,.32),(16.68,.04,-2.46,1.10,.30),
                        (17.61,.14,-1.27,1.,.51),(19.19,.28,-.48,.65,.42)]
        for z,high,low,w,tip in stations:
            fin.append(np.array([[s*(3.28+u),v,z] for u,v in [
                (-w,high),(w,high),(w,high-.48),(tip,low),(-tip,low),(-w,high-.48)]]))
        for i,(a,b) in enumerate(zip(fin,fin[1:])):
            if faired and i==2:
                link(key,a,b,['joint','edge','wing','panel','hull','edge'],skip=(2,))
                recess(key,[a[2],b[2],b[3],a[3]],s*RIGHT-.38*UP,'porcelain','edge',.085,.76,.80)
            else:
                link(key,a,b,['joint','edge','porcelain' if faired else 'wing','panel','hull','edge'])
        paint(key,fin[0],-AFT,'panel')
        paint(key,fin[-1],AFT,'jade')
        key = (owner,'Octagonal intake and casing')
        rings = [octagon(z,x,w,y-h,y+h,cut) for z,w,h,cut in [
            (13.47,1.03,1.16,.41),(13.98,1.25,1.38,.46),(14.70,1.38,1.49,.47),
            (16.53,1.38,1.49,.47),(17.00,1.36,1.46,.46),(17.26,1.27,1.31,.41)]]
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            metal = ('pearl','ivory','wing','pearl','joint')[i]
            outer = 2 if s==1 else 6
            link(key,a,b,[metal,metal,metal,'ivory','drive','ivory',metal,metal],skip=(outer,0) if faired else (outer,))
            if faired:
                q = [a[0],b[0],b[1],a[1]]
                if i==2:
                    recess(key,q,UP,'ivory','latch',.063,.78,.51)
                else:
                    paint(key,q,UP,metal,RIGHT)
            q = np.array([a[outer],b[outer],b[outer+1],a[outer+1]])
            if i==2 and faired:
                left,right = q[[0,3]],q[[1,2]]
                for low,high,style in [(0,.18,'socket'),(.18,.79,'glacier'),(.79,1,'slate')]:
                    aa = left[0]+low*(left[1]-left[0])
                    bb = right[0]+low*(right[1]-right[0])
                    cc = right[0]+high*(right[1]-right[0])
                    dd = left[0]+high*(left[1]-left[0])
                    if low==.18:
                        paint(key,[aa,bb,cc,dd],RIGHT*s,style,AFT)
                    else:
                        recess(key,[aa,bb,cc,dd],RIGHT*s,'pearl',style,.072,.77,.85)
            elif i==2:
                recess(key,q,RIGHT*s,'ivory','ivory',.07,.88,.82)
            else:
                paint(key,q,s*RIGHT,metal,q[1]-q[0])
        paint(key,rings[-1],AFT,'drive')
        edge = octagon(13.45,x,.87,y-.97,y+.97,.32)
        throat = octagon(14.20,x,.80,y-.86,y+.86,.27)
        for j in range(8):
            k = (j+1)%8
            paint(key,[rings[0][j],rings[0][k],edge[k],edge[j]],-AFT,'ivory')
            paint(key,[edge[j],edge[k],throat[k],throat[j]],-AFT,'joint')
        paint(key,throat,-AFT,'grille',RIGHT)
        # Recessed intake slats. Only the mouth crosses the front of the pod.
        for offset in (-.48,-.24,0,.24,.48):
            loft(key,[(13.74,x+offset,.038,y-.83,y+.83,.017),
                      (14.23,x+offset,.047,y-.83,y+.83,.018)],'joint',front='drive')
        key = (owner,'Exhaust bell')
        profile = [(17.08,1.26,'joint'),(17.42,1.29,'depth'),(17.55,1.30,'edge'),
                   (17.70,1.30,'sleeve'),(19.51,1.19,'depth'),(19.61,1.15,'joint'),
                   (20.36,1.06,'depth'),(20.45,1.07,'joint'),(20.59,1.04,'panel'),
                   (20.59,.90,'depth'),(20.42,.87,'sleeve'),(19.54,.81,'joint'),(19.41,.7,'grille')]
        bell = [round_ring(x,y,z,r) for z,r,_ in profile]
        for i,(a,b) in enumerate(zip(bell,bell[1:])):
            z,r,style = profile[i]
            dz,dr = profile[i+1][0]-z,profile[i+1][1]-r
            for j in range(len(a)):
                k = (j+1)%len(a)
                radial = unit((a[j]+a[k])/2-a.mean(0))
                out = dz*radial-dr*AFT
                q = [a[j],a[k],b[k],b[j]]
                if style=='sleeve':
                    u0,u1 = (8,306) if dz>0 else (310,460)
                    v0,v1 = (792,884) if dz>0 else (812,867)
                    if j%2==0:
                        v0,v1 = v1,v0
                    paint(key,q,out,'drive',chart=[[u0,v0],[u0,v1],[u1,v1],[u1,v0]])
                else:
                    paint(key,q,out,style,a[k]-a[j])
        paint(key,bell[-1],AFT,'grille',RIGHT)


def build():
    cockpit()
    bow()
    cargo()
    engines()
    write_study(OUT,'02',MAT)


def write_study(folder,revision,library,translation=(0,-1.185,14.72),sockets=(),motion=None):
    def save(name,data):
        (folder/name).write_text(json.dumps(data,indent=None if name=='geometry.json' else 2)+'\n',encoding='utf8')

    folder.mkdir(exist_ok=True,parents=True)
    materials = audit.material_table([audit.DATA/library])
    used = {}
    areas = Counter()
    parts = {k:dict(origin=(np.asarray(v)-CENTER).tolist()) for k,v in origins.items()}
    meshes = []
    points = []
    for (owner,label),triangles in objects.items():
        local = []
        for name,t in triangles:
            if name not in used:
                m = materials[mesh.crc(name)]
                image = m['texture'].split('.')[0]+'.png' if m['texture'] else None
                if image:
                    m['image'].save(folder/image)
                used[name] = dict(image=image,colour=m['colour'].tolist(),texture=m['texture'])
            if 'metal' in (name+used[name]['texture']).lower():
                assert label in ('Cargo bay','Roof hatch')
            u,v = t[1]-t[0],t[2]-t[0]
            a = np.linalg.norm(np.cross(u[:3],v[:3]))*.5
            assert a>1.e-9, label
            if name!='L_glass':
                assert abs(u[6]*v[7]-u[7]*v[6])>1.e-11, (label,t)
            areas[name] += float(a)
            points.append(t[:,:3])
            tri = t.copy()
            tri[:,:3] -= origins[owner]
            local.append([name,tri.astype('<f4').tolist()])
        meshes.append(dict(owner=owner,label=label,triangles=local))
    hp = [dict(owner=label+'_engine_lod1',name='HpEngine0'+str(i),values=dict(Position=[0,0,4.59]))
          for i,(_,label) in enumerate(sides,1)]
    hp.extend(sockets)
    save('controls.json',dict(hardpoints=hp,motion=motion))
    save('geometry.json',dict(materials=used,parts=parts,objects=meshes))
    dims = np.ptp(np.concatenate(points),axis=0).tolist()
    groups = {owner:sorted({m for (part,label),tris in objects.items() if part==owner for m,t in tris})
              for owner in origins}
    print('Material groups',sum(map(len,groups.values())),groups)
    save('manifest.json',dict(stage='BHF20 Blender review '+revision,triangles=len(points),dimensions=dims,
         groups=groups,library=library,mat_sha256=sha(audit.DATA/library),materials=used,area=areas,center=CENTER.tolist(),
         cockpit=first.SOURCE,cockpit_sha256=sha(audit.DATA/first.SOURCE),translation=translation))
    print(len(points),dims,areas)


if __name__=='__main__':
    build()
