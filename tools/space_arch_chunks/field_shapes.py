"""Silhouette studies for the six field asteroids. Only writes local working data."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import binary_fill_holes, gaussian_filter
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/procedural_asteroids'))
from debris_audit import lod_mesh

TOPIC = ROOT / 'out/space_arch_chunks'
OUT = TOPIC / 'field_blends'
SOURCE = TOPIC / 'review/field_sources.json'


# Each outline is drawn in the front elevation. Depth runs from near to far.
# Several planes per shoulder let a break continue around the rock in profile.
def block(name, outline, near, far, bevel=.20, lean=(0, 0), rake=0):
    poly = np.array(outline)
    middle = poly.mean(axis=0)
    rng = np.random.default_rng(sum((i+1)*ord(c) for i, c in enumerate(name)))
    points = []
    for t, inset in [(0, bevel), (.24, 0), (.76, .025), (1, bevel*1.25)]:
        for x, z in poly:
            cut = inset*rng.uniform(.55, 1.45)
            depth = near + (far-near)*(t + rng.uniform(-.046, .046))
            points.append((x + cut*(middle[0]-x) + t*lean[0],
                           depth + rake*x,
                           z + cut*(middle[1]-z) + t*lean[1]))
    return name, points


def knife():
    yield block('Blade', [(-.82,-1.13),(-.83,-.64),(-.37,.32),(.44,1.08),
                          (.64,.83),(.78,-.03),(.51,-.54),(-.32,-1.02)],
                -.46,.52,.33,(-.06,.02),.19)
    yield block('Broken face', [(-.85,-.78),(-.62,-.43),(.36,.34),(.57,.16),
                                (.44,-.38),(-.05,-.72),(-.75,-1.03)],
                -.64,.04,.16,(.08,.12),-.08)
    yield block('Upper shelf', [(-1.04,.28),(-.35,.67),(.34,.84),(.17,.55),
                                (-.3,.27),(-.86,.13)], -.64,.43,.20,(-.05,.12),.07)
    yield block('Lower shelf', [(-.89,-.04),(-.47,.31),(.05,.42),
                                (-.13,.14),(-.63,-.11)],
                -.76,.32,.16,(.01,.04),.19)
    yield block('Back ridge', [(-.64,-.55),(-.48,.29),(.34,.90),(.46,.20),(.15,-.48)],
                .12,.81,.24,(.16,-.16),-.22)


def offset():
    yield block('Foot', [(-.69,-1),(-1,-.60),(-.81,-.19),(-.06,-.34),
                         (.37,-.43),(.16,-.82),(-.26,-1.08)],
                -.63,.69,.32,(-.12,.06),-.12)
    yield block('Lower ledge', [(-.85,-.76),(-.99,-.53),(-.81,-.32),(.52,-.22),
                                (.73,-.34),(.27,-.55),(-.45,-.81)],
                -.86,.55,.18,(-.14,-.07),.19)
    yield block('Neck', [(-.98,-.49),(-.89,.34),(-.51,.59),(.14,.08),
                         (-.04,-.20),(.26,-.46),(-.39,-.74)],
                -.65,.88,.25,(.13,-.04),-.14)
    yield block('Shear', [(-.97,-.04),(-.54,.37),(.84,.80),(.93,.51),
                          (.65,.29),(-.43,-.11)], -.84,.67,.14,(-.18,-.08),.09)
    yield block('Cap', [(-1,.22),(-.51,.88),(-.08,.92),(.96,1.02),
                        (1.1,.71),(.77,.52),(-.68,.17)],
                -.71,.74,.20,(-.10,.03),.17)
    yield block('Back shoulder', [(-.65,.18),(-.33,.68),(.63,.91),(.77,.57),(.13,.25)],
                .28,1,.25,(-.14,-.19),-.26)


def ridge():
    yield block('Keel', [(-.89,-.36),(-.74,-.72),(-.37,-1.04),(.22,-.92),
                         (.75,-.53),(.71,.03),(-.61,.14)],
                -.68,.71,.32,(-.08,.06),-.12)
    yield block('High ridge', [(-.84,-.25),(-.8,.57),(-.54,.82),(.51,1.14),
                               (.62,.93),(.34,.1),(-.02,-.31)],
                .05,.99,.14,(.06,-.14),.20)
    yield block('Left column', [(-1,-.29),(-.87,.47),(-.64,.65),(-.32,.68),
                                (-.39,-.10),(-.67,-.52)],
                -.52,.52,.21,(-.02,.08),.1)
    yield block('Right column', [(.04,-.76),(.16,.51),(.82,.86),(1,.57),
                                 (.91,.03),(.59,-.60),(.28,-.85)],
                -.55,.50,.23,(.01,-.14),.04)
    yield block('Middle spine', [(-.59,-.63),(-.31,.24),(.22,.62),(.32,.44),
                                 (.03,-.39),(-.33,-.74)],
                -.82,.18,.18,(.03,.15),.17)
    yield block('Front knuckle', [(-.88,-.55),(-.78,-.08),(-.68,.11),(-.14,.28),
                                  (-.05,.15),(-.23,-.52),(-.53,-.77)],
                -1.02,-.32,.18,(.04,.04),.11)
    yield block('Low steps', [(.13,-.69),(.19,-.31),(.85,-.03),(.78,-.29),(.49,-.62)],
                -.71,-.07,.23,(.11,-.06),-.04)
    yield block('Back fracture', [(-.84,-.39),(-.32,.10),(.62,.44),(.45,-.34),
                                  (-.29,-.74)], .58,1.07,.24,(-.04,-.11),-.20)


def crevasse():
    yield block('Basin', [(-.84,-.78),(-.73,-.28),(.60,.54),(.87,.41),
                          (.72,-.40),(.05,-.96),(-.46,-1.08)],
                -.43,.89,.34,(-.11,.02),-.23)
    yield block('Glacier wall', [(-.71,-.88),(-.33,-.16),(.38,.93),(.52,1.13),
                                 (.84,.85),(.91,.42),(.47,-.39),(-.26,-.94)],
                -.34,.59,.22,(-.14,.12),.05)
    yield block('White bank', [(-.97,-.65),(-1.05,.24),(-.51,.73),(-.14,.84),
                               (.04,.63),(-.43,-.20),(-.77,-.74)],
                -.72,.73,.22,(.08,.13),.18)
    yield block('West shelf', [(-1.05,-.19),(-.91,.12),(-.38,.29),
                               (-.56,-.11),(-.89,-.36)], -.85,.21,.23,(-.04,.04),.24)
    yield block('Blue seam', [(-.62,-.93),(-.11,-.08),(.81,.52),(.68,-.1),
                              (-.04,-.68)], -.73,.07,.17,(.08,.07),.20)
    yield block('Fore lip', [(-.71,-.92),(-.31,-.34),(.73,.26),(.60,-.33),
                             (.12,-.78),(-.40,-1.12)], -1.01,-.15,.25,(.08,-.03),.32)
    yield block('Back break', [(-.88,-.32),(-.67,.43),(.19,.62),(.31,-.03),
                               (-.24,-.56)], .54,1.02,.24,(-.04,-.10),-.13)


def ice_block():
    yield block('Foot', [(-.91,-.97),(-.79,-.08),(.39,-.25),(.44,-.54),
                         (.29,-.84),(-.42,-1.07)], -.77,.78,.21,(-.04,.06),.28)
    yield block('Glacial shelf', [(-.96,-.73),(-.76,.18),(-.02,.28),
                                  (-.09,-.28),(.32,-.4),(-.25,-.67)],
                -.88,.77,.13,(.03,.09),.13)
    yield block('Backbone', [(-.87,-.57),(-.75,.59),(.15,.83),(.29,.28),
                             (-.01,-.31)], -.51,.91,.16,(.14,.03),-.24)
    yield block('Upper plate', [(-.77,.16),(-.73,.65),(.49,.84),(.83,.64),
                                (.11,.07),(-.37,-.04)], -.71,.66,.15,(-.02,-.1),-.08)
    yield block('Clear tip', [(-.59,.48),(-.31,.74),(1.31,1.20),(.93,.7),
                              (.32,.48),(-.32,.28)], -.66,.62,.09,(-.21,-.07),.16)
    yield block('Rear lip', [(-.86,-.87),(-.49,-.24),(.28,-.25),(.21,-.59),
                             (-.4,-.79)], .61,1.05,.18,(-.08,.09),-.21)


def lance():
    # Long axis is Z while sculpting, then mapped to the native longitudinal axis.
    def stem(z,x,y,w,d):
        return [(x+dx*w, y+dy*d, z+dz*w) for dx,dy,dz in [
            (-1,.2,.1),(-.41,-.8,-.25),(.28,-1,.19),(1,-.12,-.1),
            (.69,.78,.12),(-.19,.86,-.18)]]
    yield 'Spine', (stem(-4.52,-.30,.06,.025,.025) + stem(-1.02,-.14,0,.37,.38)
                    + stem(.54,-.04,-.02,.48,.43) + stem(3.12,.02,0,.12,.16))
    yield 'Point', (stem(.92,-.10,.05,.38,.31) + stem(2.42,.09,.04,.34,.23)
                    + stem(4.55,.22,-.05,.015,.02))
    yield 'Upper barb', [(0,.18,1.49),(.13,-.28,1.3),(-.35,-.18,2.38),
                         (-.64,-.12,3.54),(-.42,.12,2.86),(-.36,.27,2.13)]
    yield 'Lower tine', [(.1,-.21,-1.64),(.18,.22,-1.3),(.74,.04,-.72),
                         (1.11,.03,.58),(.79,-.08,.12),(.75,.16,-.02),
                         (.28,-.14,-.50),(.34,.24,-.45)]
    yield 'Trailing hook', [(-.2,-.16,-2.61),(-.07,.21,-2.31),(-.96,.14,-1.17),
                            (-.54,-.05,-2.26),(-.34,-.16,-1.87)]
    yield 'Ventral shard', [(.01,.08,-2.97),(-.29,.17,-2.82),(-.06,-.15,-2.34),
                            (.56,-.76,-2.02),(.11,-.33,-2.64)]
    yield 'Rear shard', [(-.24,.15,-.21),(.25,.21,-.56),(.17,.16,.54),
                         (-.53,.97,.99),(-.25,.68,.11)]
    yield 'Spur', [(-.27,-.01,1.09),(-.24,-.15,1.79),(.03,.25,1.66),
                   (-.94,.04,1.9),(-.55,-.11,1.51)]
    yield 'Front shard', [(-.31,-.29,.71),(.16,-.26,1.14),(-.34,-.18,1.96),
                          (.17,-.87,2.18),(-.06,-.56,1.16)]


FORMS = {'rock_asteroid30':knife, 'rock_asteroid60':offset, 'rock_asteroid90':ridge,
         'ice_asteroid90':crevasse, 'ice_block_asteroid60':ice_block, 'ice_spike_asteroid125':lance}

def distance_field(shape):
    # Intersect the planes of each slab, then fuse the slabs in a single solid.
    size = 1.48
    step = .041
    limit = 4.86 if shape == lance else size
    axes = [np.arange(-n, n, step, dtype='f') for n in (size,size,limit)]
    x,y,z = np.meshgrid(*axes,indexing='ij')
    xyz = np.stack((x,y,z),axis=-1)
    amount = .50 if shape == lance else 1
    x = x + amount*(.039*np.sin(6*z+3*y) + .022*np.cos(11*y-4*x) + .009*np.cos(26*x-9*y))
    y = y + amount*(.052*np.cos(4*x-3*z) + .018*np.sin(12*z+9*x) + .009*np.sin(21*y+27*z))
    z = z + amount*(.036*np.sin(6*y-3*x) + .011*np.cos(10*x-6*y) + .009*np.cos(21*x+17*y))
    distance = np.full(x.shape,10,dtype='f')
    group = np.zeros(x.shape,dtype='i')
    parts = list(shape())
    for i, (name, points) in enumerate(parts):
        hull = ConvexHull(points)
        box = tuple(slice(np.searchsorted(a,b-.16),np.searchsorted(a,c+.16))
                    for a,b,c in zip(axes, hull.min_bound, hull.max_bound))
        distances = np.full(x[box].shape,-100,dtype='f')
        for a,b,c,d in hull.equations.astype('f'):
            np.maximum(distances, a*x[box]+b*y[box]+c*z[box]+d, out=distances)
        group[box][distances<distance[box]] = i
        np.minimum(distance[box], distances, out=distance[box])
    if shape == offset:
        # Undercut the entire overhang, including the rear of the shoulder.
        wedge = np.minimum(x+.30+.13*y, np.minimum(.11+.30*x-z,z+.40-.21*x))
        distance = np.maximum(distance,wedge)
    elif shape == ice_block:
        notch = np.minimum(x+.13-.07*y,np.minimum(.18+.30*x-z,z+.38-.14*x))
        distance = np.maximum(distance,notch)
    elif shape == ridge:
        slit = .057 - np.abs(x+.12-.26*z)
        distance = np.maximum(distance,np.minimum(slit,-y-.40+.37*z))
    elif shape == lance:
        hook = np.minimum(x-.35-.33*z, np.minimum(.90-z, z+.10))
        distance = np.maximum(distance,hook)
    distance = gaussian_filter(np.minimum(distance, .12), sigma=.78)
    # In a narrow seam two corners on a voxel diagonal can touch at just
    # one edge. Join the closest corner before extracting the outer skin.
    for iteration in range(12):
        fixed = 0
        for axis in range(3):
            field = np.moveaxis(distance, axis, 0)
            a, b = field[:,:-1,:-1], field[:,1:,:-1]
            c, d = field[:,1:,1:], field[:,:-1,1:]
            saddle = ((a<0)==(c<0)) & ((b<0)==(d<0)) & ((a<0)!=(b<0))
            for idx in zip(*np.where(saddle)):
                outer = [corner for corner in (a,b,c,d) if corner[idx]>=0]
                if len(outer)==2:
                    min(outer,key=lambda f:f[idx])[idx] = -.007
                    fixed += 1
        # Also remove isolated point contacts on a body diagonal.
        corners = np.lib.stride_tricks.sliding_window_view(distance, (2,2,2))
        flags = corners<0
        count = flags.sum(axis=(3,4,5))
        diagonal = (flags[:,:,:,0] == flags[:,:,:,1,::-1,::-1]).all(axis=(3,4))
        for idx in zip(*np.where(diagonal & ((count==2)|(count==6)))):
            offsets = np.argwhere(corners[idx]>=0)
            nearest = min(offsets,key=lambda o:corners[idx][tuple(o)])
            distance[tuple(np.add(idx,nearest))] = -.007
            fixed += 1
        if not fixed:
            break
    distance[binary_fill_holes(distance<0) & (distance>=0)] = -.007
    return xyz, distance, group, [name for name,points in parts]


def surface(shape):
    xyz, distance, group, names = distance_field(shape)
    inside = distance < 0
    # Surface nets. Each sign-changing edge is shared by four neighbouring cells.
    sums = np.zeros_like(xyz)
    counts = np.zeros_like(group)
    faces = []
    for axis in range(3):
        start = np.argwhere(inside != np.roll(inside, -1, axis))
        end = start.copy()
        end[:,axis] += 1
        a, b = tuple(start.T), tuple(end.T)
        fraction = distance[a]/(distance[a]-distance[b])
        cut = xyz[a] + (xyz[b]-xyz[a])*fraction[:,None]
        cells = []
        for u,v in [(0,0),(1,0),(1,1),(0,1)]:
            indices = start.copy()
            indices[:,(axis+1)%3] -= u
            indices[:,(axis+2)%3] -= v
            sums[tuple(indices.T)] += cut
            counts[tuple(indices.T)] += 1
            cells.append(np.ravel_multi_index(tuple(indices.T),distance.shape))
        quad = np.array(cells).T
        quad[~inside[a]] = quad[~inside[a],::-1]
        faces.append(quad)
    used = counts>0
    ids = np.cumsum(used.ravel())-1
    verts = sums[used]/counts[used,None]
    faces = ids[np.concatenate(faces)]
    return dict(vertices=verts.round(5).tolist(),faces=faces.tolist(),groups=names,
                membership=group[used].tolist())


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    records = json.loads(SOURCE.read_text(encoding='utf-8'))
    for nick, shape in FORMS.items():
        row = records[nick]
        path = Path(row['path'])
        assert hashlib.sha256(path.read_bytes()).hexdigest()==row['sha256'], path
        groups, lods, warnings = lod_mesh(path)
        assert not warnings and lods[0]==row['lods']['0']
        xyz = np.concatenate([g['corners'][...,:3] for g in groups]).reshape(-1,3)
        blender = xyz[:,[0,2,1]]*[1,-1,1]
        data = surface(shape)
        data.update(nickname=nick, source=str(path), sha256=row['sha256'], triangles=lods[0],
                    low=blender.min(axis=0).tolist(), high=blender.max(axis=0).tolist())
        (OUT/(path.stem+'.json')).write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')
        print(path.stem, len(data['faces']), flush=True)


if __name__ == '__main__':
    main()

