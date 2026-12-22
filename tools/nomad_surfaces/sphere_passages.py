"""Verify the assembled passages, with the separate locked doors open and shut."""
from sphere_power_site import orientation
from sphere_sur import *
from sphere_sun_export import ROT, POS, SUN
from sphere_power_site import play_space


def clearance(triangles):
    # Minimum distance of projected triangles to the passage axis, including
    # triangles that contain the origin and triangles parallel to the axis.
    p = triangles[:,:,:2]
    q = np.roll(p,-1,axis=1)
    cross = p[:,:,0]*q[:,:,1]-q[:,:,0]*p[:,:,1]
    if ((cross>1.e-8).all(1)|(cross<-1.e-8).all(1)).any():
        return 0.
    edge = q-p
    t = np.clip(-(p*edge).sum(2)/np.maximum((edge*edge).sum(2),1.e-20),0,1)
    return float(np.linalg.norm(p+t[:,:,None]*edge,axis=2).min())


def field_occupied(point,zones):
    for center,rot,size in zones:
        distance = (point-center)@rot
        if size.size==1:
            if np.linalg.norm(distance)<=size[0]:
                return False
        elif (abs(distance)<=size/2).all():
            return False
    return True


def passages(inventory,raw):
    models = {arch:n for n,row in inventory.items() for arch in row['objects']}
    system = list(sections(SYSTEM))
    field = dict(ini(FIELD))
    assert field['field']['cube_size']==['1650']
    excluded = {n.lower() for n in field['exclusion zones']['exclusion']}
    zones = [(vec(r['pos']),angles(r),vec(r['size'])) for k,r in system
             if k=='zone' and r['nickname'] in excluded]
    assert len(zones)==len(excluded)
    solids = {}
    objects = []
    adapters = defaultdict(list)
    for k,row in system:
        if k!='object':
            continue
        model = models[row['archetype']]
        if model not in BOXES and not model.startswith('sphere_dyson_'):
            continue
        pos = vec(row['pos'])
        rotation = angles(row).round()
        if model=='sphere_dyson_adapter':
            axis = int(np.argmax(abs(rotation[:,2])))
            key = (axis,*np.delete(pos,axis).tolist())
            adapters[key].append(pos[axis])
        objects.append((model,pos,rotation))
    assert len(adapters)==11
    for model in {o[0] for o in objects}|{'dyson_medium_box_fixed2'}:
        solids[model] = np.concatenate(list(faces(surface_data(raw[model]))))
    report = []
    totals = Counter()
    for (axis,u,v),ends in adapters.items():
        assert len(ends)==2
        # Include the exposed adapter lips. Treat all doors as independently
        # removable and also prove that each one blocks its own axis when shut.
        low,high = min(ends)-160,max(ends)+160
        center = np.insert([u,v],axis,(high+low)/2)
        extent = np.insert([100.,100.],axis,(high-low)/2)
        near = list(objects)
        mins = np.floor((center-extent-1100)/1650).astype(int)
        maxs = np.floor((center+extent+1100)/1650).astype(int)
        for cell in product(*(range(i,j+1) for i,j in zip(mins,maxs))):
            point = np.array(cell)*1650+825
            if field_occupied(point,zones):
                near.append(('dyson_medium_box_fixed2',point,orientation(point)))
        gaps = {}
        doors = 0
        for model,pos,rotation in near:
            if (abs(pos-center)>extent+2100).any():
                continue
            t = solids[model]@rotation.T+(pos-center)
            if (t.min((0,1))>extent).any() or (t.max((0,1))<-extent).any():
                continue
            within = (t[:,:,axis].max(1)>=-extent[axis]) & (t[:,:,axis].min(1)<=extent[axis])
            if not within.any():
                continue
            gap = clearance(np.delete(t[within],axis,axis=2))
            if model=='sphere_dyson_locked_door':
                assert gap<.01
                doors += 1
            else:
                gaps[model] = round(min(gap,gaps.get(model,np.inf)),3)
            totals[model] += 1
        report.append(dict(axis='XYZ'[axis],center=center.tolist(),radius=min(gaps.values()),
                           closed_doors=doors,by_model=gaps))
    assert sum(r['closed_doors'] for r in report)==8
    return dict(passages=report,counts=totals,minimum=min(r['radius'] for r in report))


def lab_check(inventory,raw):
    positions = {row['archetype']:vec(row['pos']) for k,row in sections(SYSTEM)
                 if k=='object' and row.get('archetype','').startswith('sph_')}
    checks = {}
    for model,pos in positions.items():
        path = DATA/inventory[model]['path']
        groups,levels,_ = lod_mesh(path)
        assert set(levels)=={0,1,2}
        data = np.concatenate([g['corners'][:,:,:3] for i in levels for g in lod_mesh(path,i)[0]])
        cells = []
        for j,(pid,hull) in enumerate(sur_check.leaf_hulls(surface_data(raw[model]))):
            assert pid==0
            planes = hull.equations
            data = data[((data@planes[:,:3].T+planes[:,3])>.002).any(axis=(1,2))]
            points = hull.points[hull.vertices]
            if model=='sph_sun_emitter':
                assert np.array_equal(pos,POS)
                points = points@ROT.T
            cells.append((str(j),points+pos))
        assert not len(data),(model,len(data))
        gaps = {k:v['min_m'] for k,v in play_space(cells).items()}
        assert min(gaps.values())>0,(model,gaps)
        checks[model] = dict(triangles=levels,gaps=gaps)
    assert len(checks)==17
    return checks
