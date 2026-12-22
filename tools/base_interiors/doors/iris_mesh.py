"""Six independent iris leaves and the annular linkage of the Bretonian deck.
All lengths in room metres. XY is the original door plane, +Z faces the room.
"""
from math import pi, sin, cos, atan2, radians, sqrt
from collections import defaultdict
import numpy as np

CENTER = np.array([0., 3.57847, -28.74755])
RADIUS = 20.60
ARM = 3.25
SKEW = radians(9)
PITCH = radians(7)
STROKE = radians(55)
COUNT = 18
STEP = 2*pi / COUNT
ROWS = [(-.05,3.8),(3.68,9.0),(8.88,14.4)]
THICKNESS = .041
SLIDE = np.array([.55,-1.])


def travel(row, turn):
    # The rear two strips only start retracting behind the front strip
    # once their leading edge has left the circular throat.
    offset = RADIUS*(sin(SKEW+turn)-sin(SKEW))
    return max(0.,offset+ROWS[row][0]-15.26)

# UV swatches on the original bs_dock-12 sheet. The two columns on the
# right are the cut edges of the original DOOR1..4 meshes.
DARK = (.840, .326, .883, .452)
RIB = (.825, .248, .905, .978)
FACE = (.297, .172, .498, .217)
STEEL = (.535, .172, .703, .216)
ACCENT = (.116, .195, .137, .218)
BRASS = (.181, .093, .187, .101)
BLACK = (.059, .099, .082, .131)
LIGHT = 'lamp'


def polar(angle, r=1.):
    return np.array([r*cos(angle), r*sin(angle)])


def rotate(vertices, angle):
    return np.asarray(vertices) @ np.array([[cos(angle), sin(angle)], [-sin(angle), cos(angle)]])


def cam(turn):
    # The roller travels in a radial slot in the synchronising ring.
    return atan2(ARM*sin(PITCH+turn), RADIUS-ARM*cos(PITCH+turn))


def clip(points, axis, sign):
    result = []
    for a,b in zip(points, np.roll(points, -1, axis=0)):
        if sign*a[axis] >= 0:
            result.append(a)
        if a[axis]*b[axis] < 0:
            result.append(a+(b-a)*a[axis]/(a[axis]-b[axis]))
    return np.array(result)


def face_fan(points):
    # The follower strip is concave near the shaft. Pick a visible
    # corner before triangulating, and use it on both skins.
    for k in range(len(points)):
        xy=np.roll(points,-k,axis=0)
        edge=xy[1:]-xy[0]
        area=edge[:-1,0]*edge[1:,1]-edge[:-1,1]*edge[1:,0]
        if area.min()>=-1e-10:
            return xy
    raise ValueError('Blade outline needs another split at the shaft')


