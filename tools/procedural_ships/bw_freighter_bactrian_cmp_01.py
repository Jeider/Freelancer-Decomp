"""First offline Bactrian CMP: fitted HPs, sliding wings and a real roof hold."""
import copy
import json
import math
import shutil
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull, HalfspaceIntersection

import bw_freighter_bactrian_05 as prev
import bw_freighter_bf28 as native
import archive_authoring_controls as controls
from bw_elite_b04_uv_09 import intersections

u = prev.u
f = native.f
ROOT = prev.ROOT
SOURCE = prev.OUT
OUT = SOURCE.parent / 'bf28_cmp_01'
ORIGINAL = native.TOPIC / 'source/bw_pir_freighter_original.cmp'
TRAVEL = 2.15
OPEN_ANGLE = math.radians(65)
HOLD = f.mesh.crc('b04_review_graphite')
PANEL = f.mesh.crc('pir_bw_panel_256D')
P = f.mesh.crc('pir_bw_panel_128')


def dump(name, data):
    native.dump(OUT / name, data)


def clip(poly, plane, inside=True):
    """Clip interpolated position/normal/UV corners against a 3D plane."""
    if not len(poly):
        return []
    sign = 1 if inside else -1
    distances = (np.asarray(poly)[:, :3] @ plane[:3] + plane[3]) * sign
    result = []
    for i, a in enumerate(poly):
        b = poly[(i + 1) % len(poly)]
        da, db = distances[i], distances[(i + 1) % len(poly)]
        if da <= 1e-10:
            result.append(a)
        if (da < -1e-10 and db > 1e-10) or (db < -1e-10 and da > 1e-10):
            result.append(a + (b - a) * (da / (da - db)))
    return result


def fan(poly):
    for i in range(1, len(poly) - 1):
        t = np.array([poly[0], poly[i], poly[i + 1]])
        if np.linalg.norm(np.cross(t[1, :3] - t[0, :3], t[2, :3] - t[0, :3])) > 2e-8:
            yield t


def subtract(groups, planes):
    result = defaultdict(list)
    for group in groups:
        for tri in group['corners']:
            tri = np.asarray(tri)
            ds = tri[:, :3] @ planes[:, :3].T + planes[:, 3]
            if np.any(ds.min(0) > 1e-9):
                result[group['material']].append(tri)
                continue
            poly = tri
            for plane in planes:
                result[group['material']].extend(fan(clip(poly, plane, False)))
                poly = clip(poly, plane)
                if len(poly) < 3:
                    break
    return u.groups(result)


def half(groups, side, gap=0):
    result = defaultdict(list)
    for g in groups:
        for t in g['corners']:
            result[g['material']].extend(fan(clip(np.asarray(t), [-side, 0, 0, gap])))
    return u.groups(result)


def add(objects, name, builder, owner='Root', category='Prototype mechanism'):
    objects.append(dict(name=name, owner=owner, category=category, groups=builder.groups()))


def face(builder, points, normal, material=PANEL, scale=.17):
    points = np.asarray(points, float)
    axis = int(np.argmax(np.abs(normal)))
    axes = [i for i in range(3) if i != axis]
    uv = points[:, axes] * scale
    builder.face(points, material, (0, 0, 1, 1), normal=normal, uv=uv)


def assign(name):
    side = 'port' if name.startswith('Port') else 'star'
    if 'Fitted Dromedary glass' in name:
        return 'bw_glass_lod1'
    if any(s in name for s in ('Solid tapered wing', 'swept wing well', 'outer wing well', 'wing underside well', 'wing weapon pad')):
        return f'bw_{side}_wing2_lod1'
    if 'Faceted lower engine' in name or 'Independent hull to engine bracket' in name:
        return f'bw_{side}_eng_lod1'
    if any(s in name for s in ('lower hull', 'deeper cabin belly', 'belly machinery', 'belly service', 'lower chine', 'lower spine', 'lower vent', 'stern underside')):
        return 'bw_boards_lod1'
    if name.startswith('Lid |') or 'Upper shoulder' in name or 'crown Inner' in name or 'crown Outer' in name:
        return 'bf28_crown_lod1'
    return 'Root'


