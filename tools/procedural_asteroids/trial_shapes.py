"""Build sculpting surfaces in the coordinate system of the retail concept plates."""
from math import sin, cos, pi
import sys
import numpy as np
from numpy.linalg import norm
from scipy.ndimage import gaussian_filter, label, binary_fill_holes, binary_closing, binary_opening
import retail_plan as plan

FIRST = plan.OUT / 'trials'
REVISED = '--revision2' in sys.argv
FIELDS = '--fields' in sys.argv
SHARP = '--sharp' in sys.argv
OUT = FIRST / 'revision_02' if REVISED else FIRST
if FIELDS:
    OUT = plan.OUT / 'fields'
WORK = OUT / 'work'
# Target triangles include the entire surface, even the underside and deep recesses.
MODELS = {
    'rock_60':      ('04C', 572),
    'ice_block_60': ('00F', 504),
    'lava01_60':    ('05C', 620),
    'lava02_60':    ('05G', 588),
    'minedout_60':  ('06G', 652),
    'icecrystal_80':('03B', 628),
    'ice_60':       ('02C', 552),
    'beryl_60':     ('08C', 696),
}
if REVISED:
    MODELS = {'minedout_60':('06G',740), 'rock_60':('04C',608), 'beryl_60':('08C',668)}
if FIELDS:
    import field_shapes
    # Triangle counts for the complete field, including the three 60 m cuts
    # repeated in rh04_verbotene_field. The reviewed sizes retain their meshes.
    MODELS = {
        'rock_10':('04A',144), 'rock_30':('04B',336), 'rock_60':('04C',608), 'rock_90':('04D',784),
        'minedout_10':('06E',192), 'minedout_30':('06F',432),
        'minedout_60':('06G',740), 'minedout_90':('06H',848),
        'beryl_10':('08A',192), 'beryl_30':('08B',416), 'beryl_60':('08C',668), 'beryl_90':('08D',912),
        'ice_10':('02A',208), 'ice_30':('02B',336), 'ice_60':('02C',552), 'ice_90':('02D',768),
        'ice_block_10':('01A',128), 'ice_block_15':('01B',208), 'ice_block_30':('01C',320),
        'ice_block_60':('00F',504), 'ice_block_200':('01E',1104),
        'icecrystal_40':('03A',384), 'icecrystal_80':('03B',628), 'icecrystal_120':('03C',928),
        'lava01_10':('05A',176), 'lava01_30':('05B',368), 'lava01_60':('05C',620), 'lava01_90':('05D',848),
        'lava02_10':('05E',176), 'lava02_30':('05F',352), 'lava02_60':('05G',588),
    }
    MODELS.update(field_shapes.MODELS)
if SHARP:
    assert FIELDS and not REVISED
    OUT = OUT/'sharp/revision_02'
    WORK = OUT/'work'
    MODELS = {k:v for k,v in MODELS.items() if k.startswith('nomad01_')}


def master_key(key):
    family = key.rsplit('_',1)[0]
    return family+('_80' if family=='icecrystal' else '_60')


def source_work(key):
    if not FIELDS or key in field_shapes.MODELS or key!=master_key(key):
        return WORK
    if key in ('rock_60','beryl_60','minedout_60'):
        return FIRST/'revision_02'/'work'
    return FIRST/'work'
y, t = .62, .43
VIEW = np.array([[cos(y),0,sin(y)], [sin(y)*sin(t),cos(t),-cos(y)*sin(t)],
                 [-sin(y)*cos(t),sin(t),cos(y)*cos(t)]])
low, high = np.minimum, np.maximum


def retail(key):
    name = key if key.startswith('badlands_') or key=='pumice' else 'ast_'+key
    return plan.SOURCE / plan.MODELS / (name+'.3db')


