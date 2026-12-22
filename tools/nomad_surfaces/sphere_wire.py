"""Add local VMeshWire contours. Keep all existing render buffers intact."""
from collections import defaultdict
import struct
import uuid

import numpy as np
from scipy.spatial import cKDTree

from sphere_sur import mesh, audit, folder, digest


def parts(root):
    submodels = [x for x in root.children if x.name.lower().endswith('.3db')]
    return submodels or [root]


def libraries(root):
    return {mesh.crc(x.name):mesh.child(x,'VMeshData').blob
            for x in mesh.child(root,'VMeshLibrary').children}


def wire_node(obj):
    for child in obj.children:
        if child.name.lower()=='vmeshwire':
            return mesh.child(child,'VWireData')


def wire_points(raw,lib):
    size,key,bias,count,length,limit = struct.unpack_from('<II4H',raw)
    assert size==16 and length>0 and length%2==0 and len(raw)==16+length*2
    indices = np.frombuffer(raw,'<u2',length,16).astype(int)
    assert len(np.unique(indices))==count
    data = lib[key]
    if struct.unpack_from('<H',data,12)[0]==2:
        # Dedicated position-only VMS, with no triangle list.
        _,mode,groups,n,_,nv = struct.unpack_from('<II4H',data)
        assert (mode,groups,n)==(2,0,0)
        vertices = np.frombuffer(data,'<f4',nv*3,16).reshape(-1,3)
    else:
        vertices = audit.decode(data)[0]
    assert indices.max()<=limit and bias+indices.max()<len(vertices)
    result = vertices[bias+indices,:3].reshape(-1,2,3)
    assert np.isfinite(result).all()
    return result


def box_edges(points):
    # The six engraved faces repeat the same socket. Trace its perimeter and
    # radial ribs once per face, leaving out the many short bevel edges.
    from itertools import product
    tree = cKDTree(points)
    edges = set()
    def edge(a,b):
        if a!=b:
            edges.add(tuple(sorted((int(a),int(b)))))
    corners = {p:tree.query(p)[1] for p in product((-2000,2000),repeat=3)}
    for p,a in corners.items():
        for q,b in corners.items():
            if sum(x!=y for x,y in zip(p,q))==1:
                edge(a,b)
    for axis in range(3):
        for sign in (-1,1):
            def face(x,y,z):
                return tree.query(np.roll([x,y,z*sign],axis+1))[1]
            for r,z in ((157,1935),(436,2000)):
                ring = [face(r*np.cos(a),r*np.sin(a),z) for a in np.arange(20)*np.pi/10]
                for a,b in zip(ring,ring[1:]+ring[:1]):
                    edge(a,b)
            for x,y in product((-1,1),repeat=2):
                corner = face(x*2000,y*2000,2000)
                for flip in (False,True):
                    def rib(u,v,z):
                        return face(x*v,y*u,z) if flip else face(x*u,y*v,z)
                    a = rib(54,833,2000)
                    b = rib(593,833,2000)
                    c = rib(593,1168,2000)
                    d = rib(54,1168,2000)
                    edge(a,b)
                    edge(b,c)
                    edge(c,d)
                    edge(d,a)
                    edge(b,rib(255,353,2000))
                    edge(c,corner)
    return sorted(edges)


def feature_edges(name,ref,lib):
    # Work in the part's own vertex range. Weld UV splits and retain true creases.
    _,key,base,num,start,_,first,ng = struct.unpack_from('<II6H',ref)
    verts,groups,indices = audit.decode(lib[key])
    coords = verts[:,:3]
    index = start
    batches = []
    for _,lo,_,count,_ in groups[first:first+ng]:
        batches.append(indices[index:index+count].reshape(-1,3)+base+lo)
        index += count
    ids = np.vstack(batches)
    assert ids.min()>=base and ids.max()<len(verts)
    used = np.unique(ids)
    pos = coords[used]
    _,firsts,local = np.unique(pos,axis=0,return_index=True,return_inverse=True)
    rep = used[firsts]
    epsilon = np.ptp(pos,axis=0).max()*.00012
    for a,b in sorted(cKDTree(coords[rep]).query_pairs(epsilon)):
        local[local==b] = a
    mapped = local[np.searchsorted(used,ids)]
    tri = coords[ids]
    normals = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    size = np.linalg.norm(normals,axis=1)
    adjacent = defaultdict(list)
    for (a,b,c),normal,area in zip(mapped,normals,size):
        if area<1.e-8 or len({a,b,c})<3:
            continue
        for i,j in ((a,b),(b,c),(c,a)):
            adjacent[min(i,j),max(i,j)].append(normal/area)
    angle = 24
    if name.startswith('dyson_') or name=='space_control_tower':
        angle = 35
    if name in ('sphere_core','sphere_arm','smallest_ring','hole_ring'):
        angle = 19
    if name.startswith('dyson_medium_box'):
        angle = 13
    if name=='sphere_dyson_adapter':
        angle = 10
    if name=='sph_sun_emitter':
        angle = 42
    threshold = np.cos(np.radians(angle))
    lines = []
    for (a,b),directions in sorted(adjacent.items()):
        if len(directions)>1 and all(abs(n@m)>=threshold for j,n in enumerate(directions)
                                     for m in directions[j+1:]):
            continue
        if np.linalg.norm(coords[rep[a]]-coords[rep[b]])<=epsilon:
            continue
        lines.append((rep[a]-base,rep[b]-base))
    if name=='dyson_box_detail_fixed':
        lines = box_edges(coords[base:base+num])
    assert lines,name
    flat = np.array(lines,dtype=int).ravel()
    assert flat.min()>=0 and max(int(flat.max())+1,len(flat))<65536
    return struct.pack('<II4H',16,key,base,len(set(flat)),len(flat),int(flat.max())+1)+flat.astype('<u2').tobytes()


