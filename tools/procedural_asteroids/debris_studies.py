"""Hand-built 50 m debris studies. Z up, metres. UVs measured from the top of the B atlas."""
import hashlib
import json
from pathlib import Path
from collections import defaultdict

import numpy as np
from numpy.linalg import norm
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/asteroid_debris'
REFS = TOPIC / 'concepts/series_02/refs'
OUT = TOPIC / 'prototypes/round_01'
IDS = ('D122', 'D130', 'D136', 'D139')
X, Y, Z = np.eye(3)
# Each rectangle contains the complete graphic, including its recessed border.
PLATE = (12, 513, 599, 1011)
SCRATCH = (11, 12, 599, 511)
NARROW = (648, 514, 1014, 1013)
MOTTLED = (1039, 511, 1617, 1011)
PIERCED = (1035, 11, 1616, 510)
DARK = (1660, 511, 2034, 1013)
INNER = (1720, 607, 1982, 925)
CROSS = (0, 1040, 256, 1300)
EDGE = (12, 1793, 1196, 2006)
CLAMP = (72, 1330, 936, 1756)
SILL = (32, 1646, 962, 1764)
SCAR = (1102, 563, 1505, 956)
RIB = (12, 1646, 1165, 2006)


def unit(v):
    return v / norm(v)


def rectangle(box):
    u,v,r,b = box
    return np.array([[u,b], [r,b], [r,v], [u,v]], float)


def strip(box, length, width, offset=0):
    # The rivet strips repeat horizontally. Keep the two rows straight.
    u,v,r,b = box
    span = length / width * (b-v)
    if box == CROSS:
        span = 256 * max(1, round(length / width))
    return (u+offset, v, u+offset+span, b)


class Part:
    def __init__(self, name):
        self.name = name
        self.faces = []
        self.hulls = []

    def face(self, corners, uv):
        p = np.array(corners, float)
        chart = np.array(uv, float)
        # A plain patch on a folded return can use a smaller crop. Fit the
        # physical outline inside its allotted rectangle without shearing it.
        axis = unit(p[1]-p[0])
        normal = unit(np.cross(axis,p[-1]-p[0]))
        plane = (p-p[0]) @ np.stack([axis,np.cross(normal,axis)]).T
        # Unfold the opposite corner about the diagonal of the two faces.
        if len(p)==4:
            diagonal = unit(plane[3]-plane[1])
            length = norm(plane[3]-plane[1])
            h = (norm(p[2]-p[1])**2-norm(p[2]-p[3])**2+length**2)/(2*length)
            perp = np.array([diagonal[1],-diagonal[0]])
            plane[2] = plane[1]+h*diagonal+perp*np.sqrt(max(0,norm(p[2]-p[1])**2-h*h))
        gradient = np.linalg.pinv(plane[1:])@(chart[1:]-chart[0])
        a,s,b = np.linalg.svd(gradient,full_matrices=False)
        distorted = s[0]>1.65*s[1]
        if len(p)==4:
            for i in range(4):
                edges = [i-1,(i+1)%4]
                rates = np.linalg.svd(np.linalg.pinv(p[edges]-p[i])@(chart[edges]-chart[i]),compute_uv=False)
                if rates[0]>1.84*rates[1]:
                    distorted = True
        if distorted and not (1040<=chart[:,1].min() and chart[:,1].max()<=1300):
            flat = plane @ a @ b
            span = np.ptp(flat,axis=0)
            scale = min(np.ptp(chart,axis=0)/span)
            chart = (flat-(flat.max(0)+flat.min(0))/2)*scale+(chart.max(0)+chart.min(0))/2
        self.faces.append((p,chart))

    def quad(self, a,b,c,d, box):
        self.face([a,b,c,d], rectangle(box))

    def band(self, a,b,c,d, box, offset=0):
        length = (norm(b-a)+norm(c-d))*.5
        width = (norm(d-a)+norm(c-b))*.5
        chart = strip(box, length, width, offset)
        self.quad(a,b,c,d,chart)
        return chart[2]-box[0]

    def collision(self, *sections):
        self.hulls.append(np.vstack(sections))