def distance(mesh, grid):
    """Distance to the triangles, signed by parity along +Z. Positive outside."""
    points, faces = mesh
    x,y,z = grid
    inside = np.zeros_like(x, bool)
    square = np.full_like(x, np.inf)
    edges = set()
    for i,j,k in faces:
        a,b,c = points[[i,j,k]]
        n = np.cross(b-a,c-a)
        n /= norm(n)
        d = (x-a[0])*n[0]+(y-a[1])*n[1]+(z-a[2])*n[2]
        projected = np.ones_like(inside)
        if abs(n[2])>1e-8:
            above = np.ones((*x.shape[:2],1),bool)
        for u,v in [(i,j),(j,k),(k,i)]:
            p = points[u]
            e = points[v]-p
            left = np.cross(n,e)
            projected &= (x-p[0])*left[0]+(y-p[1])*left[1]+(z-p[2])*left[2]>=0
            if abs(n[2])>1e-8:
                above &= ((y[:,:,:1]-p[1])*e[0]-(x[:,:,:1]-p[0])*e[1])*n[2]>=0
            if (v,u) in edges:
                continue
            edges.add((u,v))
            h = np.clip(((x-p[0])*e[0]+(y-p[1])*e[1]+(z-p[2])*e[2])/np.dot(e,e),0,1)
            gap = (x-p[0]-h*e[0])**2+(y-p[1]-h*e[1])**2+(z-p[2]-h*e[2])**2
            np.minimum(square,gap,out=square)
        if abs(n[2])>1e-8:
            inside ^= above & (d*n[2]<0)
        np.minimum(square,d*d,out=square,where=projected)
    return np.sqrt(square)*np.where(inside,np.float32(-1),np.float32(1))


def union(a,b,r):
    return low(a,b) - .25/r * high(r-abs(a-b),0)**2


def cut(a,tool,r=.64):
    return -union(-a,tool,r)


def prism(x,y,z,center,radius,length,lean,phase):
    u = y-center[1]
    a = x-center[0]-lean*u
    b = z-center[2]-.16*u
    # Hexagonal prism with an oblique termination and a second broken corner.
    wall = np.maximum.reduce([a*cos(phase+i*pi/3)+b*sin(phase+i*pi/3) for i in range(6)])
    side = wall-radius+high(u-length*.77,0)*.39
    end = high(u+.38*a-.24*b-length, u-.53*a+.4*b-length-.34*radius)
    return high(high(side,end),-u-.65*radius)


