"""Collision and readback for the two unobstructed ports in solar_plant_big."""
from collections import defaultdict
import struct
import numpy as np
from depot_terminal_dt16_cmp import full,mesh,sha,sur,sur_check
from solar_plant_lods import DOCK,FREIGHT,HUB,BLADES


def wedges(triangles,center,count,offset):
    angles = np.arange(count)*2*np.pi/count+np.deg2rad(offset)
    directions = np.array([np.cos(angles),np.sin(angles)])
    # Assign the whole triangle, including its longest edge, to a supporting
    # half-space. A slice by centroid alone could close off the bore.
    scores = ((triangles-center)[:,:,:2]@directions).min(1)
    return scores.argmax(1),scores.max(1)


def regions(name,triangles):
    if name==HUB:
        # The fixed half bearing must leave the centre open as well.
        for tri in triangles:
            x,y,z = tri.mean(0)
            yield ('bearing',0 if y>abs(x) else np.sign(x)),tri
    elif name in BLADES:
        for tri in triangles:
            r = np.linalg.norm(tri[:,:2],axis=1)
            yield ('panel' if min(r)>BLADES[name][1]-1 else 'web'),tri
    elif name!='Root':
        for tri in triangles:
            yield 'leaf',tri
    else:
        dock,d = wedges(triangles,DOCK,18,0)
        cargo,c = wedges(triangles,FREIGHT,12,15)
        for i,tri in enumerate(triangles):
            x,y,z = tri.mean(0)
            lo,hi = tri.min(0),tri.max(0)
            if lo[1]>20:
                key = 'crest'
            elif hi[1]<-47 and lo[2]>=DOCK[2]+41.999:
                key = 'aft stay' if hi[2]>46 else 'rear'
            elif lo[1]>-54 and hi[2]<=FREIGHT[2]-35.999:
                key = 'body'
            elif lo[1]>-54 or lo[2]>=DOCK[2]+41.999:
                assert c[i]>8
                key = ('intake',cargo[i])
                if hi[1]<-14 and hi[2]>70:
                    # The bearing projects above the rack. One convex hull
                    # across both would cover the cargo mounts on the slope.
                    key = 'bearing lip' if hi[1]>-15 else 'lower vane'
            else:
                assert d[i]>19.48
                key = ('tunnel',dock[i])
                if np.max(abs(tri[:,0]))>35 and (lo[0]>22 or hi[0]<-22):
                    key = ('wing',np.sign(x))
            yield key,tri


def collision(path,decoded,joints):
    by_name = {j['name']:j for j in joints}
    parts,own = {},{}
    independent = set()
    for name,groups in decoded.items():
        t = np.concatenate([g['corners'] for g in groups])[:,:,:3]
        j = by_name.get(name)
        if j and j['kind']!='fix':
            independent.add(name)
        if j:
            # train_sur transforms row vectors, the engine uses columns.
            parts[name] = sur.Part(name,t,{},j['parent'],np.array(j['rotation']).T,np.array(j['origin']))
        else:
            parts[name] = sur.Part(name,t,{})
        cells = defaultdict(list)
        for key,tri in regions(name,t):
            cells[key].extend(tri)
        own[name] = []
        for key,points in cells.items():
            vertices = np.unique(np.array(points).round(4),axis=0)
            if np.linalg.matrix_rank(vertices-vertices.mean(0),.005)<3:
                normal = np.linalg.svd(vertices-vertices.mean(0))[2][-1]
                vertices = np.vstack((vertices+.025*normal,vertices-.025*normal))
            hull = sur.make_hull(vertices,mesh.crc(name))
            own[name].append(hull)

    raw = bytearray(b'vers'+struct.pack('<f',2))
    report = {}
    fixed = {name:p for name,p in parts.items() if name not in independent}
    for name in parts:
        hulls = sur.transformed_hulls(name,fixed,own) if name in fixed else own[name]
        blob,lo,hi = sur.encode_surface(hulls)
        # BuildIVP_Real only gives a child its own body when its SUR has !fxd.
        # The fixed centre blade is already in Root. Leave docking behaviour alone.
        physical = name=='Root' or (name in BLADES and name in independent)
        raw.extend(struct.pack('<II',mesh.crc(name),3 if physical else 2))
        if physical:
            raw.extend(b'!fxd')
        raw.extend(b'exts'+struct.pack('<6f',*lo,*hi))
        raw.extend(b'surf'+struct.pack('<I',len(blob))+blob)
        report[name] = dict(hulls=len(hulls),own=len(own[name]),faces=sum(len(h.faces) for h in hulls))
    path.write_bytes(raw)
    coverage = sur_check.validate(path,parts,independent_parts=independent)
    return dict(path=str(path),sha256=sha(path),parts=report,coverage=coverage)


