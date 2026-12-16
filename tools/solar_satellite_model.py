"""Stuttgart SA03 mechanical study. Coordinates in metres, native FL axes."""
from collections import defaultdict
from math import cos, sin, radians, pi
import numpy as np
from scipy.spatial.transform import Rotation


def turn(axis,angle):
    return Rotation.from_euler(axis,angle,degrees=True).as_matrix()


I = np.eye(3)
BACK = turn('y',180)
# X cross Y = Z. A cartridge's +Z points out, +Y faces observer A.
SOCKETS = [turn('z',a) @ np.array([[-1.,0,0],[0,0,1],[0,1,0]]) for a in (0,-120,120)]
# Atlas windows in native top-left UV. The fastening strips and conduit
# elbows use the same three-stud and brass crops as the platform sleeves.
HULL = 'STADTL3_256Br'
PANEL = 'STADTL3_256LY'
STEEL = 'STADTLS2_128Dr'
DARK = 'STADTL2_256Dr'
FRAME = 'FACTORY1_256LDr'
TECH = 'FACTORY1_256Dr'
TEAL = 'cell_enamel'
IRON = 'drum_iron'
GLASS = 'STAWIN2_128'
patch = {
    'base':(HULL,.03,.164,.313,.253),
    'plate':(PANEL,.557,.297,.984,.554),
    'shield':(HULL,.555,.585,.987,.978),
    'light':(PANEL,.031,.600,.308,.970),
    'door':(PANEL,.778,.017,.981,.260),
    'tile':(STEEL,.01,.01,.992,.99),
    'strap':(STEEL,.21,.274,.53,.496),
    'recess':(IRON,.01,.01,.99,.99),
    'inner':(IRON,.02,.02,.98,.98),
    'yellow':('SLNDPD_64',.122,.207,.22,.325),
    'vents2':(DARK,.035,.230,.245,.268),
    'wiring':(TECH,.104,.354,.24,.744),
    'inset':(IRON,.206,.11,.535,.264),
    'edge':(TECH,.116,.37,.229,.513),
    'bolts':(FRAME,.028,.343,.076,.765),
    'bright':(FRAME,.534,.369,.792,.610),
    'rib':(FRAME,.534,.146,.801,.305),
    'grille':(TECH,.019,.14,.338,.305),
    'cable':(FRAME,.005,.006,.42,.015),
    'conduit':(FRAME,0.,1.,1.,0.),
    'brass':(FRAME,.043,.360,.059,.376),
    'pin':(FRAME,.040,.36,.062,.38),
    'pipes':(TECH,.364,.253,.493,.311),
    'vents':(TECH,.572,.708,.799,.782),
    'lamp':(GLASS,.507,.827,.751,.970),
    'handle':(PANEL,.032,.308,.304,.524),
    'enamel':(TEAL,.0,.0,1.,1.),
}


def chamfer(w,h,c):
    x,y = w/2,h/2
    if not c:
        return np.array([(-x,-y),(x,-y),(x,y),(-x,y)])
    return np.array([(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)])


def boxuv(style,xy):
    _,u,v,s,t = patch[style]
    return np.array([u,t])+np.array([s-u,v-t])*xy


