"""Series 03. Four hand-drawn structures in metres, Blender axes, X along the shaft."""
import json
from pathlib import Path
import numpy as np
from numpy.linalg import norm

import debris_studies as study
from debris_studies import (Part, X, Y, Z, unit, PLATE, SCRATCH, NARROW, MOTTLED,
                            DARK, INNER, CROSS, EDGE, CLAMP, SILL, RIB)
from debris_studies_check import contacts, hits, triangles

OUT = study.TOPIC / 'prototypes/round_02'
# Crops use the common panel order from debris_studies. The game A atlas is flipped.
MECH = (0, 1330, 2048, 2016)
SEAM = (0, 1510, 2048, 1650)
STRIPS = (EDGE, CLAMP, SILL, RIB, MECH, SEAM, CROSS)
FIELD = (0, 0, 2048, 1024)


def panel(part, a, b, c, d, tile, offset=0):
    """Run the long strip along AB. Select whole stamped plates on short facets."""
    length = (norm(b-a)+norm(d-c))*.5
    width = (norm(c-b)+norm(d-a))*.5
    if tile==FIELD or (max(length,width)>23 and tile not in (CROSS,CLAMP,MECH)
                       and min(length,width)>8.5):
        # Two complete rows on broad skins, one across narrow flanks. Project
        # the ragged ends along the band so screw heads keep their physical size.
        if width>length:
            a,b,c,d = a,d,c,b
            width,length = length,width
        axis = unit((b-a)+(c-d))
        height = 1024 if width>21 else 512
        v = 0 if height==1024 or tile in (PLATE,SCRATCH,FIELD) else 512
        u = np.array([0,(b-a)@axis,(c-a)@axis,(d-a)@axis])*height/width
        u += offset%2048
        part.face([a,b,c,d],np.column_stack([u,[v,v,v+height,v+height]]))
        return offset+height*length/width
    if tile not in STRIPS:
        if length > width*1.95:
            tile = RIB if tile != DARK else CLAMP
        elif width > length*1.95:
            return part.band(a,d,c,b,EDGE if tile != DARK else CLAMP,offset)
        elif length < width*.87 and tile not in (NARROW, DARK):
            part.quad(a,d,c,b,tile)
            return offset
        else:
            part.quad(a,b,c,d,tile)
            return offset
    if tile == CROSS:
        if width > length*1.25:
            part.band(a,d,c,b,CROSS)
        else:
            part.band(a,b,c,d,CROSS)
        return offset
    return part.band(a,b,c,d,tile,offset)


def radial(angle):
    t = np.radians(angle)
    return -Y*np.cos(t)+Z*np.sin(t)


def xy(angle):
    t = np.radians(angle)
    return X*np.cos(t)+Y*np.sin(t)


def transform(parts, rotation, shift):
    for part in parts:
        part.faces = [(np.round(v@rotation.T+shift,7),uv) for v,uv in part.faces]
        part.hulls = [np.round(v@rotation.T+shift,7) for v in part.hulls]


def beam(parts, name, start, end, width, height, face=-Y, tile=RIB, tear=0):
    p,q = np.array(start,float),np.array(end,float)
    axis = unit(q-p)
    across = unit(np.cross(axis,face))
    front = np.cross(across,axis)
    corners = np.array([across*width*u + front*height*v
                        for u,v in [(-.5,.5),(.5,.5),(.5,-.5),(-.5,-.5)]])
    a,b = p+corners,q+corners
    if tear:
        b += np.outer([.57,-.42,.09,-.91],axis*tear)
    part = Part(name)
    for i,texture in enumerate([tile,SILL,tile,EDGE]):
        j = (i+1)%4
        panel(part,a[i],b[i],b[j],a[j],texture,64*i)
    part.quad(*a,INNER)
    part.quad(*b,DARK)
    part.collision(a,b)
    parts.append(part)


def ribbon(parts, name, sections, tiles, trim=EDGE, back=SEAM):
    """Four-corner sections ordered outside left/right, inside right/left."""
    part = Part(name)
    offsets = [0.,0.,0.,0.]
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        for j,tile in enumerate([tiles[i%len(tiles)],trim,back,trim]):
            k = (j+1)%4
            offsets[j] = panel(part,a[j],b[j],b[k],a[k],tile,offsets[j])
            # The lining is wound in reverse. Use the same physical diagonal
            # as the outside so the two skins cannot cross on a twisted panel.
            if j==2:
                v,uv = part.faces[-1]
                part.faces[-1] = (np.roll(v,1,axis=0),np.roll(uv,1,axis=0))
        part.collision(a,b)
    for section in (sections[0],sections[-1]):
        part.quad(*section,INNER)
    parts.append(part)