def prepare_geometry():
    data = json.loads((SOURCE / 'geometry.json').read_text('utf8'))
    source_objects = data['objects']
    objects = []
    for old in source_objects:
        entry = copy.deepcopy(old)
        entry['owner'] = assign(entry['name'])
        for g in entry['groups']:
            g['corners'] = np.asarray(g['corners'], float)
        name = entry['name']
        if name == 'Lid | Clipped roof leaves':
            clipped=defaultdict(list)
            for g in entry['groups']:
                for t in g['corners']:
                    poly=clip(t,[0,0,-1,-4.865])
                    poly=clip(poly,[0,0,1,-3.855])
                    poly=clip(poly,[1,0,0,-1.268])
                    poly=clip(poly,[-1,0,0,-1.268])
                    clipped[g['material']].extend(fan(poly))
            for side, door in ((-1, 'baydoor02_lod1'), (1, 'baydoor01_lod1')):
                objects.append(dict(entry, name=('Port' if side < 0 else 'Starboard') + ' | moving double-hump roof leaf',
                                    groups=half(u.groups(clipped), side, .012), owner=door))
        else:
            if 'crown inset' in name:
                entry['owner'] = 'baydoor02_lod1' if name.startswith('Port') else 'baydoor01_lod1'
            objects.append(entry)

    # Keep approved upper UVs. Add an inward skin and thin edges to each leaf.
    roof = next(e for e in source_objects if e['name'] == 'Lid | Clipped roof leaves')
    roof_ts = u.triangles(roof)
    zs = sorted(set(round(float(z), 5) for z in roof_ts[:, :, 2].flatten()))
    # Stations are structural bends, not every UV subdivision.
    zs = [-4.865, -2.55, -1.80, -.32, 1.05, 3.855]
    ys = [5.8, 5.8, 5.0, 5.0, 5.8, 5.8]
    for side, door in ((-1, 'baydoor02_lod1'), (1, 'baydoor01_lod1')):
        b = u.B()
        a, c = sorted((side * .012, side * 1.10))
        top_a,top_c=sorted((side*.012,side*1.268))
        for z0, z1, y0, y1 in zip(zs, zs[1:], ys, ys[1:]):
            q = [[a, y0 - .16, z0], [c, y0 - .16, z0], [c, y1 - .16, z1], [a, y1 - .16, z1]]
            face(b, q, [0, -1, (y1-y0)/(z1-z0)], HOLD, .25)
            for x,xt,nx in ((a,top_a,-1),(c,top_c,1)):
                face(b, [[x,y0-.16,z0],[x,y1-.16,z1],[xt,y1,z1],[xt,y0,z0]], [nx,0,0], P)
        for z, y, nz in ((zs[0],ys[0],-1),(zs[-1],ys[-1],1)):
            face(b, [[a,y-.16,z],[c,y-.16,z],[top_c,y,z],[top_a,y,z]], [0,0,nz], P)
        add(objects, ('Port' if side<0 else 'Starboard')+' | cargo leaf inward skin and edges', b, door, 'Cargo interior')
        b=u.B()
        for z0,z1 in ((-4.70,-4.44),(3.43,3.69)):
            profile=np.array([[.92,5.51],[1.00,5.51],[1.255,5.755],
                              [1.255,5.795],[1.195,5.795],[.92,5.59]])
            rings=[np.c_[side*profile[:,0],profile[:,1],np.full(len(profile),z)] for z in (z0,z1)]
            native.loft(b,rings,material=P)
        add(objects,('Port' if side<0 else 'Starboard')+' | cargo lift shoes',b,'bf28_cargo_'+('port' if side<0 else 'star')+'_lift')

    # The hold is wholly above the wing tunnels. Its walls follow the valley.
    b = u.B()
    face(b, [[-1.28,2.50,-4.88],[1.28,2.50,-4.88],[1.28,2.50,3.87],[-1.28,2.50,3.87]], [0,1,0], HOLD, .25)
    for side in (-1,1):
        for z0,z1,y0,y1 in zip(zs,zs[1:],ys,ys[1:]):
            face(b, [[side*1.28,2.50,z0],[side*1.28,2.50,z1],[side*1.28,y1-.18,z1],[side*1.28,y0-.18,z0]], [-side,0,0], HOLD, .25)
    for z, y, nz in ((zs[0],ys[0],1),(zs[-1],ys[-1],-1)):
        face(b, [[-1.28,2.50,z],[1.28,2.50,z],[1.28,y-.18,z],[-1.28,y-.18,z]], [0,0,nz], HOLD, .25)
    add(objects, 'Cargo | continuous floor and four inner bulkheads', b, category='Cargo interior')

    changes = []
    pockets = []
    for side, label in ((-1,'Port'),(1,'Starboard')):
        wing = next(e for e in objects if e['name']==label+' | Solid tapered wing with broad root bevels')
        xyz = u.triangles(wing)[:,:,:3].reshape(-1,3)
        hull = ConvexHull(np.vstack((xyz,xyz-[side*(TRAVEL+.12),0,0])))
        planes = np.unique(hull.equations.round(9),axis=0)
        planes[:,3] -= .035
        pockets.append(dict(side=side,planes=planes))
        for entry in objects:
            if 'wing' in entry['owner'] or 'eng_' in entry['owner'] or entry['category']=='Cargo interior':
                continue
            before = sum(len(g['corners']) for g in entry['groups'])
            new = subtract(entry['groups'], planes)
            after = sum(len(g['corners']) for g in new)
            if before != after:
                changes.append(dict(object=entry['name'],side=side,before=before,after=after))
                entry['groups'] = new
        # Dark receiver walls terminate inside the hull, behind the wing root.
        # Intersect the convex sweep with two transverse planes, then skin it.
        points = []
        for x in (side*.96, side*3.94):
            for i,a in enumerate(planes):
                for c in planes[i+1:]:
                    m=np.array([[1.,0,0],a[:3],c[:3]])
                    if abs(np.linalg.det(m))<1e-9:
                        continue
                    p=np.linalg.solve(m,[x,-a[3],-c[3]])
                    if np.max(planes[:,:3]@p+planes[:,3])<1e-6:
                        points.append(p)
        points=np.unique(np.round(points,7),axis=0)
        limits=np.array([[side,0,0,-3.94],[-side,0,0,.96]])
        points=HalfspaceIntersection(np.vstack((planes,limits)),points.mean(0)).intersections
        h=ConvexHull(points);b=u.B()
        outer=points.copy()
        radial=outer[:,1:]-outer[:,1:].mean(0)
        outer[:,1:]+=radial/np.maximum(np.linalg.norm(radial,axis=1,keepdims=True),1e-8)*.025
        outer[abs(outer[:,0]-side*.96)<1e-5,0]-=side*.025
        mouth_edges=set()
        for ids,plane in zip(h.simplices,h.equations):
            q=points[ids]
            if np.all(abs(q[:,0]-side*3.94)<1e-5):
                continue
            face(b,q,-plane[:3],PANEL)
            face(b,outer[ids],plane[:3],P)
            for i,j in zip(ids,np.roll(ids,-1)):
                if abs(points[i,0]-side*3.94)<1e-5 and abs(points[j,0]-side*3.94)<1e-5:
                    mouth_edges.add(tuple(sorted((i,j))))
        for i,j in mouth_edges:
            face(b,[points[i],points[j],outer[j],outer[i]],[side,0,0],P)
        add(objects,label+' | lined wing receiver',b)
        # Fixed carrier stays with the wing collision family, engine is separate.
        b=u.B()
        native.loft(b,[native.octagon(z,.10,-.08,.08,.025)+[side*3.45,1.10,0] for z in (2.7,4.0)],material=P)
        add(objects,label+' | fixed slider rail',b,f'bw_{"port" if side<0 else "star"}_wing_lod1')

    # Real narrow sockets for the rising hinge shoes; their complete travel
    # crosses the edge of the shoulder before clearing it.
    for carrier in [e for e in objects if e['owner'].endswith('_lift')]:
        side=-1 if carrier['name'].startswith('Port') else 1
        for z0,z1 in ((-4.70,-4.44),(3.43,3.69)):
            xyz=u.triangles(carrier)[:,:,:3].reshape(-1,3)
            xyz=xyz[(xyz[:,2]>=z0-1e-6)&(xyz[:,2]<=z1+1e-6)]
            h=ConvexHull(np.vstack((xyz,xyz+[side*.42,.42,0])))
            planes=np.unique(h.equations.round(9),axis=0);planes[:,3]-=.012
            for entry in objects:
                if entry['owner'].startswith('baydoor') or entry['owner'].endswith('_lift') or entry['category']=='Cargo interior':
                    continue
                before=sum(len(g['corners']) for g in entry['groups'])
                new=subtract(entry['groups'],planes)
                after=sum(len(g['corners']) for g in new)
                if before!=after:
                    changes.append(dict(object=entry['name'],side=side,before=before,after=after,mechanism='cargo lift socket'))
                    entry['groups']=new
    for entry in objects:
        cleaned=[]
        for g in entry['groups']:
            t=np.asarray(g['corners']);p=t[:,:,:3].astype('<f4').astype(float)
            keep=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)>1e-8
            if keep.any():
                cleaned.append(dict(g,corners=t[keep]))
        entry['groups']=cleaned
    data['objects']=[e for e in objects if e['groups']]
    data['triangles']=sum(len(g['corners']) for e in data['objects'] for g in e['groups'])
    data['prototype_mechanics']=dict(source=(SOURCE/'geometry.json').as_posix(),source_sha256=u.digest(SOURCE/'geometry.json'),
        wing_travel=TRAVEL,wing_axis='X only; both sides simultaneous',door_degrees=65,
        door_hinges=[[-1.28,5.8,0],[1.28,5.8,0]],cargo_floor_y=2.50,
        door_lift=[.42,.42,0],door_lift_seconds=.6,receiver_changes=changes)
    dump('geometry.json',data)
    dump('receiver_planes.json',pockets)
    return data


