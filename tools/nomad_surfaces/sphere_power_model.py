"""Solid Dyson power plant K and tower G. All dimensions in metres.

Design frame: right, up, towards the pilot. Native origin (-24750, 0, 0).
Each section has an explicit pivot and is exported without placement rotation.
"""
from collections import defaultdict

import numpy as np
from scipy.spatial.transform import Rotation


SILVER = 'detailmap_dyson_skin05'
BASALT = 'detailmap_dyson_skin03'
SLATE = 'detailmap_dyson_skin01'
BELT = 'detailmap_dyson_dtl2_128'
ORIGIN = np.array([-24750, 0, 0])
AXES = np.array([-1, 1, -1])
X, Y, Z = np.eye(3)


def unit(v):
    return v / np.linalg.norm(v)


def rectangle(a, b, cut):
    return np.array([[-a+cut,-b], [a-cut,-b], [a,-b+cut], [a,b-cut],
                     [a-cut,b], [-a+cut,b], [-a,b-cut], [-a,-b+cut]])


def polygon(sides):
    t = np.arange(sides) * 2*np.pi / sides + np.pi / sides
    return np.column_stack((np.cos(t), np.sin(t)))


def bevel(shape, fraction):
    # Split each arris into a narrow facet without rounding the primary faces.
    d = (np.roll(shape, -1, axis=0) - shape) * fraction
    return np.stack((shape - np.roll(d, 1, axis=0), shape + d), axis=1).reshape(-1, 2)