def girder(name, start, end, width, depth, normal, front=EDGE, torn=False):
    # Face width is perpendicular to the length. The other pair of faces
    # carries the darker metal of the side returns.
    obj = Part(name)
    a,b = np.array(start,float),np.array(end,float)
    axis = unit(b-a)
    side = unit(np.cross(normal,axis))
    facing = np.cross(axis,side)
    frame = np.array([side*width*x + facing*depth*y
                      for x,y in [(-.5,.5),(.5,.5),(.5,-.5),(-.5,-.5)]])
    base,tip = frame+a,frame+b
    if torn:
        tip += np.outer([.15,-.23,.32,-.1],axis*width)
    for i in range(4):
        j = (i+1)%4
        obj.band(base[i],tip[i],tip[j],base[j],front if i%2==0 else SILL)
    obj.quad(*base, INNER)
    obj.quad(*tip, SCAR)
    obj.collision(base,tip)
    return obj


def peel(name, root, bend, tip, breadth, normal, thickness):
    # Torn folded metal. One side projects further than the other at the lip.
    p = np.array([root,bend,tip],float)
    span = np.array(breadth,float)
    n = np.array(normal,float)*thickness
    cross = []
    for i,point in enumerate(p):
        a = point-span*(.50,.49,.28)[i]
        b = point+span*(.50,.48,.25)[i]
        if i==2:
            b += (p[1]-p[2])*.44+n*.61
        cross.append(np.array([a,b,b-n,a-n]))
    return bent_wall(name,cross,[MOTTLED,SCAR],False,False)


