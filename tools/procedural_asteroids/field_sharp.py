"""Keep the points of the retail shell and put fractures on individual edges."""
import numpy as np
from numpy.linalg import norm
from scipy.spatial import Delaunay

import retail_plan as plan
import refine


# Retail welded vertex pairs, followed by start, deepest point, end and
# depth of a single break as fractions of that edge. Keep the wide faces open.
CHIPS = {
    'nomad01_10': {
        (0,1): (.29,.48,.56,.052), (5,7): (.16,.24,.49,.038),
    },
    'nomad01_30': {
        (6,12): (.25,.46,.54,.049), (11,15): (.48,.60,.84,.042),
        (2,10): (.38,.51,.57,.047), (0,4): (.20,.35,.61,.038),
    },
    'nomad01_60': {
        (21,22): (.30,.46,.52,.057), (0,3): (.53,.59,.78,.045),
        (5,11): (.20,.31,.52,.064), (8,12): (.26,.47,.62,.054),
        (19,24): (.35,.41,.69,.041), (13,18): (.47,.64,.71,.055),
    },
    'nomad01_90': {
        (0,4): (.34,.43,.65,.053), (20,22): (.57,.64,.79,.055),
        (1,3): (.21,.43,.55,.06), (6,9): (.37,.46,.73,.067),
        (14,21): (.52,.69,.75,.052), (7,16): (.19,.26,.41,.035),
    },
    'nomad01_200': {
        (0,3): (.23,.38,.45,.05), (2,7): (.54,.66,.82,.055),
        (8,13): (.17,.24,.42,.042), (24,25): (.37,.56,.64,.064),
        (22,25): (.23,.34,.58,.051), (9,12): (.42,.56,.79,.046),
        (18,24): (.50,.62,.71,.046), (12,19): (.17,.34,.41,.061),
    },
    'badlands_small': {
        (1,9): (.42,.58,.65,.045), (7,14): (.34,.46,.71,.047),
        (2,6): (.48,.54,.74,.052), (11,13): (.17,.34,.41,.046),
        (3,4): (.28,.36,.53,.031),
    },
    'badlands_medium02': {
        (18,22): (.27,.44,.49,.031), (2,10): (.47,.55,.76,.045),
        (1,12): (.32,.48,.55,.056), (19,21): (.38,.45,.61,.037),
        (5,8): (.26,.33,.62,.052), (17,19): (.50,.64,.76,.036),
        (10,22): (.16,.26,.40,.043),
    },
    'badlands_large': {
        (1,8): (.26,.42,.49,.038), (15,19): (.47,.54,.69,.041),
        (11,20): (.31,.43,.50,.037), (31,33): (.47,.54,.67,.031),
        (5,14): (.26,.35,.51,.048), (10,22): (.49,.65,.73,.043),
        (28,30): (.22,.29,.48,.025), (23,29): (.43,.60,.71,.054),
        (16,19): (.32,.46,.54,.049), (20,24): (.19,.28,.46,.048),
    },
}