class Section:
    def __init__(self, name, pivot, lod):
        self.name = name
        self.pivot = np.array(pivot)
        self.lod = lod
        self.far = lod==2
        self.faces = defaultdict(list)
        self.cells = []
        self.labels = []

    def face(self, material, points, uv):
        for i in range(1, len(points)-1):
            ids = [0,i,i+1]
            xyz = points[ids]
            normal = np.cross(xyz[1]-xyz[0], xyz[2]-xyz[0])
            assert np.linalg.norm(normal) > .001, (self.name, points)
            normal = np.tile(unit(normal), (3,1))
            self.faces[material].append(np.column_stack((xyz, normal, uv[ids])))

    def skin(self, label, rings, sides, cap=SILVER, span=410., split=False):
        # Rings run counterclockwise looking back towards the start.
        # The longitudinal coordinate follows each corner through every bend.
        rings = np.array(rings)
        # On the intermediate mesh join the two bevel edges at their midpoint.
        # These rings stay within the corresponding full-detail SUR solid.
        if self.lod==1 and rings.shape[1]==16:
            rings = (rings[:,0::2]+rings[:,1::2])*.5
            if label=='Sleeve':
                rings = rings[[0,2,3,5]]
                sides = [SLATE,SILVER,SLATE]
        count = rings.shape[1]
        run = np.vstack((np.zeros(count), np.cumsum(np.linalg.norm(np.diff(rings,axis=0),axis=2),axis=0)))
        for k, (a,b,style) in enumerate(zip(rings[:-1],rings[1:],sides,strict=True)):
            for i in range(count):
                j = (i+1) % count
                panel = np.array([a[i],a[j],b[j],b[i]])
                mat = style[i] if isinstance(style,list) else style
                d = unit(a[j]-a[i])
                h = panel - a[i]
                u = h @ d
                t = np.linalg.norm(h - np.outer(u,d),axis=1)
                if mat == BELT:
                    uv = np.column_stack((u,t)) * (.605 / t.max()) + [0,.37]
                else:
                    # Compute a local isometric chart for shoulders, tapers and mitres.
                    # Equal-width pipe runs share V on both sides of each joint.
                    uv = np.column_stack((u,t+run[k,i])) / span
                    if split:
                        side = unit(b[i]-a[i])
                        start = (a[j]-a[i]) @ side
                        uv[:,0] = [0, np.linalg.norm(a[j]-a[i]-side*start)/span,
                                   np.linalg.norm(a[j]-a[i]-side*start)/span, 0]
                        uv[:,1] = (h @ side + run[k,i]) / span
                self.face(mat,panel,uv)
        for end in (rings[0,::-1], rings[-1]):
            u = unit(end[1]-end[0])
            v = unit(np.cross(np.cross(u,end[2]-end[1]),u))
            self.face(cap,end,(end-end.mean(0)) @ np.column_stack((u,v)) / span)
        if split:
            for a,b in zip(rings,rings[1:]):
                self.cells.append(np.vstack((a,b)))
        else:
            self.cells.append(rings.reshape(-1,3))
        self.labels.extend([label]*(len(rings)-1 if split else 1))

    def lathe(self, label, base, profile, sides=8, ratio=1., axis=Y):
        # For a vertical axis the planar coordinates are X and -Z.
        u = unit(np.cross(axis,Z if abs(axis[2]) < .9 else -Y))
        v = np.cross(axis,u)
        shape = polygon(sides)
        if not self.far:
            shape = bevel(shape,.065)
        cross = np.outer(shape[:,0],u)+np.outer(shape[:,1]*ratio,v)
        rings = [np.array(base)+axis*h+cross*r for h,r,m in profile]
        self.skin(label,rings,[m for h,r,m in profile[1:]])

    def spire(self, base, width, depth, height, lean, yaw=0):
        rotation = Rotation.from_euler('y',yaw,degrees=True).as_matrix()
        cut = min(width,depth)*.13
        shape = rectangle(width/2,depth/2,cut)
        cross = np.column_stack((shape[:,0],np.zeros(8),-shape[:,1])) @ rotation.T
        profile = [(0,1.08),(.20,1),(.91,.58),(1,.40)]
        if self.far:
            profile = [(0,1.08),(1,.47)]
        rings = [base+cross*scale+np.array([lean*t,height*t,0]) for t,scale in profile]
        self.skin('Pylon',rings,[SILVER]*(len(rings)-1),span=345)

    def chevrons(self, center, lower, upper, ratio=1.):
        # A shallow V locked into each broad sloping face of a bell.
        height,radius = lower
        top,outer = upper
        shape = rectangle(.062*outer,.049*outer,.022*outer)
        if self.far:
            shape = shape[[0,2,4,6]]
        for normal in (Z,-Z,X,-X):
            tangent = np.cross(Y,normal)
            for sign in (-1,1):
                rings = []
                for t,sweep in [(0,.056),(1,.26)]:
                    mid = normal * ((radius+(outer-radius)*t)*np.cos(np.pi/8))
                    mid += tangent * (sweep*outer*sign)
                    ring = mid + np.outer(shape[:,0],tangent) - np.outer(shape[:,1],normal)
                    rings.append(center + Y*(height+(top-height)*t) + ring*[1,1,ratio])
                self.skin('Keystone',rings,[SLATE],cap=BASALT,span=350)

    def pipe(self, path, radius, cuffs=(), socket=False):
        points = np.array(path,float)
        directions = np.diff(points,axis=0)
        directions /= np.linalg.norm(directions,axis=1)[:,None]
        first = directions[0]
        u = unit(np.cross(first,Z if abs(first[2])<.9 else Y))
        v = np.cross(first,u)
        shape = polygon(8)
        if self.lod==0:
            shape = bevel(shape,.11)
        cross = radius*(np.outer(shape[:,0],u)+np.outer(shape[:,1],v))
        rings = [points[0]+cross]
        for i,(before,after) in enumerate(zip(directions,directions[1:]),1):
            normal = unit(before+after)
            # Intersection with the shared bisector gives identical cuts at a bend.
            miter = cross - np.outer(cross @ normal,before)/(before@normal)
            rings.append(points[i]+miter)
            cross = miter - np.outer(miter @ after,after)
        rings.append(points[-1]+cross)
        side = [SILVER,SLATE,SILVER,SILVER,SILVER,SLATE,SILVER,SILVER]
        if self.lod==0:
            side = [m for mat in side for m in (SILVER,mat)]
        self.skin('Duct',rings,[side]*len(directions),span=375,split=True)
        for segment,t in cuffs:
            if self.far:
                continue
            axis = directions[segment]
            center = points[segment]*(1-t)+points[segment+1]*t
            self.lathe('Sleeve',center,[(radius*x,radius*y,m) for x,y,m in [
                (-.36,1.01,SLATE),(-.28,1.12,SLATE),(-.21,1.15,SILVER),
                (.21,1.15,SILVER),(.28,1.12,SILVER),(.36,1.01,SLATE)]],axis=axis)
        if socket:
            self.anchor(points[-1],directions[-1],radius)

    def anchor(self, end, axis, radius):
        # Wall planes vary with the orientation of the adjacent 1650 m field cell.
        # Seat the wide backplate across that relief; only the throat projects.
        profile = [(-230,1.75,SLATE),(385,1.75,BASALT),(443,1.62,SILVER),
                   (447,1.42,SLATE),(500,1.36,BASALT),(504,1.21,SILVER),
                   (590,1.13,SLATE),(624,.99,SILVER)]
        if self.far:
            profile = [profile[i] for i in (0,1,3,7)]
        self.lathe('Wall seat',end,[(h,r*radius,m) for h,r,m in profile],axis=-axis)


