"""Read back the staged models and test their surfaces and animations offline."""
from collections import Counter
import os
from pathlib import Path
import subprocess
import numpy as np
from scipy.spatial import ConvexHull
import check_bhf20_native as native
from bh_freighter_release import (
    WORK, INSTALLED, ASSETS, NAME, MAT, SIDES, WINGS, ENGINES, PARENT, RECEIVERS,
    mesh, audit, proto, extract, source, group, read, save, sha,
)


def load(info,levels,materials,identities):
    path = Path(info['path'])
    assert sha(path)==info['sha256']
    _,nodes = mesh.read_tree(path.read_bytes())
    flat = {key.lower():n.blob for key,n in mesh.walk(nodes)}
    assert not any('material library' in k or 'texture library' in k for k in flat)
    library = mesh.child(nodes[0],'VMeshLibrary')
    models = {}
    for item in library.children:
        crc = mesh.crc(item.name)
        assert info['salt'] in item.name and crc not in identities
        identities.add(crc)
        if not item.name.endswith('_wire.vms'):
            models[crc] = audit.decode(mesh.child(item,'VMeshData').blob)
    if path.suffix=='.cmp':
        components = extract(path)['components']
        joints = proto.full.constructs(flat)
        channels = proto.full.channels(flat,joints)
        assert len(joints)==9 and len(channels)==(6 if info['animated'] else 0)
        assert all(j['parent']==PARENT.get(j['name'],'Root') for j in joints)
        assert all(c['finite'] and c['native_size_valid'] and c['bound_joint'] and
                   c['monotonic_times'] and not c.get('parent_mismatch') for c in channels)
    else:
        components = {'':levels[0][0]['owner']}
    assert len(models)==3*len(components)
    result = []
    for i,level in enumerate(levels):
        bodies = {}
        for file,owner in components.items():
            prefix = '/\\/'
            if file:
                prefix += file.lower()+'/'
            ref = flat[prefix+'multilevel/level'+str(i)+'/vmeshpart/vmeshref']
            groups = audit.extract(ref,models)
            expected = group([o for o in level if o['owner']==owner])
            assert len(groups)==len(expected)
            for before,after in zip(expected,groups):
                assert before['material']==after['material'] and after['material'] in materials
                assert np.array_equal(before['corners'],after['corners'])
                assert np.isfinite(after['corners']).all()
            bodies[owner] = np.concatenate([g['corners'] for g in groups])
        result.append(bodies)
    return result


def topology(t):
    p = t[:,:,:3].astype(float)
    uv = t[:,:,6:].astype(float)
    assert np.abs(np.linalg.det(uv[:,1:]-uv[:,:1])).min()>1e-10
    normals = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    assert np.all(np.sum(normals*t[:,0,3:6],axis=1)>1.e-10)
    edges = Counter((tuple(a),tuple(b)) for tri in p for a,b in zip(tri,np.roll(tri,1,axis=0)))
    assert all(n==1 and edges[b,a]==1 for (a,b),n in edges.items())
    assert np.sum(np.cross(p[:,0],p[:,1])*p[:,2])/6>0


def clearance(bodies,hp,origins):
    # Intersect the actual exported faces with the horizontal plane of the HP.
    # A segment crosses the allowed sector if it meets either boundary ray
    # or has an endpoint inside. Test both wing positions at every distance.
    checks = []
    for i,sign in enumerate((-1,1)):
        h = hp['HpTurret0'+str(i+2)]
        values = h['values']
        assert np.allclose(values['Orientation'],np.eye(3).flatten())
        assert h['owner']==SIDES[i]
        angles = sorted([-sign*np.degrees(values[k][0]) for k in ('Min','Max')])
        assert np.allclose(angles,[-15,75])
        for offset in (0,1.02):
            world = []
            for owner,t in bodies.items():
                points = t[:,:,:3]+origins[owner]
                if owner in WINGS:
                    points[:,:,0] += offset if owner==WINGS[0] else -offset
                world.append(points)
            a = np.concatenate(world)-values['Position']
            a[:,:,0] *= sign
            b = np.roll(a,1,axis=1)
            mask = (a[:,:,1]>=0)!=(b[:,:,1]>=0)
            p,q = a[mask],b[mask]
            points = p-(q-p)*(p[:,1]/(q-p)[:,1])[:,None]
            segments = points[:,[0,2]].reshape(-1,2,2)
            v = np.degrees(np.arctan2(points[:,0],-points[:,2]))
            assert not np.any((v>=angles[0]) & (v<=angles[1]))
            for theta in np.radians(angles):
                u = segments @ [np.cos(theta),np.sin(theta)]
                forward = segments @ [np.sin(theta),-np.cos(theta)]
                crosses = u[:,0]*u[:,1]<0
                t = u[crosses,0]/(u[crosses,0]-u[crosses,1])
                assert not np.any(forward[crosses,0]*(1-t)+forward[crosses,1]*t>0)
            checks.append(dict(name=h['name'],offset=offset,clear=True,nearest_edges=[
                float(v[v<0].max()),float(v[v>0].min())]))
    return checks


