"""Read the static field and M06, check the exported plant in native world space."""
from itertools import product
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.spatial.transform import Rotation

from sphere_power_export import DATA, ROOT, TOPIC, sha, mesh, sur_check
from sphere_power_model import ORIGIN, AXES
from sphere_power_layout import K, build
from audit_system import ini
sys.path.insert(0,str(ROOT/'tools/procedural_asteroids'))
from debris_audit import sections, lod_mesh, materials

SYSTEM = DATA/'UNIVERSE/SPECIAL/SPHERE/sphere.ini'
MISSION = DATA/'MISSIONS/M06/m06.ini'
CAMERA = DATA/'SCRIPTS/MOD/m06_lab_explode_camera.thn'
FIELD = DATA/'SOLAR/ASTEROIDS_MOD/DYSON/sphere_field.ini'
SOLAR = DATA/'SOLAR/solararch.ini'
AST = DATA/'SOLAR/asteroidarch.ini'


def vec(s):
    return np.fromstring(s,sep=',')


def angles(s):
    return Rotation.from_euler('xyz',vec(s.get('rotate','0,0,0')),degrees=True).as_matrix()


def orientation(center):
    # CmnAsteroid::compute_cube_id and compute_cube_orientation at frequency 0.
    x,y,z = [int(abs(a)) >> 7 for a in center]
    seed = ((x|1024)<<21) | ((z | (1024 if center[2]<0 else 0))<<10) | y
    if center[1]<0:
        seed |= 512
    def rand():
        nonlocal seed
        seed = (214013*seed+2531011)&0xffffffff
        return (seed>>16)&32767
    for _ in range(rand()>>13):
        rand()
    rand()
    values = [90*(rand()>>13) for _ in range(3)]
    return Rotation.from_euler('xyz',values,degrees=True).as_matrix().round().astype(int)


def field_cells():
    settings = dict(ini(FIELD))
    assert settings['field']['cube_size']==['1650']
    assert float(settings['field']['empty_cube_frequency'][0])==0
    assert settings['cube']['asteroid'][0].startswith('dyson_smallbox_detail, 0.00000')
    names = {name.lower() for name in settings['exclusion zones']['exclusion']}
    zones = [s for kind,s in sections(SYSTEM) if kind=='zone' and s['nickname'] in names]
    assert len(zones)==len(names)
    keep = []
    # Include the tunnel field beyond the mouths in the flight previews.
    cells = np.array(list(product(range(-19,-11),range(-3,3),range(-7,10))))*1650+825
    mask = np.ones(len(cells),bool)
    for zone in zones:
        p = (cells-vec(zone['pos']))@angles(zone)
        size = vec(zone['size'])
        if zone['shape']=='box':
            mask &= (abs(p)>=size/2).any(axis=1)
        else:
            assert zone['shape']=='sphere'
            mask &= np.linalg.norm(p,axis=1)>=size[0]
    for center in cells[mask]:
        keep.append(dict(position=center.tolist(),matrix=orientation(center).tolist()))
    return keep


