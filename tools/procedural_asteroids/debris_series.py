"""The 48 hand-authored profiles on drawing sheets D97-D144. Metres, Z up."""
import json
from pathlib import Path
import re
import sys
import numpy as np
from numpy.linalg import norm

import debris_studies as study
from debris_studies import (Part, X, Y, Z, unit, PLATE, SCRATCH, NARROW, MOTTLED,
                            PIERCED, DARK, INNER, CROSS, EDGE, CLAMP, SILL, RIB,
                            close_part, export_part, hulls, metrics)
from debris_studies_check import contacts, hits, triangles

OUT = study.TOPIC / 'release_01'
PROFILES = study.ROOT / 'docs/ru/asteroid_debris_modeling.md'
TITLES = {int(n):text.strip() for n,text in re.findall(
    r'^\| D(\d+) · ([^|]+)\|',PROFILES.read_text('utf8'),re.M) if 97<=int(n)<=144}
FAMILIES = ('hub','drum','skin','deck')
TILES = (PLATE,NARROW,MOTTLED,SCRATCH)
PIPES = (18,1327,2002,2007)
BANDS = (RIB,EDGE,SILL,CLAMP,CROSS,PIPES)


def family(n):
    return ((n-97)%24)//6


def bisectors(edges):
    axes = [unit(d) for d in edges]
    return np.array([axes[0]]+[unit(a+b) for a,b in zip(axes,axes[1:])]+[axes[-1]])


def rail(obj, quads, faces, reverse, trim, far, broken):
    # Every profile is closed. Separate the collision sectors only at real bends.
    # Omit nearly collinear rings at distance, including UV-only divisions.
    if far:
        quads = list(quads)
        i = 1
        while i<len(quads)-1:
            a,b,c = quads[i-1:i+2]
            t = np.clip(np.sum((b-a)*(c-a))/np.sum((c-a)**2),0,1)
            if norm(b-a-t*(c-a),axis=1).max()<2.1:
                quads.pop(i)
            else:
                i += 1
    offsets = [0.]*4
    obj.liners = {}
    for i,(a,b) in enumerate(zip(quads,quads[1:])):
        for j,box in enumerate((faces[i%len(faces)],trim,reverse,trim)):
            k = (j+1)%4
            if box==CROSS:
                depth = min(.16,.42/max(norm(a[j]-a[j-1]),norm(b[j]-b[j-1])))
                boundary = [a[j],b[j],b[k],a[k]]
                opposite = [a[j-1],b[j-1],b[(k+1)%4],a[(k+1)%4]]
                obj.liners[len(obj.faces)] = {tuple(p):p+(q-p)*depth for p,q in zip(boundary,opposite)}
                # Across narrow sectors the vertical dimension is the long axis.
                u,v,w,t = a[j],b[j],b[k],a[k]
                if norm(v-u)+norm(w-t)<norm(t-u)+norm(w-v):
                    u,v,w,t = u,t,w,v
                obj.band(u,v,w,t,(0,1039,256,1300))
            elif box in BANDS:
                if box in (EDGE,RIB,CLAMP) and norm(a[k]-a[j])>8:
                    box = PIPES
                offsets[j] = obj.band(a[j],b[j],b[k],a[k],box,offsets[j])
            else:
                obj.quad(a[j],b[j],b[k],a[k],box)
        obj.collision(a,b)
    for index,other in [(0,1),(-1,-2)]:
        end = quads[index]
        if not far and index in broken:
            # One crushed lip, with the opposite corner left short. A recessed
            # fracture reads as a cut even when the atlas has no tear markings.
            tangent = unit(end.mean(0)-quads[other].mean(0))
            extent = min(norm(end[1]-end[0]),norm(end[2]-end[1]),4.)
            apex = end.mean(0)-tangent*extent*.42
            for j in range(4):
                obj.face([end[j-1],end[j],apex],[(1730,917),(1980,917),(1860,668)])
        else:
            obj.quad(*end,INNER)