def standalone(manifest,hp,origins):
    cache = native.CACHE
    env = os.environ.copy()
    env['PATH'] = str(native.GAME/'bin')+';'+env['PATH']
    def run(*argv):
        r = subprocess.run([str(x) for x in argv],env=env,cwd=cache,capture_output=True,timeout=30)
        assert r.returncode==0,(argv,r.stdout[-370:],r.stderr[-240:])
        return r.stdout.decode(errors='replace')
    checks = {}
    for path in ASSETS.glob('*.sur'):
        log = run(native.ROOT/'src/obj/train_sur_check/check.exe',path)
        assert 'PASS' in log
        checks[path.name] = log.splitlines()[-1]
    for path in ASSETS.glob('*.3db'):
        log = run(cache/'check.exe',native.INI,path,'review')
        assert 'HP Root dpconnect' in log
        checks[path.name] = 'Native DpConnect'
    # Existing read-only RendComp harness without the optional station dock test.
    wire_cache = cache.parent/'depot_terminal_native'
    for info in manifest['exports']:
        expected = [str(len(origins))]
        for name,value in origins.items():
            local = value.copy()
            if info['animated'] and name in WINGS:
                local[0] += 1.02 if name==WINGS[0] else -1.02
            expected.append(name+' '+' '.join(map(str,local)))
        points = [h for h in hp.values() if h['owner']=='Root']
        expected.append(str(len(points)))
        for h in points:
            v = h['values']
            expected.append(h['name']+' '+' '.join(map(str,v['Position']+v['Orientation'])))
        wire = [k+' '+str(r['edges']) for k,r in info['resources'].items() if r.get('edges')]
        expected += [str(len(wire)),*wire]
        target = cache/'ship_wire.txt'
        target.write_text('\n'.join(expected)+'\n',encoding='utf8')
        log = run(wire_cache/'check.exe',wire_cache/'dacom.ini',info['path'],target)
        assert log.count('PASS WIRE')==len(wire)
        checks[Path(info['path']).name] = wire
    return checks


def check_recesses(data,origins):
    charts = {}
    entries = read(WORK/'uv.json')
    assert len(entries)==52
    for entry in entries:
        owner,label = entry['owner'],entry['label']
        faces = next(o['triangles'] for o in data['objects'] if o['owner']==owner and o['label']==label)
        first,n = entry['first'],4*entry['sides']
        textures = [data['materials'][m]['texture'] for m in entry['materials']]
        assert len(set(textures))==3
        for i,(mat,tri) in enumerate(faces[first:first+n+entry['bed']]):
            band = 2 if i>=n else (i%4)//2
            assert mat==entry['materials'][band]
            if label in ('Centre intake','Aft service hatch') or (label=='Continuous dorsal fairing' and first==222):
                continue
            for v in tri:
                x,y,z = np.round(origins[owner]+v[:3],5)
                key = (label.removeprefix('port ').removeprefix('starboard '),abs(x),y,z,band)
                pair = charts.setdefault(key,[set(),set()])
                pair[int(x>0)].add((mat,*np.round(v[6:],5)))
    assert all(port==starboard for port,starboard in charts.values())
    return dict(recesses=len(entries),matched_corner_sets=len(charts),distinct_diffuse_maps=True)


def check_uv_changes(levels,uv):
    baseline = [read(INSTALLED/'geometry.json')['objects'],
                read(INSTALLED/'medium.json'),read(INSTALLED/'far.json')]
    changes = []
    ratios = []
    for before,after in zip(baseline,levels):
        assert len(before)==len(after)
        changed = {}
        worst = 1.
        for old,obj in zip(before,after):
            assert (obj['owner'],obj['label'])==(old['owner'],old['label'])
            if old['triangles']==obj['triangles']:
                continue
            assert len(old['triangles'])==len(obj['triangles'])
            count = 0
            for a,b in zip(old['triangles'],obj['triangles']):
                if a!=b:
                    assert [v[:6] for v in a[1]]==[v[:6] for v in b[1]]
                    corners = np.array(b[1])
                    edges = corners[1:]-corners[0]
                    gradient = np.linalg.pinv(edges[:,:3])@edges[:,6:]
                    high,low = np.linalg.svd(gradient,compute_uv=False)
                    assert 0<low and high/low<1.3,(obj['label'],high,low)
                    worst = max(worst,float(high/low))
                    count += 1
            changed[obj['label']] = count
        changes.append(changed)
        ratios.append(worst if changed else None)
    assert not changes[2]
    uv['changed_triangles'] = changes
    uv['max_changed_aspect'] = ratios