def tube(name, start, end, across, sides, radius, thickness, coarse, collar=False, lean=False):
    obj = Part(name)
    start,end = np.array(start,float),np.array(end,float)
    axis = unit(end-start)
    right = unit(across-axis*np.dot(axis,across))
    up = np.cross(axis,right)
    angle = (np.arange(sides)+.5)*2*np.pi/sides
    rim = np.outer(np.cos(angle),right)+np.outer(np.sin(angle),up)
    near = start+rim*radius
    inner = start+rim*(radius-thickness)
    length = norm(end-start)
    # Inclined cuts open the mouth towards the forward view.
    uneven = np.array([.02,-.13,.14,-.07,.26,-.04,.18,-.21])[:sides]
    cut = uneven*radius*(1.55 if not coarse else 1.)
    if lean:
        cut += .31*radius*np.sin(angle)
    mouth = end+rim*radius+np.outer(cut,axis)
    lining = end+rim*(radius-thickness)+np.outer(cut-.08,axis)
    rings = [near]
    bands = []
    if collar:
        for t,r,tex in [(.11,1.02,DARK),(.17,1.18,SILL),(.45,1.18,CLAMP),(.53,1.0,EDGE)]:
            if coarse and t in (.11,.53):
                continue
            rings.append(start+(end-start)*t+rim*radius*r)
            bands.append(tex)
    if not collar and not coarse:
        # Girder sections seen on the sides of the damaged drum and tower.
        for t in ((.22,.44) if sides==8 else (.16,.32,.48,.64)):
            rings.append(start+(end-start)*t+rim*radius)
            bands.append(NARROW if sides==8 else DARK)
    shoulder = start+(end-start)*(.70 if lean else (.8 if sides==4 else .61))+rim*radius
    bands.append(DARK if collar or sides==4 else NARROW)
    rings.append(shoulder)
    for i in range(sides):
        j = (i+1)%sides
        for k,tex in enumerate(bands):
            a,b = rings[k],rings[k+1]
            if tex in (SILL,CLAMP,EDGE):
                obj.band(a[i],a[j],b[j],b[i],tex,i*260)
            elif not collar and sides==8 and i%2:
                obj.band(a[i],b[i],b[j],a[j],CROSS)
            elif sides==4:
                obj.quad(a[i],a[j],b[j],b[i],(1640,506,2040,1017) if (k+i)%3 else MOTTLED)
            else:
                obj.quad(a[i],a[j],b[j],b[i],tex)
        obj.band(near[i],near[j],inner[j],inner[i],SILL)
        # Matched barbs on both lips leave a solid fracture surface.
        outer = [mouth[i],mouth[j]]
        inside = [lining[i],lining[j]]
        if not coarse:
            bias = (.33,.59,.46,.68)[i%4]
            chip = axis*radius*(-.32,.27,-.32,-.17,.19,-.28,.27,-.25)[i]
            outer.insert(1, mouth[i]*(1-bias)+mouth[j]*bias+chip)
            inside.insert(1, lining[i]*(1-bias)+lining[j]*bias+chip*.86)
        for k in range(len(outer)-1):
            obj.band(outer[k],outer[k+1],inside[k+1],inside[k],SCAR,0)
        for lower,row,tex in [(inner,inside,INNER),(shoulder,outer,DARK if collar else MOTTLED)]:
            if sides==4 and lower is shoulder:
                tex = DARK
            # Map the broken edge by its actual position along the wall.
            p = np.vstack([lower[i],lower[j],row[::-1]])
            t = unit(lower[j]-lower[i])
            q = (p-lower[i]) @ np.stack([t,axis]).T
            size = np.ptp(q,axis=0)
            u,v,r,b = tex
            if lower is inner:
                u,v,r,b = 1702,564,2002,969
                uv = np.array([1850,b])+((q-[size[0]/2,0])*[1,-1])*min(298/size[0],404/size[1])
            else:
                uv = np.array([u,b])+q/size*[r-u,v-b]
            if len(row)==2:
                obj.face(p,uv)
            else:
                for ids in ([0,1,3],[1,2,3],[0,3,4]):
                    obj.face(p[ids],uv[ids])
        # Each wall gets its own collision slab. Never fill the bore.
        obj.collision(near[[i,j]],inner[[i,j]],outer,inside,*[r[[i,j]] for r in rings[1:]])
    return obj


def backing(name,quads):
    # Dark inset core visible through the cut-outs in the truss atlas.
    obj = Part(name)
    for front,rear in quads:
        obj.quad(*front,DARK)
        obj.quad(*rear,INNER)
        for i in range(4):
            j = (i+1)%4
            obj.band(front[i],front[j],rear[j],rear[i],SILL)
    return obj


def bent_wall(name, stations, panels, coarse, torn=True):
    # Each station has four corners: front lower / upper, back upper / lower.
    obj = Part(name)
    offsets = [0.]*4
    for i,(a,b) in enumerate(zip(stations,stations[1:])):
        panel = panels[i]
        if panel == CROSS:
            obj.band(a[0],a[1],b[1],b[0],CROSS,0)
        elif name=='Offset wheel sector' and i<4:
            obj.quad(a[0],a[1],b[1],b[0],NARROW if i==0 else (1640,511,2034,1013))
        else:
            obj.quad(a[0],b[0],b[1],a[1],panel)
        if panel==CROSS:
            obj.band(a[3],a[2],b[2],b[3],CROSS,0)
        else:
            obj.quad(a[3],b[3],b[2],a[2],DARK if i%2==0 else INNER)
        for j in (1,3):
            k = (j+1)%4
            trim = RIB if name=='Offset wheel sector' else EDGE
            offsets[j] = obj.band(a[j],b[j],b[k],a[k],trim,offsets[j])
        obj.collision(a,b)
    for index,neighbour in ((0,1),(-1,-2)):
        a = stations[index]
        if coarse or not torn:
            obj.quad(*a,INNER)
            continue
        direction = unit(a.mean(axis=0)-stations[neighbour].mean(axis=0))
        peaks = []
        for i in range(4):
            j = (i+1)%4
            ridge = (a[i]+a[j])*.5 + direction*(2.5,.81,1.66,1.32)[i]
            obj.face([a[i],ridge,a[j]],[[1180,720],[1340,593],[1480,720]])
            peaks.extend([a[i],ridge])
        center = a.mean(axis=0)-direction*.86
        for i,point in enumerate(peaks):
            obj.face([point,peaks[(i+1)%8],center],[[1700,740],[1910,740],[1820,932]])
        obj.hulls[index] = np.vstack([obj.hulls[index],peaks])
    return obj