class Body:
    def __init__(self):
        self.groups = defaultdict(list)
        self.cells = defaultdict(list)
        self.rot = I
        self.origin = np.zeros(3)
        self.cell = ''

    def frame(self,rot,center=(0,0,0)):
        self.rot = rot
        self.origin = np.array(center,dtype=float)

    def face(self,style,points,uv,cell=None):
        p = np.array(points)@self.rot.T+self.origin
        self.cells[cell or self.cell].extend(p)
        coords = boxuv(style,np.asarray(uv))
        for i in range(1,len(p)-1):
            ids = [0,i,i+1]
            a,b,c = p[ids]
            n = np.cross(b-a,c-a)
            assert np.linalg.norm(n)>1.e-7,(style,p)
            n /= np.linalg.norm(n)
            self.groups[patch[style][0]].append(np.column_stack((p[ids],np.tile(n,(3,1)),coords[ids])))

    def cap(self,style,xy,z,cell=None):
        uv = (xy-xy.min(0))/np.ptp(xy,axis=0)
        self.face(style,np.column_stack((xy,np.full(len(xy),z))),uv,cell)

    def wall(self,style,xy,z0,top,z1,cell=None):
        for i in range(len(xy)):
            a,b = xy[i-1],xy[i]
            length = np.linalg.norm(b-a)
            uv = [[0,0],[length/5,0],[length/5,(z1-z0)/5],[0,(z1-z0)/5]]
            self.face(style,[(*a,z0),(*b,z0),(*top[i],z1),(*top[i-1],z1)],uv,cell)

    def pad(self,style,x,y,w,h,corner,z0,z1,side='strap',bevel=0,trim='tile'):
        xy = chamfer(w,h,corner)+[x,y]
        self.wall(side,xy,z0,xy,z1-bevel)
        if bevel:
            top = chamfer(w-2*bevel,h-2*bevel,corner*.85)+[x,y]
            self.wall(trim,xy,z1-bevel,top,z1)
            xy = top
        self.cap(style,xy,z1)

    def lathe(self,profile,styles,count=12,phase=None,span=None,sectors=None):
        # Each style spans one complete cross-section step. Long strips
        # advance in physical distance and close at the radial seam.
        assert len(profile)==len(styles)+1
        if phase is None:
            phase = -.5*360/count
        first,last = span or (0,count)
        angles = np.radians(phase+np.arange(first,last+1)*360/count)
        xy = np.column_stack((np.cos(angles),np.sin(angles)))
        rows = [np.column_stack((xy*r,np.full(len(xy),z))) for r,z in profile]
        for j,style in enumerate(styles):
            r,z = profile[j]
            s,t = profile[j+1]
            if style is None:
                continue
            for i in range(last-first):
                cell = sectors[i] if sectors else self.cell
                quad = [rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]]
                if style in ('tile','enamel','inner','recess'):
                    # Circumferential shell or a planar annular face.
                    if abs(s-r)>abs(t-z):
                        uv = np.array(quad)[:,:2]/(2*max(s,r))+.5
                    else:
                        repeat = max(1,round(pi*(r+s)/(9 if style=='enamel' else 12)))
                        u = (first+i)*repeat/count
                        v = z/10
                        uv = [[u,v],[u+repeat/count,v],[u+repeat/count,t/10],[u,t/10]]
                else:
                    uv = [[0,0],[1,0],[1,1],[0,1]]
                self.face(style,quad,uv,cell)
        if span:
            # Close the ends of the window walls, which have a rectangular section.
            for k,sign in [(0,1),(-1,-1)]:
                self.face('strap',[row[k] for row in rows[:-1]][::sign],[[0,0],[1,0],[1,1],[0,1]])

    def disc(self,style,r,z,count=12,back=False,offset=-.5):
        a = (np.arange(count)+offset)*2*pi/count
        xy = np.column_stack((np.cos(a),np.sin(a)))*r
        self.cap(style,xy[::-1] if back else xy,z)

    def pin(self,x,y,r,z0,z1,n=6):
        a = np.arange(n)*2*pi/n
        xy = np.column_stack((np.cos(a),np.sin(a)))*r+[x,y]
        self.wall('brass',xy,z0,xy,z1)
        self.cap('pin',xy,z1)