def objects(out):
    arch = {s['nickname']:s for k,s in sections(SOLAR) if k=='solar'}
    ast = next(s for k,s in sections(AST) if s.get('nickname')=='dyson_smallbox_detail')
    refs = dict(field=DATA/ast['da_archetype'])
    objects = []
    gates = []
    old = []
    for k,s in sections(SYSTEM):
        if k!='object':
            continue
        if s['nickname'].startswith('sphere_shield_gen'):
            old.append(s)
        if s['nickname'].startswith('sphere_ast_') and 'pos' in s:
            x,y,z = vec(s['pos'])
            if x in (-25580,-20630) and -6500<=z<=-5100:
                # BEFORE_LAB_init removes locks 03..06 at the active entrance.
                if s['nickname'] in ['sphere_ast_locked_door%02d'%i for i in range(3,7)]:
                    continue
                gates.append(dict(name=s['nickname'],model=s['archetype'],position=vec(s['pos']),matrix=angles(s)))
        if s['nickname'] in ('sphere_shipping01','sphere_transport01','sphere_transport02',
                             'sphere_transport03','sphere_core_d07','sphere_core_box_b17'):
            objects.append(dict(name=s['nickname'],model=s['archetype'],position=vec(s['pos']),matrix=angles(s)))
    assert len(old)==7 and len(objects)==6
    for k,s in sections(MISSION):
        if k=='msnsolar' and s['nickname'] in ('sphere_laboratory01','lab_shield01','lab_shield02'):
            w,x,y,z = vec(s['orientation'])
            objects.append(dict(name=s['nickname'],model=s['archetype'],position=vec(s['position']),
                                matrix=Rotation.from_quat([x,y,z,w]).as_matrix()))
    assert len(objects)==9
    assert len(gates)==22
    for obj in objects+gates:
        refs[obj['model']] = DATA/arch[obj['model']]['da_archetype']
    meshes = {}
    extra = {}
    maps = {}
    for key,path in refs.items():
        groups,_,warnings = lod_mesh(path)
        assert not warnings
        corners = np.concatenate([g['corners'] for g in groups])
        meshes[key] = corners.astype('<f4')
        libs = [DATA/'SOLAR/Solar_mat_dyson.mat'] if key=='field' else [
            DATA/lib for lib in arch[key]['material_library']]
        for lib in libs:
            library = materials(lib)
            for g in groups:
                mid = g['material']
                mat = library.get(mid)
                if mat and mat['blob']:
                    maps[str(mid)] = mat['name']
                    extra[mat['name']] = np.frombuffer(mat['blob'],dtype='u1')
        extra[key+'_ids'] = np.concatenate([np.full(len(g['corners']),g['material']) for g in groups])
    files = [SYSTEM, MISSION, FIELD, CAMERA, SOLAR, AST, *refs.values()]
    for row in old:
        path = DATA/arch[row['archetype']]['da_archetype']
        groups,_,warnings = lod_mesh(path)
        assert not warnings
        meshes[row['archetype']] = np.concatenate([g['corners'] for g in groups]).astype('<f4')
        row['matrix'] = angles(row)
        row['position'] = vec(row['pos'])
        files.extend([path,path.with_suffix('.sur')])
        _, nodes = mesh.read_tree(path.read_bytes())
        assert not any('/hardpoints/' in key.lower() for key,_ in mesh.walk(nodes))
    np.savez(out/'source/context.npz',**meshes,**extra)
    return dict(models=objects, gates=gates, cells=field_cells(), previous=old, maps=maps,
                hashes={str(p):sha(p) for p in files}),meshes


def hulls(out,report):
    result = []
    clouds = []
    wire = {}
    for row in report['sections']:
        path = out/'assets'/row['sur']['file']
        assert sha(path)==row['sur']['sha256']
        (_,chunks), = sur_check.read_sur(path.read_bytes())
        edges = []
        for _,hull in sur_check.leaf_hulls(dict(chunks)[b'surf']):
            clouds.append((row['name'],hull.points[hull.vertices]+row['position']))
            for i,face in enumerate(hull.simplices):
                for j,adjacent in enumerate(hull.neighbors[i]):
                    if adjacent>i and hull.equations[adjacent,:3] @ hull.equations[i,:3] < .99999:
                        edges.append(hull.points[np.delete(face,j)])
            eq = hull.equations.copy()
            eq[:,3] -= eq[:,:3] @ row['position']
            result.append((row['name'],eq))
        wire[row['name']] = np.array(edges,dtype='<f4')
    np.savez(out/'source/collision.npz',**wire)
    return result,clouds


def distance(points,solids):
    # The largest positive supporting-plane offset bounds Euclidean
    # clearance from below. A negative value denotes actual penetration.
    best = np.full(len(points),np.inf)
    for name,e in solids:
        best = np.minimum(best,(points@e[:,:3].T+e[:,3]).max(axis=1))
    return best