def hoop(parts, name, x, r, depth, width, angles, tiles, notches=None):
    """An incomplete load-bearing hoop. Leave a real opening between its ends."""
    sections = []
    for i,t in enumerate(angles):
        direction = radial(t)
        ring = np.array([X*(x+dx*width)+direction*(r-dr*depth)
                         for dx,dr in [(-.5,0),(.5,0),(.5,1),(-.5,1)]])
        if notches and t in notches:
            side = [1,2] if x>0 else [0,3]
            ring[side] -= np.sign(x)*notches[t]*X
        if i in (0,len(angles)-1):
            tangent = radial(t+90)*np.sign(angles[-1]-angles[0])
            ring += np.outer([.34,-.16,-.25,.12],tangent*min(width,depth))
        sections.append(ring)
    ribbon(parts,name,sections,tiles,RIB if depth>=6 else EDGE,CLAMP)


def shaft(parts, name, profile, bore, sides, tiles, ragged=(0,0), split_tail=False):
    """Turn a hollow stepped profile. Do not span the bore with a single convex hull."""
    part = Part(name)
    wheel = np.array([radial((i+.5)*360/sides) for i in range(sides)])
    shell = [x*X+wheel*r for x,r in profile]
    core = [profile[i][0]*X+wheel*bore for i in (0,-1)]
    for end,scale in zip([0,-1],ragged):
        steps = np.array([.14,-.38,-.86,.09,.38,-.4,.42,.13,-.22,.55,.31,-.27])
        cut = np.outer(np.roll(steps[:sides],end*3)*scale,X)
        shell[end] += cut
        core[end] += cut
    for i in range(sides):
        j = (i+1)%sides
        for k,(a,b) in enumerate(zip(shell,shell[1:])):
            tex = tiles[k]
            if isinstance(tex,list):
                tex = tex[i%len(tex)]
            # Keep collar rivets going around the circumference.
            if norm(b[i]-a[i]) < norm(a[i]-a[j])*.72:
                panel(part,a[i],a[j],b[j],b[i],tex,i*260)
            else:
                panel(part,a[i],b[i],b[j],a[j],tex,131*i)
        for a,b in zip((shell[0],shell[-1]),core):
            panel(part,a[i],a[j],b[j],b[i],SILL,110*i)
        a,b = core
        panel(part,a[i],b[i],b[j],a[j],SEAM,i*120)
        # A single long hull from the tall coupling to the tail would fill
        # the space around the narrow exposed duct, between the two hoops.
        if split_tail:
            seam = profile[-2][0]*X+wheel*bore
            part.collision(*[row[[i,j]] for row in shell[:-1]+[core[0],seam]])
            part.collision(*[row[[i,j]] for row in [shell[-2],shell[-1],seam,core[1]]])
        else:
            part.collision(*[row[[i,j]] for row in shell+core])
    parts.append(part)


def skin(parts,name,rows,tiles,thick=1.6):
    """Fold a sheet over successive ribs. Rows give the two edges and normal."""
    sections = []
    for a,b,n in rows:
        inside = unit(n)*thick
        sections.append(np.array([a,b,b-inside,a-inside]))
    ribbon(parts,name,sections,tiles,SILL,MOTTLED)


def torn_end(parts,name,root,r,angles,lengths,tiles,thick=1.4):
    rows = []
    for angle,length in zip(angles,lengths,strict=True):
        n = radial(angle)
        a = root*X+r*n
        b = a+length*X+n*(abs(length)*.065)
        rows.append((a,b,n))
    skin(parts,name,rows,tiles,thick)