def sculpt(key, grid, surface):
    x,y,z = grid
    # Inclined bedding, broad cross fractures and a second set of shear planes.
    bed = y+.22*x-.13*z
    cross = x-.35*y+.21*z
    fault = .42*np.sin(.44*x+.23*z)+.27*np.cos(.66*y-.37*z)
    mask = np.zeros_like(x)
    body = surface.copy()
    if (REVISED or FIELDS) and key=='rock_60':
        # A long tilted shoulder carries three offset masses. Break up the outline
        # with steps at bedding contacts rather than cutting craters in the face.
        along = .84*x+.53*y
        across = .84*y-.53*x+.26*z
        bed = across + 1.8*np.sin(.18*along+.09*z) + .52*fault
        ridge = z+.29*y-.17*x
        body -= 3.6*np.exp(-((along+8)/11)**2-((across-3)/10)**2)
        body -= 3.3*np.exp(-((along-13)/8)**2-((across+6)/14)**2)
        body -= 3.9*np.exp(-((bed+14)/6)**2-((along+9)/12)**2)
        body -= 2.8*np.exp(-((along+1)/7)**2-((bed-25)/8)**2)
        body += 1.5*np.tanh(.51*(bed-10))-.9*np.tanh(.86*(bed+7))
        body += 1.2*np.sin(.285*bed+.10*z)*np.cos(.18*along+.14*z)
        body += .84*np.sin(.39*along-.15*z)*np.cos(.21*ridge+.12*x)
        body += .45*fault
        # Skim the exposed ends of the strata to form flat fracture facets.
        body = -union(-body,-(x-.19*y+.24*z-25.7+.45*fault),1.2)
        body = -union(-body,-(-x+.32*y+.21*z-28.4+.68*fault),1.1)
        body = -union(-body,-(-z-.41*y-.12*x-26.8+.28*fault),.93)
        return body,mask
    if (REVISED or FIELDS) and key=='beryl_60':
        # Retain the oblique rim of 08C. The ore sits flush in two exposed beds.
        window = np.sqrt(((x-.1*y)*.68)**2+(.85*y-5-.23*x)**2)-11.8-.22*(z-21)
        window += 1.4*np.sin(.21*x-.12*y+.13*z)
        layer = y-.39*x+2.3+.13*(z-24)+1.6*fault+1.45*np.sin(.27*x+.13*z)
        ledge = 25.4+.12*x-.04*y+1.18*np.tanh(.66*layer)+1.36*fault
        body = cut(body,high(window+fault,ledge-z),1.32)
        band = low(abs(layer)-2.5,abs(layer-6+.8*fault)-.74)
        body += high(0,1-abs(bed+15+fault)*.4)*1.8
        body += .8*high(0,1-abs(band)*.6)
        body += .48*np.cos(.21*cross+.16*z)*np.sin(.36*bed)
        mask = np.clip(.8-band*.36,0,1)*np.clip((z-12)*.15,0,1)
        return body,mask
    if key=='rock_60':
        # The overhanging face and two broken terraces share a diagonal floor.
        u = x-.24*y+1
        w = y+.29*x+3
        shelf = np.sqrt((u*.78)**2+(w+.16*z)**2)-11.3
        rim = high(shelf, .66*u+w-8.3)+fault*1.7+1.6*np.sin(.24*u+.17*w)
        depth = z-.19*x+.12*y
        step = high(depth-15,low(w+2.2+fault,depth-10.9))
        body = cut(body,high(rim-.52*(depth-13),-step+.48*fault),1.18)
        body = cut(body,high(.72*x+y-4,high(14-z+.24*x,x+7.5-.22*y))+.94*fault,.94)
        for cx,cy,cz,r in [(-14,12,19,6.8),(-9,17,15,3.8),(9,-14,24,5.6),
                           (9,10,-29,11.3),(-12,-16,-23,8.3),(-23,12,-7,4.2),
                           (-28,1,6,8.6),(22,-13,4,8.2)]:
            bowl = np.sqrt((x-cx)**2+(y-cy)**2+(z-cz)**2)-r
            body = cut(body,bowl+.38*fault,1.14)
        body += 1.08*high(0,1-abs(bed+19+fault)*.42)*np.clip(-.1*x,0,1)
        body += 1.37*high(0,1-abs(cross-8+fault)*.53)*np.clip(-.11*z,0,1)
        body += .68*np.sin(.42*bed+.7*fault)*np.sin(.26*cross+.18*z)
    if key=='ice_block_60':
        # Cut an oblique shoulder, then chip the lip in two different directions.
        cleave = high(abs(bed-2+.42*x)-1.25,18-z-.31*x)
        body = cut(body,cleave,.48)
        body = cut(body,high(x+14.2+.22*z,abs(y-4+.34*z)-3.3),.55)
        body = cut(body,high(abs(cross+3)-1.7,-bed+21+.2*z),.38)
        body = cut(body,high(abs(x+4+.62*y)-3.3,z+19+.4*y),.6)
        body += 1.42*high(0,1-abs(bed+16+fault)*.46)*np.clip(-.11*x,0,1)
        body += .85*high(0,1-abs(cross-8)*.55)
    if key=='ice_60':
        # Offset shelves across the front and a deeper side split at the crown.
        crest = y+.16*x+.9*fault
        upper = high(crest-13,high(12-z+.21*x-.22*crest,5-crest-.14*(z-10)))
        body = cut(body,upper,1.16)
        flank = y-.19*x-.9*fault
        lower = high(-flank-9-.16*z,high(flank+4-.11*z,13-z-.14*x-.39*flank))
        body = cut(body,lower,1.1)
        body = cut(body,high(abs(cross+9)-2.2,15-y+.17*z),.65)
        body = cut(body,high(abs(x-.32*y-6)-3.5+.11*y, z+17+.11*x),.86)
        body += 1.7*high(0,1-abs(bed-3+fault)*.42)*np.clip(-.1*z,0,1)
    if key=='icecrystal_80':
        # Two tightly attached spearlets and a broken tip with a steep step.
        body = cut(body,high(28-y+.36*x, x+2.7+.24*z),.46)
        body = cut(body,high(abs(cross+1)-2.4,21-y-.35*z),.4)
        body = cut(body,high(abs(bed-6)-1.5, -x+6),.42)
        for args in [((-8,-24,2.4),4.2,22,-.11,.22),((1,-24,5),3.6,17,.12,.54)]:
            body = union(body,prism(x,y,z,*args),1.25)
        body += .82*high(0,1-abs(x+.16*y-.12*z+9)*.81)
    if key=='lava01_60':
        # Intersection of three plates. The distance to the nearest plate boundary
        # sets both the physical gouge and the incandescent channel at its bottom.
        u = x-1.6+.20*y+2.35*fault+.9*np.sin(.21*z)+1.55*np.sin(.29*y-.32*z)
        v = y+3-.12*x+1.32*fault+1.74*np.cos(.31*x+.29*z)
        plates = [v-.48*u,-v,.92*u+.24*v]
        a,b,c = np.sort(plates,axis=0)
        groove = (c-b)*.55
        body += 3.35*high(0,1-groove/2.5)+1.08*high(0,1-groove/5)
        body += .84*high(0,1-abs(bed-13+fault)*.48)
        mask = np.clip(1-groove/2.05,0,1)
    if key=='lava02_60':
        # Bowl flared towards the observer. The upper overhang shields the lava.
        u = x+.13*y+1
        v = y-.22*x+4
        r = high(np.sqrt((u*.69)**2+(v*1.12)**2),abs(v-.19*u)*1.24)+1.72*fault
        r += 1.15*np.sin(.43*u-.24*v)+.8*np.cos(.53*v+.29*x)
        depth = z-11.1-.12*x
        shell = high(r-8.6-.25*depth,-depth+.27*fault)
        body = cut(body,shell,1.22)
        mask = np.clip((10-r)*.48,0,1)*np.clip((3.75-depth)*.4,0,1)
        for cx,cy,cz,radius in [(-13,10,19,4.4),(-10,14,16,2.7),(1,17,12,3.1),
                                (12,-12,20,3.7),(-8,-9,-23,6.5),(9,9,-21,4.1)]:
            pit = np.sqrt((x-cx)**2+(y-cy)**2+(z-cz)**2)-radius
            body = cut(body,pit,.85)
        body += high(0,1-abs(bed+19)*.36)*1.6
    if key=='minedout_60':
        u = x-.34*y+3.1
        v = y+.32*x-.35
        # The lower of two quarry benches retains a tall unbroken outer rim.
        width = high(np.sqrt((u-.35*v)**2+.68*v*v)-10.6,abs(v+.15*x)-10.6)
        width += fault*1.55+.72*np.sin(.33*u+.31*v)-.38*(z-10)
        floor = high(z-13-.21*x,low(v+1.2+fault,z-7.2-.19*x))
        body = cut(body,high(width,-floor+.36*fault),1.17)
        body = cut(body,high(abs(bed+12)-1.85,z+10),.65)
        body += high(0,1-abs(cross-7+fault)*.57)*1.35
    if key=='beryl_60':
        # Broken host ledge with two real hexagonal growths embedded at their bases.
        window = np.sqrt(((x-.1*y)*.68)**2+(.85*y-5-.23*x)**2)-11.8-.22*(z-21)
        body = cut(body,high(window+fault,21-z+.24*x),1.12)
        for args in [((-5,-6,26),3.6,11.4,-.05,.08),((4,-4,27.2),3.9,17,.06,.12)]:
            rod = prism(x,y,z,*args)
            mask = high(mask,np.clip(.5+(body-rod)*.9,0,1))
            body = union(body,rod,.4)
        mask *= np.clip(.25*(y+6-.15*x),0,1)
        body += high(0,1-abs(bed+15+fault)*.4)*1.8
    return body, mask