class Fragment:
    def __init__(self,far):
        self.parts = []
        self.far = far

    def member(self,name,path,width,depth,front=-Y,tiles=(RIB,),broken=(0,-1),back=DARK,trim=EDGE):
        # A mitred rectangular beam. Front names the face carrying the panels.
        p = np.array(path,float)
        axis = bisectors(np.diff(p,axis=0))
        side = np.array([unit(np.cross(front,t)) for t in axis])
        visible = np.cross(axis,side)
        widths = np.broadcast_to(width,(len(p),))
        depths = np.broadcast_to(depth,(len(p),))
        rings = []
        for c,h,v,t,w,d in zip(p,side,visible,axis,widths,depths):
            rings.append(np.array([c+h*w*a+v*d*b for a,b in
                                   [(-.5,.5),(.5,.5),(.5,-.5),(-.5,-.5)]]))
        if not self.far:
            for i,j in [(0,1),(-1,-2)]:
                if i in broken:
                    reach = min(widths[i]*.32,depths[i]*.46,norm(p[i]-p[j])*.29)
                    rings[i] += np.outer([.70,-.35,.96,-.76],unit(p[i]-p[j])*reach)
        obj = Part(name)
        rail(obj,rings,tiles,back,trim,self.far,broken)
        self.parts.append(obj)

    def bar(self,name,a,b,w,d,tex=RIB,front=-Y):
        self.member(name,[a,b],w,d,front,(tex,))

    def sheet(self,name,stations,thick,tiles=TILES,trim=EDGE,back=DARK,broken=(0,-1)):
        # Stations are pairs of points across a folded skin. The inner return
        # follows the fold rather than extruding the entire sheet along Z.
        p = np.array(stations,float)
        mid = p.mean(1)
        across = p[:,1]-p[:,0]
        normals = bisectors(np.cross(np.diff(mid,axis=0),across[1:]+across[:-1]))
        rings = []
        for (u,v),n in zip(p,normals):
            d = n*thick*.5
            rings.append(np.array([u+d,v+d,v-d,u-d]))
        obj = Part(name)
        rail(obj,rings,tiles,back,trim,self.far,broken)
        self.parts.append(obj)

    def wall(self,name,profile,thick=2.6,tiles=TILES,trim=EDGE):
        self.sheet(name,[((x,y,lo),(x,y,hi)) for x,y,lo,hi in profile],thick,tiles,trim)

    def tube(self,name,start,end,r,sides=8,belt=False):
        # No end disks. One return wall for each side of the open bore.
        # A large ring dominates the profile when seen along the shaft.
        n = 5 if self.far and sides>5 and r<10 else sides
        a,b = np.array(start,float),np.array(end,float)
        axis = unit(b-a)
        right = unit(np.cross(Z if abs(axis[2])<.84 else Y,axis))
        up = np.cross(axis,right)
        angles = (np.arange(n)+.5)*2*np.pi/n
        rim = np.outer(np.cos(angles),right)+np.outer(np.sin(angles),up)
        cut = np.array([.17,-.27,.39,-.06,.21,-.37,.15,-.04])[:n]
        torn = np.outer(cut,axis*min(r,norm(b-a)*.31))
        nose = b+rim*r+torn
        lining = b+rim*r*.78+torn*.91
        rear = a+rim*r*(1.16 if belt else 1)
        inside = a+rim*r*.78
        outer = [rear]
        if belt and not self.far:
            outer.append(a+(b-a)*.44+rim*r*1.16)
        outer.append(nose)
        obj = Part(name)
        for i in range(n):
            j = (i+1)%n
            for k,(u,v) in enumerate(zip(outer,outer[1:])):
                if belt and k==0 and not self.far:
                    obj.band(u[i],u[j],v[j],v[i],CLAMP,240*i)
                elif not self.far and sides==4 and norm(v[0]-u[0])>r*4.8:
                    obj.band(u[i],v[i],v[j],u[j],PIPES if i%2 else RIB)
                elif i%3==1:
                    obj.band(u[i],v[i],v[j],u[j],EDGE)
                else:
                    obj.quad(u[i],v[i],v[j],u[j],TILES[i%4])
            obj.band(rear[i],rear[j],inside[j],inside[i],SILL)
            obj.band(nose[i],nose[j],lining[j],lining[i],SILL)
            obj.quad(inside[i],lining[i],lining[j],inside[j],INNER)
        if sides>=6 and belt and not self.far:
            # Four paired facets leave the shaft clear. An eight-sided
            # through bore does not require eight independent SUR leaves.
            for i in range(0,n,2):
                pick = np.arange(i,i+3)%n
                obj.collision(inside[pick],lining[pick],*[row[pick] for row in outer])
        else:
            # Small torn beam ends have no gameplay-sized opening.
            obj.collision(inside,lining,*outer)
        self.parts.append(obj)