class Metal:
    def __init__(self):
        self.faces = defaultdict(list)

    def polygon(self, v, uv, lamp=False):
        for i in range(1,len(v)-1):
            ids = [0,i,i+1]
            tri = v[ids]
            normal = np.cross(tri[1]-tri[0],tri[2]-tri[0])
            length = np.linalg.norm(normal)
            if length < 1e-8:
                continue
            corners = np.column_stack((tri, np.tile(normal/length, (3,1)), uv[ids]))
            self.faces['light' if lamp else 'door'].append(corners)

    def face(self, xy, z, patch, back=False, coords=None):
        xy = np.asarray(xy)
        points = np.column_stack((xy,np.full(len(xy),z)))
        if coords is None:
            coords = (xy-xy.min(0))/np.maximum(np.ptp(xy,0),1e-8)
        if patch == LIGHT:
            uv = np.full((len(xy),2),.5)
        else:
            u,v,s,t = patch
            uv = coords*[s-u,t-v]+[u,v]
        if back:
            points,uv = points[::-1],uv[::-1]
        self.polygon(points,uv,patch==LIGHT)

    def sides(self, lower, upper, z0, z1, uv=RIB):
        u,v,s,t = uv
        for i in range(len(lower)):
            j=(i+1)%len(lower)
            pts = np.array([[*lower[i],z0],[*lower[j],z0],[*upper[j],z1],[*upper[i],z1]])
            self.polygon(pts,np.array([[u,v],[u,t],[s,t],[s,v]]))

    def solid(self, xy, z0, z1, patch, bevel=0., edge=DARK):
        # Convex outline, counter-clockwise seen from the hangar.
        points=np.asarray(xy,float)
        self.face(points,z0,DARK,back=True)
        self.sides(points,points,z0,z1-bevel,edge)
        top=points
        if bevel:
            center=points.mean(0)
            top=center+(points-center)*(1-bevel/(.5*np.ptp(points,0).min()))
            self.sides(points,top,z1-bevel,z1,STEEL)
        self.face(top,z1,patch)

    def pin(self, xy, radius, z0, z1, patch, count=12, bevel=.04):
        points = [xy+polar(i*2*pi/count,radius) for i in range(count)]
        self.solid(points,z0,z1,patch,bevel)

    def ring(self, inner, outer, z0, z1, patch, count=144):
        uv = np.array([[0,0],[1,0],[1,1],[0,1]])
        for i in range(count):
            a,b = polar(2*pi*i/count),polar(2*pi*(i+1)/count)
            plate=np.array([inner*a,outer*a,outer*b,inner*b])
            self.face(plate,z1,patch,coords=uv)
            self.face(plate,z0,DARK,back=True,coords=uv)
        for radius,sign in ((inner,-1),(outer,1)):
            rim=[polar(sign*i*2*pi/count,radius) for i in range(count)]
            self.sides(rim,rim,z0,z1,DARK)

    def groups(self, materials):
        return [dict(material=materials[k],unused=204, corners=np.array(v,'<f4')) for k,v in self.faces.items()]


def leaf(index, row):
    angle = index*pi/3
    pivot = polar(angle+SKEW,RADIUS)
    plate = Metal()
    # The leading edge is straight. Extend the tail past the neighbouring
    # leaf's edge to keep the six corners sealed throughout the stroke.
    lap = RADIUS*(2/sqrt(3)-cos(SKEW)-sin(SKEW)/sqrt(3))+.16
    outline=np.array([[-lap-.03,-.05],[19.,-.05],[21.,1.95],[21.,3.55],
                      [19.9,4.0],[15.2,7.50],[11.8,11.3],[14.4/sqrt(3)-lap,14.4]])
    low, high = ROWS[row]
    outline=clip(outline-[0,low],1,1)+[0,low]
    outline=clip(outline-[0,high],1,-1)+[0,high]
    # Split exactly along both mirror lines of the original crest.
    world=rotate(outline,angle)
    for sx in (-1,1):
        half=clip(world,0,sx)
        if len(half)<3:
            continue
        for sy in (-1,1):
            quadrant=clip(half,1,sy)
            if len(quadrant)<3:
                continue
            quadrant=face_fan(quadrant)
            uv=np.abs(quadrant)*[.0508,.05055]+[.0006,.231]
            uv=np.clip(uv,0,.998)
            front=np.column_stack((quadrant-pivot,np.zeros(len(quadrant))))
            plate.polygon(front,uv)
            back=np.r_[0,np.arange(len(front)-1,0,-1)]
            plate.polygon(front[back]-[0,0,THICKNESS],uv[back])
    plate.sides(world-pivot,world-pivot,-THICKNESS,0.)
    # A recessed dark seal and a narrow polished lip along the opening.
    for y0,y1,patch in ((-.045,.115,BLACK),(.115,.155,STEEL)) if row==0 else ():
        edge=np.array([[-lap+.17,y0],[18.8,y0],[18.8,y1],[-lap+.24,y1]])
        plate.face(rotate(edge,angle)-pivot,.005,patch)
    a,b=low+.03,high-.03
    rear=np.array([[a/sqrt(3)-lap,a],[a/sqrt(3)-lap+.11,a],
                   [b/sqrt(3)-lap+.11,b],[b/sqrt(3)-lap,b]])
    plate.face(rotate(rear,angle)-pivot,.006,BLACK)
    return plate,pivot


