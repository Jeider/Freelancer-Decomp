"""Solid shelves for the station rock, in metres in the 1A reference elevation."""
import hashlib
import json
import sys

import numpy as np
from scipy import ndimage
from scipy.spatial import ConvexHull, cKDTree

from layered_1a import BASE, original, SOURCE_SHA, compare
from field_shapes import block
from cliff_beds import bedding, fault, unit


# In the chosen view, x runs from the left overhang to the right horn.
# Negative y points towards the viewer. Keep the 3DB origin and vertical axis.
RIGHT = np.array([1., .52, 0.])
RIGHT /= np.linalg.norm(RIGHT)
BASIS = np.array([RIGHT, [-RIGHT[1], RIGHT[0], 0], [0, 0, 1.]])
STEP = 16
ORIGIN = np.array([-2307., -2601., -4199.], dtype='f')
END = np.array([2480., 2040., 1020.])


def native_distance(points, faces, axes):
    # Intersect the intact 286-face skin with vertical lines. An odd number
    # of crossings below a sample means solid rock, including at the sill.
    x, y, z = axes
    crossings = np.zeros((len(x), len(y), len(z)), dtype=np.int8)
    for a, b, c in points[faces]:
        edges = np.array([b[:2] - a[:2], c[:2] - a[:2]])
        if abs(np.linalg.det(edges)) < 1e-8:
            continue
        xs = np.flatnonzero((x >= min(a[0], b[0], c[0])) & (x <= max(a[0], b[0], c[0])))
        ys = np.flatnonzero((y >= min(a[1], b[1], c[1])) & (y <= max(a[1], b[1], c[1])))
        grid = np.stack(np.meshgrid(x[xs], y[ys], indexing='ij'), axis=-1)
        uv = (grid - a[:2]) @ np.linalg.inv(edges)
        i, j = np.nonzero((uv.min(axis=2) >= 0) & (uv.sum(axis=2) < 1))
        heights = a[2] + uv[i, j] @ (np.array([b[2], c[2]]) - a[2])
        crossings[xs[i], ys[j], np.searchsorted(z, heights)] += 1
    assert (crossings.sum(2) % 2 == 0).all()
    inside = crossings.cumsum(2, dtype=np.int8) % 2 == 1
    distance = ndimage.distance_transform_edt(~inside).astype('f')
    distance -= ndimage.distance_transform_edt(inside).astype('f')
    distance -= .5 * np.sign(distance)
    return ndimage.gaussian_filter(distance * STEP, 1.08)


def formations():
    # Sections in the vertical plane. Every slab reaches into the original
    # solid. The lower faces of the ledges are exposed to raking light.
    yield block('West canopy', [(-1980,-255), (-1590,-20), (-1000,173), (-440,171),
                               (-518,-74), (-1470,-453), (-1840,-439)],
                -1350, 110, .11, (-60, 115), -.18)
    yield block('Shale tongue', [(-1720,-295), (-1260,-120), (-635,54), (-695,-118),
                                 (-1520,-456)], -1510, -235, .09, (-114, 55), -.17)
    yield block('Broken cornice', [(-1610,-781), (-1265,-650), (-490,-342), (-432,-483),
                                    (-1300,-863), (-1520,-852)],
                -1320, -180, .15, (78, 196), -.18)
    yield block('Left spur', [(-1040,-790), (-705,-168), (-460,22), (-206,105),
                              (-168,-426), (-345,-846), (-885,-1140)],
                -1875, -406, .18, (100, 89), -.37)
    yield block('Split fin', [(-623,-925), (-430,-820), (-215,-693), (-132,-848),
                              (-220,-1234), (-490,-1520), (-727,-1475)],
                -1610, -127, .17, (-75, 43), -.55)
    yield block('Lower overhang', [(-1242,-1570), (-615,-1350), (-84,-1162),
                                    (-130,-1406), (-650,-1695), (-1080,-1720)],
                -1070, -143, .10, (70, -35), -.30)
    yield block('Window ledge', [(-1033,-2160), (-545,-1980), (12,-1763),
                                 (-48,-2024), (-639,-2253), (-946,-2261)],
                -672, 25, .085, (80,-24), -.16)
    yield block('Foot of the escarpment', [(-780,-2540), (-334,-2388), (28,-2197),
                                           (4,-2354), (-329,-2516), (-634,-2651)],
                -521, 73, .105, (42,-39), -.12)
    yield block('Slate at the sill', [(-485,-2816), (-140,-2699), (61,-2655),
                                     (44,-2741), (-303,-2909)],
                -436, 15, .12, (68,-42), -.14)
    yield block('Fluted column', [(209,-332), (396,140), (785,145), (873,-204),
                                  (596,-965), (306,-1284), (154,-1054)],
                -1970, -1052, .19, (81, 110), -.055)
    yield block('Split basalt', [(742,-203), (934,-49), (1350,22), (1483,-113),
                                 (1338,-789), (1006,-1080), (796,-930)],
                -2175, -835, .14, (48, 290), .147)
    yield block('East steps', [(198,-1346), (288,-1016), (823,-816),
                               (870,-954), (577,-1670), (295,-1846)],
                -1770, -807, .145, (67, 25), -.15)
    yield block('East ridge', [(804,-1680), (953,-1206), (1524,-970),
                               (1459,-1237), (1125,-1810), (831,-2005)],
                -1820, -900, .15, (25, 84), .13)
    yield block('Window pier', [(861,-2120), (1110,-1980), (1220,-2256),
                                (1102,-2690), (902,-2942), (791,-2608)],
                -1530, -610, .17, (73, -86), .16)
    yield block('Trailing ledge', [(-1360,-944), (-1010,-493), (323,-164),
                                   (394,-393), (-670,-892)], 206, 1450, .13, (70, 52), .20)
    yield block('Rear face', [(-888,-1320), (-736,-240), (-198,78), (-65,-258),
                              (-245,-903), (-541,-1425)], 300, 1580, .17, (82, -159), -.04)
    yield block('High table', [(-1501,-111), (-1135,260), (-605,487), (-457,399),
                                (-507,161), (-1132,-229)], -674, 882, .17, (-185, -143), -.08)