def build(key,source,work,limit):
    v,f,_ = plan.mesh(source)
    blob = next(n.blob for n in plan.nodes(source) if n.name=='VMeshData')
    _,_,raw,idx = refine.decode(blob)
    assert np.array_equal(v[f],raw[idx,:3])
    glass = key.startswith('badlands_')
    chips = CHIPS[key]
    charts = raw[idx,6:10]
    if glass:
        # Only the diffuse map is used. The second glass channel is absent
        # on two meshes and contains collapsed islands on the third.
        charts = np.concatenate((charts[:,:,:2],charts[:,:,:2]),axis=2)
    lo,hi = v.min(0),v.max(0)
    span = min(hi-lo)
    x,y,z = v[f].transpose(1,0,2)
    normal = np.cross(y-x,z-x)
    area = norm(normal,axis=1)*.5
    normal /= 2*area[:,None]
    adjacent = {(a,b):i for i,t in enumerate(f) for a,b in zip(t,np.roll(t,-1))}
    assert chips.keys()<=adjacent.keys()
    points = list(v)
    flat = list(v)
    controls = {}
    for (a,b),i in adjacent.items():
        if a>b:
            continue
        j = adjacent[b,a]
        edge = v[b]-v[a]
        length = norm(edge)
        width = 2*min(area[i],area[j])/length
        direction = normal[i]+normal[j]
        direction /= norm(direction)
        angle = np.degrees(np.arccos(np.clip(normal[i]@normal[j],-1,1)))
        sign = np.sign(edge@np.cross(normal[i],normal[j]))
        profile = []
        if (a,b) in chips:
            start,mid,end,depth = chips[a,b]
            cut = min(length*depth,.14*width,.12*span)
            profile = [(start,0),(mid,-cut),(end,0)]
        elif glass:
            # One change of slope on a long arris. Short tips stay planar.
            if angle>21 and length>span*.61:
                at = .5+.17*np.sin(.13*v[a,1]+.28*v[b,0])
                amount = min(.026*length,.06*width,.036*span)
                profile = [(at,sign*amount)]
        elif length>span*.54 and angle>4:
            # Soft crown of a plate bounded by the angular torn rim.
            sag = min(.11*length*np.sin(np.radians(angle*.5)),.09*width,.072*span)
            if angle>80:
                sag *= .52
            profile = [(.5,sign*sag)]
            if angle<73 and length>span*1.12:
                profile = [(.33,sign*.91*sag),(.67,sign*.84*sag)]
        controls[a,b] = []
        for t,shift in profile:
            p = v[a]+t*edge
            delta = np.clip(direction*shift,.85*(lo-p),.85*(hi-p))
            controls[a,b].append((len(points),t))
            points.append(p+delta)
            flat.append(p)

    faces,owner,uv = [],[],[]
    basis = np.eye(3)
    for i,tri in enumerate(f):
        ids = list(tri)
        bary = list(basis)
        for corner in range(3):
            a,b = tri[corner],tri[(corner+1)%3]
            u,w = basis[corner],basis[(corner+1)%3]
            if a>b:
                a,b,u,w = b,a,w,u
            for index,t in controls[a,b]:
                ids.append(index)
                bary.append((1-t)*u+t*w)
            if (a,b) in chips:
                # The break ends on each neighbouring face. The two flake
                # lengths differ, forming a compact wedge across the edge.
                start,t,end,_ = chips[a,b]
                across = .33 if adjacent[a,b]==i else .22
                t = t+.17*(end+start-2*t)
                pos = (1-across)*((1-t)*u+t*w)+across*(1-u-w)
                ids.append(len(points))
                bary.append(pos)
                points.append(pos@v[tri])
                flat.append(pos@v[tri])
        # Choose diagonals in the actual source plane. Use the same weights
        # on the chart of each side of a seam and preserve the original tips.
        bary = np.array(bary)
        axis = v[tri[1]]-v[tri[0]]
        axis /= norm(axis)
        projected = (bary@v[tri]-v[tri[0]])@np.array([axis,np.cross(normal[i],axis)]).T
        local = Delaunay(projected).simplices
        matrix = bary[local]
        valid = np.linalg.det(matrix)>1e-9
        local = local[valid]
        assert np.isclose(np.linalg.det(matrix[valid]).sum(),1)
        faces.extend(np.array(ids)[local])
        uv.extend(bary[local]@charts[i])
        owner.extend([i]*len(local))
    faces = np.array(faces)
    points = np.array(points)
    flat = np.array(flat)
    # Taper a break locally at the base of a thin sliver. Keep the shared
    # edge in front of both flake tips even where the glass is very acute.
    for attempt in range(10):
        a,b,c = points[faces].transpose(1,0,2)
        cross = np.cross(b-a,c-a)
        steep = (cross*normal[owner]).sum(1)<.45*norm(cross,axis=1)
        if not steep.any():
            break
        tips = np.unique(faces[steep])
        points[tips] = .65*points[tips]+.35*flat[tips]
    assert not steep.any()
    assert np.array_equal(v,points[:len(v)])
    assert refine.topology(points,faces)==2 and len(faces)<=limit
    np.savez(work/(key+'_low.npz'),points=points,faces=faces,uv=uv,source_faces=owner)
    print(key,len(faces),'triangles',len(v),'original corners',len(chips),'local breaks')