def solid(field):
    # A contact between diagonal voxels has two possible surface connections.
    # Resolve it on the sampled solid before constructing the polygonal surface.
    inside = binary_closing(binary_opening(field<0, iterations=2),iterations=2)
    for iteration in range(10):
        fix = np.zeros_like(inside)
        for axis in range(3):
            i,j = (axis+1)%3, (axis+2)%3
            a = np.roll(inside,1,i)
            b = np.roll(inside,1,j)
            opposite = np.roll(a,1,j)
            ambiguous = (a==b) & (inside==opposite) & (inside!=a)
            fix |= ambiguous
            fix |= np.roll(ambiguous,-1,i)
        # A corner-only contact has no checkerboard face. It would weld two
        # unrelated fans to one vertex in the dual mesh.
        around = np.zeros_like(inside,dtype=np.uint8)
        for offset in np.ndindex(2,2,2):
            around += np.roll(inside,offset,(0,1,2))
        for dx in ((0,0,0),(0,0,1),(0,1,0),(0,1,1)):
            opposite = tuple(1-i for i in dx)
            a = np.roll(inside,dx,(0,1,2))
            b = np.roll(inside,opposite,(0,1,2))
            corner = ((around==2)&a&b) | ((around==6)&~a&~b)
            fix |= corner
            fix |= np.roll(corner,(-1,0,0),(0,1,2))
            fix |= np.roll(corner,tuple(-v for v in dx),(0,1,2))
            fix |= np.roll(corner,(-1,-1,0),(0,1,2))
        if not fix.any():
            break
        inside |= fix
    labels, _ = label(inside)
    inside = binary_fill_holes(labels==(np.argmax(np.bincount(labels.ravel())[1:])+1))
    field[inside & (field>=0)] = -.11
    field[~inside & (field<0)] = .11
    return field