def half_rim(coarse):
    # In the vertical XZ plane the centre of the hub lies left of the arc.
    parts = [tube('Hollow shaft and collar',(-10.6,6,-10),(-10.6,-12.8,-10),X,8,6.65,1.06,coarse,True)]
    contour = [(-16.8,21.4,-15.6,14.4),(-4.2,21.4,-4.2,14.4),
               (1.7,21.4,.15,14.4),(15.1,11.1,9.6,7.85),
               (18.7,5.7,11.7,4.35),(18.7,-5.7,11.7,-5.4)]
    arc = []
    for x,z,u,v in contour:
        arc.append(np.array([[u,-4,v],[x,-4,z],[x,3,z],[u,3,v]],float))
    parts.append(bent_wall('Offset wheel sector',arc,[PLATE,CROSS,MOTTLED,CROSS,NARROW],coarse))
    parts.append(girder('High spoke',(-10.4,0,-3.55),(-8.1,0,15.8),4.4,4.2,-Y,RIB))
    parts.append(girder('Diagonal spoke',(-4.9,0,-6.49),(13.7,0,3.8),4.1,4.35,-Y,RIB))
    parts.append(tube('Fractured spur',(-16.44,0,-6.98),(-21.05,0,.43),Y,4,2.54,.5,True))
    if not coarse:
        parts.append(peel('Outer split',(-14,-3.55,20.8),(-17.7,-3.95,21.1),(-20.1,-4.7,19.5),
                          (0,0,2.45),-Y,.49))
        parts.append(peel('Hanging skin',(15,-3.51,-4.65),(15,-3.92,-7.3),(14.6,-4.9,-9.6),
                          (4.1,0,0),-Y,.6))
    return parts


def crushed_drum(coarse):
    # Lower rim and buckled upper rim are independently drawn in plan.
    rings = [
        (-20,  8,-6, -19, 9, 9),(-22, -1,-9, -22, 0, 8),
        (-17,-10,-9, -17,-8, 8),(-14,-12,-9, -14,-9,7.3),
        ( -3,-11,-8,  -3,-8,4.8),( 4,-13,-10, 4,-8,.5),
        ( 7,-13,-10,  7,-8,1.1),(18, -6,-9, 16,-3,6.8),
        (20, -3,-9, 18,-1,7.3),(21,  9,-7, 18, 8,6.5),
        (17, 14,-5, 14,12,4)]
    stations = []
    for i,row in enumerate(rings):
        foot,head = np.array(row,float).reshape(2,3)
        l = np.array(rings[max(i-1,0)][:3])
        r = np.array(rings[min(i+1,len(rings)-1)][:3])
        inside = unit(np.cross(Z,r-l))*2.25
        stations.append(np.array([foot,head,head+inside,foot+inside]))
    shell = bent_wall('Crushed barrel',stations,
                      [NARROW,PLATE,CROSS,MOTTLED,NARROW,CROSS,PLATE,CROSS,MOTTLED,DARK],coarse)
    mast = tube('Sheared stanchion',(-3,4,-8.6),(10.2,-.55,20.9),X,8,5.65,1.0,coarse,lean=True)
    foot = girder('Barrel chord',(-20.65,2,-6.45),(19.1,3,-6.45),4.9,8.2,-Y)
    parts = [shell,mast,foot]
    if not coarse:
        parts.append(peel('Folded side flange',(-20.9,1,7.35),(-21.9,4,9.3),(-22.65,7,11.02),
                          (0,4.35,-1),-X,.57))
        parts.append(peel('Flaring rim',(17.6,4,6.23),(18.7,5.5,7.61),(20.5,5.6,8.52),
                          (0,5.8,0),Z,.68))
    for i in (2,5,7):
        a,b = stations[i:i+2]
        outer = np.array([a[0],b[0],b[1],a[1]])
        inner = np.array([a[3],b[3],b[2],a[2]])
        parts.append(backing('Recess behind seam '+str(i),
                             [(.68*outer+.32*inner,.32*outer+.68*inner)]))
    return parts