def spindle(far):
    # D145. The small hoop opens towards the observer, the large one away.
    p = []
    if far:
        shaft(p,'Core',[(-95,14),(-48,15),(35,14),(97,11)],9,6,
              [FIELD,FIELD,FIELD],(7,3))
    else:
        shaft(p,'Core',[(-84,14),(-64,14),(-62,16),(-51,16),(-48,12),
              (-25,12),(-22,16),(-5,16),(-2,12),(17,12),(19,15),(38,15),
              (41,12),(65,12),(68,14),(82,14),(84,10),(94,10)],8.7,8,
              [[DARK,CROSS,NARROW],SILL,MECH,EDGE,FIELD,EDGE,[PLATE,CROSS,MOTTLED],
               RIB,FIELD,SILL,MECH,EDGE,FIELD,RIB,[NARROW,CROSS],EDGE,SEAM],(3,3))
        torn_end(p,'Flayed mouth',-80,14.55,[24,66,111,156,201,246,283,310],
                 [-14,-18,-9,-20,-12,-15,-6,-10],[SCRATCH,NARROW,EDGE,DARK,PLATE])
        beam(p,'Bent tooth',(-82,-8,-10),(-99,-9,-13),2.8,2.1,-Z,SILL,1.3)
        beam(p,'Spine shoe',(-79,0,13),(-65,0,13),8,4,Z,CROSS)
        for i,t in enumerate([22,71,157,243]):
            beam(p,'Splinter '+str(i),91*X+9.2*radial(t),
                 (101-i%3*3)*X+9.1*radial(t),1.8,1.3,radial(t),EDGE,1)
    big = [-99,-57,-16,24,64,109] if far else [-99,-75,-50,-25,0,25,50,73,97,111]
    hoop(p,'Crescent',36,50,8.5,16,big,[PLATE,CROSS,MOTTLED,CROSS,SCRATCH,CROSS,PLATE,RIB,CROSS])
    little = [66,125,179,235,284,326] if far else [66,97,130,165,199,236,266,299,326]
    hoop(p,'Fork',-54,34,6,10,little,[EDGE,PLATE,RIB,MOTTLED,CROSS,NARROW])
    for i,t in enumerate([70,4,-56]):
        beam(p,'Main spoke '+str(i),33*X+12*radial(t),36*X+46*radial(t),6,7,-X,EDGE)
    for i,t in enumerate([119,243,326]):
        beam(p,'Fork spoke '+str(i),-55*X+13*radial(t),-54*X+31*radial(t),5,5,-X,RIB)
    beam(p,'Lower bridge',(-55,-5,-30),(37,-2,-44),9,7,Z,CROSS)
    if not far:
        beam(p,'Fractured cap',(37,12,44),(33,23,41),7,3,Z,SILL,3)
        beam(p,'Heel plate',(32,1,-45),(34,14,-43),11,4,-Z,EDGE,2)
    return p


