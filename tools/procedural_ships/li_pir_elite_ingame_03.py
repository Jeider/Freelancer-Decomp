"""DX06 third game review. Wing seats and flat cheek louvres. Offline only."""
import numpy as np
from li_pir_elite_ingame_02 import (
    OUT as BASE, SHIP, DATA, FOLDER, MAT, HULL, mesh, cmp, sur, verify, native, native_wire,
    ORIGINS, WINGS, DAMAGE, decode, groups, check_skin, cap_path, sha, read, write, extract, crc)
from li_freighter_lf47_09_hp_fit import MODELS,prop

OUT=BASE.parent/'ingame_03'
MODEL=OUT/SHIP.name
REVIEW=OUT/'li_pir_elite_open.cmp'
BLEND=BASE/'li_pir_elite_ingame_02.blend'
PAIR=('HpWeapon03','HpWeapon04')
SLOTS='pir_liberty3_256'


def unit(v):
    return v/np.linalg.norm(v)


def vents(objects):
    body=next(o for o in objects if o['label']=='Airframe')
    # Both sides use one mirrored chart. Work in the positive half of the ship.
    panel=[np.array(t) for m,t in body['faces'] if m==SLOTS and t[0][0]>0]
    assert len(panel)==2
    points=np.unique(np.vstack(panel)[:,:3],axis=0)
    assert len(points)==4 and points[:,2].max()<-2
    old=[]
    for tri in panel:
        a,b,c=tri[:,:3]
        old.append(unit(np.cross(b-a,c-a)))
    # Fit only the depth of the grille. Leave the mouth and bezel untouched.
    plane=np.column_stack([np.ones(4),points[:,1:]])
    fit=np.linalg.lstsq(plane,points[:,0],rcond=None)[0]
    inset=points.copy()
    inset[:,0]=plane@fit
    normal=unit(np.array([1.,-fit[1],-fit[2]]))
    up=unit(inset[inset[:,1]>.35].mean(0)-inset[inset[:,1]<.35].mean(0))
    right=unit(np.cross(normal,up))
    # Use only the uninterrupted fins on Liberty 3. The physical surround
    # already supplies all four borders. The two triangles share one plane.
    chart=inset@np.column_stack([right,-up])
    chart-=(chart.max(0)+chart.min(0))*.5
    uv=(chart*158+[599,139])/1024
    assert (uv*1024>[555,34]).all() and (uv*1024<[643,246]).all()
    coords={tuple(p):(q,tex) for p,q,tex in zip(points,inset,uv)}
    changed=[]
    for i,(mat,face) in enumerate(body['faces']):
        touched=False
        for vertex in face:
            x,y,z=vertex[:3]
            key=(abs(x),y,z)
            if key not in coords:
                continue
            q,tex=coords[key]
            vertex[0]=float(np.sign(x)*q[0])
            if mat==SLOTS:
                vertex[6:8]=tex.tolist()
            touched=True
        if touched:
            changed.append(i)
    assert len(changed)==20
    # Keep one normal per existing wall quad for clean edges at the corners.
    for i,j in zip(changed[::2],changed[1::2]):
        assert body['faces'][i][0]==body['faces'][j][0]
        area=[]
        for k in (i,j):
            a,b,c=np.array(body['faces'][k][1])[:,:3]
            area.append(np.cross(b-a,c-a))
        axis=unit(sum(area))
        for k in (i,j):
            for v in body['faces'][k][1]:
                assert axis@v[3:6]>.95
                v[3:6]=axis.tolist()
    return dict(faces=changed,old_angle=float(np.degrees(np.arccos(old[0]@old[1]))),
                max_depth=float(abs(inset-points).max()),pixels=(uv*1024).tolist())


def seat(objects,part):
    pad=next(o for o in objects if o['part']==part and o['label']=='Wing seat')
    top=[np.array(t)[:,:3] for _,t in pad['faces'] if np.ptp(np.array(t)[:,1])<1.e-6]
    assert len(top)==2
    corners=np.unique(np.vstack(top),axis=0)
    assert corners.shape==(4,3) and np.allclose(np.ptp(corners,axis=0),[.45,0,.45])
    a,b,c=top[0]
    assert np.allclose(unit(np.cross(b-a,c-a)),[0,1,0])
    return corners.mean(0)


