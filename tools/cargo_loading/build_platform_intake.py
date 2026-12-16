"""mplatform_cargo. Cut both ends of the live trade drum without changing its rig."""
import json
import struct
import numpy as np

from build_platform import SOURCE, SUR_HASH, panels, mesh
from nebula_control.native_asteroid_lods import encode

DATA = panels.DATA
OUT = panels.ROOT / 'out/cargo_loading/route/manufacturing_platform/intake_02'
CMP = OUT / 'manufacturing_platform_cargo.cmp'
SUR = CMP.with_suffix('.sur')
MAT = DATA / 'SOLAR/Solar_mat_misc01.mat'
DRUM = 'quarters_lod1'
HASH = '401a50963889a1351a26d56bed51e5caf6bf8617c4abdb780a3b3ba6d1145a9b'
PODS = DATA / 'EQUIPMENT/MODELS/COMMODITIES/crates_old'
PANEL = 'STADTL3_256LY'
WALL = 'STADTL3_256Br'
FACTORY = 'FACTORY1_256Dr'
PLATE = 'STADTLS2_128Dr'
WINDOW = 'STAWIN2_128'
HIDDEN_X = 32
PREVIOUS = OUT.parent/'intake_01'
INSTALLED = SOURCE.with_name(CMP.name)


def parts(nodes):
    return {name: mesh.child(nodes[0], file) for name, file in panels.components(nodes).items()}


def refs(part):
    return [n for p, n in mesh.walk([part]) if p.lower().endswith('/vmeshref')]


def wire(part):
    return mesh.child(mesh.child(part, 'VMeshWire'), 'VWireData')


def libraries(nodes):
    return {mesh.crc(n.name): mesh.child(n, 'VMeshData')
            for n in mesh.child(nodes[0], 'VMeshLibrary').children}