def hubs(s,n):
    if n==97:
        s.tube('Shattered coupling',(23,0,0),(8,0,0),14,8,True)
        s.tube('Upper fork',(17,0,8),(-25,0,10),5.65,4)
        s.tube('Lower fork',(17,0,-8),(-15,-2,-11),5.25,4)
    elif n==98:
        s.member('Overhanging rim',[(-26,0,6),(-16,0,15),(1,0,19),(11,0,17),(24,0,11)],
                 8,8,tiles=(DARK,PLATE,CROSS,MOTTLED))
        s.bar('Long spoke',(2,0,17),(12,0,-11),3.7,4.2)
        s.bar('Short spoke',(21,0,11),(12,0,-11),3.5,4.2)
        s.tube('Off-centre eye',(12,5,-12),(12,-6,-12),5,4)
    elif n==99:
        s.tube('Bent axle',(-2,1,1),(-26,-3,-4),5.7,6)
        s.tube('Upturned axle',(1,1,2),(24,1,9),5,6)
        s.member('Binding',[(-7,0,0),(0,1,1),(5,1,3)],12,12,tiles=(CLAMP,CROSS),broken=())
        s.bar('Broken post',(-1,0,6),(-5,0,22),4.3,4,EDGE)
    elif n==100:
        s.member('Curled wheel',[(-23,1,-1),(-9,-7,-13),(12,-5,-11),(20,0,-1),(20,2,12)],
                 [4,8,9,9,8],7,tiles=(RIB,CROSS,PLATE,CROSS))
        s.bar('Folded spoke',(20,1,10),(-23,-2,4),4.4,5.3)
        if not s.far:
            s.bar('Socket',(20,1,10),(13,1,9),7,8,CLAMP)
    elif n==101:
        s.wall('Sliced socket',[(13,11,-14,23),(2,10,-18,24),(-6,4,-21,23),
                                 (-6,-4,-22,19),(4,-11,-24,18),(14,-11,-18,15)],
               3.2,(DARK,MOTTLED,RIB,CROSS,PLATE))
        s.bar('Broken rib',(-4,0,9),(-26,2,15),5.7,5)
        s.member('Bent rib',[(-5,0,-7),(-19,0,-11),(-26,-2,-20)],5,5)
    elif n==102:
        s.tube('Through axle',(-23,0,0),(24,0,0),5.8,8,True)
        s.member('Collar', [(-6,0,0),(5,0,0)],13,13,tiles=(CLAMP,),broken=())
        s.member('Crooked spoke',[(1,0,5),(10,0,17),(17,0,17),(21,1,11)],
                 [6,7,5,4],5,tiles=(PLATE,CROSS,RIB))
        s.member('Splayed flange',[(-1,0,-5),(-13,-3,-16),(-18,-5,-19)],
                 [4,10,14],[4,2.4,1.9],tiles=(DARK,SCRATCH))
    elif n==121:
        s.tube('Short sleeve',(-9,8,1),(-9,-9,1),8,6,True)
        s.member('Wheel return',[(-3,3,17),(6,2,21),(15,1,19),(22,0,9),(22,0,-8),
                                 (13,0,-18),(0,0,-20),(-9,-2,-20),(-18,-4,-15)],
                 [4,5,6,6,6,6,4,4,3],6,tiles=(DARK,RIB,NARROW,CROSS,MOTTLED,EDGE,RIB,DARK))
        s.member('Pressed web',[(-3,-1,1),(8,-1,2),(22,-1,0)],[5,11,16],3,tiles=(DARK,SCRATCH))
        s.bar('Foot spoke',(-9,0,-4),(-6,0,-20),4,5)
    elif n==122:
        s.tube('Hollow shaft and collar',(-10.6,6,-10),(-10.6,-12.8,-10),6.65,8,True)
        s.bar('High spoke',(-10.4,0,-4),(-8.1,0,16.3),4.4,4.2)
        s.bar('Diagonal spoke',(-5,0,-6.49),(13.7,0,3.8),4.1,4.35)
        s.bar('Fractured spur',(-15.35,0,-7.42),(-21.05,0,.43),3.6,3.6,DARK)
        if s.far:
            s.member('Wheel sector',[(-18,0,18),(0,0,18),(15,0,5),(15,0,-8)],7,7,tiles=TILES)
        else:
            s.member('Wheel sector',[(-18,0,18),(-4,0,18),(1,0,18),(12,0,9.5),(15,0,5),(15,0,-7)],
                     7,7,tiles=(PLATE,CROSS,DARK,CROSS,NARROW))
    elif n==123:
        s.tube('Axle',(-3,0,-10),(-26,-2,-12),5.8,8,True)
        s.wall('Sheared bulkhead',[(-7,1,-16,0),(0,-3,-16,2),(19,-4,-13,4),
                                    (21,5,-12,16),(2,10,-10,11),(-7,5,-10,8)],4,
               (CROSS,PLATE,MOTTLED,DARK,SCRATCH))
        s.member('Buckled crest',[(4,1,-6),(5,3,4),(-7,5,21)],[6,9,8],7,tiles=(RIB,DARK))
        s.bar('Second crest',(6,-2,-1),(17,4,14),4,4)
    elif n==124:
        s.tube('Stub',(4,1,1),(-21,-3,1),6.8,6,True)
        s.bar('Socket block',(-3,1,1),(10,0,1),13,13,CROSS)
        s.member('Forward elbow',[(4,0,-3),(1,-12,-12),(-11,-18,-13)],[9,11,9],6,Z,(PLATE,RIB))
        s.member('Rear elbow',[(4,3,3),(8,9,14),(12,10,19),(19,12,19)],6,5,tiles=(EDGE,RIB,NARROW))
        if not s.far:
            s.member('Gusset',[(8,-5,1),(19,-6,-3)],[12,2],3,tiles=(MOTTLED,),broken=())
    elif n==125:
        s.wall('Split casing',[(11,-7,-12,-2),(5,-13,-13,2),(-8,-14,-13,4),(-17,-8,-14,4),
                                 (-19,3,-14,7),(-13,10,-12,6),(-1,12,-13,0),(13,8,-14,4),(18,1,-14,2)],
               3,(DARK,PLATE,CROSS,SCRATCH,MOTTLED,DARK,NARROW,PLATE))
        s.bar('Rim support',(9,9,0),(15,10,14),5.3,5.3)
        s.member('Raised arc',[(-5,9,13),(4,10,17),(15,10,16),(20,8,14),(25,4,10)],6,5,
                 tiles=(SCRATCH,PLATE,CROSS,MOTTLED))
    elif n==126:
        s.member('Low arc',[(-21,-4,-8),(-11,-8,-11),(-5,-9,-11),(8,-9,-10),(16,-5,-8)],9,7,
                 tiles=(DARK,CROSS,PLATE,NARROW))
        s.member('Upper arc',[(-17,5,11),(-6,3,11),(0,4,11),(13,6,12),(21,10,13)],8,7,
                 tiles=(NARROW,CROSS,PLATE,DARK))
        s.member('Slanted web',[(-5,-7,-9),(6,5,11)],12,4,tiles=(PLATE,))
        s.bar('Broken spoke',(17,8,13),(21,10,23),4,4)