def surface_net(field, origin, step):
    # One vertex per crossing cell. Quads connect the four cells touching a cut edge.
    shape = np.array(field.shape)
    cells = np.zeros((*field.shape,3), np.float32)
    count = np.zeros(field.shape,np.int16)
    quads = []
    for axis in range(3):
        a,b,c = np.roll(np.eye(3,dtype=int),-axis,axis=0)
        other = np.roll(field,-1,axis)
        idx = np.array(np.where((field<0)!=(other<0))).T
        left,right = field[tuple(idx.T)],other[tuple(idx.T)]
        p = idx + (left/(left-right))[:,None]*a
        ring = np.array([idx,idx-b,idx-b-c,idx-c])
        for corner in ring:
            cells[tuple(corner.T)] += p
            count[tuple(corner.T)] += 1
        flat = np.ravel_multi_index(tuple(ring.transpose(2,1,0)),shape)
        flat[left>0] = flat[left>0,::-1]
        quads.append(flat)
    used = count>0
    remap = np.cumsum(used.ravel())-1
    pos = cells[used]/count[used,None]
    return pos*step+origin, remap[np.vstack(quads)]


def build(key):
    if source_work(key)!=WORK:
        return
    if (REVISED or FIELDS) and key.startswith('minedout_'):
        import trial_quarry
        trial_quarry.build(retail(key),VIEW,WORK,MODELS[key][1])
        return
    points, faces, _ = plan.mesh(retail(key))
    if key in ('beryl_10','mineable_10','mineable_plain_10'):
        # The retail mesh has two coincident pairs. Count each crossing once.
        _,keep = np.unique(np.sort(faces,axis=1),axis=0,return_index=True)
        faces = faces[np.sort(keep)]
        assert len(faces)==14
    pts = (points @ VIEW.T).astype(np.float32)
    shape = master_key(key)
    step = .43 if shape=='icecrystal_80' else .58
    scale = np.ones(3)
    offset = np.zeros(3)
    additional = FIELDS and key in field_shapes.MODELS
    if additional:
        scale = np.full(3,np.ptp(points,axis=0).max()/60.)
        if key.startswith('ice_spike'):
            scale = np.ptp(points,axis=0)/[26.,26.,80.]
        offset = (points.max(0)+points.min(0))*.5
        pts = ((points-offset)/scale).astype(np.float32)
        step = .41 if key.startswith('badlands') else (.68 if MODELS[key][1]<500 else .56)
        if key.startswith('ice_spike'):
            step = .32
    elif FIELDS:
        # Evaluate the sculpt in the family frame. Restore each native size
        # and orientation before fitting the six original axis extrema.
        guide = plan.mesh(retail(shape))[0]@VIEW.T
        scale = np.ptp(pts,axis=0)/np.ptp(guide,axis=0)
        offset = pts.min(0)-guide.min(0)*scale
        pts = ((pts-offset)/scale).astype(np.float32)
        if MODELS[key][1]<500:
            step *= 1.24
    start = pts.min(axis=0)-7.113
    extent = np.ceil((np.ptp(pts,axis=0)+15)/step).astype(int)
    grid = np.indices(extent,dtype=np.float32)*step+start[:,None,None,None]
    if key.startswith('ice_spike'):
        field,mask = field_shapes.needles(pts,faces,grid)
    else:
        d = distance((pts,faces),grid)
        # Round off triangle joins on the coarse master, retaining the retail mass.
        bevel = {'icecrystal_80':.64,'ice_block_60':1.07,'lava01_60':1.22}.get(shape,1.85)
        if additional:
            bevel = .68 if key.startswith(('badlands','nomad')) else 1.27
        d = gaussian_filter(d,bevel/step)-.31*bevel
        if additional:
            field,mask = field_shapes.shape(key,grid,d)
        else:
            field, mask = sculpt(shape,grid,d)
    field = solid(gaussian_filter(field,.76))
    assert all(np.min(field.take([0,-1],axis))>0 for axis in range(3)), key
    points,quads = surface_net(field,start,step)
    points = points*scale+offset
    if additional:
        points = points@VIEW.T
    np.savez(WORK/(key+'.npz'),points=points,quads=quads,step=step*scale,origin=start*scale+offset,mask=mask,
             target=MODELS[key][1])
    print(key,len(points),len(quads),flush=True)


if __name__=='__main__':
    WORK.mkdir(exist_ok=True,parents=True)
    if SHARP:
        import field_sharp
        for name,(art,limit) in MODELS.items():
            field_sharp.build(name,retail(name),WORK,limit)
    else:
        for name in [a for a in sys.argv[1:] if a not in ('--revision2','--fields')] or MODELS:
            build(name)