def intake(front, side, level):
    # Directions are sorted from the original twelve rim vertices. Dimensions
    # below are apothems (clearance across flats), not vertex radii.
    added = {}
    angle = np.deg2rad(np.arange(-165, 180, 30))
    radial = np.column_stack((np.cos(angle), np.sin(angle))) / np.cos(np.pi / 12)

    def ring(x, radius):
        return np.column_stack((np.full(12, side*x), radial*radius))

    def face(material, points, uv):
        p = np.array(points)
        if len(uv) == 4 and np.ndim(uv) == 1:
            u, v, right, bottom = uv
            uv = [(u, v), (right, v), (right, bottom), (u, bottom)]
        for ids in [[0, 1, 2], [0, 2, 3]][:len(p)-2]:
            if side < 0:
                ids.reverse()
            a, b, c = p[ids]
            normal = np.cross(b-a, c-a)
            normal /= np.linalg.norm(normal)
            tri = np.column_stack((p[ids], [normal]*3, np.array(uv)[ids]))
            added.setdefault(mesh.crc(material), []).append(tri)

    def mapped(quad, material, center_uv, scale, swap=False):
        # Measure in the facet's own plane. The two edges of a bevel
        # have different lengths and must stay different in the atlas.
        a, b, c, d = quad
        along = b-a
        along /= np.linalg.norm(along)
        across = d-a
        across -= along * np.dot(across, along)
        across /= np.linalg.norm(across)
        uv = np.array(quad) @ np.array([along,across]).T
        if swap:
            uv = uv[:,::-1]
        uv = center_uv + (uv-uv.mean(0))*scale
        face(material, quad, uv)

    def guide(q):
        # Keep the location of both guide rails. Map the complete surround
        # from a single flat sheet and use four native amber windows per bay.
        a, b, c, d = q
        def at(u, v):
            return ((1-u)*a + u*b)*(1-v) + ((1-u)*d + u*c)*v
        lip = np.array([at(.38,.08), at(.62,.08), at(.62,.92), at(.38,.92)])
        inner = lip.copy()
        inner[:,1:] *= 1.035
        origin = np.mean(q,axis=0)
        axes = np.array([(b-a)/np.linalg.norm(b-a),(d-a)/np.linalg.norm(d-a)])
        for k in range(4):
            j = (k+1) % 4
            border = [q[k],q[j],lip[j],lip[k]]
            face(PLATE, border, (.67,.4) + (border-origin) @ axes.T * .044)
            mapped([lip[k],lip[j],inner[j],inner[k]], PLATE, (.38,.51), .032)
        face(WINDOW, inner, [(0,.614), (0,.778), (1,.778), (1,.614)])

    def band(start, end, material, center_uv, scale):
        for i in range(12):
            j = (i+1) % 12
            mapped([start[i], start[j], end[j], end[i]], material, center_uv, scale)

    def bulkhead(back):
        # Fixed end plate. The two inset panels are the actual bolted hatches
        # from FACTORY1, framed by the same worn alloy as the barrel.
        rim = ring(56.45, 9.86)
        band(back, rim, PLATE, (.37,.27), .049)
        corners = np.array([[-1,-1],[1,-1],[1,1],[-1,1]])
        # Match the 570 x 334 px hatch artwork rather than cropping its frame.
        outer = np.column_stack((np.full(4,side*56.45),corners*[5.97,6.92]))
        inner = np.column_stack((np.full(4,side*55.9),corners*[5.55,6.50]))

        def plate(p):
            uv = .5 + np.array(p)[:,1:3]*.044
            face(PLATE,p,uv)

        for k, start in enumerate((1,4,7,10)):
            j = (k+1)%4
            a,b,c,d = [rim[i%12] for i in range(start,start+4)]
            plate([a,b,outer[k]])
            plate([b,c,outer[j],outer[k]])
            plate([c,d,outer[j]])
            border = [outer[k],outer[j],inner[j],inner[k]]
            if k in (0,2):
                mapped(border, PLATE, (.38,.51), .034)
            else:
                # Split the seam at the middle of the two panel edges.
                # Share one unfolded chart across all three triangles.
                mid = (inner[k]+inner[j])*.5
                depth = np.hypot(.55,.42)*.034
                u = .034*np.array([-6.92,6.92,6.50,-6.50,0])
                uv = np.column_stack((u+.38,[.51,.51,.51+depth,.51+depth,.51+depth]))
                for ids in ([0,1,4],[0,4,3],[1,2,4]):
                    face(PLATE,np.array(border+[mid])[ids],uv[ids])
        left = (inner[3]+inner[0])*.5
        right = (inner[1]+inner[2])*.5
        for half in ([inner[0],inner[1],right,left], [left,right,inner[2],inner[3]]):
            uv = np.array(half)[:,1:3]
            uv[:,1] = abs(uv[:,1])-3.25
            face(FACTORY,half,(.666,.225)+uv*.02555)

    back = ring(57, 10.35)
    if level == 0:
        # Two uninterrupted tiers of native hull plating, no ornamental
        # quadrant inserts or grille. Keep the factory window belt intact.
        seat = ring(95.35, 16.25)
        collar = ring(94.98, 15.92)
        lip = ring(94.98, 12.65)
        bore = ring(92.1, 10.7)
        band(front[:,:3], seat, PANEL, (.169,.207), .0315)
        band(seat, collar, PLATE, (.37,.27), .044)
        band(collar, lip, PANEL, (.096,.068), .022)
        band(lip, bore, PLATE, (.365,.391), .050)
        start = ring(90.8, 10.35)
        band(bore, start, PLATE, (.37,.27), .052)
        for row,x in enumerate((80.8, 70.8, 60.8)):
            end = ring(x, 10.35)
            for i in range(12):
                j = (i+1)%12
                quad = [start[i],start[j],end[j],end[i]]
                if i in (2,8):
                    guide(quad)
                elif i in (5,11):
                    # Recessed service lines from the station body.
                    mapped(quad, FACTORY, (.89,.497), .0215)
                elif row == 1:
                    mapped(quad, FACTORY, (.664,.225), .0295, swap=True)
                else:
                    mapped(quad, WALL, (.441,.854), .0265)
            start = end
        band(start, back, PLATE, (.365,.39), .06)
        bulkhead(back)
    else:
        # Retain the factory atlas on the distant silhouette. Unfold the
        # whole tube at constant scale instead of stretching a thin strip.
        edge = ring(95.35, 12.65 if level == 1 else 10.35)
        mid = front[:,6:8].mean(0)
        uv = mid + (front[:,6:8]-mid) * (edge[0,1]/front[0,1])
        cap = 'Platform_256_lod2' if level == 2 and side > 0 else 'Platform_256_lod'
        for i in range(12):
            j = (i+1) % 12
            face(cap, [front[i,:3], front[j,:3], edge[j], edge[i]],
                 [front[i,6:8], front[j,6:8], uv[j], uv[i]])
        if level == 1:
            bore = ring(91, 10.35)
            band(edge, bore, PLATE, (.365,.391), .050)
            edge = bore
        band(edge, back, PLATE, (.39,.5), .025)
        for i in range(12):
            points = [back[i],back[(i+1)%12],[57*side,0,0]]
            uv = np.array(points)[:,1:3]*.0127 + [.665,.505]
            face(FACTORY, points, uv)
    return added


def cut(groups, level):
    faces = {g['material']: g['corners'] for g in groups}
    assert len(faces) == len(groups)
    for side in (-1, 1):
        removed = []
        for mat, corners in faces.items():
            r = np.linalg.norm(corners[:,:,1:3], axis=2)
            inside = ((corners[:,:,0]*side).min(1) > 85) & (r.min(1) < 18)
            removed.extend(corners[inside])
            faces[mat] = corners[~inside]
        assert len(removed) == (66 if level == 0 else 12)
        points = np.vstack(removed)
        rim = points[np.linalg.norm(points[:,1:3], axis=1) > 18]
        _, ids = np.unique(rim[:,:3], axis=0, return_index=True)
        rim = rim[ids]
        assert len(rim) == 12
        rim = rim[np.argsort(np.arctan2(rim[:,2], rim[:,1]))]
        for mat, triangles in intake(rim, side, level).items():
            if mat in faces:
                faces[mat] = np.concatenate((faces[mat], triangles))
            else:
                faces[mat] = np.asarray(triangles)
    return [dict(material=m, corners=t) for m,t in faces.items() if len(t)]