def rename(root):
    salt = uuid.uuid4().hex[:12]
    names = {}
    ids = {}
    for i,resource in enumerate(mesh.child(root,'VMeshLibrary').children):
        new = f'sp_{salt}_{i}.vms'
        names[resource.name] = new
        ids[mesh.crc(resource.name)] = mesh.crc(new)
        resource.name = new
    aliases = {}
    for i,ob in enumerate(parts(root)):
        if ob is not root:
            new = f'sp_{salt}_{i}.3db'
            aliases[ob.name.lower()] = new
            names[ob.name] = new
            ob.name = new
        for path,leaf in mesh.walk([ob]):
            if path.lower().endswith(('/vmeshref','/vwiredata')):
                key = struct.unpack_from('<I',leaf.blob,4)[0]
                leaf.blob = leaf.blob[:4]+struct.pack('<I',ids[key])+leaf.blob[8:]
    if aliases:
        seen = set()
        for path,leaf in mesh.walk([root]):
            if path.lower().endswith('/file name'):
                old = mesh.string(leaf.blob).lower()
                leaf.blob = aliases[old].encode('ascii')+b'\0'
                seen.add(old)
        assert seen==set(aliases)
    return dict(salt=salt,resources=names,crc=ids)


def source_content(root):
    # Normalize only export-private resource names. Compare all geometry, metadata,
    # animation, materials, hardpoints and semantic object names byte for byte.
    lib = mesh.child(root,'VMeshLibrary')
    keys = {mesh.crc(a.name):i for i,a in enumerate(lib.children)}
    models = {x.name.lower():i for i,x in enumerate(parts(root)) if x is not root}
    payload = []
    for path,node in mesh.walk([root]):
        key = path.lower()
        if key.endswith('/vwiredata'):
            continue
        chunks = key.split('/')
        if chunks[2] in models:
            chunks[2] = str(models[chunks[2]])
        data = node.blob
        if '/vmeshlibrary/' in key:
            chunks[-2] = str(keys[mesh.crc(chunks[-2])])
        if key.endswith('/vmeshref'):
            crc = struct.unpack_from('<I',data,4)[0]
            data = data[:4]+struct.pack('<I',keys[crc])+data[8:]
        if key.endswith('/file name'):
            data = struct.pack('<I',models[mesh.string(data).lower()])
        payload.append(('/'.join(chunks),digest(data)))
    return payload


def read_wires(root):
    lib = libraries(root)
    result = []
    for ob in parts(root):
        node = wire_node(ob)
        assert node,ob.name
        result.append(wire_points(node.blob,lib))
    return result


def add_wires(name,raw):
    header,(root,) = mesh.read_tree(raw)
    lib = libraries(root)
    before = source_content(root) if name!='jump_hole' else None
    original = {}
    generated = {}
    modified = False
    for i,obj in enumerate(parts(root)):
        node = wire_node(obj)
        if node and struct.unpack_from('<I',node.blob,4)[0] in lib:
            original[i] = wire_points(node.blob,lib)
            if name in ('beast','beast_generator_alt','doors'):
                # Exclusive DrawIndexedPrimitive range. Retain all original lines.
                limit = int(np.frombuffer(node.blob,'<u2',offset=16).max())+1
                node.blob = node.blob[:14]+struct.pack('<H',limit)+node.blob[16:]
                modified = True
            continue
        refs = [leaf.blob for path,leaf in mesh.walk([obj]) if path.lower().endswith('/vmeshref')]
        # K/M/B and the emitter have authored low-detail silhouettes.
        ref = refs[-1] if name.startswith('sph_') else refs[0]
        wire = feature_edges(name,ref,lib)
        if node:
            node.blob = wire
        else:
            obj.children.append(folder('VMeshWire',mesh.Node('VWireData',wire)))
        generated[i] = wire_points(wire,lib)
        modified = True
    mapping = {}
    if modified:
        mapping = rename(root)
        result = mesh.write_tree(header,[root])
        _,(root,) = mesh.read_tree(result)
        assert source_content(root)==before
    else:
        result = raw
    wires = read_wires(root)
    for i,lines in enumerate(wires):
        if i in original:
            assert np.array_equal(lines,original[i])
        else:
            assert np.array_equal(lines,generated[i])
            assert (np.linalg.norm(lines[:,0]-lines[:,1],axis=1)>0).all()
    report = dict(segments=sum(map(len,wires)),parts=len(wires),
                  new_parts=sorted(generated),preserved_parts=len(original),**mapping)
    return result,report
