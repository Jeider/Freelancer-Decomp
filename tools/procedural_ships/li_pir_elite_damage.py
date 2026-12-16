"""DX06 survivor shells clipped from the corresponding textured flight LOD."""
from collections import defaultdict
import numpy as np
from scipy.optimize import linprog
from li_pir_elite_release import WINGS, TAIL, ENGINES, DAMAGE, physical, triangle, unit

# The planes run across the fixed wing skin before the sliding joint, through
# the base of the fin and behind the raised cheek on the smaller drive.
CUTS = {
    WINGS[0]: ([-1, 0, -.073], 2.605, [-1, -.43, 0]),
    WINGS[1]: ([1, 0, -.073], 2.605, [1, -.43, 0]),
    TAIL: ([-.103, .619, 1], 7.352, [0, 1.12, 1]),
    ENGINES[0]: ([.093, -.159, 1], 7.314, [0, 0, 1]),
    ENGINES[1]: ([-.128, .435, 1], 6.91, [0, 0, 1]),
}


def cut_skin(objects, part, level):
    normal, distance, _ = CUTS[part]
    rows = []
    links = {}
    ragged = {}
    rng = np.random.default_rng(216+list(DAMAGE).index(part))
    # Start with intact triangles, including the native skin on the shared
    # drive/casing joint. The raised flutes and fin ornaments come off.
    for obj in objects:
        if physical(obj['part']) != part:
            continue
        if obj['label'] in ('Shoulder flutes', 'Fin relief', 'Sliding panel', 'Wing seat'):
            continue
        for mat, values in obj['faces']:
            t = np.array(values)
            depth = t[:, :3] @ normal - distance
            if depth.max() < 0:
                rows.append([mat, values])
                continue
            if depth.min() > 0:
                continue
            # One apex on one side of the cut, two vertices on the other.
            i = next(i for i in range(3) if depth[i] * depth[i-1] < 0 and depth[i] * depth[(i+1)%3] < 0)
            a, b, c = np.roll(t, -i, axis=0)
            x, y, z = np.roll(depth, -i)
            first = a + (b-a) * (x/(x-y))
            last = a + (c-a) * (x/(x-z))
            size = np.linalg.norm(last[:3] - first[:3])
            step = (.38, .85, 0)[level] if part in WINGS else (.30, .68, 0)[level]
            count = int(np.ceil(size / step)) if level < 2 else 1
            cut = np.linspace(first, last, count+1)
            edge = cut.copy()
            # Pull points along rays inside the original triangle, never
            # across a panel boundary or into the other side of a joint.
            for k in range(1,count):
                ray = a-cut[k]
                amount = .18 if part in WINGS else .099
                delta = min(.30,amount/np.linalg.norm(ray[:3])) * rng.uniform(.26,1)
                edge[k] += delta * ray
            # Subdivide only along the exposed tear. Interpolating the full
            # record preserves both UV islands on either side of a seam.
            if x < 0:
                pieces = [[a, p, q] for p, q in zip(edge, edge[1:])]
                edge = edge[::-1]
                cut = cut[::-1]
            else:
                mid = count // 2
                pieces = [[edge[mid], b, c]]
                for k in range(count):
                    pieces.append([b if k < mid else c, edge[k+1], edge[k]])
            for piece in pieces:
                rows.append([mat, np.array(piece).tolist()])
            for p, q, actual in zip(cut, cut[1:], edge):
                key = tuple(p[:3].round(9))
                links[key] = q[:3].round(9)
                ragged[key] = actual[:3]
    ring = []
    key = min(links)
    while key in links:
        point = links.pop(key)
        ring.append(point)
        key = tuple(point)
    assert not links and np.allclose(ring[0] @ normal, distance)
    return rows, np.array(ring), np.array([ragged[tuple(p)] for p in ring])


