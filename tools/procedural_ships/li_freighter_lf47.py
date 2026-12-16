"""Dixie LF47 + LF46. Flight coordinates, nose towards -Z. Offline LOD0."""
from collections import defaultdict
from pathlib import Path
import numpy as np

import style_audit as audit
from li_elite import crc, unit

TOPIC = Path(__file__).resolve().parents[2] / 'out/ship_design/li_freighter'
OUT = TOPIC / 'prototypes/lf47_01'
NAME = 'li_pir_freighter'
LIBERTY = audit.DATA / 'ships/liberty'
DONOR = LIBERTY / NAME / (NAME + '.cmp')
RHINO = LIBERTY / 'li_freighter/li_freighter.cmp'
MAT = LIBERTY / 'li_playerships.mat'

X, Y, Z = np.eye(3)
SIDES = (-1, 1)
FIXED = ('Li_port_sidepanel_lod1', 'Li_starboard_sidepanel_lod1')
SLIDES = ('Li_port_sidepanel2_lod1', 'Li_starboard_sidepanel2_lod1')
DOORS = ('BayDoor01_lod1', 'BayDoor02_lod1')
ENGINES = ('Engine01_lod1', 'Engine02_lod1')
GLASS = 'glass_lod1'
CABIN_MOVE = -1.35 * Z
ORIGINS = {'Root': np.zeros(3), GLASS: CABIN_MOVE,
           ENGINES[0]: [0, 1.65, 13.72], ENGINES[1]: [0, -.19, 13.72]}
for i, s in enumerate(SIDES):
    ORIGINS[FIXED[i]] = [s * 1.72, .29, 1.45]
    ORIGINS[SLIDES[i]] = ORIGINS[FIXED[i]]
    ORIGINS[DOORS[i]] = [s * 1.47, 3.68, -.90]

# Atlas crops, in pixels of the mod's 1024 maps. Use only the shared LI palette.
PATCH = {
    'hull': ('liberty1_256LB', 179, 525, 668, 798),
    'flank': ('liberty1_256LB', 703, 821, 993, 1003),
    'blue': ('freighter1B', 12, 555, 323, 778),
    'rim': ('liberty1_256', 405, 488, 615, 768),
    'ivory': ('freighter1W', 10, 555, 307, 773),
    'edge': ('liberty1_256', 703, 821, 996, 1005),
    'slate': ('liberty1_256', 187, 822, 475, 997),
    'well': ('liberty1_256LB', 780, 533, 988, 774),
    'shadow': ('freighter1D', 483, 558, 701, 602),
    'joint': ('freighter1D', 16, 558, 326, 770),
    'blade': ('freighter1W', 471, 445, 712, 504),
    'wine': ('liberty1_256R', 703, 825, 997, 1006),
    'lens': ('freighter1W', 61, 71, 173, 180),
    'grille': ('engine_grill01', 24, 24, 1000, 1000),
    'floor': ('metal03D', 0, 0, 512, 512),
    'inner': ('metal03', 0, 0, 512, 512),
}
objects = defaultdict(list)


def face(key, points, outward, paint, along=None):
    """Convex faces only. One chart across both triangles of a panel."""
    p = np.array(points, float)
    n = unit(np.cross(p[1] - p[0], p[2] - p[0]))
    name, x0, y0, x1, y1 = PATCH[paint]
    if along is None:
        edges = np.roll(p, -1, axis=0) - p
        along = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    a = unit(along - n * np.dot(n, along))
    uv = p @ np.array([a, np.cross(n, a)]).T
    span = np.maximum(np.ptp(uv, axis=0), 1e-8)
    scale = np.array([x1 - x0, y1 - y0]) / span
    if paint not in ('lens', 'grille'):
        scale[:] = min(*scale, 145)
    size = 512 if paint in ('floor', 'inner') else 1024
    uv = ((uv - (uv.min(0) + uv.max(0))/2) * scale + [(x0+x1)/2, (y0+y1)/2]) / size
    for i in range(1, len(p)-1):
        ids = [0, i, i+1]
        normal = unit(np.cross(p[i]-p[0], p[i+1]-p[0]))
        assert abs(normal @ outward) > 1e-7, (key, p, outward)
        if normal @ outward < 0:
            ids.reverse()
            normal = -normal
        t = np.column_stack((p[ids], np.tile(normal, (3,1)), uv[ids]))
        objects[key].append((name, t))


