"""Large field debris, D145–D204. Layouts follow the ten approved concept sheets."""
import json
from pathlib import Path
import re
import sys
import numpy as np
from numpy.linalg import norm

import debris_studies as study
import debris_large as pilot
from debris_large import (X,Y,Z,unit,radial,transform,shaft,beam,hoop,skin,ribbon,
                          PLATE,MOTTLED,DARK,SCRATCH,CROSS,FIELD,RIB,MECH,EDGE,CLAMP,SILL)

OUT = study.TOPIC/'release_02'
CONCEPTS = study.TOPIC/'concepts/series_03'
TITLES = {int(n):text for n,text in re.findall(r'^- D(\d+) · (.+)$',
          (CONCEPTS/'README.md').read_text('utf8'),re.M)}
assert sorted(TITLES)==list(range(145,205))


def length(n):
    return 200 if ((n-145)//6)%2==0 else 100


def basis(axis):
    along = unit(np.array(axis,float))
    cross = unit(np.cross(Z if abs(along[2])<.95 else Y,along))
    return np.array([along,cross,np.cross(along,cross)]).T


class Structure:
    def __init__(self,far):
        self.parts = []
        self.far = far

    def name(self,label):
        return f'{label} {len(self.parts)+1:02}'

    def bar(self,a,b,w=6,h=None,tile=CROSS,front=-Y,broken=False):
        if h is None:
            h = w*.82
        direction = unit(np.subtract(b,a))
        if abs(direction@front)>.94:
            front = basis(direction)[:,2]
        tear = min(w*.47,norm(np.subtract(b,a))*.2) if broken and not self.far else 0
        beam(self.parts,self.name('Brace'),a,b,w,h,front,tile,tear)

    def beams(self,path,width,height=None,tile=CROSS,front=-Y):
        for i,(a,b) in enumerate(zip(path,path[1:])):
            self.bar(a,b,width,height,tile,front,i==len(path)-2)

    def pipe(self,a,b,r=12,band=.52,split=True,sides=8):
        """One hollow conduit. Reserve raised collars and peeled end plates for LOD0."""
        items = []
        a,b = np.array(a,float),np.array(b,float)
        l = norm(b-a)
        n = max(5,sides-3) if self.far and sides>5 and r<18 else sides
        step = min(r*.62,l*.14)
        profile = [(0,r),(l,r)]
        tiles = [FIELD if r>7 else CLAMP]
        if band and not self.far:
            mid = l*band
            profile = [(0,r),(mid-step*1.35,r),(mid-step,r*1.23),
                       (mid+step,r*1.23),(mid+step*1.35,r),(l,r)]
            tiles = [FIELD,EDGE,[MECH,CROSS,PLATE,MECH],RIB,FIELD]
        scale = min(r*.59,l*.11)
        if self.far and split:
            # Keep the torn mouth as one irregular loop when the sleeve is removed.
            overhang = 1.68*min(l*.34,r)-min(r*.94,l*.4)
            profile[0] = (-max(0,overhang-.86*scale),r*1.07)
            if band and r>=18:
                profile.insert(1,(l*band,r*1.21))
                tiles = [FIELD,PLATE]
        shaft(items,self.name('Spindle'),profile,r*.74,n,tiles,(scale,scale*.65))
        if split and not self.far:
            pilot.torn_end(items,self.name('Casing'),min(r*.94,l*.4),r*1.08,
                           [18,61,103,145,187,233,277,309],
                           np.array([-1.38,-1.15,-1.68,-.82,-1.47,-1.18,-.9,-1.32])*min(l*.34,r),
                           [MOTTLED,CROSS,SCRATCH,CLAMP,PLATE],r*.14)
            if r>=10:
                beam(items,self.name('Broken spline'),(.52*r,0,r),(-1.04*r,1,r*1.25),
                     r*.29,r*.21,Z,EDGE,r*.13)
        transform(items,basis(b-a),a)
        self.parts.extend(items)

    def arc(self,c,r,lo,hi,width=13,depth=7,spokes=(),axis=X,inner=7,tiles=None,step=24):
        items = []
        if self.far:
            step = 42 if r>=30 and depth<=9 else 55
        elif width<8 and r<20:
            step = 43
        angles = np.linspace(lo,hi,max(2,round(abs(hi-lo)/step))+1)
        if tiles is None:
            tiles = [MOTTLED,CROSS,PLATE,SCRATCH,RIB,CROSS,PLATE]
        cut = {} if self.far else {angles[0]:.31*width,angles[-1]:.24*width}
        hoop(items,self.name('Broken hoop'),0,r,depth,width,angles,tiles,cut)
        frame = basis(axis)
        transform(items,frame,c)
        self.parts.extend(items)
        for t in spokes:
            v = frame@radial(t)
            self.bar(c+v*inner,c+v*(r-depth*.6),min(7,width*.51),min(6,depth),RIB,frame[:,0])

    def plate(self,rows,normal,thickness=3,tiles=(PLATE,FIELD,MOTTLED,CROSS)):
        stations = [(np.array(a,float),np.array(b,float),normal) for a,b in rows]
        skin(self.parts,self.name('Skin'),stations,tiles,thickness)

    def deck(self,a,b,across,normal=Z,depth=4):
        """A remnant of decking with open flanges, staggered edges and a kink at one end."""
        a,b,across = np.array(a,float),np.array(b,float),np.array(across,float)
        axis = unit(b-a)
        rows = []
        cuts = [(0,3,-4),(.45,0,2),(1,5,0)] if self.far else [
                (0,3,-4),(.18,-2,3),(.4,0,-1),(.62,4,5),(.79,2,-6),(1,5,0)]
        for t,j,k in cuts:
            offset = across*(t-.5)-normal*max(0,t-.65)*depth*1.8
            rows.append((a+offset+axis*j,b+offset+axis*k))
        self.plate(rows,normal,depth,(FIELD,PLATE,MECH,FIELD,MOTTLED))
        if not self.far:
            for t in [-.44,.37]:
                offset = across*t-normal*depth
                self.bar(a+offset+axis*4,b+offset+axis*5,depth*1.3,depth,CROSS,normal,True)

    def elbow(self,a,knee,b,r):
        # Mitre both halves on the angle bisector, including the inside wall.
        a,knee,b = np.array(a,float),np.array(knee,float),np.array(b,float)
        incoming,outgoing = unit(knee-a),unit(b-knee)
        side = unit(np.cross(incoming,outgoing))
        mid = unit(incoming+outgoing)
        n = 6 if self.far else 8
        angles = np.arange(n)*2*np.pi/n+np.pi/n
        shell,inside = [],[]
        for p,d in [(a,incoming),(knee,mid),(b,outgoing)]:
            v = np.cross(d,side)
            if d is mid:
                v /= incoming@mid
            wheel = np.outer(np.cos(angles),side)+np.outer(np.sin(angles),v)
            shell.append(p+wheel*r)
            inside.append(p+wheel*r*.73)
        obj = study.Part(self.name('Bent conduit'))
        for i in range(n):
            pair = [i,(i+1)%n]
            for k in range(2):
                front,back = shell[k][pair],shell[k+1][pair]
                l,m = inside[k][pair],inside[k+1][pair]
                pilot.panel(obj,front[0],back[0],back[1],front[1],FIELD,256*i)
                pilot.panel(obj,l[0],m[0],m[1],l[1],CLAMP,106*i)
                obj.collision(front,back,l,m)
            for k in [0,-1]:
                obj.band(*shell[k][pair],*inside[k][pair[::-1]],SILL)
        self.parts.append(obj)
        if not self.far:
            for d in [incoming,-outgoing]:
                self.arc(knee-d*min(r*1.42,norm(knee-a)*.62,norm(b-knee)*.62),
                         r*1.17,13,351,r*.48,r*.36,axis=d,tiles=[EDGE,CLAMP])


def shafts(s,n):
    if n==146:
        s.pipe((-88,0,0),(95,0,0),14,.68)
        s.beams([(-60,0,19),(-45,0,40),(56,0,40),(73,0,12)],13,20)
        s.beams([(-46,-36,10),(28,-36,10),(40,-34,-15),(25,-32,-33),(-35,-32,-33)],10,13)
        for x in (-30,23):
            s.bar((x,0,8),(x,-36,10),8,9,RIB)
            s.bar((x,0,13),(x,0,39),7,8,EDGE)
        s.bar((76,0,11),(82,5,42),11,9,FIELD,broken=True)
    if n==147:
        s.elbow((-95,0,-9),(6,0,-9),(33,0,12),14)
        s.pipe((32,0,12),(97,0,12),12,.58,False)
        s.arc((32,0,9),44,-114,207,14,8,[-62,55,142])
        s.beams([(-79,-2,-19),(-69,-12,-35),(28,-12,-31),(34,-9,-28)],9,12)
        s.bar((-51,-7,-13),(-50,-12,-35),6,7,EDGE)
    if n==148:
        s.pipe((-91,0,0),(95,0,0),13,.23)
        s.arc((49,0,0),48,35,142,38,7,[62,118])
        s.arc((53,0,0),47,-121,5,31,9,[-91,-15])
        s.arc((-50,0,0),21,-98,209,17,7,axis=X)
        for t in (58,125,-74,-118):
            s.bar(52*X+radial(t)*43,-11*X+radial(t)*46,11,7,CROSS,radial(t),True)
        for t in [-88,154,22]:
            s.bar(-55*X+radial(t)*16,-66*X+radial(t)*45,7,6,EDGE,X,True)
    if n==149:
        s.pipe((-93,0,1),(96,0,1),8,.75)
        s.arc((-61,0,0),26,-173,162,11,7,[-110,50,154])
        s.beams([(-72,0,12),(-53,0,35),(65,0,35),(86,1,7)],6,7)
        s.deck((-63,-26,-13),(75,-26,-13),(0,0,29),-Y)
        for x in [-49,4,63]:
            s.bar((x,-26,-11),(x,0,2),7,7,RIB)
            s.bar((x,0,4),(x,0,35),5,6,EDGE)
    if n==150:
        s.pipe((-87,0,1),(95,0,1),16,.33)
        s.arc((57,0,0),47,-117,33,23,9,[-55,3])
        s.arc((10,0,0),23,-139,185,17,9,[54])
        s.beams([(-67,-24,-26),(-43,-20,-40),(56,-12,-40)],12,16,FIELD,Z)
        s.bar((-36,-18,-39),(-37,0,-11),9,7,RIB)
        s.bar((12,0,14),(3,3,44),10,10,CROSS,broken=True)


def drums(s,n):
    if n==151:
        s.pipe((-44,0,1),(43,0,1),14,.46)
        s.arc((-9,0,0),48,127,431,14,8,[170,246,328,404])
        s.arc((31,0,0),30,-40,122,10,6,[10,88])
        s.bar((-8,0,45),(33,0,27),9,7,CROSS,broken=True)
    if n==152:
        s.arc((0,0,0),48,-31,194,71,5,tiles=[FIELD,PLATE,FIELD])
        s.arc((-7,0,0),49,-22,184,6,4,tiles=[EDGE])
        s.bar((-14,-42,-14),(-6,45,-8),6,5,RIB)
        s.pipe((-5,31,-16),(19,-23,54),10,.62)
        s.bar((-6,45,-8),(3,27,0),7,7)
        for x in [-28,13,27]:
            s.bar((x,-41,-21),(x,-38,-35+x*.22),5,4,EDGE,broken=True)
    if n==153:
        s.pipe((-47,0,0),(48,0,0),11,.56)
        s.pipe((8,18,-42),(8,-18,42),10,.45)
        s.arc((5,0,0),43,-91,9,12,6,[-30])
        s.arc((5,0,0),43,100,190,12,6,[150])
    if n==154:
        s.pipe((-23,0,0),(40,0,0),13,.44,False)
        s.arc((0,0,0),46,4,155,33,8,[90,142])
        s.arc((-13,0,0),43,-121,-14,22,6,[-75])
        s.bar((-13,8,-39),(30,14,-37),9,10,CROSS,Z,True)
        s.bar((22,8,0),(31,14,-39),6,7,CLAMP)
        s.pipe((0,35,-22),(2,5,-3),7,0)
    if n==155:
        s.pipe((0,0,44),(0,0,-35),12,.46)
        for t in [8,98,188,278]:
            s.arc((0,0,4),45,t,t+76,6,34,axis=Z,tiles=[PLATE,CROSS,MOTTLED])
            v = basis(Z)@radial(t+39)
            s.bar(10*v+10*Z,42*v+4*Z,7,7,RIB,Z)
            s.bar(42*v+5*Z,47*v-Z*(13+t%17),10,5,FIELD,v,True)
    if n==156:
        s.pipe((-5,0,0),(45,0,0),10,.5,False,4)
        s.arc((22,0,0),41,-108,202,13,8,[-82,68])
        s.arc((-19,0,0),45,121,421,14,7)
        for t in [160,281,34]:
            s.bar(-20*X+41*radial(t),24*X+37*radial(t),7,8,RIB)
        s.bar((-21,37,-12),(31,0,0),8,8,FIELD)

def lines(s,n):
    if n==157:
        s.pipe((-96,6,16),(91,6,16),12,.62)
        s.elbow((-86,-16,-34),(-25,-16,-17),(96,-16,-17),10)
        s.arc((41,-3,0),43,-139,185,12,9,[-59,87])
        for x in [-34,71]:
            s.beams([(x,7,23),(x,-29,21),(x,-26,-22),(x,-8,-25)],6,8,FIELD)
        s.plate([((-89,9,19),(-89,8,-39)),((-55,9,18),(-55,9,-21)),
                 ((-21,9,19),(-21,9,-32)),((4,9,21),(4,9,-4))],-Y)
    if n==158:
        s.elbow((-94,0,0),(-19,0,0),(90,-37,-16),13)
        s.elbow((-22,0,0),(15,21,28),(91,26,28),12)
        s.arc((-22,0,0),17,-176,169,17,6)
        s.beams([(80,-34,-16),(97,-2,-9),(96,26,11),(80,25,32)],9,11,FIELD)
        s.bar((-29,0,9),(31,-17,-3),6,7,CROSS,Z)
    if n==159:
        s.pipe((-92,0,12),(90,0,12),11,.53)
        s.deck((-94,0,-12),(93,0,-12),(0,56,0))
        for x in [-64,-9,59]:
            s.beams([(x,-22,-12),(x,-22,27),(x,22,27),(x,22,-12)],7,7,RIB)
            s.bar((x,0,4),(x,-3,-16),10,10)
        s.arc((29,0,-17),35,-164,4,11,6)
        s.bar((21,-34,-16),(38,-30,-16),6,6,RIB)
    if n==160:
        s.pipe((-86,-14,-7),(88,-14,-7),10,.38)
        s.bar((95,15,12),(-94,15,12),15,17,CROSS,broken=True)
        s.arc((-15,0,0),44,-96,166,19,10,[36,147])
        s.bar((-16,12,16),(-15,-12,-7),11,9,FIELD)
        s.arc((34,0,0),43,-132,-32,83,4,tiles=[FIELD])
        s.bar((36,-14,-9),(36,-21,-38),6,5,EDGE)
        s.deck((-83,13,9),(-10,13,8),(0,0,33),-Y)
    if n==161:
        for i in [-1,1]:
            s.pipe((-93,i*14,i*19),(90,i*14,i*19),10,.58 if i>0 else .35)
        for x in [-61,9,67]:
            s.bar((x,-15,-24),(x,14,24),13,10,RIB)
        s.deck((-42,12,28),(96,12,28),(0,34,4))
        s.plate([((16,-26,-28),(45,-4,36)),((45,-18,-27),(81,2,36)),
                 ((69,-18,-14),(95,2,31))],-Y,4)
        s.bar((61,14,19),(61,-15,21),8,8,EDGE)
    if n==162:
        s.bar((82,0,18),(-94,0,18),17,18,CROSS,broken=True)
        s.beams([(62,0,18),(73,0,-12),(18,-8,-14),(1,-10,-39),(-93,-10,-39)],15,16,FIELD)
        for x in [-49,4]:
            s.beams([(x,0,16),(x,49,16),(x,50,5)],7,8,RIB)
        s.bar((47,0,21),(64,-1,-10),6,6,EDGE)
        s.pipe((-94,-10,-39),(-61,-10,-39),10,0,False,4)
        s.deck((-73,0,25),(48,0,25),(0,21,0),Z,3)
        if not s.far:
            s.beams([(-86,-10,-33),(-96,-12,-30),(-101,-14,-32)],3,4,RIB)
            for x in [-49,4]:
                s.bar((x+15,0,19),(x,24,16),5,6,EDGE,Z)


def frames(s,n):
    if n==163:
        s.pipe((-46,-23,0),(45,-23,0),11,.7)
        s.pipe((4,18,46),(-11,6,-45),9,.46)
        s.deck((-44,-5,9),(46,-5,9),(0,24,0))
        s.deck((-43,27,9),(43,27,9),(0,22,0))
        for x in [-30,31]:
            s.bar((x,-18,6),(x,36,6),8,6,RIB,Z)
        s.beams([(36,-24,-6),(36,-21,-35),(-40,-20,-35)],8,7)
        s.bar((-5,11,-34),(-5,-21,-34),8,8)
    if n==164:
        s.pipe((-48,0,0),(31,0,0),18,.55)
        for t in (58,179,301):
            v = radial(t)
            s.pipe(10*X+46*v,10*X+10*v,12,0,True,4)
            s.bar(4*X+41*v,4*X+42*radial(t+120),5,6,RIB,X)
            s.bar(3*X+40*v,2*X+14*radial(t+36),5,6,EDGE,X)
        s.arc((1,0,0),25,-152,163,10,9)
    if n==165:
        s.elbow((-40,0,-38),(-8,0,22),(45,0,22),15)
        s.beams([(-44,16,43),(30,16,43),(34,16,-32),(-34,16,-32)],8,7)
        s.beams([(-43,-20,-40),(38,-20,-28),(37,-20,-13)],7,7)
        for x in [-32,33]:
            s.bar((x,-21,-31),(x,16,-31),7,8,RIB)
        s.bar((31,0,21),(31,18,24),7,6,EDGE)
        s.bar((-10,0,23),(-10,16,43),6,5)
    if n==166:
        s.beams([(-46,-25,-31),(28,-25,-32),(41,-25,38),(-43,-25,42)],9,9)
        for i,z in enumerate([-27,-8,12,35]):
            s.deck((-43+i*7,0,z),(34,0,z-4),(0,54,0))
        s.bar((-34,14,-28),(27,14,32),12,9,FIELD)
        s.bar((29,14,-33),(39,14,31),7,7,RIB)
    if n==167:
        s.pipe((0,0,44),(0,0,-41),10,.43)
        s.pipe((-30,0,34),(27,0,34),12,0)
        s.deck((-44,0,-15),(6,0,-15),(0,52,2))
        s.deck((-4,4,22),(46,4,22),(0,46,-2))
        s.beams([(-44,25,-17),(0,25,-17),(36,24,21)],7,6)
        s.bar((-43,25,-15),(-44,23,-34),7,7,RIB,broken=True)
    if n==168:
        s.beams([(-37,8,-43),(-40,8,39),(40,8,39),(42,8,-35)],10,9)
        s.plate([((-39,8,25),(-39,8,-40)),((-15,8,18),(-15,8,-27)),
                 ((4,10,2),(4,10,-32)),((21,11,14),(21,11,-14)),
                 ((37,11,34),(37,11,-26))],-Y,3)
        s.pipe((-24,-35,-16),(36,10,-19),10,.55,True,4)
        s.bar((-38,8,27),(37,5,-21),8,8,RIB)
        s.bar((-20,-29,-19),(-36,10,-35),6,6,CROSS)


def bridges(s,n):
    if n==169:
        s.pipe((-91,0,0),(94,0,0),10,.62)
        s.arc((-19,0,0),47,-4,184,22,10,[49,122])
        s.deck((-91,-17,-4),(76,-17,-4),(0,35,0))
        s.bar((-21,-43,0),(-21,-43,-43),10,12,CROSS)
        s.bar((-21,-42,-37),(-21,-15,-6),7,7,RIB)
        s.beams([(68,-30,-7),(68,-26,20),(68,22,22),(68,18,-33)],7,7)
        s.bar((-79,-31,-7),(-79,-32,-26),6,7,FIELD,broken=True)
    if n==170:
        s.bar((-88,0,9),(92,0,9),13,17,CROSS)
        for sign in (-1,1):
            t = 0 if sign<0 else 180
            s.arc((sign*64,0,1),42,t-101,t+91,23,9,[t-51,t+42])
            s.bar((sign*61,0,8),(sign*63,1,-7),11,8,RIB)
        s.pipe((-12,-34,3),(-12,33,3),10,.57)
        s.deck((-32,-14,-19),(34,-14,-19),(0,28,0))
        s.bar((-24,-8,-21),(-24,0,11),7,7,RIB)
    if n==171:
        s.pipe((-92,-20,-34),(94,-20,-34),10,.61)
        s.beams([(-79,-19,-34),(-70,-12,7),(-44,4,43),(-20,25,44),(-16,40,12)],12,16,FIELD)
        s.deck((-68,3,7),(85,3,7),(0,40,2))
        s.deck((-65,3,-23),(20,3,-23),(0,44,0))
        s.bar((-57,-13,7),(94,-13,10),9,7)
        for x in [-36,19,66]:
            s.bar((x,-20,-34),(x,-13,8),7,7,RIB)
        s.bar((-31,12,43),(-32,14,-22),7,6,EDGE)
    if n==172:
        s.bar((89,0,15),(-96,0,15),20,20,CROSS,broken=True)
        s.deck((-83,0,25),(72,0,25),(0,22,0))
        s.beams([(-40,0,11),(-41,0,-28),(3,0,-23),(47,0,13)],10,14,FIELD)
        s.bar((86,2,-13),(61,2,52),8,8,EDGE,broken=True)
        s.pipe((-89,0,-19),(-34,0,-19),8,0,True,4)
    if n==173:
        s.pipe((-94,0,-25),(91,0,-25),10,.23)
        s.deck((-91,0,-15),(96,0,-15),(0,48,0))
        for x,r,lo,hi in [(-57,38,33,194),(-3,34,3,105),(39,29,55,202),(80,24,-19,93)]:
            s.arc((x,0,-9),r,lo,hi,11,6)
            angle = hi-8 if hi>180 else lo+6
            s.bar((x,0,-17),np.array([x,0,-9])+radial(angle)*(r-3),6,6,RIB)
    if n==174:
        s.pipe((-97,0,0),(42,0,0),11,.63)
        for sign in (-1,1):
            s.bar((-27,-20,45*sign),(14,-19,-41*sign),11,11,CROSS)
            s.bar((-13,-17,18*sign),(86,-17,18*sign),9,10,FIELD)
            s.deck((16,0,16*sign),(83,0,16*sign),(0,40,0))
        s.bar((6,0,-24),(6,0,22),11,11,RIB)
        s.bar((26,3,-18),(26,3,19),7,9,RIB)


def wheels(s,n):
    if n==175:
        s.pipe((-30,0,0),(24,0,0),12,.59)
        s.arc((0,0,0),49,-72,111,12,6)
        for start,end,r in [(-71,106,46),(110,130,38),(142,162,28),(189,221,36),(233,272,46)]:
            rows = []
            for t in np.linspace(start,end,1+max(1,round((end-start)/(49 if s.far else 27)))):
                v = radial(t)
                rows.append((9*X+v*10,-3*X+v*r,-X))
            skin(s.parts,s.name('Dish sector'),rows,[PLATE,MOTTLED,FIELD],4)
        s.arc((15,0,0),46,103,269,6,6,[119,172,226,257])
        s.bar((2,12,42),(16,15,40),6,7)
    if n==177:
        s.arc((0,0,-28),51,-88,143,18,14,axis=Z)
        s.deck((-42,-10,-22),(37,-10,-22),(0,45,0))
        s.bar((-17,-10,-28),(-17,-10,38),15,17,FIELD,broken=True)
        s.arc((-10,-9,4),44,-46,91,19,10,axis=Y)
        for z in [10,-13]:
            s.bar((-41,-10,z),(29,-10,z),8,10,CROSS)
        s.deck((0,-7,-22),(0,-7,7),(30,0,0),-Y)
    if n==178:
        s.bar((-17,0,0),(19,0,0),39,33,FIELD)
        s.arc((-4,5,21),41,26,256,20,7,axis=Z)
        s.arc((6,-7,-15),45,189,429,22,6,axis=Z)
        s.pipe((-39,-8,3),(50,-8,3),9,0,True,4)
        s.beams([(-17,-33,17),(-17,-12,13),(15,0,-10),(21,-42,-14)],9,10)
        s.bar((30,12,18),(14,7,10),8,8)
    if n==179:
        profile = [(-43,21),(-26,23),(-15,36),(13,36),(21,24),(39,22)]
        if not s.far:
            profile[1:1] = [(-35,21),(-33,26),(-27,26)]
        shaft(s.parts,'Stepped hub',profile,15,7 if s.far else 10,
              [FIELD,EDGE,MECH,RIB,PLATE,[CROSS,FIELD,PLATE],RIB,FIELD],(8,4))
        s.arc((23,0,0),38,-71,131,32,5,[7,78,109],inner=21)
        s.beams([(-3,-29,2),(2,-53,7),(17,-54,5)],15,16)
        s.bar((-8,17,24),(-14,28,50),16,17,FIELD,broken=True)
        s.bar((28,20,-7),(33,29,-43),10,10,RIB,broken=True)
    if n==180:
        s.pipe((-18,0,0),(18,0,0),14,.42,False)
        for t,x,r,spread in [(62,2,43,32),(173,12,52,21),(296,-15,47,27)]:
            v = radial(t)
            s.arc((x,0,0),r,t-spread,t+spread,22,8,tiles=[FIELD,PLATE,CROSS])
            s.bar(v*11,v*(r-5)+x*X,14,16,CROSS,X)
            if not s.far:
                s.bar(10*X+v*11,(x+9)*X+v*(r-4),5,5,EDGE,X)
        s.bar((-15,-22,-35),(-9,6,-36),10,9,RIB,broken=True)


def jackets(s,n):
    if n==182:
        s.pipe((-72,0,0),(95,0,0),10,.69)
        for x,w,a,b in [(-75,40,-24,268),(-17,88,48,309),(58,81,-79,258)]:
            s.arc((x,0,0),32,a,b,w,5)
        s.arc((35,0,0),39,5,287,8,10,[94,235])
        s.beams([(-46,-4,-27),(-23,-24,-48),(13,-31,-45)],8,9)
        s.bar((-92,0,29),(96,0,30),6,8,RIB)
    if n==183:
        s.pipe((-94,0,0),(99,0,0),13,.33,True,4)
        for x,r,lo,hi in [(-43,46,-111,89),(0,31,-98,13),(22,32,68,124),(52,43,-55,124)]:
            s.arc((x,0,0),r,lo,hi,12,r-9,tiles=[FIELD,CROSS,PLATE])
        s.beams([(52,4,36),(79,12,47),(97,14,46)],6,8)
    if n==184:
        s.pipe((-61,0,0),(92,0,0),12,.8)
        s.arc((-57,0,0),30,11,266,82,6,[48,176])
        s.arc((34,0,0),37,41,169,119,6)
        s.beams([(-94,-25,15),(-22,-25,15),(3,-14,34),(92,-14,35)],8,10,RIB)
        s.bar((-21,0,22),(-18,0,-48),9,10,CROSS,broken=True)
        s.deck((52,0,-10),(95,0,-10),(0,60,0))
    if n==185:
        s.pipe((-72,0,0),(101,0,0),17,.52)
        s.arc((51,0,0),23,-150,184,19,8)
        for t in [-70,5,98,165]:
            s.bar(51*X+radial(t)*18,55*X+radial(t)*33,11,9,PLATE,X,True)
        for lo,hi in [(21,163),(161,328)]:
            rows = []
            for t in np.linspace(lo,hi,4 if s.far else 7):
                v = radial(t)
                end = -94+9*np.sin(np.radians(3*t))
                rows.append((-5*X+v*16,end*X+v*47,v))
            skin(s.parts,s.name('Flared shield'),rows,[FIELD,PLATE,CROSS],5)
        s.arc((-44,0,0),36,44,302,9,10)
    if n==186:
        for x,z,r in [(-62,19,19),(-24,13,15),(8,19,18)]:
            s.arc((x,0,z),r,-124,229,22,6,axis=Y,step=44)
        s.beams([(-94,0,-7),(-81,0,22),(-65,0,38),(15,0,38),(44,0,31),(94,0,31)],9,22,FIELD)
        s.beams([(-90,0,-3),(-16,0,-3),(31,0,4),(30,0,32)],10,22)
        s.deck((19,0,36),(95,0,36),(0,47,0))
        s.bar((38,0,31),(64,0,13),11,9,MOTTLED,broken=True)
        s.pipe((-77,0,-40),(73,0,-40),10,.65)
        for x in [-42,26]:
            s.beams([(x,2,4),(x,2,-23),(x,-8,-38)],10,10,RIB)


def shells(s,n):
    if n==187:
        s.pipe((-44,0,0),(42,0,0),10,.66)
        s.arc((7,0,0),46,-92,227,29,8,[51,161,212])
        s.arc((21,0,0),48,-59,172,8,6)
        s.arc((-20,0,0),45,32,121,40,5)
        s.arc((-25,0,0),45,-121,-30,39,6)
        s.bar((14,1,1),(24,-61,-6),13,14,CROSS,broken=True)
    if n==188:
        for a,b,d in [((-47,-4,-26),(-9,3,44),55),((-10,3,44),(49,5,-12),64),
                      ((49,5,-12),(-47,-3,-26),48)]:
            v = unit(np.cross(np.subtract(b,a),Y))
            s.deck(a,b,(0,d,0),v,6)
        s.bar((-34,-4,-1),(37,1,5),9,10,CROSS)
        s.beams([(38,-14,-13),(39,-24,-35),(30,-37,-43)],9,10,PLATE)
        s.deck((32,-12,-12),(26,-31,-49),(27,0,3),unit(-Y+Z*.48),3)
    if n==189:
        s.pipe((-42,0,0),(46,0,0),11,.45)
        s.deck((-27,19,18),(26,19,18),(0,49,0))
        s.deck((-26,-19,-15),(25,-19,-15),(0,54,0))
        s.bar((0,-5,18),(0,-5,-16),40,10,FIELD)
        s.beams([(6,37,17),(6,-13,16),(7,-17,-14),(6,-41,-17)],7,7)
        for x,l in [(-14,37),(17,31)]:
            s.deck((x,-39,-12),(x,-49,-l),(17,0,0),unit(-Y+Z*.52))
    if n==190:
        for x,r,w in [(-25,38,25),(-3,46,22),(18,49,15)]:
            s.arc((x,0,0),r,-112,210,w,9,tiles=[RIB,PLATE,MOTTLED])
        s.bar((7,-30,27),(-12,23,-29),8,9,FIELD)
        s.arc((-34,0,0),38,-159,-68,31,5)
        s.arc((-35,0,0),38,38,84,21,5)
        if not s.far:
            pilot.torn_end(s.parts,s.name('Bellows'),-25,35,[119,141,169,195,225],
                           [-20,-9,-28,-14,-21],[MOTTLED,PLATE],3)
    if n==191:
        s.arc((0,0,0),37,-10,211,38,12)
        s.arc((0,0,0),40,-22,204,9,6,tiles=[CLAMP,CROSS])
        s.arc((-31,0,-4),29,36,184,36,8)
        s.arc((26,0,0),31,-48,98,39,7)
        s.pipe((2,8,21),(47,11,43),8,.51)
        s.beams([(-41,24,1),(-9,24,2),(4,24,17),(23,-17,21),(36,-31,-18)],8,8,RIB)
    if n==192:
        s.arc((-12,0,0),48,-102,137,37,5)
        s.arc((21,0,0),44,-96,131,10,6,[4,46,91,123])
        s.pipe((-28,-8,1),(36,0,0),9,.62)
        for t in [-80,12,74,130]:
            s.bar(-26*X+radial(t)*45,24*X+radial(t)*41,7,7,CROSS,radial(t),True)
        s.beams([(14,0,1),(13,-29,-29),(4,28,-33)],7,6,RIB)


def yard(s,n):
    if n==193:
        s.pipe((58,0,-29),(-97,0,-29),15,.32,False,4)
        s.bar((66,0,31),(-84,0,31),19,20,CROSS,broken=True)
        s.deck((-63,0,41),(62,0,41),(0,23,0))
        s.beams([(52,2,-29),(88,-8,-28),(97,-11,5),(75,-5,40),(51,0,31)],15,19)
        s.bar((58,0,-27),(75,0,33),10,10,MOTTLED)
        s.pipe((-21,0,6),(-21,0,28),16,.48,False)
        s.bar((-64,0,-18),(-95,3,-14),7,8,EDGE,broken=True)
    if n==194:
        s.elbow((-104,-21,-17),(24,-21,-17),(97,9,4),16)
        for x,y,z in [(-52,-20,-17),(79,2,1)]:
            s.arc((x,y,z),34,-105,84,12,10,[-57,63])
        s.plate([((-70,7,-24),(19,7,-22)),((-77,9,4),(30,9,4)),
                 ((-65,13,35),(22,13,36)),((-39,17,45),(34,17,43))],-Y,4)
        s.beams([(-60,-12,-12),(-60,6,6),(-7,8,38),(77,13,46)],8,7,RIB)
        s.bar((19,-12,-19),(21,10,32),7,7)
    if n==195:
        s.bar((-98,0,0),(95,0,0),16,21,CROSS,broken=True)
        s.deck((-70,0,-11),(87,0,-11),(0,24,0))
        for x in [-82,-8]:
            s.beams([(x,0,-33),(x,-15,-9),(x,-15,21),(x,0,43)],10,11,FIELD)
        s.pipe((-44,-35,0),(-44,15,0),9,.35,False)
        s.arc((-44,-22,0),34,-86,195,14,6,[-75,-30,10,54,102,159],Y)
        s.beams([(75,0,4),(96,-5,-26),(80,-7,-42)],11,10)
        s.bar((91,1,-29),(68,7,-40),6,8,RIB,broken=True)
    if n==196:
        s.pipe((-94,0,0),(93,0,0),12,.38)
        s.bar((-86,0,38),(95,0,38),9,10,CROSS,broken=True)
        for x in [-76,19,65]:
            s.bar((x,0,9),(x,0,41),7,6,RIB)
        for x,t,r,w in [(-58,-118,42,24),(3,-68,37,18),(68,-8,32,14)]:
            rows = []
            for angle in np.linspace(t,t+170,4 if s.far else 8):
                v = radial(angle)
                center = X*(x+(angle-t-85)*.12)
                rows.append((center-X*w*.5+v*r,center+X*w*.5+v*r,v))
            skin(s.parts,s.name('Helical shroud'),rows,[PLATE,CROSS,MOTTLED],5)
            for a in [t+23,t+146]:
                root = X*(x+(a-t-85)*.12)
                s.bar(root+radial(a)*8,root+radial(a)*(r-3),8,8,CROSS,X)
    if n==197:
        s.bar((-91,-8,-23),(92,-8,-23),12,18,CROSS)
        s.bar((-86,18,-5),(93,18,-5),9,9,CROSS,broken=True)
        s.arc((-81,0,1),44,-117,110,17,9,[-91],axis=(1,.24,-.11),inner=23)
        for x in [-72,-35,15,68]:
            s.bar((x,-8,-22),(x,17,-4),7,8,RIB)
        s.beams([(63,-8,-23),(90,-8,-19),(91,-7,14),(65,-10,15)],13,27,FIELD)
        s.beams([(50,-7,-24),(23,-11,-42),(-21,-18,-41)],7,7,RIB)
    if n==198:
        s.pipe((-31,-9,-11),(-104,-9,-11),23,.59,True)
        s.pipe((57,7,-4),(96,7,-4),20,.61,True)
        s.beams([(-78,-10,6),(-69,-10,26),(-37,-6,42),(43,5,39),
                 (78,8,24),(83,8,12)],13,18)
        s.deck((-86,-9,-26),(-94,-20,-44),(18,0,0),unit(-Y+Z*.48),3)


def sockets(s,n):
    if n==199:
        s.pipe((0,0,-31),(0,0,45),16,.67)
        s.arc((0,0,34),21,5,343,17,7,axis=Z)
        s.pipe((-48,-2,7),(-10,0,7),14,.6,True,4)
        for sign in [-1,1]:
            s.beams([(-33,0,6),(-26,sign*17,4),(-4,sign*16,-2)],10,10,RIB)
        s.beams([(9,0,-19),(37,1,-20),(55,2,3),(40,3,33),(15,0,28)],12,14)
    if n==200:
        s.beams([(25,2,39),(-23,0,39),(-44,0,20),(-43,0,-22),
                 (-26,0,-37),(18,-6,-37),(43,-9,-13),(43,-12,7)],11,12)
        s.pipe((-28,0,28),(-28,37,28),14,0,False,4)
        s.pipe((29,-34,-22),(29,-4,-22),13,.65,True,4)
        s.deck((-35,-11,-31),(15,-11,-31),(0,33,0))
        s.bar((33,-10,-14),(41,-8,16),7,6,FIELD,broken=True)
        s.bar((16,1,39),(38,2,46),7,8,RIB,broken=True)
    if n==201:
        for tip,angle,size in [((-43,5,35),-111,51),((52,8,23),37,60),((-15,-10,-48),157,51)]:
            axis = unit(np.array(tip))
            s.arc(axis*(size*.56),17,angle,angle+216,size,5,axis=axis)
            s.bar(axis*6,axis*size+Y*12,12,11,CROSS,broken=True)
        s.pipe((9,-41,12),(1,8,0),9,.68)
        s.beams([(-25,-8,20),(26,-8,11),(-4,-13,-22),(-25,-8,20)],8,7,CROSS)
    if n==203:
        s.arc((0,0,0),43,-124,193,23,9,[11,127,172],axis=(1,.26,.04))
        s.pipe((-49,0,0),(0,0,0),19,0,True,4)
        s.pipe((0,0,-2),(50,11,-4),16,.73,False,4)
        s.beams([(0,-24,-27),(-14,4,-9),(-10,21,31),(0,35,22)],7,7,EDGE)
        s.bar((-19,4,10),(-30,-18,51),7,7,RIB,broken=True)
    if n==204:
        s.beams([(-34,4,31),(-42,-4,12),(-39,-5,-18),(-23,0,-35),
                 (12,3,-35),(33,4,-12),(42,5,15)],12,17)
        s.bar((-43,0,8),(9,0,13),10,10,RIB)
        s.bar((-9,0,-8),(-9,0,32),7,8,CROSS)
        s.pipe((-15,0,11),(14,0,13),21,.57,False)
        s.arc((5,0,13),26,-93,202,15,8,tiles=[MOTTLED,PLATE,FIELD])
        s.deck((29,6,-13),(58,17,16),(0,28,0),unit(-X+Z),5)
        s.bar((-24,0,-32),(-29,0,-51),16,22,FIELD,broken=True)
        s.beams([(18,0,-30),(31,-9,-39),(48,-18,-34)],9,12,RIB)


def construct(n,far):
    s = Structure(far)
    families = [shafts,drums,lines,frames,bridges,wheels,jackets,shells,yard,sockets]
    families[(n-145)//6](s,n)
    return s.parts


def build(n,source):
    name = f'D{n}'
    folder = OUT/'models'/name
    folder.mkdir(parents=True,exist_ok=True)
    file = folder/'geometry.json'
    if (folder/(name+'.blend')).exists():
        old = json.loads((folder/'scene.json').read_text('utf8'))
        assert study.sha(folder/(name+'.blend'))==old['sha256'],name+' edited by hand'
    if name in pilot.BUILD:
        approved = pilot.OUT/name
        record = json.loads((pilot.OUT/'validation.json').read_text('utf8'))[name]['scene']
        assert study.sha(approved/(name+'.blend'))==record['sha256']
        assert study.sha(approved/'geometry.json')==record['geometry_sha256']
        data = json.loads((approved/'geometry.json').read_text('utf8'))
        assert data['source']==source
    else:
        near,far = construct(n,False),construct(n,True)
        # Coarser rings can have vertices beyond the fine polygon's flats.
        # Fit the whole low level about the same pivot, never individual parts.
        full = np.vstack([v for part in near for v,uv in part.faces])
        low = np.vstack([v for part in far for v,uv in part.faces])
        center = (full.max(0)+full.min(0))*.5
        bounds = np.array([length(n),100,100])
        high_scale = min(bounds/np.ptp(full,axis=0))
        low_scale = min(bounds/(2*np.abs(low-center).max(0)))
        if low_scale<high_scale:
            ratio = low_scale/high_scale
            transform(far,np.eye(3)*ratio,center*(1-ratio))
        data = pilot.assemble(name,source,near,far,length(n))
    data.update(title=TITLES[n],family=(n-145)//6+1,length=length(n))
    stats = data['stats']
    xyz = np.vstack([p['vertices'] for p in data['LOD0']])
    stats['radius'] = round(float(norm(xyz,axis=1).max()),2)
    assert abs(np.ptp(xyz,axis=0).max()-length(n))<1.e-5,(n,stats['xyz'])
    assert stats['near']['triangles']>stats['far']['triangles'],name
    file.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    return stats


def main():
    inv = json.loads((study.TOPIC/'inventory.json').read_text('utf8'))['models']
    source = study.validate_sources(inv,1)
    errors = []
    for n in list(map(int,sys.argv[1:])) or TITLES:
        try:
            stats = build(n,source)
            print(n,stats['xyz'],stats['near']['triangles'],stats['far']['triangles'],
                  stats['near']['aspect'],flush=True)
        except Exception as exc:
            print('ERROR',n,type(exc).__name__,exc,flush=True)
            errors.append(n)
    if errors:
        raise SystemExit('Failed '+str(errors))


if __name__=='__main__':
    main()