def check_refit(hp,levels,origins):
    previous = INSTALLED/'assets'/(NAME+'.cmp')
    assert sha(previous)==read(INSTALLED/'validation.json')['files'][previous.name]
    original = {h['name']:h for h in extract(previous)['hardpoints']}
    assert hp.keys()==original.keys()
    for name,h in hp.items():
        old = original[name]
        assert (h['owner'],h['kind'])==(old['owner'],old['kind'])
        assert h['tree']==old['tree'],name
    positions = {name:hp[name]['values']['Position']
                 for name in ('HpPilot','HpEngineGlow','HpEngine01','HpEngine02')}
    assert abs(positions['HpPilot'][1]-.84)<1.e-6
    gaps = {}
    for i,owner in enumerate(ENGINES):
        mount = positions[f'HpEngine0{i+1}']
        assert hp[f'HpEngine0{i+1}']['owner']==owner
        assert abs(positions['HpEngineGlow'][2]-origins[owner][2]-mount[2])<1.e-5
        gaps[owner] = []
        for level in levels:
            grille = np.vstack([tri for o in level if o['owner']==owner and o['label'] in ('Exhaust bell','Bell')
                                for mat,tri in o['triangles'] if mat=='engine_grill01'])
            gap = mount[2]-grille[:,2]
            assert 0<gap.min()<=gap.max()<.01
            gaps[owner].append([float(gap.min()),float(gap.max())])
    return dict(previous=sha(previous),positions=positions,exhaust_gap=gaps)


def main():
    before = source()
    manifest = read(WORK/'manifest.json')
    data = read(WORK/'geometry.json')
    levels = [data['objects'],read(WORK/'medium.json'),read(WORK/'far.json')]
    origins = {k:np.array(o['origin'],float) for k,o in data['parts'].items()}
    report = read(WORK/'native_check.json')
    materials = audit.material_table([MAT])
    used = {}
    for info in data['materials'].values():
        mat = materials[mesh.crc(info['name'])]
        assert mat['name']==info['name'] and mat['texture']==info['texture']
        assert not mat['texture'] or mat['image'] is not None
        used[mesh.crc(info['name'])] = mat['name']
    for objects in levels:
        for obj in objects:
            for name,t in obj['triangles']:
                info = data['materials'][name]
                if 'metal' in (info['name']+info['texture']).lower():
                    assert obj['label'] in ('Roof hatch','Cargo bay')
    uv = check_recesses(data,origins)
    check_uv_changes(levels,uv)
    identities = set()
    for model,check in zip(manifest['exports'],report['checks']):
        assert check['sha256']==model['sha256']
        bodies = load(model,levels,used,identities)
        hp = {h['name']:h for h in extract(Path(model['path']))['hardpoints']}
        refit = check_refit(hp,levels,origins)
        for name,h in hp.items():
            assert h['owner']=={'HpTurret02':SIDES[0],'HpTurret03':SIDES[1],
                                'HpTurret05':SIDES[1]}.get(name,before[name]['owner'])
            if name not in ('HpWeapon01','HpTurret02','HpTurret03'):
                assert h['tree']==before[name]['tree']
        assert hp['HpTurret03']['values']['Position']==before['HpTurret03']['values']['Position']
        assert np.array_equal(hp['HpTurret02']['values']['Position'],
                              np.array(hp['HpTurret03']['values']['Position'])*[-1,1,1])
        pad = next(o for o in levels[0] if o['label']=='HpWeapon01 seat')
        point = hp['HpWeapon01']['values']['Position']
        bottom,top = proto.intersections([dict(groups=group([pad]))],1,np.array(point)[[0,2]])
        assert abs(bottom-point[1])<1e-5
        hull = [o for o in levels[0] if o['label']=='Ventral keel']
        keel,_ = proto.intersections([dict(groups=group(hull))],1,np.array(point)[[0,2]])
        assert top>keel>bottom
    visibility = [clearance(b,hp,origins) for b in bodies]
    areas = {}
    for owner,cap in read(WORK/'caps.json').items():
        loaded = load(manifest['caps'][owner],cap['levels'],used,identities)
        for level in loaded:
            topology(level[owner])
        if owner in SIDES:
            wing = WINGS[SIDES.index(owner)]
            area = 0
            for key in (owner,wing):
                xyz = bodies[0][key][:,:,:3].reshape(-1,3)+origins[key]
                area += ConvexHull(xyz[:,[0,2]]).volume
            remnant = loaded[0][owner][:,:,:3].reshape(-1,3) @ np.array(cap['rotation']).T+cap['origin']
            areas[owner] = ConvexHull(remnant[:,[0,2]]).volume/area
    assert len(set(m['salt'] for m in [*manifest['exports'],*manifest['caps'].values()]))==6
    tests = standalone(manifest,hp,origins)
    files = {f.name:sha(f) for f in ASSETS.iterdir() if f.is_file()}
    assert len(files)==10
    assert all(sha(Path(p))==digest for p,digest in manifest['sources'].items())
    assert sha(WORK/(NAME+'.blend'))==read(WORK/'scene.json')['sha256']
    save('validation.json',dict(files=files,materials=list(used.values()),native=tests,
        private_resource_crcs=len(identities),hardpoints=len(hp),changed_values=[],
        refit=refit,uv=uv,
        closure_all_caps=True,area_convex_estimate=areas,triangle_roundtrip=True,clearance=visibility,
        pilot_controls=sha(proto.OUT.with_name('bhf20_cmp_03')/proto.REVIEW.name),
        installed=False),True)
    print('Checked',len(files),'assets,',len(identities),'resources,',areas)


if __name__=='__main__':
    main()