def bridge(key, a, b, paints, inward=False):
    """Connect successive convex sections along any of the ship axes."""
    center = (a.mean(0) + b.mean(0)) / 2
    for i in range(len(a)):
        j = (i+1) % len(a)
        panel = np.array([a[i], a[j], b[j], b[i]])
        outward = panel.mean(0) - center
        paint = paints if isinstance(paints, str) else paints[i]
        face(key, panel, -outward if inward else outward, paint)


def section(z, w, low, high, cut, x=0):
    return np.array([[x-w+cut,high,z], [x+w-cut,high,z], [x+w,high-cut,z],
                     [x+w,low+cut,z], [x+w-cut,low,z], [x-w+cut,low,z],
                     [x-w,low+cut,z], [x-w,high-cut,z]], float)


def hull(key, rows, paints, front='joint', back='joint'):
    rings = [section(*row) for row in rows]
    if front:
        face(key, rings[0], -Z, front, X)
    for a,b in zip(rings, rings[1:]):
        bridge(key, a, b, paints)
    if back:
        face(key, rings[-1], Z, back, X)
    return rings


def rim(key, outside, inside, normal, paint):
    for i in range(len(outside)):
        j = (i+1) % len(outside)
        face(key, [outside[i], outside[j], inside[j], inside[i]], normal, paint,
             outside[j]-outside[i])


def recess(key, quad, normal, trim, bed, depth, width=.86, height=.77, blades=0):
    """Inset within the actual surface. Vanes follow the tapered jambs."""
    a,b,c,d = np.asarray(quad)
    def row(t):
        left = a*(1-t) + d*t
        right = b*(1-t) + c*t
        return np.array([(left+right)/2 + u*width*(right-left)/2 for u in (-1,1)])

    start = (1-height)/2
    edge = np.vstack((row(start), row(1-start)[::-1]))
    rim(key, quad, edge, normal, trim)
    base = edge - depth*normal
    bridge(key, edge, base, 'joint', inward=True)
    face(key, base, normal, bed, b-a)
    for i in range(blades):
        t = start + (i+.2)*height/blades
        tip = row(t) - .22*depth*normal
        root = row(t+.67*height/blades) - depth*normal
        face(key, [*tip, *root[::-1]], normal, 'slate', tip[1]-tip[0])
        face(key, [*tip, *row(t)[::-1]-depth*normal], -unit(d-a), 'well')


def canopy(scene, mats):
    # Same native boundary as BHF20. Retain the three panes and every frame
    # triangle through the first transverse ring, plus the inner window reveals.
    for group in scene:
        material = mats[group['material']]['name']
        if material == 'L_glass':
            key = GLASS, 'Rhino glazing'
        elif group['part'].lower().startswith('li_freighter') and material == 'metal03':
            key = 'Root', 'Window liner'
            material = 'freighter1D'
        elif group['part'].lower().startswith('li_freighter') and material in (
                'freighter1', 'freighter1_2side', 'liberty1_256'):
            key = 'Root', 'Rhino frame'
        else:
            continue
        for tri in group['corners']:
            p = tri[:,:3]
            if key[1] == 'Rhino frame' and not (
                    p[:,2].max() < -8.45 and p[:,2].min() < -9.38
                    and p[:,1].min() > 2.17 and p[:,1].max() < 4.13
                    and np.abs(p[:,0]).max() < 1.24):
                continue
            t = tri.copy()
            t[:,:3] += CABIN_MOVE
            objects[key].append((material, t))
    assert len(objects[GLASS, 'Rhino glazing']) == len(objects['Root', 'Rhino frame']) == 120
    key = 'Root', 'Cockpit bulkhead'
    # Fit the slanted rear edge of the frame. The forward face closes the cabin.
    ring = section(-9.86, 1.228, 2.11, 4.119, .362)
    ring[2,1] = ring[7,1] = 3.462
    ring[2,0],ring[7,0] = 1.188,-1.188
    ring[3,1] = ring[6,1] = 2.861
    ring[4:6,0] = [1.223,-1.223]
    rear = section(-8.66, 1.55, 2.07, 3.689, .32)
    face(key, ring, -Z, 'well')
    bridge(key, ring, rear, ['blue','rim','flank','joint','joint','joint','flank','rim'])
    face(key, rear, Z, 'joint')