def add_slabs(distance, axes):
    for name, points in formations():
        hull = ConvexHull(points)
        box = tuple(slice(np.searchsorted(a, b - 220), np.searchsorted(a, c + 220))
                    for a, b, c in zip(axes, hull.min_bound, hull.max_bound))
        x, y, z = np.ix_(*(axis[s] for axis, s in zip(axes, box)))
        field = np.full(distance[box].shape, -1e5, dtype='f')
        for a, b, c, d in hull.equations.astype('f'):
            np.maximum(field, a*x + b*y + c*z + d, out=field)
        np.minimum(distance[box], field, out=distance[box])


def rock_relief(distance, axes):
    rng = np.random.default_rng(116)
    # Joints shared by neighbouring rock faces. Columns are slightly inclined.
    seeds = rng.uniform((-3450, -3650), (3450, 3470), (424, 2))
    tile = np.arange(-3710, 3710, 9, dtype='f')
    queries = np.stack(np.meshgrid(tile, tile, indexing='ij'), axis=-1)
    lengths, ids = cKDTree(seeds).query(queries, k=2)
    joints = ((lengths[:,:,1] - lengths[:,:,0]) * .5).astype('f')
    depths = rng.uniform(-57, 57, len(seeds)).astype('f')[ids[:,:,0]]
    noise = rng.normal(size=(64, 64, 64)).astype('f')

    for i in range(0, len(axes[0]), 14):
        cells = distance[i:i+14]
        idx = np.nonzero(abs(cells) < 440)
        x, y, z = axes[0][i + idx[0]], axes[1][idx[1]], axes[2][idx[2]]
        def chips(a, b, c):
            return ndimage.map_coordinates(noise, (a, b, c), order=1, mode='grid-wrap')

        large = chips(x/314, y/251, z/291)
        small = chips(x/95, y/119, z/82)
        level = bedding(x, y, z) + large*21 + small*10
        crack = fault(x, y, z) + 23*large + 11*small
        u = x + .19*z + large*29 + small*8
        v = y + .09*z + large*17 - small*7
        a, b = np.rint((u + 3710)/9).astype(int), np.rint((v + 3710)/9).astype(int)
        gap = joints[a,b]
        relief = .70*depths[a,b] - 39*unit(1-gap/32) + 22*large + 12*small
        # Thick resistant beds with sloping toes and recessed undersides.
        beds = np.interp(level,
            [-3520,-3260,-3120,-2910,-2830,-2610,-2580,-2495,-2420,-2290,-2190,-2090,
             -2040,-1980,-1805,-1720,-1640,-1580,-1430,-1370,-1280,-1080,-986,-922,
             -821,-748,-712,-560,-518,-439,-390,-312,-120,-65,-20,45,91,204,258,330,373,430,480,600],
            [0,13,-24,36,-8,-14,44,65,21,-45,15,-52,
             80,56,95,-34,19,-64,-45,67,84,92,55,-63,
             -25,52,-34,-56,99,96,59,84,73,-54,-21,77,82,-28,39,-50,60,35,-14,9]).astype('f')
        plates = chips(x/312, y/302, level/73)
        flake = chips(x/145, y/154, level/31)
        strength = .60 + .40*unit((z+3590)/1140)
        # Preserve the throat and the thin bottom sill of the native opening.
        throat = unit((875-abs(x-444))/462) * unit((-z-1580)/450) * unit((z+3460)/430)
        strength *= 1 - .51 * throat
        # Deep undercuts are continuous along the inclined bedding.
        erosion = np.interp(level,[-3700,-3350,-3140,-3070,-3010,-2840,-2730,-2680,
                         -2550,-2340,-2180,-1980,-1940,-1760,-1710,-1640,-1510,-1490,
                         -1280,-1210,-1150,-970,-815,-759,-685,-652,-555,-260,-225,-140,
                         -25,31,86,110,225,279,341,373,421,510],
                         [0,-54,23,-34,33,-42,-37,28,12,-27,64,-50,0,37,-50,47,
                          -28,39,14,-28,30,-32,-47,0,-12,56,-31,2,47,0,-35,7,-34,39,-18,14,-32,23,-25,0])
        protrusion = relief + .82*beds + .85*erosion + 27*plates + 14*flake
        d = cells[idx] - strength*protrusion
        # A continuous split runs from the crown down between the two spurs.
        end = -975 - .12*z + 30*large
        penetration = np.maximum(end-y, z+128-.14*x)
        cut = 49 + .106*penetration - abs(crack)
        cut = np.minimum(cut, np.minimum(penetration, z+1670+.13*y))
        d = np.maximum(d, cut)
        # Secondary breaks across the plateau, right pillar and reverse.
        for plane, depth in [
                (x - 773 - .22*z - .32*(y+1900), -1670-y + .15*z),
                (x + 987 + .29*y - .22*z, z - 133 + .06*y),
                (x - 763 - .28*y + .17*z, z - 198 + .16*y),
                (x + 478 + .19*z + .21*(y-1200), y - 970 + .25*z)]:
            width = 17 + .136*depth - abs(plane + 17*large + 9*small)
            d = np.maximum(d, np.minimum(depth, width))
        cells[idx] = d
    return ndimage.gaussian_filter(distance, .87)