def play_space(clouds):
    # For two convex solids A,B the signed distance from the origin to any
    # separating plane of A-B bounds their clearance from below. Test whole
    # volumes, including ends of pipes and both LODs, without point sampling.
    from scipy.spatial import ConvexHull
    def box(lo,hi):
        return np.array(list(product(*zip(lo,hi))),float)
    entry = box([-21450,-1650,-9900],[-19800,1650,0])
    exit_lane = box([-23100,-1650,4000],[-19800,1650,14850])
    entry_face = box([-21450,-1650,-4950],[-19800,1650,-4950])
    exit_face = box([-23100,-1650,8250],[-19800,1650,8250])
    lab = [-25500,-500,4000]
    launch = [-26500,-500,3800]
    volumes = dict(entry=entry,exit=exit_lane,
                   second_gate=box([-26400,-1650,-9900],[-24750,1650,-3300]),
                   to_lab=np.vstack((entry_face,lab)),
                   from_lab=np.vstack((launch,lab,exit_face)))
    result = {}
    for key,points in volumes.items():
        best = np.inf
        for name,cloud in clouds:
            gap = np.maximum(points.min(0)-cloud.max(0),cloud.min(0)-points.max(0))
            if gap.max()>best:
                continue
            diff = (cloud[:,None,:]-points).reshape(-1,3)
            clearance = ConvexHull(diff).equations[:,3].max()
            if clearance<best:
                best = clearance
                nearest = name
        result[key] = dict(min_m=round(float(best),1),nearest=nearest,points=points.tolist())
    best = np.inf
    for name,cloud in clouds:
        projected = cloud[:,[0,2]]-np.array(lab)[[0,2]]
        poly = ConvexHull(projected)
        if poly.equations[:,2].max()<=0:
            best,nearest = 0.,name
            break
        a = projected[poly.vertices]
        ab = np.roll(a,-1,axis=0)-a
        t = np.clip(-(a*ab).sum(1)/(ab*ab).sum(1),0,1)
        radius = np.linalg.norm(a+ab*t[:,None],axis=1).min()
        if radius<best:
            best,nearest = radius,name
    result['battle'] = dict(min_m=round(float(best-2000),1),nearest=nearest,radius=2000)
    return result


def missions(solids,context,field):
    mission = MISSION.read_text(encoding='cp1251')
    lab = [-25500,-500,4000]
    exit_point = [-20600,0,-4500]
    reload = [-24500,-500,3000]
    launch = [-26500,-500,3800]
    assert all(', '.join(map(str,p)) in mission for p in (exit_point,reload,launch))
    assert '-24500, -500, 3700' in CAMERA.read_text()
    paths = dict(approach=[exit_point,lab], reload=[reload,lab],
                 launch=[lab,launch], explosion_camera=[[-24500,-500,3700],lab],
                 escape_direct=[launch,[-21500,0,13000]])
    for z in (3850,4150):
        for name,p in [('arrival',exit_point),('reload',reload)]:
            paths[name+'_shield_'+str(z)] = [p,[-25500,-382,z]]
    for kind,section in ini(MISSION):
        name = section.get('nickname',[''])[0]
        if kind=='objlist' and name in ('ol_lab_patrol01','ol_lab_patrol02'):
            route = [vec(line.split(',',1)[1].rsplit(',',2)[0]) for line in section['gotovec']]
            paths[name] = [route[-1]]+route
    assert len(paths)==11
    paths['exit_turn'] = [launch,[-23500,-200,5660],[-21450,0,7340],[-21500,0,9000]]
    paths['entry_turn'] = [[-20630,825,-5600],exit_point,lab]
    cells = np.array([c['position'] for c in context['cells']])
    radius = np.max(abs(field[:,:,:3]))
    field_gaps = {}
    for name,x in [('k_lower',(0,245)),('k_upper',(-810,2150))]:
        paths[name] = [K+np.array([*x,z]) for z in [-1630,1510]]
    paths['launch_to_opening'] = [launch,[-21450,0,8250]]
    paths['upper_approach'] = [[-20630,825,-4500],lab]
    paths['lower_approach'] = [[-20630,-825,-4500],lab]
    clearances = {}
    for name,points in paths.items():
        p = np.array(points,float)
        samples = []
        for a,b in zip(p,p[1:]):
            samples.extend(np.linspace(a,b,int(np.ceil(np.linalg.norm(b-a)/10))+1))
        sampled = distance(np.array(samples),solids)
        clearances[name] = round(float(sampled.min()-5),1)
        if name.endswith('_turn'):
            separation = abs(np.array(samples)[:,None,:]-cells).max(axis=2)
            field_gaps[name] = round(float(separation.min()-radius-5),1)
    spawns = [vec(line) for line in re.findall(r'Act_SpawnShip = (?:lab_\w+|alaric_cloak), [^,]+, ([\d., -]+?, [\d.-]+, [\d.-]+),',mission)]
    spawns = [v for v in spawns if len(v)==3 and np.linalg.norm(v-lab)<5000]
    assert len(spawns)>=8
    clearances['spawns'] = round(float(distance(np.array(spawns),solids).min()),1)
    clearances['shield_death_zone'] = round(float(distance(np.array([[-21500,0,2000]]),solids)[0]-180),1)
    return dict(segments=paths,spawns=spawns,lower_bounds=clearances,field_gaps=field_gaps)