def folded_skin(coarse):
    # Rows follow the free upper edge, crown, fold, inner wall and return lip.
    # Each column is a hand-set cross section along the damaged cowling.
    stations = [
        [(-24,-10,10),(-23,4,12),(-17,8,3),(-19,6,-5),(-23,-4,-19)],
        [(-14,-10,12),(-14,4,13),(-14,8,4),(-14,6,-5),(-16,-4,-17)],
        [( -3,-10,11),( -3,4,12),( -3,8,3),( -3,6,-5),( -4,-3,-14)],
        [(  7, -9,10),(  7,4,11),(  7,8,2),(  7,6,-5),(  4,-2,-11)],
        [( 15, -7, 4),( 15,4, 6),( 15,8,1),( 15,6,-4),( 12, 2, -7)],
        [( 24, -6, 2),( 23,4, 3),( 20,7,0),( 19,6,-3),( 16, 3, -6)]]
    obj = Part('Bent top and short return')
    outside = np.array(stations,float)
    inside = outside+np.array([(0,0,-1.7),(0,-.8,-1.6),(0,-1.85,-.35),
                               (0,-1.75,.95),(0,-1.1,1.35)])
    charts = [[PLATE,NARROW,MOTTLED,PIERCED,SCRATCH],
              [NARROW,MOTTLED,PLATE,NARROW,MOTTLED],
              [DARK,INNER,DARK,INNER,DARK],
              [PLATE,NARROW,MOTTLED,SCRATCH,NARROW]]
    for j in range(4):
        for i in range(5):
            for skin in (outside,inside):
                box = charts[j][i]
                if skin is inside:
                    box = [PLATE,NARROW,MOTTLED,PIERCED,MOTTLED][i] if j==0 else (DARK if j==2 else MOTTLED)
                obj.quad(skin[i,j],skin[i+1,j],skin[i+1,j+1],skin[i,j+1],box)
        # One convex piece per fold, splitting the large transverse buckle.
        for start,end in ((0,4),(3,6)):
            obj.collision(outside[start:end,j:j+2].reshape(-1,3),inside[start:end,j:j+2].reshape(-1,3))
    for j in (0,-1):
        offset = 0
        for i in range(5):
            offset = obj.band(outside[i,j],outside[i+1,j],inside[i+1,j],inside[i,j],EDGE,offset)
    for i,sign in [(0,-1),(-1,1)]:
        for j in range(4):
            a,b = outside[i,j:j+2]
            c,d = inside[i,j:j+2]
            if coarse:
                obj.band(a,b,d,c,SILL)
                continue
            # A torn sheet is closed along the fracture, with alternating folds.
            tip = sign*X*(2.15,1.14,1.87,2.7)[j]+Y*(.3 if j%2 else -.6)
            tooth = .59*a+.41*b+tip
            lining = .59*c+.41*d+tip*.85
            obj.face([a,tooth,b],[[1190,742],[1310,598],[1490,742]])
            obj.face([c,lining,d],[[1710,851],[1830,712],[1980,851]])
            obj.band(a,tooth,lining,c,SILL)
            obj.band(tooth,b,d,lining,SILL)
            hull = obj.hulls[2*j+int(sign>0)]
            obj.hulls[2*j+int(sign>0)] = np.vstack([hull,tooth,lining])
    support = girder('Single diagonal brace',(-17,-4.05,-16.24),(-7.35,-8.2,10.64),4.3,3.8,-Y,CROSS)
    parts = [obj,support]
    if not coarse:
        # Distinct doubled seams on the free edge and the short lower return.
        parts.append(girder('Torn edge of lower lip',(-22.8,-4.3,-17.8),(-3.9,-3.15,-13.1),
                            2.45,1.68,-Y,EDGE,True))
        parts.append(girder('Broken return',(-22.35,-4.42,-17.7),(-25.65,-4.8,-20.4),
                            2.16,1.52,-Y,SILL,True))
        parts.append(girder('Delaminated corner',(-21,-7.41,9.3),(-26.7,-8.3,6.1),
                            1.23,4.55,-Y,EDGE,True))
        parts.append(peel('Torn lip',(-21,-1.7,-17.35),(-24.6,-2.62,-19.12),(-26.9,-4.6,-22.94),
                          (0,3.5,1.3),-Z,.48))
        parts.append(peel('Outer return',(-21,1.6,-13.1),(-23.3,1.24,-15.86),(-23.95,1.67,-19.3),
                          (0,3.7,1.4),-Z,.84))
        parts.append(peel('Peeling upper skin',(-22,-3.6,10.36),(-25.08,-3.31,9.95),(-27.6,-3.7,7.1),
                          (0,4.25,.84),Z,.69))
    return parts