def bow():
    key = 'Root','Prow'
    skin = ['hull','edge','hull','slate','joint','slate','hull','edge']
    rings = hull(key, [(-14.70,1.58,-1.07,1.48,.44), (-14.12,2.01,-1.32,2.14,.46),
                       (-13.18,2.29,-1.51,2.225,.4), (-11.89,2.52,-1.63,2.225,.41),
                       (-9.34,2.58,-1.63,2.225,.41), (-7.68,2.48,-1.56,2.225,.38),
                       (-6.14,1.80,-1.47,2.225,.36)], skin, None, 'slate')
    front = rings[0]
    top = front.copy()
    top[:,1] = np.maximum(top[:,1], -.29)
    face(key, top[:4].tolist()+top[6:].tolist(), -Z, 'hull', X)
    chin = np.array([[-.87,-1.07,-14.7],[.87,-1.07,-14.7],
                     [.63,-.29,-14.7],[-.63,-.29,-14.7]])
    recess(key, chin, -Z, 'slate','lens',.12,.52,.52)
    for i,s in enumerate(SIDES):
        face(key, [chin[1],front[4],front[3],top[3],chin[2]]*np.array([s,1,1]),
             -Z, 'edge', Y)
        key2 = 'Root','Cheek '+str(i+1)
        hull(key2, [(-13.43,.30,1.12,2.175,.13,s*1.68), (-12.11,.48,1.22,2.61,.21,s*1.95),
                    (-10.95,.559,1.25,2.91,.24,s*1.97), (-9.12,.56,1.12,2.99,.23,s*1.985),
                    (-7.38,.51,1.12,2.99,.22,s*1.89), (-6.30,.3,1.16,2.84,.16,s*1.75)],
             ['blue','rim','flank','well','well','well','flank','rim'])
    hull(('Root','Bridge collar'), [(-9.51,1.34,2.08,3.54,.34), (-8.69,1.68,2.10,3.65,.32),
         (-7.49,1.72,2.04,3.65,.31), (-6.12,1.80,1.84,3.53,.28),
         (-5.61,1.87,1.90,3.46,.24)], skin)
    hull(('Root','Crown'), [(-9.45,.53,3.62,3.985,.1),(-8.25,.78,3.35,3.93,.14),
          (-7.21,.86,3.41,3.93,.12),(-6.86,.8,3.3,3.69,.09)], skin)
    hull(('Root','Chin beam'), [(-13.67,.66,-1.73,-.84,.14),(-12.72,1.18,-1.986,-1.14,.2),
          (-10.26,1.4,-1.986,-1.23,.23),(-8.89,1.37,-1.986,-1.32,.19),
          (-8.11,1.22,-1.72,-1.3,.15)], ['joint','joint','blue','rim','slate','rim','blue','joint'])


def side_plate(key, s, outline, start, end, paint, edge, bevel=.0):
    """Outline is a list of (station, height) pairs."""
    ring = np.array([[s*start,y,z] for z,y in outline])
    tip = ring + s*(end-start-bevel)*X
    bridge(key, ring, tip, edge)
    face(key, ring, -s*X, 'joint')
    if bevel:
        inner = tip + s*bevel*X
        inner[:,1:] -= bevel * np.sign(inner[:,1:]-inner[:,1:].mean(0))
        bridge(key, tip, inner, 'rim')
        tip = inner
    face(key, tip, s*X, paint, Z)