def wall_seats(context,model):
    # Shoot along each connector into the actual oriented field geometry.
    wall = np.concatenate([model[:,:,:3]@np.array(c['matrix']).T+c['position'] for c in context['cells']])
    lo,hi = wall.min(1),wall.max(1)
    def test(axis,point,near):
        n = np.argmax(abs(axis))
        xy = [i for i in range(3) if i!=n]
        uv = near[:,:,xy]-point[xy]
        keep = (uv.min(1)<=0).all(1)&(uv.max(1)>=0).all(1)
        tri = near[keep]
        q = uv[keep]
        mat = q[:,1:]-q[:,:1]
        valid = abs(np.linalg.det(mat))>1.e-6
        weights = np.einsum('ni,nij->nj',-q[valid,0],np.linalg.inv(mat[valid]))
        inside = (weights>=-1.e-6).all(1)&(weights.sum(1)<=1.000001)
        s = tri[valid][inside,:,n]
        d = (s[:,0]+((s[:,1:]-s[:,:1])*weights[inside]).sum(1)-point[n])*axis[n]
        return round(float(d[d>=-1400].min()),1)
    readings = {}
    for section in build():
        for index,(label,vertices) in enumerate(zip(section.labels,section.cells)):
            if label not in ('Wall seat','Solid spindle'):
                continue
            ring = ORIGIN+vertices[:16]*AXES
            center = ring.mean(axis=0)
            axis = np.sign(center-(ORIGIN+vertices[16:32]*AXES).mean(0)).round()
            axis[np.ptp(ring,axis=0)>1] = 0
            assert abs(axis).sum()==1
            keep = (hi>=ring.min(0)-1401*abs(axis)).all(1)&(lo<=ring.max(0)+1401*abs(axis)).all(1)
            near = wall[keep]
            points = [center]
            for start,end in zip(ring,np.roll(ring,-1,axis=0)):
                for p in np.linspace(start,end,8,endpoint=False):
                    points.extend([p,.5*(center+p)])
            readings[section.name+'_'+str(index)] = [-test(axis,p,near) for p in points]
    assert len(readings)==12
    return readings


def main():
    out = TOPIC/f'gk_{int(sys.argv[1]):02d}'
    report = json.loads((out/'manifest.json').read_text())
    context,models = objects(out)
    solids,clouds = hulls(out,report)
    report = missions(solids,context,models['field'])
    report['clear_space'] = play_space(clouds)
    print({k:(v['min_m'],v['nearest']) for k,v in report['clear_space'].items()})
    report['seats'] = wall_seats(context,models['field'])
    report['neighbours'] = {}
    for obj in context['models']+context['gates']:
        p = models[obj['model']][:,:,:3].reshape(-1,3) @ obj['matrix'].T+obj['position']
        lo,hi = p.min(0),p.max(0)
        corners = np.array(list(product(*zip(lo,hi))))
        gap = min((corners@eq[:,:3].T+eq[:,3]).min(0).max() for _,eq in solids)
        report['neighbours'][obj['name']] = round(float(gap),1)
    print(report['lower_bounds'],report['field_gaps'],
          {k:min(v) for k,v in report['seats'].items()},report['neighbours'],sep='\n')
    for label,data in [('context',context),('checks',report)]:
        (out/(label+'.json')).write_text(json.dumps(data,indent=2,default=lambda v:v.tolist()),encoding='utf8')
    assert min(report['lower_bounds'].values())>75
    assert min(v['min_m'] for v in report['clear_space'].values())>100
    assert min(report['field_gaps'].values())>75
    assert min(report['neighbours'].values())>0
    assert min(map(min,report['seats'].values()))>0


if __name__=='__main__':
    main()