def drum(body):
    sectors = [f'Drum {i}' for i in range(12)]
    profile = [(1.34,-7),(7.98,-7),(8.2,-6.84),(9.88,-6.84),(10.15,-6.68),
               (12,-4.55),(12,4.55),(10.15,6.68),(9.88,6.84),(8.2,6.84),
               (7.98,7),(1.34,7),(1.34,-7)]
    body.lathe(profile,['recess','inset','inner','strap','plate','tile','plate',
                        'strap','inner','inset','recess','inner'],sectors=sectors)
    for side in (I,BACK):
        for i in range(12):
            rot = side@turn('z',i*30)
            axis = rot[:,1]
            body.cell = sectors[round(np.arctan2(axis[1],axis[0])*6/pi)%12]
            body.frame(rot)
            # Single sloping bezel, no hidden plate underneath the glass.
            bezel = chamfer(4.05,1.55,.29)+[0,8.89]
            glass = chamfer(2.52,.83,.26)+[0,8.89]
            body.wall('inset',bezel,6.83,glass,7.123)
            body.cap('lamp',glass,7.123)
    for i in range(12):
        if i%4==0:
            continue
        rot = turn('z',30*i)@turn('x',-90)
        body.frame(rot)
        body.cell = sectors[(i+3)%12]
        if i%4==2:
            body.pad('inset',0,0,4.28,7.9,.37,11.50,11.69)
            body.pad('wiring',0,0,2.9,5.7,.22,11.66,11.74,'edge')
        else:
            # Leave a channel for each run to the neighbouring saddle.
            gap = -.92 if i%4==1 else .92
            for lo,hi in [(-4.36,gap-.4),(gap+.4,4.36)]:
                body.pad('bolts',0,(lo+hi)/2,1.28,hi-lo,0,11.55,12.16,'strap')


def terminal(body,x,y,z):
    # The low, six-sided cable entries on manufacturing_platform_lod have
    # a flared foot and share the stud at the top of FACTORY1 with the run.
    angle = np.arange(6)*pi/3
    xy = np.column_stack((np.cos(angle),np.sin(angle)))
    base = xy*.52+[x,y]
    top = xy*.275+[x,y]
    for i in range(6):
        body.face('conduit',[(*base[i-1],z-.05),(*base[i],z-.05),
                             (*top[i],z+.245),(*top[i-1],z+.245)],
                  [[.057,.002],[.144,.004],[.118,.032],[.073,.038]])
    body.face('conduit',[(*p,z+.245) for p in top],xy*[.05,.049]+[.1,.063])


def feed(body,half):
    # X is the outer flank of the socket, Y points toward a face of the drum,
    # Z follows the generator axis. The other flank is a rotation through 180°.
    body.frame(half)
    rows = []
    # Native raised section measured on the long L0 run at Z=85.375..117.030.
    # Retain the top, both bevels and the native V intervals of the three faces.
    for offset,h in [(-.26,-.04),(-.13,.185),(.13,.185),(.26,-.04)]:
        y = .92+offset
        r = 12*cos(pi/12)
        # Intersect the two offset faces at their common corner, then follow
        # the octagonal saddle and the tapered socket into the side panel.
        corner = (12+h/cos(pi/12))/np.sqrt(2)
        shoulder = 5.48*cos(pi/8)
        taper = 4.14*cos(pi/8)
        flank = h-np.tan(pi/16)*y
        rows.append([
            ((r+.15+h)*sin(pi/3)-.45,y,(r+.15+h)*.5+.45*sin(pi/3)),
            ((r+.15+h)*sin(pi/3)-2.08*.5,y,(r+.15+h)*.5+2.08*sin(pi/3)),
            ((r+h)*sin(pi/3)-2.37*.5,y,(r+h)*.5+2.37*sin(pi/3)),
            (corner,y,corner),
            (shoulder+h,y,(r+h-(shoulder+h)*.5)/cos(pi/6)),
            (shoulder+h,y,11.34+.28*h),
            (taper+h,y,13.37+.28*h),
            (3.94+flank,y,13.66),
            (3.90+flank,y,17.1),
            (4+flank,y,18.55),
            (3.79+h,y,18.89),
            (3.79+h,y,21.65+offset),
            (3.79+h,-.92+offset,21.65+offset),
            (3.79+h,-.92+offset,26.82)])
    # Corner mitres use a shared line of vertices. Keep U continuous at
    # every bend and sample along the length rather than projecting the flank.
    sections = np.transpose(rows,(1,0,2))
    centre = sections.mean(axis=1)
    distance = np.r_[0,np.cumsum(np.linalg.norm(np.diff(centre,axis=0),axis=1))]
    v = [.002,.03336,.0939,.1238]
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        u,t = .1+distance[i:i+2]*(.0606/.26)
        for j in range(3):
            body.face('conduit',[a[j],a[j+1],b[j+1],b[j]],
                      [[u,v[j]],[u,v[j+1]],[t,v[j+1]],[t,v[j]]])
    body.frame(half@turn('y',60))
    terminal(body,-.9,.92,12*cos(pi/12)+.15)
    body.frame(half@turn('y',90))
    terminal(body,-26.82,-.92,3.79)