def drums(s,n):
    if n==103:
        s.wall('Pier side',[(-11,9,-18,-8),(-7,1,-17,15),(-4,-2,-17,23),(2,-3,-17,22)],
               3,(MOTTLED,EDGE,CROSS))
        s.wall('Sloping plates',[(1,-3,-8,22),(11,-1,-7,14),(16,1,-7,12)],3,(PLATE,MOTTLED))
        s.wall('Starboard post',[(15,1,-16,13),(20,6,-17,7)],3,(CROSS,))
        s.bar('Chord',(-1,-1,9),(-26,-6,6),4.4,5)
        s.bar('Sill',(0,-3,-16),(18,3,-16),2,3)
        if not s.far:
            s.bar('Left strut',(1,-3,-15),(8,-1,-7),1.25,1.35)
            s.bar('Right strut',(8,-1,-7),(16,2,-15),1.25,1.35)
    elif n==104:
        s.member('Broken belt',[(-23,4,10),(-13,0,9),(-3,-1,10),(5,-1,8),(20,4,12)],
                 [7,10,9,10,8],8,tiles=(DARK,PLATE,CROSS,MOTTLED))
        s.tube('Oblique neck',(0,0,9),(-6,-8,-21),8,6)
        s.bar('Edge truss',(4,-4,9),(-2,-12,-15),3.2,2.9,CROSS)
    elif n==105:
        s.tube('Beam end',(16,1,1),(-23,-4,-8),4.8,4)
        s.bar('Cross beam',(-2,16,-3),(5,-15,-3),5,5,EDGE,Z)
        s.wall('Rim fragment',[(11,3,-1,12),(16,1,0,17),(24,3,4,20)],3.8,(CROSS,SCRATCH))
        if not s.far:
            s.bar('Torn cap',(16,1,16),(22,1,21),2.1,2.4)
    elif n==106:
        s.member('Beaded edge',[(-25,7,3),(-13,0,4),(12,0,7),(22,8,12)],7,3.8,Z,(RIB,EDGE,RIB))
        s.wall('Hanging board',[(-6,0,-16,5),(5,0,-13,6),(10,0,-10,7),(20,7,-4,10)],
               3,(SCRATCH,CROSS,PLATE))
        s.bar('Stub',(-3,12,2),(-3,-11,2),3.7,4.2,EDGE,Z)
    elif n==107:
        s.wall('Split pillar',[(-17,-9,-18,-6),(-10,-8,-16,13),(-4,-6,-15,21),(9,-5,-16,20),
                                  (14,0,-15,21),(10,8,-14,19),(-6,8,-17,16),(-18,10,-20,-4)],
               2.4,(SCRATCH,CROSS,PLATE,DARK,MOTTLED,PLATE,DARK))
        s.member('Turned foot',[(2,-6,-12),(3,-15,-14),(4,-18,-18),(4,-24,-19)],
                 [11,11,10,9],3,Z,(RIB,CLAMP,SILL))
    elif n==108:
        s.wall('Reverse bends',[(-22,-1,-9,10),(-15,-4,-10,10),(-4,-5,-8,7),
                                   (8,5,-7,13),(12,4,-6,15),(16,-3,-9,8),(24,-6,-11,5)],
               3,(CROSS,MOTTLED,PLATE,CROSS,NARROW,DARK))
        s.bar('Skew stiffener',(-10,5,18),(11,-2,-21),4.4,5)
    elif n==127:
        s.wall('Missing back sector',[(-17,11,-4,8),(-22,3,-3,13),(-18,-9,-3,13),(-9,-16,-4,12),
                                       (-4,-17,-4,12),(10,-16,-4,12),(15,-13,-4,12),(21,-4,-4,13),
                                       (20,7,-4,12),(13,15,-5,9),(6,16,-6,5)],3,
               (DARK,NARROW,PLATE,CROSS,MOTTLED,CROSS,SCRATCH,PLATE,NARROW,DARK))
        s.bar('Upper chord',(-21,4,10),(20,1,10),3.6,4)
        s.member('Offset leg',[(-6,-15,0),(-6,-15,-12),(-8,-14,-21)],[9,9,12],9,tiles=(PLATE,NARROW))
    elif n==128:
        s.member('Barrel on edge',[(-17,0,-18),(-1,0,-21),(11,0,-10),(12,0,6),(2,0,17),(-10,0,19),(-17,0,16)],
                 4,15,-Y,(RIB,EDGE,CROSS,RIB,DARK,EDGE),trim=CLAMP)
        s.tube('Side heel',(10,0,0),(26,1,2),5.5,6)
        s.bar('Broken chord',(11,0,-4),(-15,-5,-8),3.8,4)
    elif n==129:
        s.wall('Narrow cheek',[(-17,12,1,16),(-20,1,-15,15),(-19,-8,-17,11),(-13,-12,-15,10)],3,
               (DARK,PLATE,CROSS))
        s.wall('Flared cheek',[(13,9,-8,11),(20,8,-11,14),(22,3,-12,16),(19,-12,-15,10)],3,
               (SCRATCH,CROSS,PLATE))
        s.bar('Diverging upper chord',(-19,0,-1),(20,6,9),4,4)
        s.bar('Diverging lower chord',(-19,0,0),(20,-7,-9),4,4)
    elif n==130:
        s.wall('Crushed barrel',[(-20,9,-6,9),(-21,-2,-8,9),(-15,-10,-9,7),(-11,-11,-9,7),
                                 (2,-10,-9,1),(6,-10,-9,1),(17,-4,-8,7),(19,7,-8,6),(16,13,-5,4)],
               2.6,(DARK,PLATE,CROSS,MOTTLED,CROSS,PLATE,NARROW,DARK))
        s.tube('Sheared stanchion',(-3,4,-8.6),(10.2,-.55,20.9),5.65,8)
        s.bar('Barrel chord',(-20.65,2,-6.45),(19.1,3,-6.45),4.9,8.2)
        if not s.far:
            s.bar('Flared lip',(18,4,5),(21,6,9),1.4,5,EDGE)
    elif n==131:
        s.member('Standing panel',[(-16,0,-19),(-16,0,-6),(-16,0,7),(-16,0,19)],
                 9,10,tiles=(MOTTLED,PLATE,NARROW),trim=CROSS)
        s.member('Upper return',[(-16,0,18),(-6,1,18),(4,3,19),(17,6,17)],
                 [10,11,8,6],3,Z,(MOTTLED,PLATE,RIB))
        s.member('Lower return',[(-16,0,-16),(-5,1,-12),(6,2,-11),(22,4,-12)],
                 [9,11,8,6],4,Z,(PLATE,NARROW,RIB))
        s.wall('Upturned scrap',[(-4,4,-13,-8),(3,6,-12,3),(10,8,-11,6)],2,(SCRATCH,MOTTLED))
    elif n==132:
        s.tube('Standing shell',(-12,-7,-20),(-12,-7,24),6.2,4)
        s.sheet('Quarter floor',[((-12,-9,-9),(-12,10,-9)),((0,-10,-9),(0,14,-9)),
                                 ((11,-10,-9),(11,10,-9)),((19,-9,-9),(19,4,-9))],2.7)
        s.wall('Arc flange',[(-12,9,-9,2),(0,14,-9,1),(11,10,-9,1),(19,4,-9,-2)],2.2)
        s.bar('Brace',(-11,-7,12),(16,-8,-9),4,4)