def ruptured_line(far):
    # D181. An exposed duct and two diaphragm rings inside a peeled-open sleeve.
    p = []
    if far:
        shaft(p,'Bore',[(-95,11),(-44,15),(-25,10),(92,9)],7,6,[RIB,MECH,SEAM],(5,2))
    else:
        shaft(p,'Bore',[(-91,10),(-68,10),(-64,14),(-53,14),(-49,17),(-28,17),
              (-25,12),(-22,9),(89,9)],7,8,[RIB,SILL,[NARROW,DARK],EDGE,MECH,CLAMP,EDGE,SEAM],
              (5,2),split_tail=True)
        torn_end(p,'Mouth',-86,10.6,[45,90,135,180,225,270,314],
                 [-7,-14,-9,-17,-8,-13,-5],[RIB,MOTTLED,DARK])
        torn_end(p,'Split sleeve',-60,14.65,[-66,-20,22,66,110,155,200,246],
                 [-10,-6,-13,-16,-7,-15,-11,-19],[SCRATCH,CROSS,NARROW,DARK])
    n = 5 if far else 8
    shaft(p,'Anchor flange',[(-31,20),(-20,20)],14 if not far else 11,n,[CROSS])
    for i,x in enumerate([1,26]):
        shaft(p,'Internal hoop '+str(i),[(x-2,23),(x+2,23)],20,n,[EDGE])
    for i,t in enumerate([55,-8,175] if far else [55,-8,-118,175]):
        beam(p,'Longeron '+str(i),-26*X+17.6*radial(t),87*X+21*radial(t),4.6,4.2,radial(t),RIB)
    # The surviving rear half is wider than the collars and tapers at the tail.
    rows = []
    cuts = [(23,46,90),(91,34,101),(154,31,96),(208,32,97),(265,17,88),(319,34,94)]
    if not far:
        cuts = [(17,54,91),(40,47,94),(71,40,101),(105,35,92),(132,30,96),
                (157,30,99),(184,28,92),(209,28,94),(236,23,98),(262,17,90),(283,22,94),(324,34,93)]
    for t,x,end in cuts:
        rows.append((x*X+31*radial(t),end*X+24*radial(t),radial(t)))
    skin(p,'Torn jacket',rows,[PLATE,MOTTLED,NARROW,SCRATCH,CROSS,PLATE],2.7)
    if not far:
        hoop(p,'Tail bulkhead',78,26,6,7,[32,88,133,170,213,261,314],[CLAMP])
    # Wide lifted flaps. Stations run across the tear, not parallel to the pipe.
    skin(p,'High flap',[
        (np.array([-26,12,9]),np.array([41,24,5]),Y-.6*Z),
        (np.array([-26,20,22]),np.array([36,32,21]),Y-.4*Z),
        (np.array([-15,26,40]),np.array([22,34,45]),Y),
        (np.array([-10,26,49]),np.array([15,31,52]),Y+.35*Z)],
        [FIELD,PLATE,MOTTLED],2.1)
    skin(p,'Low flap',[
        (np.array([-28,3,-17]),np.array([72,2,-18]),-Z+.55*Y),
        (np.array([-25,-15,-27]),np.array([56,-23,-26]),-Z),
        (np.array([-16,-29,-33]),np.array([46,-34,-26]),-Z-.85*Y),
        (np.array([-10,-34,-15]),np.array([36,-35,-6]),-Y)],
        [FIELD,PLATE,FIELD],2.4)
    if not far:
        beam(p,'Lifted rail',(-14,24,38),(24,35,44),4,3,Z,EDGE,1.5)
        beam(p,'Shredded strip',(59,-17,19),(31,-9,34),7,2.6,Z,EDGE,2)
        beam(p,'Cut flange',(-17,-31,-30),(-19,-24,-39),5,3,-Y,EDGE,2)
    return p

def gyro(far):
    # D176. Two opposed drum remnants linked by crossed stays on a tilted axis.
    p = []
    top = [-119,-63,-4,52,108,171] if far else [-119,-96,-70,-46,-22,2,27,53,79,103,127,150,171]
    bottom = [96,153,220,278,339,402] if far else [96,118,141,167,193,219,245,271,298,324,351,377,402]
    for side,angles in [(1,top),(-1,bottom)]:
        x = side*27
        name = 'Crown' if side>0 else 'Sump'
        broken = {-46:3,-22:8,27:1,53:6,79:2,324:3,351:1,377:7,402:2}
        hoop(p,name,x,46,6,19,angles,[CROSS,MOTTLED,EDGE,PLATE,CROSS,SCRATCH,NARROW,PLATE],broken)
        if not far:
            # One ragged edge at the break, with the opposite end peeled away.
            t = angles[0] if side>0 else angles[-1]
            root = x*X+43*radial(t+side*2)
            for k,reach in enumerate([8,4,11]):
                a = root+(k-1)*4.8*X
                beam(p,name+' lip '+str(k),a,a-side*reach*radial(t+90)+1.4*radial(t),
                     4.1,2.4,radial(t),EDGE,1.3)
            hoop(p,name+' outer rail',x-side*8.6,46.6,3,3,angles[1::2],[EDGE])
    if not far:
        for i,t in enumerate([368,375,381]):
            root = -29*X+43*radial(t)
            beam(p,'Bent skirt '+str(i),root,root-X*(10+i*2)+radial(t)*3,4,3,radial(t),SILL,2)
    if far:
        shaft(p,'Pivot',[(-30,11),(30,11)],6,6,[CLAMP])
    else:
        shaft(p,'Pivot',[(-31,12),(-20,12),(-17,9),(-8,9),(-6,11),(9,11),
              (11,9),(18,9),(20,13),(31,13)],6,8,
              [CROSS,SILL,SEAM,EDGE,[MECH,NARROW],RIB,DARK,EDGE,CLAMP],(2,2))
    for side,angles in [(1,[-78,32,144]),(-1,[113,230,313])]:
        for i,t in enumerate(angles):
            beam(p,'Spoke %d %d'%(side,i),side*20*X+8*radial(t),
                 side*27*X+44*radial(t),6,6,X,CLAMP)
    for i,(a,b) in enumerate([(322,28),(230,144),(113,84),(369,-66)]):
        beam(p,'Skew brace '+str(i),-24*X+43*radial(a),24*X+43*radial(b),4.7,4.7,
             radial((a+b)*.5),RIB)
    # Tilt both drums and the bore as a single rigid object.
    t = np.radians(17)
    transform(p,np.array([[np.sin(t),0,-np.cos(t)],[0,1,0],[np.cos(t),0,np.sin(t)]]),0)
    return p