def platform(name, origin, run, depth, width, coarse, upper):
    obj = Part(name)
    u = unit(np.array(run,float))
    v = Y
    normal = np.cross(u,v)
    origin = np.array(origin,float)
    length = norm(run)
    spans = [0,.28,.59,1]
    across = [0,.36,1]
    sections = []
    for i,du in enumerate(spans):
        row = []
        for j,dv in enumerate(across):
            offset = 0
            if i==0:
                offset = (1.7,-.85,2.3)[j]
            if i==3 and not upper:
                offset = (-2.4,.15,0)[j]
            p = origin+(length*du+offset)*u+dv*depth*v
            row.append([p-normal*width,p])
        sections.append(row)
    deck = np.array(sections)
    # Front and far rows of plating share real, slightly torn end points.
    for i in range(3):
        for j in range(2):
            for k in (0,1):
                a,b,c,d = deck[i,j,k],deck[i+1,j,k],deck[i+1,j+1,k],deck[i,j+1,k]
                if k==0:
                    obj.quad(a,b,c,d,[DARK,INNER,MOTTLED][i])
                elif upper:
                    obj.band(a,d,c,b, (18,1327,2002,2007),390*j+540*i)
                elif j==0:
                    obj.band(a,b,c,d,CLAMP,540*i)
                else:
                    obj.quad(a,b,c,d,[PLATE,NARROW,MOTTLED][i])
    for j in (0,2):
        for i in range(3):
            a,b = deck[i,j]
            d,c = deck[i+1,j]
            obj.band(a,d,c,b,CROSS,256*i)
    obj.collision(deck.reshape(-1,3))
    for i in (0,-1):
        for j in range(2):
            a,b = deck[i,j]
            d,c = deck[i,j+1]
            if coarse or i==-1 and upper:
                obj.band(a,d,c,b,EDGE)
                continue
            sign = -1 if i==0 else 1
            tear = sign*u*(1.65 if j==0 else 2.5)
            high = (b+c)*.5+tear+normal*.45
            low = (a+d)*.5+tear*.68+normal*.33
            obj.face([b,high,c],[[1090,710],[1250,572],[1470,710]])
            obj.face([a,low,d],[[1730,770],[1870,645],[1980,770]])
            obj.band(a,low,high,b,INNER)
            obj.band(low,d,c,high,INNER)
            obj.hulls[0] = np.vstack([obj.hulls[0],high,low])
    return obj