def shear_layers(verts):
    # Work in the inclined bedding plane. Translation along the dip gives
    # even narrow ledges a broken lip without cutting a hole between them.
    x, y, z = (verts @ BASIS.T).T
    h = z - .341*x - .062*y
    h += 21*np.sin(.004*x + .002*y) + 10*np.sin(.006*y - .009*z)
    h += 105*unit(.5 + fault(x,y,z)/240)
    rng = np.random.default_rng(108)
    breaks = np.arange(-4300., 1600., 110.)
    breaks += rng.uniform(-24, 25, len(breaks))
    knots = (breaks[:,None] + [0, 33, 54]).ravel()
    layers = rng.uniform(.32, 1, len(breaks))[:,None] * [-25, 30, 22]
    shift = np.interp(h, knots, layers.ravel())
    resistant = unit((h+465)/90)*unit((-h-68)/95) + unit((h+1260)/90)*unit((-h-985)/85)
    shift *= (.56 + .44*unit((z+3650)/1360)) * (1-.76*resistant)
    shift *= np.clip(.80 + .32*np.sin(.008*x-.002*z+.005*y), .35, 1.1)
    dx = .44*shift * np.tanh((x-42)/725)
    dy = shift * np.tanh((y+70)/425)
    x += dx
    y += dy
    z += .341*dx + .062*dy
    # Tilt the vertical joint planes where they break off at the crown.
    z += 13*np.sin(x*.021-y*.007) + 6*np.cos(.049*x+.017*y)
    return np.stack([x,y,z], axis=1) @ BASIS


def close_cells(field):
    # Eliminate voxel-sized flakes, trapped bubbles and diagonal contacts.
    labels, count = ndimage.label(field < 0)
    main = np.bincount(labels.ravel())[1:].argmax()+1
    field[(labels != 0) & (labels != main)] = 4
    field[ndimage.binary_fill_holes(field < 0) & (field >= 0)] = -4
    for _ in range(12):
        fixed = 0
        for axis in range(3):
            f = np.moveaxis(field, axis, 0)
            a, b = f[:,:-1,:-1], f[:,1:,:-1]
            c, d = f[:,1:,1:], f[:,:-1,1:]
            saddle = ((a<0)==(c<0)) & ((b<0)==(d<0)) & ((a<0)!=(b<0))
            for idx in zip(*np.where(saddle)):
                outer = [corner for corner in (a,b,c,d) if corner[idx]>=0]
                if len(outer) == 2:
                    min(outer, key=lambda f:f[idx])[idx] = -2
                    fixed += 1
        inside = field < 0
        corners = [inside[i:inside.shape[0]-1+i,j:inside.shape[1]-1+j,k:inside.shape[2]-1+k]
                   for i,j,k in np.ndindex(2,2,2)]
        total = sum(corners)
        diagonal = (total==2) | (total==6)
        for i in range(4):
            diagonal &= corners[i] == corners[7-i]
        for x,y,z in zip(*np.where(diagonal)):
            cell = field[x:x+2,y:y+2,z:z+2]
            nearest = np.where(cell>=0, cell, np.inf).argmin()
            cell.flat[nearest] = -2
            fixed += 1
        if not fixed:
            return
    raise ValueError('Unresolved cell contacts')