def dome(far):
    # D202. Three meridians share a socket. The front is torn out between
    # the central rail and the right heel, exposing a transverse duct.
    p = []
    apex = np.array([4.,32.,41.])
    feet = [np.array([-46.,-30.,-30.]),np.array([2.,-49.,-34.]),np.array([46.,7.,-34.])]
    def arch(i,angle):
        d = np.radians(angle)
        return apex+(feet[i]-apex)*[np.sin(d),np.sin(d),1-np.cos(d)]
    angles = [0,30,60,90] if far else [0,14,30,45,60,75,90]
    for i,end in enumerate(feet):
        out = unit((end-apex)*[1,1,0])
        across = np.cross(Z,out)
        rows = []
        for t in angles:
            point = arch(i,t)
            n = out*np.sin(np.radians(t))+Z*np.cos(np.radians(t))
            rows.append((point-4.2*across,point+4.2*across,n))
        skin(p,'Arch '+str(i),rows,[EDGE,CROSS,PLATE,RIB,CROSS,NARROW],6.6)
        if not far:
            beam(p,'Frayed foot '+str(i),end+3*Z-3*out,end-(8+i)*Z-2*out,6,4,out,SEAM,4)
    for i,t in enumerate([32,62]):
        beam(p,'Header '+str(i),arch(0,t)-2*Z,arch(1,t)-2*Z,5,4,Z,CROSS)
    beam(p,'Broken header',arch(1,36)-3*Z,arch(1,36)*.3+arch(2,36)*.7-3*Z,5,4,Z,RIB,2)
    beam(p,'Back post',apex,(5,32,-30),8,7,-Y,CLAMP)
    beam(p,'Rear diagonal',(5,32,-24),arch(2,46)-2*Z,5,4,-Y,CROSS)
    if not far:
        beam(p,'Broken lower stay',(5,32,-26),(37,13,-15),5,4,Z,EDGE,2)
    beam(p,'Rear tie',arch(0,62)-3*Z,(6,32,-19),5,4,Z,RIB)
    beam(p,'Sheared strut',(6,32,-19),(-14,-8,3),4,3,-Y,EDGE,2)
    if not far:
        beam(p,'Web left',arch(0,30)-2*Z,arch(0,61)*.37+arch(1,61)*.63-3*Z,3,2,-Y,EDGE)
        beam(p,'Web right',arch(1,28)-2*Z,arch(1,59)*.62+arch(0,59)*.38-3*Z,3,2,-Y,SILL)
        beam(p,'Ruptured tie',(-15,-8,3),arch(0,56)-5*Z,4,3,-Y,SILL,1)
    # Axle spans the back of the empty bay and terminates in the side plate.
    if far:
        shaft(p,'Cross shaft',[(-43,8),(46,8)],5,6,[CLAMP])
    else:
        shaft(p,'Cross shaft',[(-43,9),(-19,9),(-17,10),(-11,10),(-9,8),(13,8),
              (15,10),(21,10),(23,8),(46,8)],5,8,
              [CLAMP,SILL,CROSS,EDGE,MECH,RIB,CROSS,EDGE,SEAM],(2,3))
    transform(p[-1:],np.eye(3),np.array([0,-20,-22]))
    # Jagged wall below the left span. Broad panels, not repetitive skinny strips.
    rows = []
    for u,h,l in [(0,1,-7),(.46,4,-11),(1,-1,-5)]:
        v = (1-u)*arch(0,63)+u*arch(1,63)
        b = (1-u)*feet[0]+u*feet[1]
        rows.append((v+h*Z,b+l*Z,-Y-.3*X))
    skin(p,'Port skirt',rows,[FIELD,PLATE],2.7)
    rows = [(np.array([41,-26,-20]),np.array([40,-31,-41]),X),
            (np.array([46,6,-6]),np.array([46,5,-36]),X),
            (np.array([37,26,-14]),np.array([38,24,-33]),X)]
    skin(p,'Starboard skirt',rows,[MOTTLED,PLATE],3)
    beam(p,'Raised sill',(40,-26,-21),(44,10,-8),4.2,3,X,CROSS)
    if not far:
        for i,u in enumerate([.09,.31,.73,.85]):
            s = (1-u)*feet[0]+u*feet[1]
            beam(p,'Ragged seam '+str(i),s+4*Z,s-(11+i)*Z+Y,3.8,3,-Y,RIB,2)
        beam(p,'Arch support',(42,6,-25),(39,-21,-21),6,6,Z,CLAMP)
    collar = []
    shaft(collar,'Broken socket',[(-7,9),(1,10),(8,8)],5,6 if far else 8,[RIB,CROSS],(1,6))
    transform(collar,np.array([Z,Y,-X]).T,apex)
    return p+collar