def fit(points,levels):
    changes={}
    for name in PAIR:
        hp=next(h for h in points if h['name']==name)
        owner=hp['owner']
        assert owner.endswith('wing3_lod1')
        centers=np.array([seat(lod,owner) for lod in levels])
        assert np.allclose(centers,centers[0])
        pos=np.array(hp['values']['Position'],'<f4')
        old=np.array(hp['values']['Orientation']).reshape(3,3)
        assert np.allclose(ORIGINS[owner]+pos-centers[0],[0,.006,0],atol=1.e-6)
        changes[name]=dict(before=hp['values'].copy(),center=centers[0].tolist(),
                           tilt=float(np.degrees(np.arccos(old[1,1]))))
        pos[1]=centers[0,1]-ORIGINS[owner][1]
        for field,value in [('Position',pos),('Orientation',np.eye(3,dtype='<f4').ravel())]:
            leaf=next(c for c in hp['tree']['children'] if c['name']==field)
            leaf['hex']=value.tobytes().hex()
            hp['values'][field]=value.tolist()
        changes[name]['after']=hp['values'].copy()
    return changes


def collision(data):
    sets,sections=sur.regions(data['ship'][0])
    ids,equipment=sur.equipment(sets,MODEL,REVIEW)
    hulls=sum(sets.values(),[])
    hulls.append(sur.shield(hulls))
    ids['Root'].add(crc('HpMount'))
    raw=sur.HEADER+sur.bc.chunk(crc('Root'),hulls,set.union(*ids.values()),True)
    for part in DAMAGE:
        local=[sur.bc.sur.make_hull(h.points-ORIGINS[part],h.hull_id) for h in sets[part]]
        raw+=sur.bc.chunk(crc(part),local,ids[part])
    sur.check(raw)
    result=read(BASE/'collision.json')
    assert result['sections']==sections and result['equipment']==equipment
    assert result['donor']==sha(sur.DONOR.with_suffix('.sur'))
    result['main']=sur.bc.verify(MODEL.with_suffix('.sur'),raw)
    result['cmp']=sha(MODEL)
    write(OUT/'collision.json',result)
    return result['main']


def build():
    assert not any(p.exists() for p in (MODEL,REVIEW,MODEL.with_suffix('.sur')))
    prior=read(BASE/'manifest.json')
    assert sha(SHIP)==prior['animated']['sha256']
    mat_hash=sha(MAT)
    assert sha(BLEND)==read(BASE/'blender.json')['scene']
    assert sha(BASE/'levels.json')==prior['levels']
    for name,value in read(BASE/'installation.json')['files'].items():
        assert sha(DATA/FOLDER/name)==value,name
    current=extract(SHIP)
    assert current==read(BASE/'installed_controls.json')
    data=read(BASE/'levels.json')
    # The author revised the shared palette after the last installation.
    # Check the atlas images while taking current Dc for both offline views.
    from PIL import Image
    from li_pir_elite_release import audit
    table=audit.material_table([MAT])
    for key,info in data['materials'].items():
        mat=table[crc(key)]
        assert mat['texture']==info['texture'] and 'Et' not in mat['kind']
        if info['image']:
            with Image.open(BASE.parent/'uv_03'/info['image']) as reference:
                assert reference.convert('RGB').tobytes()==mat['image'].convert('RGB').tobytes()
        info['colour']=mat['colour'].tolist()
    assert sha(MAT)==mat_hash
    changes=fit(current['hardpoints'],data['ship'])
    grilles=[vents(level) for level in data['ship']]
    OUT.mkdir(exist_ok=True)
    write(OUT/'levels.json',data,None)
    header,_=mesh.read_tree(SHIP.read_bytes())
    levels=groups(data['ship'])
    animated=cmp.export(header,MODEL,levels,current['hardpoints'],data['lines'],True,HULL)
    review=cmp.export(header,REVIEW,levels,current['hardpoints'],data['lines'],False,HULL)
    assert len({animated['salt'],review['salt'],prior['animated']['salt'],prior['review']['salt']})==4
    write(OUT/'controls.json',extract(MODEL))
    hull=collision(data)
    report=dict(name=prior['name'],source_cmp=sha(SHIP),source_sur=sha(SHIP.with_suffix('.sur')),
                source_blend=sha(BLEND),source_mat=sha(MAT),levels=sha(OUT/'levels.json'),
                animated=animated,review=review,sur=hull,assets={MODEL.name:sha(MODEL),
                MODEL.with_suffix('.sur').name:hull['sha256']},caps=prior['caps'],wire=prior['wire'],
                triangles=prior['triangles'],ranges=prior['ranges'],exhaust=prior['exhaust'],
                changes=changes,vents=grilles)
    write(OUT/'manifest.json',report)
    print(report['assets'],grilles[0])


if __name__=='__main__':
    build()