def fallen_span(coarse):
    upright = tube('Ripped square post',(15.3,6.45,-17.6),(15.3,6.45,27.7),X,4,3.9,.68,coarse)
    bottom = platform('Lower deck',(-24,-12,-12.4),(42.5,0,0),21,5.25,coarse,False)
    upper = platform('Collapsed deck',(-23,-9,-7.1),(36.7,0,18.3),18.3,4.1,coarse,True)
    tie = girder('Surviving knee',(15.6,6.55,-8.6),(6.1,6.55,3.37),3.7,4.8,-Y)
    parts = [upright,bottom,upper,tie]
    # Keep both lattice strips backed on either LOD, even from a low rear angle.
    for y in (-11.24,8.24):
        parts.append(girder('Lower deck web',(-22.05,y,-15.025),(16.4,y,-15.025),5.18,1.14,-Y,DARK))
    for y in (-8.15,8.45):
        parts.append(girder('Upper deck web',(-20.74,y,-8.265),(13.1,y,8.608),3.97,1.26,-Y,DARK))
    if not coarse:
        parts.append(girder('Torn bearer',(13.22,5.8,7.5),(13.22,-7.9,7.5),4.95,4.2,X,SILL,True))
        parts.append(peel('Torn lower edge',(14,-9,-12.88),(17.2,-8.84,-13.72),(19.3,-8.6,-16.3),
                          (0,5.15,0),Z,.63))
        parts.append(peel('Upper flange',(-19.1,-6.3,-6.63),(-23.3,-6.6,-7.39),(-26.1,-6.65,-7.16),
                          (0,4.09,0),Z,.55))
        parts.append(peel('Post splinter',(15.45,3.98,25.6),(15.27,3.34,28),(14.8,2.66,30.42),
                          (3.01,0,0),-Y,.43))
    return parts


BUILD = dict(zip(IDS,(half_rim,crushed_drum,folded_skin,fallen_span)))

def close_part(part):
    # Propagate winding across shared edges before converting Z-up to game space.
    points,indices,edges,faces = [],{},defaultdict(list),[]
    for i,(p,uv) in enumerate(part.faces):
        loop = []
        for v in p:
            key = tuple(v)
            if key not in indices:
                indices[key] = len(points)
                points.append(v)
            loop.append(indices[key])
        for a,b in zip(loop,loop[1:]+loop[:1]):
            edges[min(a,b),max(a,b)].append((i,a<b))
        faces.append([loop,uv])
    adjacent = defaultdict(list)
    for pair in edges.values():
        assert len(pair)==2,(part.name,pair)
        (a,p),(b,q) = pair
        adjacent[a].append((b,p==q))
        adjacent[b].append((a,p==q))
    seen = {0:False}
    stack = [0]
    while stack:
        i = stack.pop()
        for other,flip in adjacent[i]:
            sign = seen[i]^flip
            if other not in seen:
                stack.append(other)
                seen[other] = sign
            assert seen[other]==sign
    assert len(seen)==len(faces)
    points = np.array(points)
    volume = 0.
    for i,(loop,uv) in enumerate(faces):
        p = points[loop]
        v = np.dot(np.cross(p[1:-1]-p[0],p[2:]-p[0]),p[0]).sum()
        volume += -v if seen[i] else v
    for i,(loop,uv) in enumerate(faces):
        if seen[i]!=(volume<0):
            loop.reverse()
            faces[i][1] = uv[::-1]
    return points,faces


