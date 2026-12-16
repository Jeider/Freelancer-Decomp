"""Keep retail Solar Plant charts and cut the two working ports through them."""
import math
from collections import defaultdict

import numpy as np


ATLAS = 49943035
HUB = 'solar_poly_lod1'
SLIDE = 'port_dock_lod1'
DOCK = np.array([-.0171, -80.2944, -3.350547266])
FREIGHT = np.array([-.0171, -.268, 105.65733333])
BLADES = {
    'solar1_lod1': (0, 68, 174.667),
    'solar2_lod1': (40, 38, 145.333),
    'solar3_lod1': (80, 38, 108),
    'solar4_lod1': (-40, 38, 145.333),
    'solar5_lod1': (-80, 38, 108),
}


def face(tris, positions, pixels):
    for i in range(1,len(positions)-1):
        ids = [0,i,i+1]
        a,b,c = xyz = np.asarray(positions,dtype=float)[ids]
        normal = np.cross(b-a,c-a)
        assert np.linalg.norm(normal) > 1e-6
        normal /= np.linalg.norm(normal)
        tris.append(np.column_stack((xyz,np.tile(normal,(3,1)),np.asarray(pixels)[ids]/256)))


def boundary(caps):
    edges = {}
    for tri in caps:
        for i,b in enumerate(tri):
            a = tri[i-1]
            key = tuple(sorted((tuple(a[:3].round(3)),tuple(b[:3].round(3)))))
            if key in edges:
                del edges[key]
            else:
                edges[key] = (a,b)
    return edges.values()


def aperture(target, caps, center, depth, cut):
    # Preserve the shared rim vertices on the first reduction. The last
    # reduction has a solid rectangular facade and needs a new inner loop.
    for a,b in boundary(caps):
        va,vb = a[:3]-center,b[:3]-center
        start = math.atan2(va[1],va[0])
        arc = math.atan2(va[0]*vb[1]-va[1]*vb[0],va[:2]@vb[:2])
        assert arc*depth < 0
        count = max(1,math.ceil(abs(arc)/.59)) if cut else 1
        angles = np.linspace(start,start+arc,count+1)
        if cut:
            radius = 20 if depth>0 else 8.95
            rim = center + radius*np.column_stack((np.cos(angles),np.sin(angles),np.zeros(count+1)))
            # Retain exact outer seam coordinates. Interpolate the native
            # radial cap UV towards the centre of its corresponding island.
            center_uv = np.array([73,38] if depth>0 else [98,186])
            scale = [-.61,.60] if depth>0 else [.61,.60]
            uv = center_uv+(rim[:,:2]-center[:2])*scale
            face(target,[a[:3],b[:3],rim[-1]], [256*a[6:],256*b[6:],uv[-1]])
            for j in range(count):
                face(target,[a[:3],rim[j+1],rim[j]], [256*a[6:],uv[j+1],uv[j]])
        else:
            rim = (a[:3],b[:3])
        for p,q in zip(rim,rim[1:]):
            offset = np.array([0,0,depth])
            face(target,[p,q,q+offset,p+offset],[[68,62],[76,62],[76,83],[68,83]])
            face(target,[p+offset,q+offset,center+offset],[[68,74],[76,74],[72,83]])


def shell(groups,level):
    # Indices refer to the hash-pinned retail 3DB, in VMeshRef order.
    result = defaultdict(list)
    c = np.concatenate([g['corners'] for g in groups]).astype(float)
    materials = [g['material'] for g in groups for tri in g['corners']]
    if level == 1:
        assert len(c)==1075
        dock = [705,706,707,880,881,882,883,884]
        freight = [770,771,772,948,949,950]
        # The central fork and its web are stationary parts of the shell.
        fixed_fan = set(range(247,259)) | set(range(977,1049))
    else:
        assert len(c)==193
        dock = [71,72,73,105]
        freight = [33,34,35,36]
        fixed_fan = set(range(119,127)) | set(range(153,193))
    c[:,:,:3] *= 2
    pos = c[:,:,:3]
    x,y,z = pos.transpose(2,0,1)
    rear = (abs(x)<32)&(y<-43.2)&(z>32)&(z<40)
    bevel = rear & (y>-50)
    z[rear] += 8
    y[bevel] -= 5.2
    if level==1:
        for vertex in np.unique(pos[freight].reshape(-1,3),axis=0):
            z[np.linalg.norm(pos-vertex,axis=2)<.002] = FREIGHT[2]
    omit = fixed_fan | set(dock+freight)
    for i,tri in enumerate(c):
        if i not in omit:
            result[materials[i]].append(tri)
    if level==1:
        # Native face 193 has no port counterpart. Close the three boundary
        # edges on that cheek with their own exact vertices and matching UV.
        cheek = c[[160,160,161],[2,1,0]].copy()
        result[materials[160]].append(cheek)
    aperture(result[ATLAS],c[dock],DOCK,42,level==2)
    aperture(result[ATLAS],c[freight],FREIGHT,-36,True)
    if level==2:
        # At grazing angles retain both diagonals between the dock and keel.
        for side in (-1,1):
            for y0,y1,y2,y3 in [(-57,-66,-76,-68),(-96,-105,-85,-77)]:
                rail = [[side*23,y0,45],[side*23,y1,45],[side*8,y2,66],[side*8,y3,66]]
                uv = [[134,118],[139,118],[139,136],[134,136]]
                face(result[ATLAS],rail,uv)
                face(result[ATLAS],rail[::-1],uv[::-1])
    return result