def keel():
    for s in SIDES:
        key = 'Root', 'Keel '+str(s)
        # Two long windows in each raked forward skid.
        a = np.array([[-10.09,-5.01],[-7.91,-5.01],[-5.29,-1.47],[-8.73,-1.47]])
        back = np.array([[s*.82,y,z] for z,y in a])
        tip = np.array([[s*1.52,y,z] for z,y in a])
        back[:2,0] *= .91
        face(key,back,-s*X,'slate')
        bridge(key,back,tip,['joint','flank','joint','hull'])
        b = a + np.array([[.25,-.27],[-.09,-.27],[-.24,-.05],[.16,-.05]])
        edge = np.array([[s*1.71,y,z] for z,y in b])
        bridge(key,tip,edge,'edge')
        l,r,t,u = edge
        mid = (l+r)/2
        high = (t+u)/2
        recess(key,[l,mid,high,u],s*X,'ivory','joint',.205,.45,.69)
        recess(key,[mid,r,t,high],s*X,'ivory','joint',.205,.57,.69)
        key = 'Root','Lower longeron '+str(s)
        hull(key,[(-7.8,.33,-2.03,-1.28,.14,s*1.38),(-6.20,.42,-2.38,-1.29,.19,s*1.38),
                  (-3.81,.42,-2.48,-1.62,.12,s*1.38),(.1,.42,-2.53,-1.62,.12,s*1.38),
                  (4.38,.42,-2.53,-1.62,.12,s*1.38),(7.43,.42,-2.27,-1.44,.15,s*1.38),
                  (9.48,.29,-1.79,-1.16,.11,s*1.38)],
             ['slate','well','blue','joint','joint','slate','flank','joint'])
        for z in (-4.65,-2.84,-1.03,.78,2.59,4.40,6.21):
            side_plate(key, s, [(z,-2.28),(z+1.,-2.28),(z+.74,-2.92),(z+.04,-2.92)],
                       1.01,1.77,'slate','joint',.075)
    hull(('Root','Ventral spine'),[(-8.98,.43,-1.91,-1.39,.14),(-6.16,.8,-2.49,-1.28,.23),
         (-3.2,.89,-2.74,-1.55,.18),(.4,.89,-2.74,-1.55,.18),(4.5,.89,-2.74,-1.55,.18),
         (7.72,.69,-2.28,-1.36,.16),(10.1,.43,-1.33,-.74,.11)],
         ['joint','slate','slate','joint','blue','joint','slate','slate'])