BUILD = {'D145':spindle, 'D181':ruptured_line, 'D176':gyro, 'D202':dome}

def make(name, source):
    builder = BUILD[name]
    length = 200 if name in ('D145','D181') else 100
    return assemble(name,source,builder(False),builder(True),length)


def assemble(name,source,near,far,length):
    points = np.vstack([study.close_part(part)[0] for part in near])
    center = (points.max(0)+points.min(0))*.5
    bounds = [length,100,100]
    scale = min(bounds/np.ptp(points,axis=0))
    data = dict(id=name,source=source,center=center.tolist(),scale=scale)
    for level,parts in [('LOD0',near),('LOD1',far)]:
        data[level] = [study.export_part(part,center,scale,True) for part in parts]
        for part in data[level]:
            faces = []
            vertices = np.array(part['vertices'])
            for ids,uv in part['faces']:
                a,b,c,d = vertices[ids]
                if abs(np.dot(unit(np.cross(b-a,c-a)),d-a)) > .001:
                    faces.append((ids[:3],uv[:3]))
                    faces.append(([ids[0],ids[2],ids[3]],[uv[0],uv[2],uv[3]]))
                else:
                    faces.append((ids,uv))
            part['faces'] = faces
            facets = triangles(part)
            edge = (np.roll(facets,-1,axis=1)-facets).reshape(-1,1,3)
            start = facets.reshape(-1,1,3)+.0001*edge
            assert not hits(start,.9998*edge,facets).any(),(name,level,part['name'])
        free = contacts(data[level])
        assert not free,(level,free)
    data['stats'] = dict(xyz=np.round(np.ptp(points,axis=0)*scale,2).tolist(),
                         near=study.metrics(data['LOD0']),far=study.metrics(data['LOD1']))
    data['collision'] = study.hulls(near,center,scale)
    return data


def reference(source):
    # Read the installed pipe only for the common camera. Never save a reference Blend.
    from debris_audit import lod_mesh
    groups, _, _ = lod_mesh(Path(source['filename']))
    corners = np.vstack([g['corners'] for g in groups]).reshape(-1,8)
    xyz = corners[:,[2,0,1]]*[-1,-1,1]
    uv = corners[:,6:8].copy()
    uv[:,1] = 1-uv[:,1]
    faces = [([i,i+1,i+2],uv[i:i+3].tolist()) for i in range(0,len(xyz),3)]
    ref = dict(id='pipe',source=source,LOD0=[dict(name='Reference',vertices=xyz.tolist(),faces=faces)],
               LOD1=[],collision=[])
    path = study.TOPIC/'tool_cache/blender/pipe_view.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(ref),encoding='utf8')


def main():
    models = json.loads((study.TOPIC/'inventory.json').read_text('utf8'))['models']
    source = study.validate_sources(models,1)
    reference(source)
    for name in BUILD:
        data = make(name,source)
        folder = OUT/name
        folder.mkdir(parents=True,exist_ok=True)
        path = folder/(name+'.blend')
        if path.exists():
            record = json.loads((folder/'scene.json').read_text('utf8'))
            assert study.sha(path)==record['sha256'],'Inspect manual edits before rebuilding'
        (folder/'geometry.json').write_text(json.dumps(data),encoding='utf8')
        print(name,data['stats'])


if __name__=='__main__':
    main()