def compressor(body):
    # Broad, stepped casing. Its dark lower skirt has a single blue gasket.
    outline = rectangle(1470,690,310)
    if not body.far:
        outline = bevel(outline,.05)
    cross = np.column_stack((outline[:,0],np.zeros(len(outline)),-outline[:,1]))
    center = np.array([-1650,1450,0])
    profile = [(-604,.66,BASALT),(-558,.76,SLATE),(-311,.952,BASALT),
               (-215,1.,BASALT),(-112,.988,BELT),(-100,1.025,SLATE),
               (-34,1.035,SILVER),(252,1.,SLATE),(459,.81,SILVER),(485,.77,SILVER)]
    if body.far:
        profile = [profile[i] for i in (0,3,4,6,7,9)]
    body.skin('Pressure housing',[center+h*Y+cross*s for h,s,m in profile],
              [m for h,s,m in profile[1:]],span=445)
    # Inclined braces wrap over both cheeks and the roof. Each is a closed rib.
    for i,x in enumerate([-2650,-1980,-1310,-640]):
        width = 206-i*12
        rise = 735-57*i
        shape = rectangle(width,802,84)
        if not body.far:
            shape = bevel(shape,.075)
        rib = np.column_stack((shape[:,0],np.zeros(len(shape)),-shape[:,1]))
        levels = [(0,1.),(.12,1.014),(.69,.957),(.96,.75),(1,.69)]
        if body.far:
            levels = [(0,1.),(.69,.925),(1,.69)]
        rings = [np.array([x-355*t,1350+rise*t,0])+rib*s for t,s in levels]
        body.skin('Raked rib',rings,[SILVER]*(len(rings)-1),span=382)
    for x in [-2420,-2020,-1140,-740]:
        shape = rectangle(97,692,57)
        cross = np.column_stack((shape[:,0],np.zeros(8),-shape[:,1]))
        levels = [(0,.58),(.17,.78),(.88,.994),(1,1.)]
        if body.far:
            levels = [(0,.63),(1,1.)]
        rings = [np.array([x-170+171*t,791+438*t,0])+cross*s for t,s in levels]
        body.skin('Under rib',rings,[SLATE]*(len(rings)-1),cap=BASALT,span=385)
    # A reduced throat points down to the distributor.
    body.pipe([(-650,1460,0),(-100,1460,0),(640,760,0),(1320,670,0)],456,[(1,.52)])


def manifold(body):
    center = np.array([1460,520,0])
    profile = [(-1040,103,BASALT),(-845,300,BASALT),(-330,808,BASALT),
               (-217,905,BASALT),(-47,976,SLATE),(19,971,BELT),(36,1014,SLATE),
               (110,1014,SILVER),(301,700,SILVER),(330,661,SILVER)]
    if body.far:
        profile = [profile[i] for i in (0,3,4,5,7,9)]
    body.lathe('Distributor',center,profile,ratio=.90)
    body.chevrons(center,(-845,300),(-330,808),.90)
    for x,z,w,d,h,lean,angle in [(-280,-212,537,475,907,76,-14),(110,8,454,504,629,90,16),
                                 (368,-288,359,399,828,-50,20),(478,166,322,350,504,-47,-3),
                                 (-285,294,430,330,527,103,10)]:
        body.spire(center+[x,165,z],w,d,h,lean,angle)