def joint(parent, name, kind, origin=(0,0,0), offset=(0,0,0), axis=(0,0,1), limits=(0,1)):
    prefix=parent.encode().ljust(64,b'\0')+name.encode().ljust(64,b'\0')
    values=list(origin)
    if kind!='Fix':
        values+=list(offset)
    values+=np.eye(3).flatten().tolist()
    if kind!='Fix':
        values+=list(axis)+list(limits)
    return prefix+np.array(values,'<f4').tobytes()


def channel(name,parent,keys,index):
    return f.folder('Joint map '+str(index), f.mesh.Node('Child name',name.encode()+b'\0'),
        f.mesh.Node('Parent name',parent.encode()+b'\0'),
        f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(keys),-1.,1)),
                 f.mesh.Node('Frames',np.array(keys,'<f4').tobytes())))


def setup_rig(nodes):
    cmpnd=f.mesh.child(nodes[0],'Cmpnd')
    names=f.component_map(nodes)
    # The broad source mesh must be partitioned under the native 16-bit VMesh limits.
    for i,name in enumerate(('bf28_crown_lod1','bf28_cargo_port_lift','bf28_cargo_star_lift')):
        template=copy.deepcopy(next(e for e in cmpnd.children if e.name!='Cons'))
        template.name='Part_'+name
        f.mesh.child(template,'Object name').blob=name.encode()+b'\0'
        f.mesh.child(template,'File name').blob=(name+'.3db').encode()+b'\0'
        index=next((c for c in template.children if c.name.lower()=='index'),None)
        if index is not None:
            index.blob=struct.pack('<I',len(names)+i)
        cmpnd.children.append(template)
        nodes[0].children.append(f.folder(name+'.3db',f.folder('MultiLevel')))
    names=f.component_map(nodes)
    fix=[];rev=[];pris=[]
    for name in names.values():
        if name=='Root':
            continue
        if name.startswith('baydoor'):
            side=1 if name=='baydoor01_lod1' else -1
            pivot=[side*1.28,5.8,0]
            parent='bf28_cargo_'+('port' if side<0 else 'star')+'_lift'
            rev.append(joint(parent,name,'Rev',pivot,pivot,[0,0,-side],[0,OPEN_ANGLE]))
        elif name.endswith('_lift'):
            side=-1 if 'port' in name else 1
            pris.append(joint('Root',name,'Pris',axis=[side*.42,.42,0]))
        elif 'wing2' in name:
            side=-1 if 'port' in name else 1
            parent=name.replace('wing2','wing')
            pris.append(joint(parent,name,'Pris',[-side*TRAVEL,0,0],axis=[side*TRAVEL,0,0]))
        else:
            fix.append(joint('Root',name,'Fix'))
    f.mesh.child(cmpnd,'Cons').children=[f.mesh.Node('Fix',b''.join(fix)),f.mesh.Node('Rev',b''.join(rev)),f.mesh.Node('Pris',b''.join(pris))]
    scripts=[]
    for script,keys in [('Sc_extend wing',[(0,1),(1.5,0)]),('Sc_launch extend',[(0,0),(5,0),(6.5,1)])]:
        scripts.append(f.folder(script,*[channel(f'bw_{s}_wing2_lod1',f'bw_{s}_wing_lod1',keys,i) for i,s in enumerate(('port','star'))]))
    cargo=[]
    for i,(side,n) in enumerate(((1,'baydoor01_lod1'),(-1,'baydoor02_lod1'))):
        parent='bf28_cargo_'+('port' if side<0 else 'star')+'_lift'
        cargo.append(channel(parent,'Root',[(0,0),(.6,1),(3.333333,1)],i*2))
        cargo.append(channel(n,parent,[(0,0),(.6,0),(3.333333,OPEN_ANGLE)],i*2+1))
    scripts.append(f.folder('Sc_open baydoor',*cargo))
    nodes[0].children=[n for n in nodes[0].children if n.name.lower()!='animation']
    nodes[0].children.append(f.folder('Animation',f.folder('Script',*scripts)))


