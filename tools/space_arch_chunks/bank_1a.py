"""Planar bedding and undercut banks for Space Arch Chunk 1A, in metres."""
import sys
import numpy as np

from cliff_1a import BASIS
from layered_1a import BASE, SOURCE_SHA, original


# Section through the cliff. Each row gives the bed height and the projection
# of the west/east ends. Short returns under the shelves leave room for shadow.
SECTION = [
    (-4250,    0,    0),
    (-3370,    0,    0),
    (-3180,  -16,  -12),
    (-3150,   21,   29),
    (-3010,   10,   14),
    (-2950,    0,    3),
    (-2690,  -16,  -24),
    (-2660,   24,   17),
    (-2440,   23,   13),
    (-2310,  -28,  -15),
    (-2180,  -54,  -19),
    (-2150,   88,   43),
    (-2070,   99,   50),
    (-2025,   10,   37),
    (-1880,  -21,   14),
    (-1830,  -79,  -69),
    (-1805,  155,   76),
    (-1750,  136,   64),
    (-1450,   36,   25),
    (-1410,   13,    0),
    (-1360,   55,   21),
    (-1320,   49,   26),
    (-1288,  -13,  -41),
    (-1260,   24,  -41),
    (-1236,   26,  -22),
    (-1214,  -36,  -51),
    (-1184,   25,  -52),
    (-1132,   29,  -21),
    (-1108,  -58,  -29),
    (-1047,    1,  -16),
    (-1025,    4,  -21),
    ( -992, -116,  -96),
    ( -957,  133,   98),
    ( -897,  136,  113),
    ( -540,   59,   65),
    ( -503,   13,   31),
    ( -464,   21,   46),
    ( -412,    4,   36),
    ( -378,   18,   33),
    ( -336,  -27,  -38),
    ( -300,   16,  -43),
    ( -262,    1,  -40),
    ( -234,  -97,  -60),
    ( -192,   88,   30),
    ( -155,  160,   83),
    (  -48,  132,   58),
    (  -12,   27,   27),
    (  120,   18,   20),
    (  250,   45,   42),
    (  330,    4,    1),
    (  660,    0,    0),
]


def split(points, faces, normal, offset):
    # Cut the shared edge once. Keep the polygon intact between cuts so
    # a geological plane never inherits a fan of tiny diagonal splits.
    dist = np.asarray(points) @ normal - offset
    result = []
    cuts = {}
    for face in faces:
        if min(dist[j] for j in face) >= -1e-6 or max(dist[j] for j in face) <= 1e-6:
            result.append(face)
            continue
        low, high = [], []
        for i,j in zip(face, face[1:]+face[:1]):
            if dist[i] <= 1e-6:
                low.append(i)
            if dist[i] >= -1e-6:
                high.append(i)
            if min(dist[i],dist[j]) < -1e-6 and max(dist[i],dist[j]) > 1e-6:
                edge = min(i,j), max(i,j)
                if edge not in cuts:
                    t = dist[i] / (dist[i] - dist[j])
                    cuts[edge] = len(points)
                    points.append(points[i] + t*(points[j]-points[i]))
                low.append(cuts[edge])
                high.append(cuts[edge])
        result.extend((low,high))
    return result


def triangles(points, faces):
    # Clip the best-shaped ear first, avoiding long diagonals on thin laminae.
    result = []
    for face in faces:
        while len(face)>3:
            p = points[face]
            a = np.roll(p,1,axis=0)-p
            b = np.roll(p,-1,axis=0)-p
            quality = np.linalg.norm(np.cross(a,b),axis=1)
            quality /= (a*a+b*b+(a-b)**2).sum(axis=1)
            j = int(quality.argmax())
            result.append([face[j-1],face[j],face[(j+1)%len(face)]])
            face.pop(j)
        result.append(face)
    return np.asarray(result)


def sculpt():
    vertices, faces, _, _ = original()
    faces = np.delete(faces,[6,7,159],axis=0).tolist()
    points = list(vertices @ BASIS.T)
    dip = np.array([-.219,-.031,1.])
    joint = np.array([1.,.16,-.079])
    for h, west, east in SECTION[1:-1]:
        faces = split(points, faces, dip, h)
    for y in (-690, 530):
        faces = split(points, faces, [0.,1.,0.], y)
    fractures = [-2220,-1510,-1260,-1208,-1030,-632,-394,-167, -70, -5,
                 47,84,149,186,302,552,830,888,973,1350,1670,2750]
    for x in fractures[1:-1]:
        faces = split(points, faces, joint, x)
    points = np.asarray(points)
    x,y,z = points.T
    h = points @ dip
    seam = points @ joint
    heights, left, right = np.array(SECTION).T
    west = np.interp(h,heights,left)
    east = np.interp(h,heights,right)
    width = np.clip((x+1200)/2600,0,1)
    shelf = west + (east-west)*width
    # A lip may end at a joint while its parent bed continues underneath.
    west_end = np.interp(seam,fractures,
        [.7,.88,1.2,.37,.73,.96,1.16,.63,.79,1.05,.72,.36,.61,.8,1.15,.84,.68,.39,.74,1.04,.7,.5])
    east_end = np.interp(seam,fractures,
        [.6,.87,.61,.74,1.07,1.2,.86,.92,1.1,.85,.67,.5,.41,.8,.58,.91,1.14,.91,.7,.64,1.17,.9])
    across = np.interp(h,[-3000,-1920,-1390,-1100,-680,-392,-155,160],[.4,.07,.29,.88,1.,.76,.04,.3])
    span = shelf.copy()
    shelf *= west_end + across*(east_end-west_end)
    facing = np.clip((y+80)/610,-1,1)
    # Large separate faces on either side of the main joint.
    relief = np.interp(seam,fractures,
        [0,34,19,-48,-19,54,23,73,11,45,36,-146,-222,-10,52,5,39,-29,12,68,4,0])
    crown = np.clip((h+1950)/570,0,1)
    front = np.clip((530-y)/1220,0,1)
    chip = relief*crown*front
    dy = facing*shelf - chip
    widening = np.clip((seam-130)/1340,-1,1)*span*.54
    # Short offset of the beds across the vertical rift.
    throw = np.interp(seam,fractures,
        [0,-19,26,-18,-11,11,28,-5,-22,13,19,-98,-123,-80,-67,-38,-36,-66,-58,-48,-87,-77])
    # Keep the left and right banks of a joint in the same dipping plane
    # when moving the two ledges independently in depth.
    dz0 = .031*dy + throw*crown
    dx = (widening - .16*dy + .079*dz0) / (1-.219*.079)
    dz = .219*dx + dz0
    pos = np.stack((x+dx,y+dy,z+dz),axis=1) @ BASIS
    faces = triangles(pos,faces)
    used, idx = np.unique(faces.ravel(),return_inverse=True)
    return pos[used], idx.reshape(-1,3), h[used]


def main(folder):
    folder.mkdir(exist_ok=True,parents=True)
    path = folder/'sculpt.npz'
    if path.exists():
        raise FileExistsError(path)
    verts, faces, beds = sculpt()
    print('Bank',len(verts),len(faces),'triangles',flush=True)
    assert len(verts)*2 == len(faces)
    np.savez_compressed(path,vertices=verts,faces=faces,source=SOURCE_SHA,
                        basis=BASIS, height=beds, section=SECTION)


if __name__ == '__main__':
    main(BASE/sys.argv[1])