def validate_sources(index,index_no):
    source = next(r for r in index if r['path'].lower().endswith(f'dyn_debris_{index_no}.3db'))
    for info in (source,source['collision']):
        assert sha(Path(info['path']))==info['sha256']
    mat = source['materials'][0]
    library = Path(mat['library'])
    assert sha(library)=='a4f96b311445efebeb9349e751ee2a5eb205c086765c0c63ca23ded1a74aec5b'
    image = REFS/Path(mat['texture']).with_suffix('.png')
    expected = ('18319f34bfef883eea323b8a040ba82ee9001b0828583aa752d3b89f0e341c7e'
                if index_no==1 else '221ea06f6e06375f8d64c9627b93086c2df9b823698efcbc92025383709a9187')
    assert sha(image)==expected
    return dict(filename=source['path'],sha256=source['sha256'],material=mat['name'],
                atlas=str(image),texture=mat['texture'],id=mat['id'])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_part(part,center,factor,first):
    vertices,faces = close_part(part)
    result = []
    for loop,coords in faces:
        uv = coords.copy()/2048.
        if not first:
            uv[:,1] = 1-uv[:,1]
        result.append((loop,uv.tolist()))
    return dict(name=part.name,vertices=((vertices-center)*factor).tolist(),faces=result)


def hulls(parts,center,factor):
    result = []
    for part in parts:
        for sections in part.hulls:
            p = np.unique(sections,axis=0)
            h = ConvexHull(p)
            t = h.simplices.copy()
            a,b,c = p[t].transpose(1,0,2)
            inside = np.sum(np.cross(b-a,c-a)*h.equations[:,:3],axis=1)<0
            t[inside] = t[inside,::-1]
            keep,rev = np.unique(t.flatten(),return_inverse=True)
            result.append(dict(name=part.name,vertices=((p[keep]-center)*factor).tolist(),
                               faces=rev.reshape(-1,3).tolist()))
    return result


def metrics(parts):
    areas,density,shapes = [],[],[]
    for part in parts:
        for ids,uv in part['faces']:
            p = np.array(part['vertices'])[ids]
            for i in range(1,len(ids)-1):
                edges = p[[i,i+1]]-p[0]
                delta = (np.array(uv)[[i,i+1]]-uv[0])*2048
                a = norm(np.cross(*edges))*.5
                b = abs(np.linalg.det(delta))*.5
                assert min(a,b)>1e-6,(part['name'],a,b)
                areas.append(a)
                density.append(np.sqrt(b/a))
                s = np.linalg.svd(np.linalg.pinv(edges)@delta,compute_uv=False)
                shapes.append(s[0]/s[1])
    order = np.argsort(density)
    acc = np.cumsum(np.array(areas)[order])/sum(areas)
    quartiles = np.array(density)[order][np.searchsorted(acc,[.25,.5,.75])]
    return dict(triangles=len(areas),texels=np.round(quartiles,2).tolist(),aspect=round(max(shapes),2))


def make(name,source):
    parts = BUILD[name](False)
    all_points = np.concatenate([close_part(o)[0] for o in parts])
    center = (all_points.max(0)+all_points.min(0))/2
    factor = 50/np.ptp(all_points,axis=0).max()
    low = BUILD[name](True)
    data = dict(id=name,source=source,center=center.tolist(),scale=factor)
    for key,level in [('LOD0',parts),('LOD1',low)]:
        data[key] = [export_part(item,center,factor,name=='D122') for item in level]
    data['collision'] = hulls(parts,center,factor)
    # Native axes are X, Z, -Y for a Z-up Blender scene.
    bounds = np.ptp(all_points,axis=0)[[0,2,1]]*factor
    radius = norm(all_points-center,axis=1).max()*factor
    data['stats'] = dict(xyz=np.round(bounds,2).tolist(),radius=round(radius,2),
                         near=metrics(data['LOD0']),far=metrics(data['LOD1']),hulls=len(data['collision']))
    return data


def main():
    inv = json.loads((TOPIC/'inventory.json').read_text('utf8'))['models']
    OUT.mkdir(exist_ok=True,parents=True)
    for i,name in enumerate(IDS,1):
        source = validate_sources(inv,i)
        data = make(name,source)
        folder = OUT/name
        folder.mkdir(exist_ok=True)
        (folder/'geometry.json').write_text(json.dumps(data),encoding='utf8')
        print(name,data['stats'])


if __name__=='__main__':
    main()