def socket(body,index,rot):
    base = f'Guide {index} '
    body.frame(rot)
    body.cell = base+'seat'
    body.lathe([(5.48,10.50),(5.48,11.34),(4.14,13.37),(3.94,13.40)],
               ['strap','light','strap'],8)
    body.lathe([(3.94,13.37),(3.94,14.04),(3.94,14.59),(3.90,17.1),
                (4,18.55),(3.12,18.55),(3.12,17.82)],
               ['inner','strap','tile','inset','strap','inner'],16,0)
    # Split the seat before the throat in the physics mesh.
    body.disc('recess',3.12,17.82,16,offset=0)
    body.lathe([(2.69,17.81),(2.69,17.92),(2.37,17.92),(2.37,17.81)],
               ['edge','brass','edge'],12)
    for a in range(0,360,60):
        body.pin(1.13*cos(radians(a)),1.13*sin(radians(a)),.26,17.81,18)
    body.cell = base+'mouth'
    body.lathe([(3.12,27.88),(4,27.88),(4,28.59),(3.63,29),(3.12,29),(3.12,27.88)],
               ['inset','tile','base','strap','inner'],16,0,
               sectors=[base+f'lip {i//2}' for i in range(16)])
    for i in (0,1):
        half = rot@turn('z',180*i)
        body.frame(half)
        body.cell = base+f'wall {i}'
        body.lathe([(3.12,18.55),(3.80,18.55),(3.80,27.88),(3.12,27.88),(3.12,18.55)],
                   [None,'inner',None,'inner'],16,0,(-2,2))
        body.frame(half@turn('y',90))
        body.pad('wiring',-23.2,0,9.42,2.96,0,3.42,3.79,'inner')
        feed(body,half)
        for s in (-1,1):
            rail = half@turn('z',s*45)
            body.frame(rail@turn('y',90)@turn('z',90))
            body.cell = base+f'rail {i} {s}'
            body.pad('bolts',0,23.2,1.16,9.98,0,3.31,3.95,'strap')


def grip(body,sign):
    # Straight 45-degree cuts leave solid material under the magnet HP.
    shift = np.array([0.,5.01*sign])
    base = chamfer(5.5,2.8,.47)+shift
    bevel = chamfer(5.3,2.6,.45)+shift
    body.wall('inner',base,8.70,base,8.88)
    body.wall('strap',base,8.88,bevel,8.99)
    outline = np.array([[0,-1.30],[2.2,-1.30],[2.65,-.85],[2.65,.85],[2.2,1.30],[0,1.30]])
    chevron = np.array([[.88,-.73],[1.30,-.73],[2.03,0],[1.30,.73],[.88,.73],[1.61,0]])
    for side in (-1,1):
        mirror = np.array([side,1])*sign
        A,B,C,D,E,F = outline*mirror+shift
        lip = chevron*mirror+shift
        a,b,c,d,e,f = lip
        for points in [(A,a,f),(A,f,F),(F,f,e),(A,B,b,a),(B,C,b),(C,c,b),
                       (C,D,c),(D,d,c),(D,E,d),(E,F,e,d)]:
            xy = np.array(points[::side])
            body.face('inset',[(*p,8.99) for p in xy],(xy-shift)/[5.3,2.6]+.5)
        floor = (chevron*.96+[.058,0])*mirror+shift
        body.wall('inner',floor[::-side],8.865,lip[::-side],8.99)
        a,b,c,d,e,f = floor
        for points in [(a,b,c,f),(f,c,d,e)]:
            xy = np.array(points[::side])
            # Use the ochre plating above the landing stripe.
            uv = ((xy-shift)*mirror-[.88,-.73])/[1.15,1.46]
            body.face('yellow',[(*p,8.865) for p in xy],uv)