def skins(s,n):
    if n==109:
        s.sheet('Ripped canopy',[((-23,-3,9),(-26,5,8)),((-14,-10,9),(-13,10,10)),((0,-10,8),(2,12,10)),
                                 ((14,-12,7),(15,11,8)),((20,-9,6),(23,3,7))],2.5)
        s.wall('Dark shoulder',[(-11,-9,1,9),(3,-10,-1,8),(15,-11,-1,7),(21,-9,-8,6)],
               3,(DARK,INNER,MOTTLED))
        s.member('Turned corner',[(17,-10,2),(19,-9,-9),(16,-12,-17)],[7,7,4],3,tiles=(NARROW,CROSS))
        if not s.far:
            s.bar('Seam',(-12,-10,1),(17,-11,-1),3,3,EDGE)
    elif n==110:
        s.sheet('Shifted shoulder',[((-23,-2,10),(-23,9,13)),((-10,-4,9),(-10,9,12)),((2,-3,9),(3,9,11)),
                                    ((16,-4,8),(17,9,10))],2.6)
        s.wall('Black seam',[(0,8,-2,12),(9,9,-2,11),(17,8,-2,10)],3,(DARK,INNER))
        s.sheet('Folded return',[((0,8,-2),(17,8,-2)),((0,-3,-5),(17,-3,-6)),
                                 ((2,-4,-14),(16,-5,-16))],2.4,(PLATE,MOTTLED),CROSS)
        if not s.far:
            s.bar('End plate',(16,-3,8),(17,8,10),4,3.8,CROSS,X)
    elif n==111:
        s.sheet('Long slope',[((-24,-10,-13),(-17,5,-4)),((-12,-9,-1),(-9,6,6)),((1,-8,9),(3,7,15))],
                2.4,(NARROW,PLATE))
        s.member('Bright ridge',[(-23,-8,-11),(-11,-7,0),(2,-6,11),(13,-5,18)],
                 [4,6,6,4],3,Z,(RIB,EDGE,MOTTLED))
        s.sheet('Short slope',[((1,-7,10),(2,7,15)),((10,-4,6),(12,7,9)),((21,-3,-7),(23,8,-9))],
                2.4,(DARK,MOTTLED))
        s.bar('Cross tie',(-10,-5,-1),(21,-2,-7),4,3,CROSS)
    elif n==112:
        # Four solid returns surround a true oblique hole.
        s.wall('Left jamb',[(-23,0,-12,10),(-15,-1,-13,15),(-10,0,-8,10)],2.8,(MOTTLED,PLATE))
        s.wall('Right jamb',[(7,0,-13,16),(15,0,-15,17),(21,0,-15,17)],3.3,(NARROW,CROSS))
        s.wall('Low edge',[(-23,-2,-17,-10),(-8,-1,-15,-7),(8,0,-16,-7)],2.8,(PLATE,SCRATCH))
        s.wall('Upper edge',[(-13,0,1,13),(-4,1,4,13),(10,0,9,16)],2.9,(NARROW,MOTTLED))
        s.sheet('Rolled lip',[((-11,-.5,2),(8,-1,9)),((-10,-6,6),(9,-5,14)),
                              ((-8,-10,7),(7,-9,17))],1.3,(DARK,SCRATCH))
        if not s.far:
            s.bar('Rivet sill',(-12,-2,-15),(19,-2,-16),2.6,2.4)
    elif n==113:
        s.member('Fork base',[(-24,0,7),(-14,0,6),(-7,0,3)],[8,11,15],2.7,Z,(SCRATCH,MOTTLED))
        s.member('Front tongue',[(-9,-5,4),(2,-10,0),(15,-11,-2),(24,-14,-8)],
                 [7,10,13,9],2.6,Z,(DARK,PLATE,SCRATCH))
        s.member('Rear tongue',[(-10,4,5),(2,9,4),(14,10,2),(22,12,2)],
                 [7,7,5,3],2.6,Z,(NARROW,DARK,RIB))
        s.bar('Short lug',(2,-8,0),(1,-21,-1),3,3,EDGE,Z)
    elif n==114:
        s.sheet('Deep fold',[((-12,-12,10),(11,-9,11)),((-13,4,17),(13,4,18)),
                             ((-12,9,15),(13,10,14)),((-12,9,-2),(12,10,-3)),
                             ((-14,-4,-7),(11,-3,-7)),((-16,-14,-17),(11,-12,-19))],
                3,(PLATE,RIB,DARK,MOTTLED,NARROW),CROSS)
        if not s.far:
            s.bar('Top strip',(-14,4,17),(14,4,18),4,3,RIB,Z)
    elif n==133:
        s.sheet('Double bend',[((-23,-7,3),(-24,5,4)),((-15,-8,13),(-15,8,14)),((-2,-8,16),(0,9,17)),
                              ((8,-8,10),(11,9,11)),((15,-10,-2),(17,7,-4)),((17,-14,-17),(18,5,-19))],
                4.8,(DARK,PLATE,RIB,INNER,NARROW),DARK)
        s.member('Buckled internal rib',[(6,0,10),(-1,0,7),(-9,-2,-5),(-18,-5,-9)],
                 [4,4,3,2],3.7,tiles=(EDGE,CROSS,SILL))
        if not s.far:
            s.bar('Cap',(-11,1,15),(1,1,18),6,4,CLAMP,Z)
    elif n==134:
        s.sheet('Upper jaw',[((-16,-10,3),(-18,10,4)),((-6,-9,3),(-6,11,4)),
                              ((8,-12,7),(8,10,8)),((22,-9,11),(26,8,13))],2.6,(EDGE,NARROW,PLATE))
        s.sheet('Lower jaw',[((-16,-10,-2),(-17,9,-2)),((-4,-9,-2),(-4,10,-2)),
                              ((7,-12,-4),(8,9,-3)),((25,-10,-9),(24,9,-8))],2.8)
        s.wall('Crushed side',[(-17,-9,-2,3),(-5,-9,-2,4),(6,-11,-4,7)],2.6,(DARK,INNER))
        s.wall('Back wall',[(-17,9,-2,4),(0,10,-3,6),(20,9,-8,11)],2.5,(DARK,MOTTLED))
        s.bar('Crimp',(-15,-11,0),(-15,10,1),10,6,DARK,Z)
        s.bar('Remnant',(-14,4,0),(-26,5,0),3.7,3.7)
    elif n==135:
        s.member('Ridge',[(0,-18,-10),(0,-5,3),(0,9,12),(0,16,19)],5,5,X,(RIB,RIB,CLAMP),trim=CROSS)
        s.sheet('Wide leaf',[((-22,-6,2),(-20,11,10)),((-13,-12,-4),(-10,12,9)),
                              ((0,-16,-9),(0,10,12))],3.5,(MOTTLED,PLATE),DARK)
        s.sheet('Recoiling leaf',[((0,-16,-9),(0,10,12)),((9,-8,-7),(11,13,9)),
                                   ((17,-2,-4),(18,19,15))],3.4,(PLATE,SCRATCH),DARK)
    elif n==136:
        s.sheet('Long overhang',[((-25,-9,8),(-22,4,12)),((-15,-10,12),(-14,5,13)),
                                  ((0,-10,11),(0,5,12)),((9,-9,9),(10,5,10)),
                                  ((15,-7,4),(15,5,6)),((24,-6,2),(23,5,3))],2.3,
                (SCRATCH,PLATE,MOTTLED,PIERCED,NARROW))
        s.wall('Deep fold',[(-22,4,-6,12),(-8,6,-5,12),(9,6,-5,10),(21,5,-3,4)],3.4,(DARK,INNER,DARK))
        s.sheet('Lower return',[((-24,-5,-19),(-19,5,-5)),((-12,-4,-16),(-12,6,-5)),
                                ((3,-2,-11),(6,6,-5)),((16,2,-7),(19,5,-3))],2.2,(PLATE,NARROW,MOTTLED))
        s.bar('Single diagonal',(-17,-4.05,-16.24),(-7.35,-8.2,11.64),4.3,3.8,CROSS)
        if not s.far:
            s.bar('Torn lip',(-24,-4,-19),(-6,-3,-13),2.4,2)
    elif n==137:
        s.member('Sunken skin',[(-23,-2,-9),(-19,0,2),(-14,0,6),(0,0,2),(11,0,3),(18,0,13),(23,1,16)],
                 [10,14,16,17,15,12,8],6,Z,(SCRATCH,RIB,PLATE,DARK,MOTTLED,NARROW),trim=DARK)
        s.member('Apron',[(-22,-7,-13),(-18,-7,-3),(-14,-7,1),(0,-7,-4),(13,-6,-2),(20,-6,9)],
                 [4,8,8,8,10,9],3,tiles=(MOTTLED,DARK,NARROW,PLATE,SCRATCH))
        s.bar('Stiffener',(-7,-12,6),(-8,10,7),5,4,EDGE,Z)
    elif n==138:
        s.wall('Corner seam',[(-18,1,-9,-2),(-9,-5,-13,-4),(0,-7,-14,-5),(14,-3,-11,-2),
                              (19,3,-10,1)],5,(CLAMP,INNER,DARK,MOTTLED))
        s.wall('Low stump',[(-18,1,-4,6),(-12,-4,-5,11),(-6,-6,-7,9)],3,(RIB,CROSS))
        s.wall('Standing tear',[(2,-6,-7,13),(6,-5,-7,18),(15,-3,-5,23),(18,2,-4,16)],3,(CROSS,PLATE,SCRATCH))
        s.bar('Lower rib',(7,-4,-9),(10,-2,-22),4.4,4.4,DARK)
        s.sheet('Underfold',[((-18,1,-8),(-10,-12,-9)),((0,-7,-13),(0,-15,-14)),
                             ((17,0,-10),(15,-9,-12))],2.6)


