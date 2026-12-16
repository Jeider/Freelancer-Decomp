"""Offline DX06 UV review. Native controls are taken from the user's open CMP."""
import math
from pathlib import Path
import numpy as np
import li_elite as mesh
import li_pir_elite_cmp as cmp
import li_pir_elite_sur as sur
import li_pir_elite_native as native
import li_pir_elite_verify as verify
from li_pir_elite_release import WORK,DONOR,NAME,SWITCH,DAMAGE,cap_path,sha,read,extract
from li_pir_elite_release import WINGS,physical
from li_pir_elite_uv import measure,pylon,BASE,OUT,ASSETS,SHIP,REVIEW,PALETTE,SAMPLE,HULL,prepare,write


def controls(data):
    hp=extract(SAMPLE)['hardpoints']
    assert len(hp)==56
    # DX06 tilts the Defender nose around native X. Rotate the two bases
    # with it, retaining the manually reviewed local positions and limits.
    angle=math.radians(3.35)
    c,s=math.cos(angle),math.sin(angle)
    tilt=np.array([[1,0,0],[0,c,s],[0,-s,c]])
    frame=next(o for o in data['ship'][0] if o['label']=='Defender frame')
    checked={}
    for name,side in [('HpWeapon01',1),('HpWeapon02',-1)]:
        h=next(h for h in hp if h['name']==name)
        original=np.array(h['values']['Orientation']).reshape(3,3)
        basis=(tilt@original).astype('<f4')
        plate=[np.array(t)[:,:3] for m,t in frame['faces'] if m=='weaponplate2'
               and np.min(np.array(t)[:,0]*side)>.8]
        assert len(plate)==2
        corners=np.unique(np.vstack(plate),axis=0)
        assert len(corners)==4
        normal=np.cross(plate[0][1]-plate[0][0],plate[0][2]-plate[0][0])
        normal/=np.linalg.norm(normal)
        error=np.linalg.norm(normal-basis[:,1])
        assert error<.002 and np.linalg.det(basis)>.99999
        assert np.allclose(basis.T@basis,np.eye(3),atol=2.e-6)
        position=np.array(h['values']['Position'])
        checked[name]=dict(normal=normal.tolist(),old=original.tolist(),new=basis.tolist(),
            error=error,position=position.tolist(),offset=float((position-corners.mean(0))@normal))
        leaf=next(n for n in h['tree']['children'] if n['name']=='Orientation')
        leaf['hex']=basis.tobytes().hex()
        h['values']['Orientation']=basis.ravel().tolist()
    return hp,checked


def groups(levels):
    return [{(o['part'],o['label']):[(m,np.array(t)) for m,t in o['faces']] for o in level}
            for level in levels]


def export():
    assert not SHIP.exists() and not REVIEW.exists()
    assert sha(SAMPLE)=='01be8d0e7cc1ca426670def930cf895d06ee49c4a62a30808da7fb1365b212b1'
    source=read(WORK/'manifest.json')
    for file in (DONOR,DONOR.with_suffix('.sur')):
        assert sha(file) in source['source'].values()
    sources={str(p):sha(p) for p in (WORK/'levels.json',SAMPLE,PALETTE,DONOR,DONOR.with_suffix('.sur'))}
    previous=read(BASE/'manifest.json')
    old_cmp=BASE/'li_pir_elite_uv02_open.cmp'
    assert sha(old_cmp)==previous['review']['sha256']
    assert sha(BASE/'assets'/SHIP.name)==previous['animated']['sha256']
    assert sha(BASE/'levels.json')==previous['levels']
    assert sources[str(PALETTE)]==previous['source'][str(PALETTE)]
    blend=BASE/'li_pir_elite_uv02.blend'
    assert sha(blend)==read(BASE/'blender.json')['scene']
    for path in (old_cmp,BASE/'assets'/SHIP.name,BASE/'levels.json',blend):
        sources[str(path)]=sha(path)
    OUT.mkdir(exist_ok=True)
    data,stats=prepare()
    old=read(BASE/'levels.json')
    assert data['materials']==old['materials']
    assert data['lines']==old['lines'] and data['origins']==old['origins']
    for i,(level,baseline) in enumerate(zip(data['ship'],old['ship'],strict=True)):
        counts=[0,0]
        for obj,prior in zip(level,baseline,strict=True):
            assert (obj['label'],obj['part'])==(prior['label'],prior['part'])
            for face,ref in zip(obj['faces'],prior['faces'],strict=True):
                if face==ref:
                    continue
                assert obj['label']=='Airframe' and face[0]==HULL
                tri=np.array(face[1])
                assert np.array_equal(tri[:,:6],np.array(ref[1])[:,:6])
                assert np.array_equal(tri[:,6:]*1024,pylon(ref[0],tri))
                assert np.linalg.det(tri[1:,6:]-tri[:1,6:])*tri[0,0]>0
                counts[int(tri[0,0]>0)]+=1
        assert counts==([13,13],[6,7],[2,2])[i],(i,counts)
    write(OUT/'materials.json',data['materials'])
    hp=extract(old_cmp)['hardpoints']
    checked=previous['updated']
    ASSETS.mkdir(exist_ok=True)
    write(OUT/'levels.json',data,None)
    write(OUT/'mapping.json',stats)
    header,_=mesh.read_tree(SAMPLE.read_bytes())
    levels=groups(data['ship'])
    lines=data['lines']
    report=dict(name=NAME,source=sources,levels=sha(OUT/'levels.json'),ranges=SWITCH,
                triangles=[sum(map(len,g.values())) for g in levels],wire=sum(map(len,lines.values())),
                updated=checked,external_mat=str(PALETTE))
    assert report['triangles']==source['triangles'] and report['wire']==source['wire']
    report['review']=cmp.export(header,REVIEW,levels,hp,lines,False,HULL)
    report['animated']=cmp.export(header,SHIP,levels,hp,lines,True,HULL)
    report['caps']={p:cmp.damage_model(header,p,groups(v),ASSETS/cap_path(p).name)
                    for p,v in data['caps'].items()}
    assert len({r['salt'] for r in [report['animated'],report['review'],*report['caps'].values()]})==7
    write(OUT/'manifest.json',report)
    write(OUT/'controls.json',extract(SHIP))
    sur.build(OUT,SHIP,REVIEW)