def midship():
    key = 'Root','Pressure hull'
    for s in SIDES:
        # The two slide boxes pass under the cargo floor, clear of the hold.
        def wall(z0,z1,y0,y1,x=1.80):
            return np.array([[s*x,y0,z0],[s*x,y0,z1],[s*x,y1,z1],[s*x,y1,z0]])
        for a,b in [(-6.14,-3.05),(-3.05,-1.4),(-1.4,1.57),(1.57,4.25),
                    (4.25,5.9),(5.9,9.43)]:
            face(key,wall(a,b,1.1,3.32),s*X,'well',Z)
            face(key,wall(a,b,-1.54,-.54),s*X,'slate',Z)
            if a in (-3.05,4.25):
                mouth = wall(a,b,-.54,1.1)
                back = wall(a,b,-.54,1.1,.46)
                bridge(key,mouth,back,'joint',inward=True)
                face(key,back,s*X,'shadow')
                rail = FIXED[SIDES.index(s)],'Guide socket '+str(a)+' '+str(s)
                outer = wall(a-.14,b+.14,-.68,1.24,1.88)
                bore = wall(a+.04,b-.04,-.5,1.06,1.88)
                rim(rail,outer,bore,s*X,'edge')
                bridge(rail,outer,outer-s*.11*X,'slate')
                bridge(rail,bore,mouth,'well',inward=True)
                slide = SLIDES[SIDES.index(s)], 'Slider '+str(a)+' '+str(s)
                bridge(slide,wall(a+.1,b-.1,-.38,.81,1.56),wall(a+.1,b-.1,-.38,.81,3.045),
                       ['joint','slate','edge','slate'])
                face(slide,wall(a+.1,b-.1,-.38,.81,1.56),-s*X,'slate')
                face(slide,wall(a+.1,b-.1,-.38,.81,3.045),s*X,'joint')
            else:
                face(key,wall(a,b,-.54,1.1),s*X,'slate',Z)
        for z0,z1 in [(-6.14,-3.84),(-3.84,-.9),(-.9,2.04),(2.04,5.8),(5.8,9.43)]:
            face(key,[[0,-2.17,z0],[s*1.8,-1.54,z0],[s*1.8,-1.54,z1],[0,-2.17,z1]],-Y,'joint',Z)
            face(key,[[s*1.4,3.32,z0],[s*1.8,3.32,z0],[s*1.8,3.32,z1],[s*1.4,3.32,z1]],Y,'edge',Z)
            if z1 <= -3.84 or z0 >= 2.04:
                face(key,[[0,3.32,z0],[s*1.4,3.32,z0],[s*1.4,3.32,z1],[0,3.32,z1]],Y,'hull',Z)
    for z,normal in [(-6.14,-Z),(9.43,Z)]:
        face(key, [[-1.8,3.32,z],[1.8,3.32,z],[1.8,-1.54,z],[0,-2.17,z],[-1.8,-1.54,z]],
             normal,'slate')

    key = 'Root','Cargo hold'
    lower = np.array([[-1.4,1.30,-3.84],[1.4,1.30,-3.84],[1.4,1.30,2.04],[-1.4,1.30,2.04]])
    bridge(key,lower,lower+2.02*Y,'inner',inward=True)
    face(key,lower,Y,'floor',Z)
    for i,s in enumerate(SIDES):
        # Shallow, chamfered lip above the pocket. The spine splits at centre.
        key = DOORS[i],'Hatch '+str(s)
        panels = []
        for z,high in [(-3.826,3.584),(-1.01,3.62),(2.024,3.62)]:
            panel = section(z,.689,3.365,high,.049,s*.70)
            # Relief on the lower meeting edge lets both leaves clear one
            # another near 10 degrees without widening the seam on top.
            seam = panel[:,0]*s < .1
            panel[seam,0] += s*np.maximum(0,3.535-panel[seam,1])*.25
            panels.append(panel)
        face(key,panels[0],-Z,'edge')
        face(key,panels[-1],Z,'edge')
        for start,end in zip(panels,panels[1:]):
            bridge(key,start,end,['hull','edge','joint','joint','inner','joint','joint','edge'])
        key = DOORS[i], 'Outer crest '+str(s)
        hull(key, [(-3.814,.14,3.55,3.95,.072,s*1.112),(-1.1,.16,3.56,4.39,.08,s*1.112),
                   (2.022,.19,3.56,4.974,.094,s*1.112)],
             ['ivory','rim','blue','well','joint','well','blue','rim'],'edge','joint')
        # The inner edge stays vertical, leaving a continuous seam in the closed pose.
        key = DOORS[i], 'Half spine '+str(s)
        hull(key,[(-3.814,.145,3.55,4.07,.043,s*.157),(-1.1,.145,3.56,4.58,.043,s*.157),
                  (2.022,.145,3.56,5.18,.043,s*.157)],
             ['rim','ivory','flank','well','joint','well','flank','ivory'],'rim','joint')
        key = 'Root','Shoulder '+str(s)
        hull(key,[(-6.07,.64,2.90,3.431,.11,s*1.96),(-4.3,.64,2.90,3.431,.11,s*1.96),
                  (-1.25,.64,2.90,3.431,.11,s*1.96),(2.12,.64,2.90,3.431,.11,s*1.96),
                  (5.66,.64,2.90,3.431,.11,s*1.96),(9.51,.64,2.90,3.431,.11,s*1.96),
                  (11.06,.49,2.54,3.15,.12,s*1.78)],
             ['blue','ivory','edge','slate','joint','slate','edge','ivory'])
        key = 'Root','Forward buttress '+str(s)
        # Fixed, raised lip following the front rake of the sliding fan.
        path = [((-7.78,-1.23),(-6.56,-1.54)),((-6.57,2.53),(-5.49,2.19)),
                ((-5.73,3.36),(-5.14,2.69)),((-5.24,3.49),(-4.93,2.87)),
                ((-3.52,3.49),(-3.4,2.87)),((-3.25,3.41),(-3.25,2.92))]
        rows = []
        for (z0,y0),(z1,y1) in path:
            p = np.array([s*1.68,y0,z0])
            q = np.array([s*1.68,y1,z1])
            rows.append(np.array([p,p+s*.987*X,p+.15*(q-p)+s*1.129*X,
                                  q+.15*(p-q)+s*1.129*X,q+s*.987*X,q]))
        for a,b in zip(rows,rows[1:]):
            bridge(key,a,b,['blue','rim','ivory','rim','slate','joint'])
        face(key,rows[0],-Y,'edge')
        face(key,rows[-1],Z,'blue')
    hull(('Root','Forward deck'), [(-7.24,1.9,2.16,3.52,.23),(-6.11,2.09,2.13,3.77,.27),
          (-5.58,2.14,3.03,3.73,.19),(-3.855,1.9,3.05,3.56,.16)],
          ['hull','edge','blue','slate','joint','slate','blue','edge'])
    for x in (-1.112,0,1.112):
        w = .29 if not x else .14
        hull(('Root','Crest lead '+str(x)),[(-5.74,w*.6,3.64,3.82,.043,x),
             (-5.14,w,3.58,3.91,.068,x),(-3.855,w,3.49,4.07 if not x else 3.95,.068,x)],
             ['rim','ivory','flank','well','joint','well','flank','ivory'])