def replace_drum(nodes, level):
    # Both parts share one VMS per level. Root group offsets are relative
    # to its own VMeshRef, so its original vertex and triangle data stay intact.
    owners = parts(nodes)
    drum = refs(owners[DRUM])[level]
    root = refs(owners['Root'])[level]
    _, mid, first, nv, start, ni, group, ng = struct.unpack_from('<II6H', drum.blob)
    assert (first, start, group) == (0,0,0)
    assert struct.unpack_from('<I', root.blob, 4)[0] == mid
    assert struct.unpack_from('<II6H', root.blob)[2:8:2] == (nv,ni,ng)
    resource = libraries(nodes)[mid]
    original = panels.audit.decode(resource.blob)
    groups = panels.audit.a.extract(drum.blob, {mid: original})
    new = encode(cut(groups, level), 0x112)
    _,_, count, indices, _, verts = struct.unpack_from('<II4H', new)
    old_verts, old_groups, old_ids = original
    headers = resource.blob[16+12*ng : 16+12*len(old_groups)]
    begin = 16 + 12*count
    end = begin + 2*indices
    resource.blob = (struct.pack('<II4H', 1,4, count+len(old_groups)-ng, indices+len(old_ids)-ni,
                                 0x112, verts+len(old_verts)-nv)
                     + new[16:begin] + headers
                     + new[begin:end] + old_ids[ni:].astype('<u2').tobytes()
                     + new[end:] + old_verts[nv:].astype('<f4').tobytes())
    drum.blob = struct.pack('<II6H',60,mid,0,verts,0,indices,0,count) + drum.blob[20:]
    ref = bytearray(root.blob)
    for offset, value in [(8,verts), (12,indices), (16,count)]:
        struct.pack_into('<H',ref,offset,value)
    root.blob = bytes(ref)
    if level == 2:
        # Keep exactly the old HUD polylines, re-indexed by native XYZ.
        stream = wire(owners[DRUM])
        positions = panels.audit.decode(new)[0][:,:3]
        lookup = {tuple(p): i for i,p in enumerate(positions)}
        old = np.frombuffer(stream.blob, '<u2', offset=16)
        ids = np.array([lookup[tuple(p)] for p in old_verts[old,:3]], '<u2')
        stream.blob = struct.pack('<II4H',16,mid,0,len(np.unique(ids)),len(ids),int(ids.max())+1) + ids.tobytes()
        stream = wire(owners['Root'])
        stream.blob = stream.blob[:8] + struct.pack('<H',verts) + stream.blob[10:]
    return dict(level=level, before=ni//3, after=indices//3)


def build():
    assert panels.digest(SOURCE) == HASH and panels.digest(SOURCE.with_suffix('.sur')) == SUR_HASH
    previous = json.loads((PREVIOUS/'model.json').read_text())
    assert panels.digest(INSTALLED) == previous['sha256']
    assert panels.digest(INSTALLED.with_suffix('.sur')) == SUR_HASH
    OUT.mkdir(exist_ok=True, parents=True)
    if CMP.exists():
        assert panels.digest(CMP) == json.loads((OUT/'model.json').read_text())['sha256']
    if SUR.exists():
        assert panels.digest(SUR) == SUR_HASH
    header, nodes = mesh.read_tree(SOURCE.read_bytes())
    levels = [replace_drum(nodes, i) for i in range(3)]
    # Rebuild from the uncut rings, with the current clone's HPs and rig.
    _, current = mesh.read_tree(INSTALLED.read_bytes())
    for name,part in parts(nodes).items():
        mesh.child(part,'Hardpoints').children = mesh.child(parts(current)[name],'Hardpoints').children
    fixed = mesh.child(mesh.child(parts(nodes)['Root'], 'Hardpoints'), 'Fixed')
    center = panels.audit.matrices(panels.audit.constructs(
        {p.lower(): n.blob for p,n in mesh.walk(current)}))[DRUM][1]
    moved = previous['moved']
    for i, side in enumerate((-1, 1), 1):
        # Terminal slots follow the HPs in reverse on delivery. The tail of
        # a 32 m load is now behind the entire bulkhead before consumption.
        name = f'HpFoundry{i:02}_hidden'
        pos = mesh.child(mesh.child(fixed, name), 'Position')
        point = center + (side*HIDDEN_X,0,0)
        moved[name] = dict(before=struct.unpack('<3f',pos.blob), after=point.tolist())
        pos.blob = struct.pack('<3f', *point)
    salt, mapping = panels.salt_resources(nodes, 'mplatform')
    CMP.write_bytes(mesh.write_tree(header,nodes))
    SUR.write_bytes(SOURCE.with_suffix('.sur').read_bytes())
    report = dict(source=str(SOURCE), source_sha256=HASH, sha256=panels.digest(CMP),
                  sur_sha256=panels.digest(SUR), export_salt=salt, resource_mapping=mapping,
                  previous_sha256=previous['sha256'], moved=moved, levels=levels)
    (OUT/'model.json').write_text(json.dumps(report,indent=2))
    print(report)


if __name__ == '__main__':
    build()