def strip(rows, name, outer, inner, density, row):
    # Unfold each pair of triangles across the actual diagonal. The common
    # scale is in pixels per metre, even on a nearly edge-on torn sliver.
    cursor = 64.
    for i, a in enumerate(outer):
        j = (i+1) % len(outer)
        b, c, d = outer[j], inner[j], inner[i]
        axis = unit(c-a)
        length = np.linalg.norm(c-a)
        u = (b-a) @ axis
        v = (d-a) @ axis
        h = np.linalg.norm(b-a-u*axis)
        k = np.linalg.norm(d-a-v*axis)
        uv = np.array([[0, 0], [u, -h], [length, 0], [v, k]])
        # Keep the seam on a fold and run the atlas along the lip.
        tangent = unit(uv[1] + uv[2] - uv[3])
        uv = uv @ np.array([tangent, [-tangent[1], tangent[0]]]).T * density
        uv -= uv.mean(0)
        uv[:,0] -= uv[:,0].min()
        if cursor + uv[:, 0].max() > 1000:
            cursor = 22.
        uv = (uv + [cursor, row]) / 1024
        cursor += np.linalg.norm(b-a) * density
        assert uv.min() > 0 and uv.max() < 1, (name, uv)
        rows[name].append(['pir_Li_dmg', triangle([a,b,c],uv[[0,1,2]]).tolist()])
        rows[name].append(['pir_Li_dmg', triangle([a,c,d],uv[[0,2,3]]).tolist()])


def backing(rows, ring, part, fin_end):
    # A single planar chart covers the entire exposed cross-section. Split
    # off the narrow fin at its foot to avoid spanning its concave corners.
    normal = unit(np.array(CUTS[part][0],float))
    u = unit(np.cross(normal, [0.,1.,0.]))
    v = np.cross(normal, u)
    frame = np.array([u,v])
    centre = (ring.min(0) + ring.max(0)) / 2
    scale = 134 if part in WINGS else 144
    loops = [ring]
    if part == TAIL:
        loops = [ring[:fin_end+1], np.vstack([ring[fin_end:],ring[:1]])]
    for loop in loops:
        xy = loop @ frame.T
        edges = np.roll(xy,-1,axis=0)-xy
        out = np.column_stack([edges[:,1],-edges[:,0]]) / np.linalg.norm(edges,axis=1)[:,None]
        # Centre of the largest circle seen from every edge.
        result = linprog([0,0,-1], np.column_stack([out,np.ones(len(out))]),
                         (out*xy).sum(1),bounds=(None,None))
        assert result.success and result.x[2] > 0, (part,result.x)
        pivot = result.x[:2] @ frame + (loop[0] @ normal) * normal
        for a,b in zip(loop,np.roll(loop,-1,axis=0)):
            p = np.array([a,b,pivot])
            uv = ((p-centre) @ frame.T * scale + [512,612]) / 1024
            assert uv.min() > 0 and uv.max() < 1
            rows['Fracture core'].append(['pir_Li_dmg',triangle(p,uv).tolist()])


def survivor(objects, part, level):
    skin, ring, torn = cut_skin(objects, part, level)
    rows = defaultdict(list)
    rows['Original skin'] = skin
    normal, distance, direction = CUTS[part]
    axis = unit(np.array(direction,float))
    # Keep a broad wing remnant. The inner return follows the dihedral
    # rather than squeezing the nose and trailing edge towards one point.
    center = (ring.min(0) + ring.max(0)) / 2
    center += axis * ((distance - center @ normal) / (axis @ normal))
    inset = (center-ring) * .23
    if part in WINGS:
        inset[:,2] *= .34
        inset[:,0] = .073 * inset[:,2] * direction[0]
    fin_end = None
    if part == TAIL:
        # Keep the foot of the fin continuous with the upper channel.
        high = (ring[:,1] > 1.768) & (abs(ring[:,0]) < .2)
        start = np.argmax(high & ~np.roll(high,1))
        ring = np.roll(ring,-start,axis=0)
        torn = np.roll(torn,-start,axis=0)
        high = (ring[:,1] > 1.768) & (abs(ring[:,0]) < .2)
        fin_end = np.count_nonzero(high)-1
        assert high[:fin_end+1].all()
        inset = -ring * .21
        inset[:,1] += .21 * 1.17
        t = np.clip((ring[high,1]-1.78)/.38,0,1)
        inset[high,1] += .21 * 1.50 * t
        inset[:,2] = .103 * inset[:,0] - .619 * inset[:,1]
    rng = np.random.default_rng(632 + list(DAMAGE).index(part))
    depth = .34 if part in WINGS else .235 if part == TAIL else .18
    jag = depth * rng.uniform(.26,1.27,len(ring))
    jag[::5] *= .42
    jag += np.maximum(0,(torn-ring) @ normal) / (axis @ normal)
    lip = ring + .18 * inset + jag[:,None]*axis
    floor = ring + inset
    if level < 2:
        strip(rows,'Scorched lip',torn,lip,144,370)
        strip(rows,'Torn return',lip,floor,144,505)
    else:
        floor = ring
    backing(rows,floor,part,fin_end)
    return [dict(part=part,label=label,faces=faces) for label,faces in rows.items()]