def radiator(i,s):
    owner = SLIDES[i]
    key = owner, 'Sliding apron '+str(s)
    # A quiet, low skirt around the three deep cells. Both guide ends travel with it.
    center = 1.65
    profile = [(-5.84,-1.34),(-4.52,2.25),(-3.04,2.61),(.27,2.64),
               (3.3,2.64),(6.37,2.46),(8.91,.54),(8.05,-1.18),(6.62,-1.67),
               (2.37,-2.31),(.76,-2.31),(-3.61,-1.81)]
    root = np.array([[s*2.965,y,z] for z,y in profile])
    edge = root + s*.19*X
    front = edge + s*.113*X
    front[:,1] *= .936
    front[:,2] = center+(front[:,2]-center)*.967
    bridge(key,root,edge,'joint')
    bridge(key,edge,front,'blue')
    # Divide the long apron at the load paths between fan and guide shoes.
    for a,n,paint in [(root,-s*X,'slate'),(front,s*X,'flank')]:
        for indices in [(0,1,11),(1,2,11),(2,3,10,11),(3,4,9,10),
                        (4,5,8,9),(5,6,7,8)]:
            face(key,a[list(indices)],n,paint,Z)

    # Radial boundaries, from the prow to the stern, in the side projection.
    # Preserve the breaks in depth across the two outer cells.
    key = owner,'Fluted shell '+str(s)
    rails = [(-6.48,.57,3.32),(-5.24,1.66,3.47),(-2.51,2.32,3.64),
             (-1.32,2.53,3.69),(1.32,2.53,3.69),(2.51,2.32,3.64),
             (5.24,1.66,3.47),(6.48,.57,3.32)]
    base = [(-1.06,-2.14),(-.83,-1.80),(-.455,-1.61),(-.25,-1.6),
            (.25,-1.6),(.455,-1.61),(.83,-1.80),(1.06,-2.14)]
    top = np.array([[s*x,y,center+z] for z,y,x in rails])
    foot = np.array([[s*(4.32-.09*abs(z)),y,center+z] for z,y in base])
    crown = top.copy()
    crown[:,0] = 3.247*s
    crown[:,1] += .101
    crown[:,2] = center + (top[:,2]-center)*1.018
    bottom = foot.copy()
    bottom[:,0] = 3.21*s
    bottom[:,1] -= .21
    for k in range(7):
        a,b = foot[k:k+2]
        d,c = top[k:k+2]
        face(key,[d,c,crown[k+1],crown[k]],Y,'blue',c-d)
        face(key,[a,b,bottom[k+1],bottom[k]],-Y,'joint')
        quad = np.array([a,b,c,d])
        if k%2 == 0:
            # Raised central facet on each structural rib.
            height = .145 if k in (2,4) else .087
            crest = np.array([.78*a+.22*b,.22*a+.78*b,.22*d+.78*c,.78*d+.22*c])
            crest += s*height*X
            face(key,[a,d,crest[3],crest[0]],s*X,'rim',d-a)
            face(key,[b,c,crest[2],crest[1]],s*X,'slate',c-b)
            face(key,crest,s*X,'hull',d-a)
            face(key,[a,b,crest[1],crest[0]],-Y,'joint')
            face(key,[d,c,crest[2],crest[3]],Y,'edge')
            continue
        # The louvres follow the opening, including its narrowing and rake.
        # Leave space for the slats between the backing and the edge of each rib.
        well = owner,'Radiator '+str(s)+' '+str(k//2+1)
        lip = quad.mean(0) + (quad-quad.mean(0))*.946
        rim(well,quad,lip,s*X,'slate')
        depth = np.abs(lip[:,0])-3.282
        inner = lip.copy()
        inner[:,0] -= s*np.minimum(.195,depth*.62)
        bridge(well,lip,inner,'joint',inward=True)
        face(well,inner,s*X,'shadow',Y)
        count = 14 if k==3 else 12
        def row(t):
            return inner[:2]*(1-t)+inner[[3,2]]*t
        for line in range(count):
            u = (line+.12)/count
            tail = row(u)
            nose = row(u+.33/count)+s*.062*X
            end = row(u+.76/count)
            face(well,[*tail,*nose[::-1]],s*X,'wine',nose[1]-nose[0])
            face(well,[*nose,*end[::-1]],s*X,'blade',nose[1]-nose[0])
    for k,direction in [(0,-Z),(-1,Z)]:
        face(key,[crown[k],top[k],foot[k],bottom[k]],direction,'slate')

    key = owner,'Fan shoe '+str(s)
    # Hexagonal end and the underside mounting land move as one.
    def shoe(x,scale):
        pts = [(-1.18,0),(-.80,.61),(.80,.61),(1.18,0),(.88,-.5),(-.88,-.5)]
        return np.array([[s*x,-2.064+y*scale,center+z*scale] for z,y in pts])
    ring = shoe(4.348,1.)
    back = shoe(3.19,1.07)
    bridge(key,back,ring,'blue')
    face(key,back,-s*X,'slate')
    end = shoe(4.47,.82)
    bridge(key,ring,end,'ivory')
    middle = shoe(4.47,.595)
    rim(key,end,middle,s*X,'rim')
    bed = shoe(4.397,.53)
    bridge(key,middle,bed,'joint',inward=True)
    seat = shoe(4.397,.412)
    rim(key,bed,seat,s*X,'well')
    pad = shoe(4.47,.344)
    bridge(key,seat,pad,'edge')
    face(key,pad,s*X,'slate',Z)
    side_plate(key,s,[(.44,-2.627),(2.83,-2.627),(2.46,-2.27),(.84,-2.27)],
               3.08,4.21,'slate','joint')


def deckhouse():
    key = 'Root','Aft crown'
    hull(key, [(2.055,1.94,3.14,3.81,.165),(3.68,2.005,3.18,4.19,.224),
               (7.4,2.05,3.15,4.03,.22),(10.53,1.88,2.91,3.63,.19)],
         ['hull','rim','blue','well','joint','well','blue','rim'])
    # Trapezoidal engine-house with inset banks on both sides and on the roof.
    def level(y,w,a,b):
        return np.array([[-w,y,a],[w,y,a],[w,y,b],[-w,y,b]])
    bottom = level(3.41,2.21,2.054,10.65)
    sill = level(3.87,2.162,2.43,10.37)
    upper = level(5.557,1.898,3.68,9.28)
    roof = level(5.814,1.71,3.978,9.016)
    bridge(key,bottom,sill,'blue')
    bridge(key,upper,roof,'ivory')
    face(key,bottom,-Y,'well')
    for k in range(4):
        j = (k+1)%4
        panel = np.array([sill[k],sill[j],upper[j],upper[k]])
        n = unit(np.cross(panel[3]-panel[0],panel[1]-panel[0]))
        if k==0:
            face(key,panel,n,'hull',X)
        else:
            recess(key,panel,n,'blue','shadow',.19,.74,.767,7)
    recess(key,roof,Y,'hull','shadow',.14,.67,.769,11)
    for x in (-1.112,0,1.112):
        w = .29 if not x else .19
        top = 5.18 if not x else 4.974
        hull(('Root','Crest root '+str(x)),[(2.054,w,3.56,top,.079,x),
             (3.094,w,3.7,top+.128,.079,x),(3.95,w,3.9,top+.182,.079,x)],
             ['rim','ivory','flank','well','joint','well','flank','ivory'],'rim','joint')


def stern():
    key = 'Root','Transom'
    skin = ['hull','rim','blue','flank','slate','flank','blue','rim']
    hull(key,[(8.98,1.80,-1.82,3.225,.49),(9.42,2.48,-1.72,3.266,.62),
         (10.62,2.485,-1.22,3.24,.57),(11.09,2.37,-.92,3.117,.46),
         (12.72,2.04,-.74,2.81,.47),(13.71,1.31,-.68,2.52,.47)],skin,'well','slate')
    for s in SIDES:
        side_plate(key,s,[(8.14,2.71),(9.43,3.11),(9.57,-1.39),(9.03,-1.64),(8.64,-1.12)],
                   1.695,1.83,'joint','slate')
        side_plate(key,s,[(9.21,.38),(9.42,2.94),(10.23,3.04),(10.17,-.93),(9.43,-1.39)],
                   1.76,2.595,'flank','blue',.111)
        # Raked return at the rear of the socket follows the apron. It stays
        # on the hull when the apron translates and closes the aft corner.
        side_plate(key,s,[(6.85,2.915),(9.54,2.915),(9.41,.57),(9.13,.77)],
                   1.73,2.45,'slate','blue',.087)
    hull(('Root','Tail keel'),[(7.68,1.015,-2.17,-1.4,.15),(9.42,1.48,-1.94,-1.21,.17),
          (11.62,1.394,-1.06,-.53,.145),(13.6,.94,-.77,-.32,.1)],
          ['joint','joint','blue','edge','flank','edge','blue','joint'])
    for owner in ENGINES:
        key = owner,'Exhaust '+owner
        y = ORIGINS[owner][1]
        def ring(z,w,h):
            return section(z,w,y-h,y+h,min(w*.426,h*.51))
        seat = ring(13.13,1.14,.896)
        shell = ring(13.798,1.192,.903)
        curb = ring(14.295,1.057,.836)
        tip = ring(14.50,.908,.751)
        inner = ring(14.50,.758,.611)
        throat = ring(14.08,.634,.513)
        grille = ring(13.99,.60,.489)
        face(key,seat,-Z,'joint')
        bridge(key,seat,shell,'slate')
        bridge(key,shell,curb,['blue','rim','hull','edge','slate','edge','hull','rim'])
        bridge(key,curb,tip,'ivory')
        rim(key,tip,inner,Z,'edge')
        bridge(key,inner,throat,'joint',inward=True)
        bridge(key,throat,grille,'well',inward=True)
        face(key,grille,Z,'grille',X)


def geometry():
    objects.clear()
    scene,mats,_ = audit.load(dict(model=str(RHINO),materials=[str(MAT)]))
    canopy(scene,mats)
    bow()
    keel()
    midship()
    for i,s in enumerate(SIDES):
        radiator(i,s)
    deckhouse()
    stern()
    return objects,mats