def clear(triangles,origin,radius,length,label):
    # Clip against a circumscribed 96-sided prism, excluding 1 mm at the stop.
    t = triangles-origin
    t[:,:,2] *= np.sign(length)
    t = t[(t.min(1)<[radius,radius,abs(length)-.001]).all(1)&
          (t.max(1)>[-radius,-radius,-160]).all(1)]
    if not len(t):
        return
    angles = np.arange(96)*np.pi/48
    normals = np.vstack(([0,0,1.],np.column_stack((np.cos(angles),np.sin(angles),np.zeros(96)))))
    offsets = np.array([abs(length)-.001]+[radius]*96)
    for tri in t[(((t@normals.T).min(1)-offsets)<=0).all(1)]:
        p = tri
        for n,b in zip(normals,offsets):
            d = p@n-b
            if min(d)>0:
                break
            if max(d)<=0:
                continue
            poly = []
            for i,v in enumerate(p):
                if d[i-1]<=0:
                    poly.append(p[i-1])
                if (d[i-1]<=0)!=(d[i]<=0):
                    poly.append(p[i-1]+(v-p[i-1])*d[i-1]/(d[i-1]-d[i]))
            p = np.array(poly)
        else:
            raise AssertionError((label,origin,radius,tri))


def read_hulls(path,names):
    owners = {mesh.crc(n):n for n in names}
    result = {}
    for pid,chunks in sur_check.read_sur(path.read_bytes()):
        hulls = sur_check.leaf_hulls(dict(chunks)[b'surf'])
        result[owners[pid]] = [h for mid,h in hulls if mid==pid]
    return result


def closed_disk(triangles):
    # Probe the front projection between the four narrow seams.
    angles = (np.arange(100)+.5)*np.pi/50
    points = np.column_stack((np.cos(angles),np.sin(angles)))
    points = (points[:,None,:]*np.arange(1,17)[None,:,None]).reshape(-1,2)
    hits = np.zeros(len(points),bool)
    for tri in triangles[:,:,:2]-DOCK[:2]:
        a,b,c = tri
        axes = np.column_stack((b-a,c-a))
        if abs(np.linalg.det(axes))<1e-6:
            continue
        u,v = ((points-a)@np.linalg.inv(axes).T).T
        hits |= (u>=0)&(v>=0)&(u+v<=1)
    assert hits.all(),points[~hits][:3]
    return len(points)


def verify(path,decoded,joints,flat):
    layers = [{n:np.concatenate([g['corners'] for g in groups])[:,:,:3] for n,groups in level.items()}
              for level in decoded]
    hulls = read_hulls(path,layers[0])
    separate = {pid for pid,chunks in sur_check.read_sur(path.read_bytes()) if b'!fxd' in dict(chunks)}
    for joint in joints:
        if joint['name'] in BLADES:
            assert (mesh.crc(joint['name']) in separate)==(joint['kind']!='fix'),joint['name']
    layers.append({n:np.concatenate([h.points[h.simplices] for h in group]) for n,group in hulls.items()})
    channels = full.channels(flat,joints)
    def pose(script,frame):
        keys = {c['child']:c['values'][frame] for c in channels if c['script']==script}
        return full.matrices(joints,keys)
    for index,layer in enumerate(layers):
        def world(name,transforms):
            r,t = transforms[name.lower()]
            return layer[name]@r.T+t
        for name in ['Root',HUB,*BLADES]:
            t = world(name,pose('sc_solar_fold',0))
            clear(t,DOCK,16,42,(index,name))
            clear(t,FREIGHT,8,-36,(index,name))
        for script in ('sc_solar_fold','sc_solar_unfold'):
            for frame in range(61):
                m = pose(script,frame)
                for name in BLADES:
                    clear(world(name,m),FREIGHT,8,-36,(index,name,script,frame))
        closed = []
        for name in layer:
            if name.startswith('door_'):
                closed.append(world(name,pose('sc_port dock open',0)))
                t = world(name,pose('sc_port dock open',100))
                clear(t,DOCK,16,42,(index,name))
        probes = closed_disk(np.concatenate(closed))
    return dict(readback=True,clear_radius_dock=16,dock_depth=42,clear_radius_cargo=8,
                closed_door_probes_per_layer=probes,cargo_depth=36,fan_samples_per_direction=61,
                checked=['LOD0','LOD1','LOD2','SUR'])