def polar(angle,r,z=0):
    t = math.radians(angle)
    return np.array([r*math.sin(t),r*math.cos(t),z])


def sector(name,count):
    angle,inner,outer = BLADES[name]
    return [polar(a,r) for r in (inner,outer)
            for a in np.linspace(angle-20,angle+20,count+1)]


def panel(name,level):
    tris = []
    count = 4 if level==1 else 2
    pts = sector(name,count)
    for i in range(count):
        corners = np.array([pts[i],pts[i+1],pts[count+2+i],pts[count+1+i]])
        pixels = np.array([[206-abs(p[0])*.70,25.7+p[1]*.687] for p in corners])
        face(tris,corners+[0,0,.92],pixels)
        face(tris,corners[::-1]-[0,0,.92],pixels[::-1])
        edges = [(0,1),(2,3)]
        if i==0:
            edges.append((3,0))
        if i==count-1:
            edges.append((1,2))
        for j,k in edges:
            a,b = corners[[j,k]]
            face(tris,[b+[0,0,.92],a+[0,0,.92],a-[0,0,.92],b-[0,0,.92]],
                 [[134,118],[134,138],[137,138],[137,118]])
    # One radial support per side on the fixed central sector.
    angle,inner,_ = BLADES[name]
    offsets = [-5,5] if not angle else [0]
    for offset in offsets:
        a = angle+offset
        web = [polar(a-4,22),polar(a+4,22),polar(a+3,inner+1),polar(a-3,inner+1)]
        uv = [[132,118],[136,118],[136,138],[132,138]]
        face(tris,web,uv)
        face(tris,web[::-1],uv[::-1])
        back = {'solar1_lod1':4.02,'solar2_lod1':6.82,'solar3_lod1':12.42,
                'solar4_lod1':9.62,'solar5_lod1':15.22}[name]
        heel = [web[0],web[1],web[1]-[0,0,back],web[0]-[0,0,back]]
        face(tris,heel,uv)
        face(tris,heel[::-1],uv[::-1])
        side = [polar(a,22,-back),polar(a,22,.55),polar(a,inner+1,.55),polar(a,inner+1,-.55),
                polar(a,24,-.55),polar(a,24,-back)]
        for indices in [(0,1,4,5),(1,2,3,4)]:
            wall = [side[i] for i in indices]
            face(tris,wall,uv)
            face(tris,wall[::-1],uv[::-1])
    return {ATLAS:tris}


def bearing(level):
    tris = []
    angles = np.linspace(-90,90,9 if level==1 else 5)
    for a,b in zip(angles,angles[1:]):
        p,q,r,s = polar(a,24.5,3.47),polar(b,24.5,3.47),polar(b,21,3.47),polar(a,21,3.47)
        uv = [[68,65],[76,65],[76,69],[68,69]]
        face(tris,[s,r,q,p],uv)
        face(tris,[p,q,q-[0,0,11],p-[0,0,11]],uv)
        face(tris,[r,s,s-[0,0,11],r-[0,0,11]],uv)
    return {ATLAS:tris}


def flat_leaf(groups):
    # Collapse the sloped frame into the number plate. Removing the frame
    # alone leaves an octagonal hole all the way through the closed doors.
    mid = next(m for m,tris in groups.items() if np.min(np.array(tris)[:,:,5])<-.95)
    tris = np.asarray(groups[mid])
    front = tris[tris[:,:,5].mean(axis=1)<-.9].copy()
    badge = front[:,:,2]<1.5
    field = front[~badge,:3]
    original = np.concatenate(list(groups.values()))[:,:,:2].reshape(-1,2)
    assert len(front)==8 and badge.sum()==6
    for i,k in zip(*np.where(badge)):
        p = front[i,k]
        if p[2]>1:
            # Keep the inner corner on both original parting lines.
            bounds = np.array([original.min(0),original.max(0)])
            p[:2] = np.where(p[:2]>0,bounds[1],bounds[0])
            p[2] = field[:,2].mean()
        else:
            d = np.linalg.norm(field[:,:2]-p[:2],axis=1)
            p[:3] = field[d.argmin()]
        p[3:6] = [0,0,-1]
    return {mid:front}


def reductions(near,retail):
    levels = [near]
    for level in (1,2):
        parts = {'Root':shell(retail[level],level),HUB:bearing(level)}
        for name in BLADES:
            parts[name] = panel(name,level)
        for name,groups in near.items():
            if name.startswith('door_'):
                parts[name] = flat_leaf(groups)
        levels.append(parts)
    return levels