def decks(s,n):
    if n==115:
        s.sheet('Notched floor',[((-23,-11,-10),(-23,4,-10)),((-14,-10,-10),(-12,10,-10)),
                                 ((-7,-3,-9),(-5,12,-10)),((6,-2,-10),(6,12,-10)),
                                 ((9,-13,-10),(10,12,-10)),((21,-13,-10),(20,13,-10))],2.7,
                (MOTTLED,EDGE,PLATE,EDGE,NARROW))
        s.wall('Low parapet',[(-23,4,-10,-1),(-11,10,-10,2),(4,12,-10,4),(20,12,-10,2)],
               2,(DARK,PLATE,MOTTLED))
        s.tube('Oblique post',(-9,8,-11),(6,8,24),3.7,4)
        if not s.far:
            s.bar('Heel rail',(-8,9,-7),(19,11,-7),4,2,CROSS)
    elif n==116:
        s.member('Broken pillar',[(-17,-1,22),(-17,0,1),(-17,0,-18),(-21,-7,-20)],
                 4.8,4.4,tiles=(NARROW,DARK,RIB))
        s.bar('Stump',(18,0,-2),(18,0,18),4,4,DARK)
        s.wall('Panels',[(-17,0,4,14),(-6,0,4,14),(6,0,4,14),(18,0,4,13)],3)
        s.bar('Web',(-17,0,2),(17,0,2),5,3.2,CROSS)
        s.bar('Lower band',(-17,0,-3),(16,0,-2),5.5,3.4,CLAMP)
        s.member('Turned corner',[(13,0,0),(12,-4,1),(10,-10,-3)],[6,7,5],1.3,Z,(SCRATCH,DARK))
    elif n==117:
        s.member('Bent spar',[(-22,-7,4),(-4,5,4),(14,13,5),(23,8,6)],4,4,Z,(DARK,NARROW,CLAMP))
        s.member('Sagging deck',[(-21,-7,4),(-8,-12,-1),(7,-11,-6),(15,0,-1),(16,12,5)],
                 [4,10,14,9,6],3,Z,(EDGE,PLATE,CLAMP,RIB),trim=CROSS)
        if not s.far:
            s.bar('Split flange',(-20,-8,3),(-21,-8,11),1.6,2.1)
    elif n==118:
        s.member('Upper bracket',[(-23,-5,10),(-16,4,15),(16,4,13)],5,5,tiles=(EDGE,CROSS))
        s.member('End post',[(16,4,14),(15,1,1),(15,-1,-13)],8,6,tiles=(NARROW,PLATE))
        s.member('Lower return',[(15,-1,-13),(4,-4,-12),(-7,-8,-14),(-18,-10,-20)],
                 [6,10,8,4],3,Z,(EDGE,PLATE,SCRATCH))
        s.bar('Single diagonal',(-20,-3,11),(14,1,-9),3.8,4,DARK)
    elif n==119:
        s.wall('Clipped partition',[(-17,1,-6,9),(-5,0,-11,8),(5,0,-16,9),(19,1,-21,8)],
               3.6,(PLATE,PIPES,MOTTLED))
        s.wall('Upper tiles',[(-9,0,7,17),(0,0,7,18),(11,0,7,18),(17,1,7,16)],3,(CROSS,PLATE,MOTTLED))
        s.member('Shelf',[(-10,1,10),(-13,-8,10),(-17,-17,9)],[12,14,10],2,Z,(RIB,CLAMP))
        s.bar('Beam end',(8,0,5),(8,12,5),4.8,5,CROSS,X)
    elif n==120:
        s.tube('Crossmember',(-23,0,1),(24,0,1),4.2,4)
        s.member('Drooping deck',[(0,1,0),(0,-11,-4),(-3,-25,-7)],[14,16,19],2.7,Z,(PLATE,MOTTLED))
        s.member('Back plate',[(0,1,0),(0,11,0),(1,18,6)],13,3,Z,(RIB,PLATE))
        if not s.far:
            s.bar('Lattice',(-6,-3,1),(5,-3,1),6,1.3,CROSS)
            s.bar('Seam',(-5,-1,0),(-9,-25,-5),4,2,EDGE,Z)
    elif n==139:
        s.tube('Ripped square post',(15.3,6.45,-17.6),(15.3,6.45,29.8),3.9,4)
        s.member('Lower deck',[(-24,-1.5,-15),(-11,-1.5,-15),(1,-1.5,-15),(18,-1.5,-15)],
                 21,5.25,Z,(PLATE,NARROW,MOTTLED),trim=CROSS)
        s.member('Fallen deck',[(-23,0,-9),(13.7,0,9.3)],18.3,4.1,Z,(PIPES,),trim=CROSS)
        s.bar('Knee',(15.6,6.55,-8.6),(6.1,6.55,3.37),3.7,4.8)
        if not s.far:
            s.bar('Torn bearer',(13.22,5.8,7.5),(13.22,-7.9,7.5),4.95,4.2,SILL,X)
    elif n==140:
        s.tube('Corner upright',(0,0,-20),(0,0,24),3.6,4)
        s.wall('Low wide wall',[(-27,-3,-18,0),(-13,-2,-17,0),(1,0,-16,0)],3,(CLAMP,RIB))
        s.wall('High wall',[(0,0,3,18),(5,11,4,20),(11,21,6,21)],3,(PLATE,MOTTLED))
        s.bar('Lattice',(0,1,4),(11,20,6),4,3.3,CROSS,X)
        s.sheet('Peeling corner',[((-19,-2,-3),(-10,-2,-2)),((-15,2,2),(-9,1,2)),
                                 ((-7,5,8),(-4,3,6))],1.2,(DARK,SCRATCH))
    elif n==141:
        s.member('Floor',[(-19,0,-7),(-7,0,-7),(8,0,-7)],20,2.5,Z,(PLATE,RIB))
        s.wall('Clipped parapet',[(-19,-9,-10,10),(-15,-9,-10,6),(-6,-9,-10,3),
                                    (4,-9,-10,-2),(10,-9,-10,-4)],2.3,(CROSS,PLATE,NARROW,CROSS))
        s.wall('Far corner',[(-18,-10,-8,10),(-18,1,-8,9),(-18,10,-8,7),(-5,10,-8,6),(8,10,-8,4)],
               2,(DARK,NARROW,MOTTLED,DARK))
        s.bar('Orphan post',(8,7,-10),(8,7,7),3.8,4,CROSS)
        s.bar('Rising arm',(8,7,6),(25,9,14),3,3,DARK)
        s.member('Bent arm',[(8,7,-2),(19,6,-1),(23,1,-14)],3,3,tiles=(DARK,NARROW))
    elif n==142:
        s.sheet('Twisted floor',[((-20,-11,3),(-20,9,7)),((-13,-10,2),(-13,10,6)),
                                 ((-4,-10,0),(-4,9,4)),((8,-11,-2),(8,9,1)),((19,-12,-5),(19,9,-4))],
                2.7,(RIB,CLAMP,PLATE,MOTTLED))
        s.bar('Back rail',(-21,9,8),(21,9,8),3.3,3.8,DARK)
        s.bar('Rear pillar',(18,9,-8),(18,9,9),3.5,3.5,NARROW)
        s.bar('Near left',(-21,-10,3),(-5,-10,2),4,4,DARK)
        s.bar('Near right',(6,-11,-2),(20,-12,-7),4,4,DARK)
        s.wall('Standing side',[(-20,-8,0,13),(-20,2,1,16),(-20,10,4,19)],2,(PLATE,CROSS))
    elif n==143:
        s.bar('Upright',(0,0,-23),(0,0,21),5,5,DARK)
        s.member('Low platform',[(0,3,-10),(-9,1,-11),(-20,-3,-12)],15,5,Z,(CLAMP,RIB),trim=CROSS)
        s.member('High platform',[(0,4,10),(10,4,10),(18,5,10)],14,5,Z,(RIB,CLAMP),trim=CROSS)
        s.bar('Back stay',(-16,6,-12),(2,8,11),3,3,DARK)
        if not s.far:
            s.member('Outer rail',[(18,9,10),(18,9,16),(7,10,17)],2.5,2.5)
            s.member('Foot rail',[(-16,1,-11),(-16,1,-5),(-22,0,-6)],2.4,2.6)
    elif n==144:
        s.member('End wall',[(-13,0,-20),(-13,0,-8),(-13,0,4),(-13,0,18)],
                 13,4,tiles=(NARROW,MOTTLED,PLATE))
        s.bar('Web',(-6,0,-20),(-6,0,18),4,4,CROSS)
        s.member('Broken upper rail',[(-7,0,11),(9,2,14),(21,1,17)],4,4,tiles=(NARROW,DARK))
        s.bar('Middle rail',(-7,0,1),(11,0,0),3.2,3.2,DARK)
        s.member('Knee',[(-7,0,-10),(5,0,-12),(12,6,-11)],3.2,3.1)
        s.wall('Apron',[(-7,0,-18,-9),(5,0,-19,-11)],2.4,(CLAMP,))