def check_skin(objects,cap,part):
    # Compare decoded 3DB corners to the intact VMesh triangle, not the
    # Python clipping inputs. Both shells are expressed in flight space.
    native=[(m,np.array(t)) for o in objects if physical(o['part'])==part
            and o['label']!='Wing seat' for m,t in o['faces']]
    kept=[]
    stretch=[]
    pixels=[]
    for o in cap:
        for mat,pts in o['faces']:
            t=np.array(pts)
            if o['label']!='Original skin':
                assert mat=='pir_Li_dmg'
                density,ratio=measure(t,t[:,6:]*1024)
                assert abs(density-144)<.1 or abs(density-134)<.1
                stretch.append(ratio)
                continue
            kept.append(t)
            for name,src in native:
                if mat!=name or not np.allclose(t[0,3:6],src[0,3:6],atol=1.e-6):
                    continue
                basis=src[1:,:3]-src[:1,:3]
                uvw=(t[:,:3]-src[:1,:3])@np.linalg.pinv(basis)
                w=np.column_stack([1-uvw.sum(1),uvw])
                if w.min() < -.0001 or np.max(abs(w@src[:,:3]-t[:,:3]))>.000002:
                    continue
                err=np.max(abs(w@src[:,6:]-t[:,6:]))*1024
                if err<.005:
                    pixels.append(float(err))
                    break
            else:
                raise AssertionError((part,mat,t))
    assert max(stretch)<1.001
    result=dict(triangles=len(kept)+len(stretch),original=len(kept),
                uv_max_error_px=max(pixels),char_max_aspect=max(stretch))
    if part in WINGS:
        def area(tris):
            a=np.array(tris)[:,:,:3]
            y=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])[:,1]
            return np.maximum(y,0).sum()/2
        result['wing_fraction']=area(kept)/area([t for m,t in native])
        assert result['wing_fraction']>.20
    return result


def check():
    report=read(OUT/'manifest.json')
    data=read(OUT/'levels.json')
    for path,digest in report['source'].items():
        assert sha(Path(path))==digest
    assert sha(OUT/'levels.json')==report['levels']
    points=extract(BASE/'li_pir_elite_uv02_open.cmp')['hardpoints']
    review=verify.read_model(REVIEW,report['review'],data['ship'],data['lines'],points=points)
    flat=verify.read_model(SHIP,report['animated'],data['ship'],data['lines'],points=points)
    scripts=verify.motion(flat,review)
    assert sha(SHIP.with_suffix('.sur'))==report['sur']['sha256']
    for p in DAMAGE:
        file=ASSETS/cap_path(p).name
        verify.read_model(file,report['caps'][p],data['caps'][p],part=p)
        assert sha(file.with_suffix('.sur'))==report['caps'][p]['sur_sha256']
    assert sha(SHIP.with_suffix('.sur'))==sha(BASE/'assets'/SHIP.with_suffix('.sur').name)
    seams=[]
    damage=[]
    for i,objs in enumerate(data['ship']):
        caps={p:levels[i] for p,levels in data['caps'].items()}
        seams.append(verify.check_damage(objs,caps,i))
        damage.append({p:check_skin(objs,caps[p],p) for p in DAMAGE})
    write(OUT/'verified.json',dict(ships=[sha(SHIP),sha(REVIEW)],levels=report['levels'],
          wire=report['wire'],controls=len(points),clips=scripts,seams=seams,states=96,damage=damage))
    write(OUT/'native.json',dict(probe=sha(native.PROBE),dll=sha(native.DLL),
          review=native.check(REVIEW,False,OUT),animated=native.check(SHIP,True,OUT)))
    print(report['triangles'],report['wire'],seams[0])


if __name__=='__main__':
    export()
    check()