def selector(body):
    body.cell = 'Captive spindle'
    body.lathe([(1.15,-7.32),(1.15,7.32)],['tile'],16)
    shape = [(1.26,0),(1.57,1.97),(3.25,3.32),(3.25,6.12),(2.52,6.93),
             (-2.52,6.93),(-3.25,6.12),(-3.25,3.32),(-1.57,1.97)]
    path = np.array(shape+[(-x,-y) for x,y in shape])
    for label,side in [('A',I),('B',BACK)]:
        body.frame(side@turn('z',-90))
        body.cell = label+' collar'
        body.lathe([(1.15,7.09),(3.91,7.09),(4.05,7.18),(4.05,7.31),
                    (3.82,7.45),(3.82,7.49)],['inner','brass','brass','strap','edge'],20)
        body.disc('strap',3.82,7.49,20)
        # Concave outline: triangulate the waist separately from the broad grips.
        top = path*[.957,.98]
        for sign in (-1,1):
            body.cell = f'{label} grip {sign}'
            for k in range(9):
                a,b = path[[k,k+1]]*sign
                u,v = top[[k,k+1]]*sign
                body.face('base',[(*a,7.39),(*b,7.39),(*b,8.53),(*a,8.53)],
                          [[0,0],[1,0],[1,1],[0,1]])
                body.face('tile',[(*a,8.53),(*b,8.53),(*v,8.72),(*u,8.72)],
                          [[0,0],[.4,0],[.4,.03],[0,.03]])
            for ids in ([0,1,8,9],[1,2,7,8],[2,3,4,5,6,7]):
                xy = top[ids]*sign
                body.face('handle',[(*p,8.72) for p in xy],xy/[6.5,13.86]+.5)
                body.cap('strap',path[ids][::-1]*sign,7.39)
            grip(body,sign)
        body.cell = label+' hub'
        body.lathe([(1.51,8.70),(1.51,8.81),(1.36,8.88),(1.13,8.88),
                    (1.04,8.82),(.92,8.82),(.88,8.94),(.8,9)],
                   ['inner','strap','brass','strap','inner','brass','pin'],16)
        body.disc('pin',.8,9,16)


def generator(body):
    body.cell = 'Generator'
    body.lathe([(1.74,-5.80),(1.74,-6),(2.05,-6),(2.21,-5.66),(2.21,-5.14),
                (2.38,-5.04),(2.45,-4.92),(2.45,-4.28),(2.35,-4.17),(2.21,-4.11),
                (2.21,3.10),(2.36,3.21),(2.45,3.29),(2.45,3.97),(2.36,4.06),
                (2.24,4.15),(2.24,5.18),(2.50,5.33),(2.50,5.83),(2.39,5.96),
                (2.07,5.96),(2.0,6)],
               ['edge','brass','strap','enamel','edge','strap','base','strap','edge',
                'enamel','edge','strap','base','strap','edge','inner','strap','cable',
                'brass','brass','strap'],16,0)
    body.disc('handle',2,6,16,offset=0)
    body.disc('inner',1.74,-5.80,16,True,0)
    body.frame(BACK)
    for a in range(0,360,60):
        body.pin(1.13*cos(radians(a)),1.13*sin(radians(a)),.225,5.79,6)
    body.pin(0,0,.42,5.79,5.92,8)


def hardpoints(scale=1):
    points = []
    def add(owner,name,p,rot=I):
        points.append(dict(owner=owner,name=name,kind='Fixed',pos=(np.asarray(p)*scale).tolist(),orientation=rot.tolist()))
    for owner in ('Root','Generator'):
        add(owner,'HpRoot',[0,0,0])
        add(owner,'HpFX01',[0,0,0])
    add('Root','HpKeyAxis',[0,0,0])
    for i,rot in enumerate(SOCKETS,1):
        add('Root',f'HpGen{i:02}',24*rot[:,2],rot)
        add('Root',f'HpGen{i:02}_out',36*rot[:,2],rot)
    for name,side in [('A',I),('B',BACK)]:
        add('Key','HpKey'+name,side@[0,0,9],side)
        for i,x in enumerate((5.01,-5.01),1):
            add('Key',f'HpKey{name}{i:02}',side@[x,0,8.99],side)
    add('Generator','HpConnect',[0,0,0])
    add('Generator','HpGrip',[0,0,6])
    return points