def truss_liners(parts,mesh,center,scale):
    # One opaque internal quad per cut-out: it looks into the body only.
    # Recover its winding from the corresponding closed outer wall.
    verts,faces = [],[]
    for obj,output in zip(parts,mesh):
        for i,coords in getattr(obj,'liners',{}).items():
            loop,chart = output['faces'][i]
            uv = np.array(chart)*2048
            uv = (uv-uv.mean(axis=0))*(275/np.ptp(uv,axis=0).max())+[1850,740]
            face = []
            for idx in loop:
                p = (np.array(output['vertices'][idx])/scale)+center
                v = min(coords,key=lambda q:norm(p-q))
                assert norm(p-v)<.00001
                face.append(len(verts))
                verts.append(((coords[v]-center)*scale).tolist())
            uv[:,1] = 2048-uv[:,1]
            faces.append((face,(uv/2048).tolist()))
    if faces:
        mesh.append(dict(name='Inside trusses',liner=True,vertices=verts,faces=faces))


def make(n, source):
    builder = (hubs,drums,skins,decks)[family(n)]
    near = Fragment(False)
    far = Fragment(True)
    builder(near,n)
    builder(far,n)
    xyz = np.vstack([close_part(p)[0] for p in near.parts])
    center = (xyz.min(0)+xyz.max(0))*.5
    scale = 50/np.ptp(xyz,axis=0).max()
    data = dict(id='D'+str(n), title=TITLES[n], family=family(n)+1, source=source,
                center=center.tolist(), scale=scale)
    for level,model in [('LOD0',near),('LOD1',far)]:
        data[level] = [export_part(p,center,scale,family(n)==0) for p in model.parts]
        free = contacts(data[level])
        assert not free,(n,level,free)
        for part in data[level]:
            faces = triangles(part)
            starts = faces.reshape(-1,1,3)
            edges = (np.roll(faces,-1,axis=1)-faces).reshape(-1,1,3)
            # Test the open segment, excluding its own two mesh vertices.
            assert not hits(starts+.0001*edges,.9998*edges,faces).any(),(n,level,part['name'])
        if family(n)!=0:
            truss_liners(model.parts,data[level],center,scale)
    data['stats'] = dict(xyz=np.round(np.ptp(xyz,axis=0)[[0,2,1]]*scale,2).tolist(),
                         radius=round(norm(xyz-center,axis=1).max()*scale,2),
                         near=metrics(data['LOD0']),far=metrics(data['LOD1']))
    data['collision'] = hulls(near.parts,center,scale)
    return data


def main():
    inv = json.loads((study.TOPIC/'inventory.json').read_text('utf8'))['models']
    sources = [study.validate_sources(inv,i) for i in range(1,5)]
    assert len(TITLES)==48
    for name in study.IDS:
        folder = study.OUT/name
        record = json.loads((folder/'scene.json').read_text('utf8'))
        assert study.sha(folder/(name+'.blend'))==record['sha256'],name
    for n in list(map(int,sys.argv[1:])) or sorted(TITLES):
        data = make(n,sources[family(n)])
        folder = OUT/'models'/data['id']
        folder.mkdir(exist_ok=True,parents=True)
        (folder/'geometry.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
        stats = data['stats']
        print(data['id'],stats['near']['triangles'],stats['far']['triangles'],
              stats['near']['aspect'],stats['far']['aspect'])


if __name__=='__main__':
    main()