def orientation(normal, forward=(0,0,-1)):
    y=u.normalize(np.array(normal,float))
    z=-np.array(forward,float);z=u.normalize(z-y*(z@y))
    x=u.normalize(np.cross(y,z))
    return np.column_stack((x,y,z))


def fit_hardpoints(nodes,objects):
    original=json.loads((SOURCE/'authoring_controls.json').read_text('utf8'))
    proposal={h['name']:copy.deepcopy(h) for h in original['hardpoints']}
    proposal['HpHardware01']=dict(name='HpHardware01',kind='Fixed',owner='Root',values=dict(Position=[0,0,0],Orientation=np.eye(3).flatten().tolist()))
    for h in proposal.values():
        h['owner']='Root'
        h['method']='native internal/default; reviewed below'
    def sethp(name,pos,owner='Root',rot=None,reason='',limits=None):
        h=proposal[name];h['owner']=owner
        h['values']['Position']=list(pos)
        h['values']['Orientation']=np.asarray(np.eye(3) if rot is None else rot).reshape(-1).tolist()
        h['method']=reason
        if limits:
            h['values']['Min']=[math.radians(limits[0])];h['values']['Max']=[math.radians(limits[1])]
            h['values']['Axis']=[0,1,0]
    by={e['name']:e for e in objects}
    pads=[('Port | cabin side weapon pad','HpWeapon02'),('Starboard | cabin side weapon pad','HpWeapon03'),
          ('Bactrian | forward deck equipment pad','HpWeapon01'),('Port | wing weapon pad','HpTurret02'),
          ('Starboard | wing weapon pad','HpTurret03'),('Port | aft shelf equipment pad','HpTurret04'),
          ('Starboard | aft shelf equipment pad','HpTurret05'),('Port | aft flank equipment pad','HpThruster01'),
          ('Starboard | aft flank equipment pad','HpThruster02')]
    for objname,name in pads:
        obj=by[objname]
        cap=next(g for g in obj['groups'] if g['material']==f.mesh.crc('weaponplate2'))
        ts=np.array(cap['corners']);v=ts[:,:,:3].reshape(-1,3)
        pos=np.unique(v.round(7),axis=0).mean(0)
        n=u.normal(ts[0])
        rot=orientation(n,(0,0,1) if 'aft shelf' in objname else (0,0,-1))
        limits=(-15,60) if objname.startswith('Port') else (-60,15)
        sethp(name,pos,obj['owner'],rot,'actual weaponplate2 cap center and outward normal: '+objname,
              limits=limits if name in ('HpTurret02','HpTurret03') else None)
        proposal[name]['pad']=objname
    for label,side,num in [('Port',-1,'02'),('Starboard',1,'01')]:
        e=by[label+' | Faceted lower engine and turned lips'];v=u.triangles(e)[:,:,:3].reshape(-1,3)
        rear=v[abs(v[:,2]-v[:,2].max())<1e-5];pos=(rear.min(0)+rear.max(0))/2
        sethp('HpEngine'+num,pos,e['owner'],reason='center of actual aft nozzle plane')
        sethp('Dp'+('Port' if side<0 else 'Star')+'_eng',[side*3.15,-.34,4.1],reason='independent engine bracket hull root; provisional damage receiver')
        sethp('Dp'+('Port' if side<0 else 'Star')+'_wing',[side*3.35,1.1,3.3],reason='fixed wing receiver; provisional damage receiver')
        wing=by[label+' | Solid tapered wing with broad root bevels'];v=u.triangles(wing)[:,:,:3].reshape(-1,3)
        tips=v[abs(v[:,0]-side*np.max(abs(v[:,0])))<.001];tip=(tips.min(0)+tips.max(0))/2
        sethp('HpRunningLight'+('04' if side<0 else '05'),tip,wing['owner'],reason='moving wingtip, outside swept receiver')
        tip[2]=v[:,2].max();sethp('HpContrail'+('02' if side<0 else '01'),tip,wing['owner'],reason='moving outer trailing edge')
    v=u.triangles(by['Central engine | shoulder collar and tapered nozzle'])[:,:,:3].reshape(-1,3)
    end=v[abs(v[:,2]-v[:,2].max())<1e-5];engine=(end.min(0)+end.max(0))/2
    sethp('HpEngine03',engine,reason='center of main nozzle exit')
    sethp('HpEngineGlow',engine,reason='main nozzle exit, shared glow')
    # Explicit functional coordinates, measured against the current shell.
    points={'HpBayDoor01':(0,4.25,-.50),'HpBayDoor02':(0,8.35,-.50),
        'HpCockpit':(0,1.62,-13.68),'HpPilot':(0,1.40,-12.95),'HpCockpitEx':(0,8.0,35),
        'HpMount':(0,-4.40,-4.25),'HpTop':(0,5.9,0),'HpShield01':(0,-4.17,-2.4),
        'HpHeadLight':(0,-.82,-19.8),'HpTractor_Source':(0,.82,-20.3),
        'HpRunningLight01':(0,.86,-20.3),'HpRunningLight02':(0,5.68,-5.18),
        'HpRunningLight03':(0,5.78,4.04),'HpRunningLight06':(0,-2.68,-14.5),
        'HpRunningLight07':(0,-1.44,11.8),'HpRunningLight08':(0,-4.17,0),
        'HpContrail03':(0,-1.56,10.0),'HpContrail04':(0,3.97,6.02),
        'HpCM01':(.85,-2.2,7.15),'HpMine01':(-.85,-2.2,7.15),
        'HpTurret01':(0,-4.18,-1.5),'HpWeapon04':(0,5.79,4.02),
        'HpDocklight01':(-1.25,4.95,-.75),'HpDocklight02':(1.25,4.95,-.75)}
    for name,pos in points.items():
        rot=orientation([0,-1,0]) if name in ('HpShield01','HpTurret01','HpMine01','HpCM01') else np.eye(3)
        sethp(name,pos,rot=rot,reason='current body / hold functional position')
    body=[e for e in objects if 'wing' not in e['owner'] and 'eng_' not in e['owner']
          and not e['owner'].startswith('baydoor') and not e['owner'].endswith('_lift')
          and e['category']!='Cargo interior']
    for name in ('HpHeadLight','HpRunningLight01','HpRunningLight02','HpRunningLight03',
                 'HpRunningLight06','HpRunningLight07','HpRunningLight08','HpShield01',
                 'HpTurret01','HpWeapon04','HpCM01','HpMine01','HpTractor_Source'):
        h=proposal[name];pos=h['values']['Position']
        lower=name in ('HpHeadLight','HpRunningLight06','HpRunningLight07','HpRunningLight08',
                       'HpShield01','HpTurret01','HpCM01','HpMine01')
        low,high=intersections(body,1,[pos[0],pos[2]])
        pos[1]=(low-.015) if lower else (high+.015)
        h['method']='vertical surface ray at the selected functional station; 0.015 external clearance'
    # Rebuild every HP tree under its real moving owner, using world flight axes.
    for file in f.component_map(nodes):
        part=f.mesh.child(nodes[0],file)
        part.children=[n for n in part.children if n.name.lower()!='hardpoints']
    semantic_files={v:k for k,v in f.component_map(nodes).items()}
    for owner in semantic_files:
        kinds=[]
        for kind in ('Fixed','Revolute'):
            rows=[]
            for h in proposal.values():
                if h['owner']!=owner or h['kind']!=kind:
                    continue
                rows.append(f.folder(h['name'],*[f.mesh.Node(k,np.array(v,'<f4').tobytes()) for k,v in h['values'].items()]))
            if rows:
                kinds.append(f.folder(kind,*rows))
        if kinds:
            f.mesh.child(nodes[0],semantic_files[owner]).children.append(f.folder('Hardpoints',*kinds))
    return list(proposal.values())