def build():
    core,key,cell = Body(),Body(),Body()
    drum(core)
    for i,rot in enumerate(SOCKETS,1):
        socket(core,i,rot)
    selector(key)
    generator(cell)
    return dict(Root=core,Key=key,Generator=cell)

def distant(level):
    # Rebuild the profiles at lower radial resolution. Keep the windows open
    # and keep the two halves of the switch on their common spindle.
    core,key,cell = Body(),Body(),Body()
    core.lathe([(1.34,-7),(10,-7),(12,-4.55),(12,4.55),(10,7),(1.34,7),(1.34,-7)],
               ['recess','plate','tile','plate','recess','inner'])
    if level==1:
        for side in (I,BACK):
            for i in range(12):
                core.frame(side@turn('z',i*30))
                core.cap('lamp',chamfer(2.52,.83,0)+[0,8.89],7.04)
    n = 16 if level==1 else 8
    bore = 3.12 if level==1 else 3.26
    for rot in SOCKETS:
        core.frame(rot)
        core.lathe([(5.48,10.5),(3.96,13.4),(4,18.55),(bore,18.55),(bore,17.92)],
                   ['plate','tile','tile','inner'],n,0)
        core.disc('recess',bore,17.92,n,offset=0)
        core.lathe([(bore,27.88),(4,27.88),(4,29),(bore,29),(bore,27.88)],
                   ['inner','tile','tile','inner'],n,0)
        for side in (0,180):
            half = rot@turn('z',side)
            core.frame(half)
            core.lathe([(bore,18.55),(3.8,18.55),(3.8,27.88),(bore,27.88),(bore,18.55)],
                       [None,'inner',None,'inner'],n,0,(-n//8,n//8))
            if level==1:
                core.frame(half@turn('y',90))
                core.pad('wiring',-23.2,0,9.42,2.96,0,3.42,3.79,'inner')

    key.lathe([(1.15,-7.42),(1.15,7.42)],['inner'],8)
    for side in (I,BACK):
        key.frame(side)
        if level==1:
            key.lathe([(4,7.1),(4,7.6)],['tile'],12)
            key.disc('tile',4,7.6)
            key.disc('tile',4,7.1,back=True)
        xy = chamfer(13.86,6.5,.87)
        key.wall('inner',xy,7.39,xy,8.99)
        key.cap('inner',xy[::-1],7.39)
        key.cap('handle',xy,8.99)
        if level==1:
            key.disc('pin',1.18,9,8)
    if level==1:
        cell.lathe([(2.17,-6),(2.45,-5),(2.45,-4.2),(2.21,-4),(2.21,3.1),
                    (2.45,3.25),(2.45,4),(2.24,4.1),(2.24,5.3),(2.50,5.4),(2.5,6)],
                   ['enamel','base','inner','enamel','inner','base','inner','inner','tile','tile'],12,0)
        cell.disc('handle',2.5,6,12,offset=0)
        cell.disc('inner',2.17,-6,12,True,0)
    else:
        cell.lathe([(2.34,-6),(2.34,5.24),(2.5,6)],['enamel','handle'],8,0)
        cell.disc('handle',2.5,6,8,offset=0)
        cell.disc('inner',2.34,-6,8,True,0)
    return dict(Root=core,Key=key,Generator=cell)


def outlines(owner):
    points,pairs = [],[]
    def tube(rot,radius,lo,hi,n):
        first = len(points)
        for z in (lo,hi):
            start = len(points)
            for i in range(n):
                a = 2*pi*i/n
                points.append(rot@[radius*cos(a),radius*sin(a),z])
                pairs.append((start+i,start+(i+1)%n))
        for i in range(0,n,n//4):
            pairs.append((first+i,first+n+i))
    if owner=='Root':
        tube(I,12,-5,5,12)
        for rot in SOCKETS:
            tube(rot,4,11.5,29,8)
    elif owner=='Key':
        for side in (I,BACK):
            start = len(points)
            for i,(x,y) in enumerate(chamfer(13.86,6.5,.87)):
                points.append(side@[x,y,9])
                pairs.append((start+i,start+(i+1)%8))
    else:
        tube(I,2.5,-6,6,8)
    return points,pairs