def tower(body):
    center = np.array([-2720,0,-5775])
    # The two collars touch the solid shaft. Their blue bands are opaque.
    shaft = [(-3820,641,BASALT),(-2930,641,BASALT),(-2804,523,SILVER),
             (-2762,523,SLATE),(-2590,387,SILVER),(-2350,387,SLATE),
             (-2120,346,SILVER),(-1350,346,SILVER),(-470,454,SILVER),
             (-305,402,SLATE),(785,402,SILVER),(1100,495,SLATE)]
    if body.far:
        shaft = [shaft[i] for i in (0,1,4,7,9,10,11)]
    body.lathe('Solid spindle',center,shaft)
    for y,r in [(-675,773),(1080,941)]:
        profile = [(-.98,.44,BASALT),(-.87,.52,SLATE),(-.35,.90,BASALT),
                   (-.22,1,BASALT),(-.10,1,SLATE),(.036,.944,BELT),
                   (.054,.981,SLATE),(.112,.966,SILVER),(.31,.595,SILVER),(.34,.548,SILVER)]
        if body.far:
            profile = [profile[i] for i in (0,3,4,5,7,9)]
        body.lathe('Pressure bell',center+y*Y,[(h*r,w*r,m) for h,w,m in profile])
        body.chevrons(center+y*Y,(-.87*r,.52*r),(-.35*r,.90*r))
    body.spire(center+[-209,1290,25],504,501,847,29,-12)
    body.spire(center+[238,1280,-80],369,413,584,-32,7)


def k_core(lod=0,inlet_path=None,cuff=(0,.57)):
    sections = []
    def section(name,pivot):
        part = Section('sph_'+name,pivot,lod)
        sections.append(part)
        return part

    # K. The pilot approaches from +Z. Leave the centre below the plant clear.
    inlet = section('k_inlet',(-3980,1580,270))
    if inlet_path is None:
        inlet_path = [(-2670,1450,0),(-3710,1450,0),(-4370,1930,610),(-5180,1930,610)]
    inlet.pipe(inlet_path,446,[cuff],True)
    compressor(section('k_press',(-1340,1260,0)))
    manifold(section('k_hub',(1460,520,0)))
    low = section('k_return',(-160,100,730))
    low.pipe([(-1450,1220,201),(-1450,583,620),(-1160,-200,883),(-532,-624,980),
              (310,-624,980),(800,-401,818),(1210,132,312),(1300,375,130)],184,[(1,.55),(3,.53),(5,.55)])
    high = section('k_bridge',(-182,2100,-515))
    high.pipe([(-2090,1740,-330),(-2090,2130,-415),(-1670,2490,-595),(-812,2490,-630),
               (-260,2190,-630),(620,2190,-630),(1230,1720,-562),(1430,720,-498)],138,[(2,.49),(4,.55),(6,.51)])
    return sections


def build(far=False):
    """Original G and K preview, retained for comparing revisions."""
    lod = 2 if far else 0
    sections = k_core(lod)
    def section(name,pivot):
        part = Section('sph_'+name,pivot,lod)
        sections.append(part)
        return part

    upper = section('k_high',(3310,1440,-665))
    upper.pipe([(1710,537,-303),(2360,808,-686),(2870,1610,-990),
                (3370,1930,-1000),(4280,1930,-1000),(5180,1930,-1000)],225,[(1,.45),(3,.53)],True)
    middle = section('k_side',(3400,380,0))
    middle.pipe([(1930,440,0),(3150,440,0),(3760,385,-450),(5180,385,-450)],177,[(0,.78),(2,.40)],True)
    drain = section('k_drop',(3020,-1230,672))
    drain.pipe([(1820,382,251),(2800,33,630),(3340,-631,818),(3340,-1630,818),
                (2910,-2270,818),(2910,-3540,818)],236,[(0,.69),(2,.54),(4,.31)],True)

    # G. The tower is behind the laboratory, offset towards the entry side.
    tower(section('g_spindle',(-2720,-600,-5775)))
    loops = section('g_loops',(-2720,108,-5775))
    loops.pipe([(-3310,960,-5795),(-3830,960,-5915),(-4210,527,-6015),
                (-4210,-260,-6015),(-3770,-750,-5945),(-3110,-750,-5765)],180,[(2,.5)])
    loops.pipe([(-2190,960,-5635),(-1570,960,-5465),(-1130,540,-5295),
                (-1130,-233,-5295),(-1580,-750,-5465),(-2320,-750,-5645)],194,[(2,.5)])
    feeds = section('g_feeds',(-3090,-1290,-6420))
    feeds.pipe([(-3120,-850,-5745),(-3600,-1150,-5510),(-4270,-1550,-5040),
                (-5180,-1550,-5040)],129,[(1,.38)],True)
    feeds.pipe([(-2510,-831,-6175),(-2130,-1240,-6770),(-1350,-2060,-7300),
                (-1350,-2060,-8500)],148,[(1,.5)],True)
    return sections