def main():
    assert shutil.disk_usage(ROOT).free>3*1024**3
    OUT.mkdir(parents=True,exist_ok=True)
    data=prepare_geometry()
    header,nodes=f.mesh.read_tree(ORIGINAL.read_bytes())
    setup_rig(nodes)
    hp=fit_hardpoints(nodes,data['objects'])
    world=defaultdict(list)
    for e in data['objects']:
        world[e['owner']].extend(e['groups'])
    world={name:f.merge(gs) for name,gs in world.items()}
    assert set(world)==set(f.component_map(nodes).values()),(set(world),f.component_map(nodes))
    native.codec.private_salt=native.salt_private
    exports=[]
    for filename,animated in [('bw_pir_freighter_review_open.cmp',False),('bw_pir_freighter_animated.cmp',True)]:
        exports.append(native.codec.export(header,nodes,world,('Sc_extend wing',0),OUT/filename,animated))
    control=controls.extract(OUT/'bw_pir_freighter_animated.cmp')
    dump('authoring_controls.json',control)
    dump('hardpoint_proposal.json',hp)
    flat={p.lower():n.blob for p,n in f.mesh.walk(nodes)}
    joints=native.reference.a.full.constructs(flat)
    channels=native.reference.a.full.channels(flat,joints)
    assert all(c['bound_joint'] and c['native_size_valid'] and c['finite'] and not c.get('parent_mismatch') for c in channels)
    materials=f.audit.material_table([native.MAT,native.ENV])
    used={g['material'] for e in data['objects'] for g in e['groups']}
    assert used<=materials.keys(),used-materials.keys()
    metadata=json.loads((SOURCE/'materials.json').read_text('utf8'))
    for mid in used:
        if str(mid) in metadata:
            continue
        m=materials[mid];image=OUT/(m['texture']+'.png');m['image'].save(image)
        metadata[str(mid)]={k:v for k,v in m.items() if k!='image'}
        metadata[str(mid)]['image_path']=image.as_posix()
    for e in data['objects']:
        for g in e['groups']:
            m=metadata[str(g['material'])]
            if 'metal' in (m['name']+' '+m['texture']).lower():
                assert e['category']=='Cargo interior',e['name']
    dump('materials.json',metadata)
    dump('rig.json',dict(joints=joints,channels=channels))
    dump('manifest.json',dict(stage='BF28 CMP/01 offline mechanical proposal',source_geometry_sha256=u.digest(SOURCE/'geometry.json'),
        original_cmp_sha256=f.digest(ORIGINAL),shared_mat=str(native.MAT),shared_mat_sha256=f.digest(native.MAT),
        geometry_sha256=u.digest(OUT/'geometry.json'),exports=exports,hardpoints=len(hp),
        installed=False,lods=1,sur=False,damage=False,wire=False))
    print('EXPORTED',len(hp),'HP',len(joints),'constructs',[(e['path'],sum(e['triangles'].values())) for e in exports],flush=True)


if __name__=='__main__':
    main()