def casing():
    part=Metal()
    # Two cheeks of the rear cartridge fit between the original deck
    # floor and the outer passage. The slot is open to the full throat.
    part.ring(14.94,22.26,-28.131,-28.082,FACE)
    part.ring(14.94,22.26,-29.245,-29.185,FACE)
    part.ring(22.13,22.26,-29.185,-28.131,DARK)
    part.ring(15.15,15.25,-28.081,-28.074,BRASS)
    # The fixed inner and outer lips capture the moving annulus.
    part.ring(16.52,22.26,-26.115,-25.94,DARK)
    part.ring(16.52,16.96,-25.93,-25.28,STEEL)
    part.ring(16.55,16.65,-25.28,-25.24,BRASS)
    part.ring(20.13,22.32,-25.93,-25.31,FACE)
    part.ring(21.86,22.37,-25.30,-25.12,STEEL)
    part.ring(21.68,21.82,-25.305,-25.26,BLACK)
    for j in range(COUNT):
        angle=SKEW+STEP*j
        center=polar(angle,RADIUS)
        part.pin(center,.89,-25.28,-25.04,DARK,16)
        part.pin(center,.41,-25.03,-24.60,STEEL,12)
        part.pin(center,.52,-24.60,-24.47,BRASS,12)
        part.pin(center,.34,-24.47,-24.42,DARK,8)
        part.pin(center,.155,-24.42,-24.36,ACCENT,6,.02)
        # Latch bays between adjacent shafts.
        pad=np.array([[20.35,-1.89],[21.52,-2.16],[21.52,1.88],[20.35,1.60]])
        part.solid(rotate(pad,angle+STEP/2),-25.30,-25.14,RIB,.055)
        part.pin(polar(angle+STEP/2,21.04),.19,-25.14,-25.07,LIGHT,8,.02)
    return part


def race():
    part=Metal()
    part.ring(17.00,20.06,-25.89,-25.62,DARK)
    for i in range(COUNT):
        angle=SKEW+STEP*i+cam(0.)
        # Clear radial track for the end of the lever as its radius changes.
        channel=np.array([[17.08,-.42],[19.98,-.42],[19.98,.42],[17.08,.42]])
        part.face(rotate(channel,angle),-25.61,BLACK)
        for side in (-1,1):
            y=side*.51
            runner=np.array([[17.10,y-.075],[19.98,y-.075],[19.98,y+.075],[17.10,y+.075]])
            part.solid(rotate(runner,angle),-25.61,-25.48,STEEL,.03)
        wing=np.array([[17.1,-1.05],[19.48,-1.72],[19.87,-1.25],[19.75,2.1],
                       [17.8,1.63],[17.1,.94]])
        part.solid(rotate(wing,angle+STEP/2),-25.61,-25.42,FACE,.10)
    return part


def crank(j):
    angle=SKEW+STEP*j
    m=Metal()
    a=angle-PITCH
    body=[[-ARM-.38,-.31],[-ARM,-.58],[-.47,-.87],[.39,-.63],
          [.73,-.17],[.62,.50],[.06,.83],[-.50,.75],[-ARM-.38,.33]]
    m.solid(rotate(body,a),-.175,.14,STEEL,.078)
    field=[[-ARM+.44,-.21],[-.86,-.46],[-.78,.44],[-ARM+.44,.22]]
    m.solid(rotate(field,a),.141,.186,DARK,.022)
    slash=[[-ARM+.57,-.06],[-1.09,-.13],[-1.07,.10],[-ARM+.57,.06]]
    m.face(rotate(slash,a),.191,BRASS)
    tip=polar(a,-ARM)
    m.pin(tip,.33,-.74,-.155,BRASS,12)
    m.pin(tip,.47,.14,.26,FACE,12)
    m.pin(tip,.25,.26,.305,BRASS,8,.018)
    return m,polar(angle,RADIUS)