def surface(field):
    # Same surface nets as field_shapes, storing only active cells.
    inside = field < 0
    cells, cuts, faces = [], [], []
    for axis in range(3):
        start = np.argwhere(inside != np.roll(inside, -1, axis))
        end = start.copy()
        end[:,axis] += 1
        a, b = tuple(start.T), tuple(end.T)
        fraction = field[a]/(field[a]-field[b])
        cut = start.astype('f')
        cut[:,axis] += fraction
        quad = []
        for u,v in [(0,0),(1,0),(1,1),(0,1)]:
            index = start.copy()
            index[:,(axis+1)%3] -= u
            index[:,(axis+2)%3] -= v
            indices = np.ravel_multi_index(tuple(index.T), field.shape)
            cells.append(indices)
            cuts.append(cut)
            quad.append(indices)
        quad = np.array(quad).T
        quad[~inside[a]] = quad[~inside[a],::-1]
        faces.append(quad)
    used, ids, counts = np.unique(np.concatenate(cells), return_inverse=True, return_counts=True)
    verts = np.zeros((len(used),3))
    np.add.at(verts, ids.ravel(), np.concatenate(cuts))
    verts = (verts / counts[:,None] * STEP + ORIGIN) @ BASIS
    return verts, np.searchsorted(used, np.concatenate(faces))


def main(folder):
    folder.mkdir(exist_ok=True, parents=True)
    out = folder/'sculpt.npz'
    if out.exists():
        raise FileExistsError(out)
    points, faces, _, _ = original()
    faces = np.delete(faces, [6, 7, 159], 0)
    axes = [np.arange(a,b,STEP,dtype='f') for a,b in zip(ORIGIN,END)]
    print('Native signed distance', flush=True)
    field = native_distance(points @ BASIS.T, faces, axes)
    print('Plates and rifts', flush=True)
    add_slabs(field, axes)
    field = rock_relief(field, axes)
    print('Close and extract', flush=True)
    # Keep blind clefts, but bridge hairline perforations at their roots.
    for radius in (3, 2, 4, 5):
        size = 2*radius + 1
        bridged = ndimage.minimum_filter(ndimage.maximum_filter(-field, size), size)
        candidate = np.maximum(bridged, -field)
        candidate = ndimage.maximum_filter(ndimage.minimum_filter(candidate, 3), 3)
        candidate = ndimage.gaussian_filter(-candidate, .58)
        close_cells(candidate)
        verts, quads = surface(candidate)
        print('Bridge radius', radius, 'Euler', len(verts)-len(quads), flush=True)
        if len(verts) == len(quads):
            break
    if len(verts) != len(quads):
        raise ValueError('Check the number of openings before reduction')
    print(len(verts), len(quads), 'Euler', len(verts)-len(quads), flush=True)
    verts = shear_layers(verts)
    np.savez_compressed(out, vertices=verts.astype('f'), faces=quads.astype('i'),
                        source=SOURCE_SHA, basis=BASIS)


def measure(folder):
    report = json.loads((folder/'verification.json').read_text(encoding='utf-8'))
    blend = folder/'space_arch_chunk1a.blend'
    assert report['blend_sha256'] == hashlib.sha256(blend.read_bytes()).hexdigest()
    meshes = np.load(folder/'checked_geometry.npz')
    original_points, original_faces, _, _ = original()
    results = []
    for level, lod in enumerate(report['lods']):
        points = meshes['v'+str(level)]
        faces = meshes['f'+str(level)]
        assert len(faces) == lod['triangles']
        views = compare(original_points, original_faces, points, faces)
        assert all(views[angle]['window'] for angle in ('front', 'angle', 'back'))
        results.append(views)
        print('LOD', level, views['angle'], flush=True)
    data = dict(blend_sha256=report['blend_sha256'], source_sha256=SOURCE_SHA,
                resolution=1200, frame_m=6000, lods=results)
    (folder/'silhouettes.json').write_text(json.dumps(data, indent=2), encoding='utf-8')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--measure']:
        measure(BASE/sys.argv[2])
    else:
        main(BASE/sys.argv[1])

