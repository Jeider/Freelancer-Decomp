"""Read the exported DX06 CMP and SUR, including static game prop contact and both grilles."""
from collections import defaultdict
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
from scipy.spatial import cKDTree, ConvexHull
from li_pir_elite_ingame_03 import (
    BASE,OUT,SHIP,MODEL,REVIEW,DAMAGE,cap_path,verify,check_skin,sur,sha,read,write,extract,MAT,
    native,native_wire,decode,PAIR,ORIGINS,crc,SLOTS,fit,seat,MODELS,prop)


def check_hulls():
    def surfaces(path):
        result=defaultdict(list)
        for part,rows in sur.bc.sur_parts(path.read_bytes()):
            for key,points in sur.bc.read_hulls(dict(rows)[b'surf']):
                result[part,key].append(points)
        return {key:np.vstack(rows) for key,rows in result.items()}
    old=surfaces(SHIP.with_suffix('.sur'))
    new=surfaces(MODEL.with_suffix('.sur'))
    assert old.keys()==new.keys()
    root=crc('Root')
    mount=crc('HpMount')
    shield=ConvexHull(new[root,mount]).equations
    changed=[]
    for (part,key),points in new.items():
        previous=old[part,key]
        if part==root and key!=mount:
            assert np.max(points@shield[:,:3].T+shield[:,3])<.0002
        if key in (mount,crc(PAIR[0]),crc(PAIR[1])):
            changed.append([part,key])
            continue
        assert np.max(cKDTree(previous).query(points)[0])<.0001
        assert np.max(cKDTree(points).query(previous)[0])<.0001
    assert len(changed)==5
    sur.check(MODEL.with_suffix('.sur').read_bytes())
    return changed


def check_vents(data):
    results=[]
    for level in data['ship']:
        obj=next(o for o in level if o['label']=='Airframe')
        sides=[]
        for sign in (-1,1):
            panels=[np.array(t) for m,t in obj['faces'] if m==SLOTS and sign*t[0][0]>0]
            assert len(panels)==2
            xyz=np.vstack(panels)[:,:3]
            uv=np.vstack(panels)[:,6:]*1024
            assert np.min(uv[:,0])>555 and np.max(uv[:,0])<643
            assert np.min(uv[:,1])>34 and np.max(uv[:,1])<246
            # One map for the entire trapezoid including the triangle diagonal.
            M=np.column_stack([uv,np.ones(len(uv))])
            axes=np.linalg.lstsq(M,xyz,rcond=None)[0]
            error=float(np.max(abs(M@axes-xyz)))
            scales=np.linalg.svd(axes[:2],compute_uv=False)
            assert error<1.e-6 and np.allclose(scales*158,1,atol=.00001)
            sides.append(dict(error=error,texels_per_meter=(1/scales).tolist()))
        results.append(sides)
    return results


def check_fit(data):
    hp={h['name']:h for h in extract(MODEL)['hardpoints']}
    old={h['name']:h for h in extract(SHIP)['hardpoints']}
    for name in hp:
        assert hp[name]['owner']==old[name]['owner'] and hp[name]['kind']==old[name]['kind']
        for before,after in zip(old[name]['tree']['children'],hp[name]['tree']['children'],strict=True):
            if before!=after:
                assert name in PAIR and before['name']==after['name'] in ('Position','Orientation')
    for name in PAIR:
        marker=hp[name]
        owner=marker['owner']
        up=np.array(marker['values']['Orientation']).reshape(3,3)[:,1]
        assert np.array_equal(up,[0,1,0])
        for level in data['ship']:
            assert np.linalg.norm(ORIGINS[owner]+marker['values']['Position']-seat(level,owner))<.000002
    # Compare the bottom vertices of actual game props in HpConnect space.
    checks={}
    for model in ('li_plasma_blaster','li_heavy_ion_blaster','li_laser_beam','li_thrustgun','li_auto_cannon'):
        path=MODELS/(model+'.cmp')
        xyz=np.unique(np.vstack(prop(path)).reshape(-1,3),axis=0)
        base=xyz[xyz[:,1]<xyz[:,1].min()+.01]
        checks[model]=dict(sha256=sha(path))
        for name in PAIR:
            rows={}
            center=seat(data['ship'][0],hp[name]['owner'])
            for label,marker in [('before',old[name]),('after',hp[name])]:
                rot=np.array(marker['values']['Orientation']).reshape(3,3)
                offset=ORIGINS[marker['owner']]+marker['values']['Position']-center
                foot=base@rot.T+offset
                rows[label]=dict(gap_mm=[float(f(foot[:,1])*1000) for f in (np.min,np.max)],
                                 inside=bool(abs(foot[:,[0,2]]).max()<.225))
            assert max(map(abs,rows['after']['gap_mm']))<4.
            checks[model][name]=rows
    return checks


def run():
    report=read(OUT/'manifest.json')
    assert sha(SHIP)==report['source_cmp'] and sha(SHIP.with_suffix('.sur'))==report['source_sur']
    assert sha(MODEL.with_suffix('.sur'))==report['sur']['sha256']
    assert sha(OUT/'levels.json')==report['levels']
    data=read(OUT/'levels.json')
    points=extract(SHIP)['hardpoints']
    assert fit(points,data['ship'])==report['changes']
    flat=verify.read_model(MODEL,report['animated'],data['ship'],data['lines'],points=points)
    review=verify.read_model(REVIEW,report['review'],data['ship'],data['lines'],points=points)
    scripts=verify.motion(flat,review)
    base,old_lib,old_lines=decode(SHIP)
    _,new_lib,new_lines=decode(MODEL)
    assert old_lines.keys()==new_lines.keys()
    assert all(np.array_equal(new_lines[k],v) for k,v in old_lines.items())
    for key,blob in base.items():
        if '/cmpnd/cons/' in key or '/animation/' in key:
            assert flat[key]==blob
    prior=read(BASE/'manifest.json')
    for key,res in report['animated']['resources'].items():
        if key=='Root':
            continue
        before=prior['animated']['resources'][key]
        for a,b in zip(res['meshes'].values(),before['meshes'].values(),strict=True):
            assert new_lib[a['crc']]==old_lib[b['crc']]
    vents=check_vents(data)
    checks=check_fit(data)
    hulls=check_hulls()
    for part,info in report['caps'].items():
        path=SHIP.parent/cap_path(part).name
        verify.read_model(path,info,data['caps'][part],part=part)
        assert sha(path.with_suffix('.sur'))==info['sur_sha256']
    for i,level in enumerate(data['ship']):
        caps={p:levels[i] for p,levels in data['caps'].items()}
        verify.check_damage(level,caps,i)
        for part in DAMAGE:
            check_skin(level,caps[part],part)
    poses=dict(animated=native.check(MODEL,True,OUT),review=native.check(REVIEW,False,OUT))
    counts={p:len(s) for p,s in new_lines.items()}
    wire=[native_wire(path,counts,OUT) for path in (MODEL,REVIEW)]
    result=dict(cmp=sha(MODEL),sur=sha(MODEL.with_suffix('.sur')),hp=len(points),changed=report['changes'],
                checks=checks,vents=vents,changed_hulls=hulls,states=96,native=poses,native_wire=wire,
                wire=counts,scripts=scripts)
    write(OUT/'verified.json',result)
    print(checks['li_laser_beam'],vents[0])


def preview():
    from PIL import Image
    from li_pir_elite_release import audit
    root=Path(__file__).resolve().parents[2]
    script=Path(__file__).with_name('li_pir_elite_ingame_03_blender.py')
    with tempfile.TemporaryDirectory(dir=native.CACHE/'blender') as tmp:
        sample=Path(tmp)/'prop.json'
        # Snapshot only decoded pixels for the current review, without changing the MAT.
        digest=sha(MAT)
        table=audit.material_table([MAT])
        data=read(OUT/'levels.json')
        current=dict(mat=digest,materials={},images=[])
        for name,row in data['materials'].items():
            entry=table[crc(name)]
            assert entry['texture']==row['texture'] and 'Et' not in entry['kind']
            current['materials'][name]=entry['colour'].tolist()
            image=row['image']
            if image and image not in current['images']:
                with Image.open(BASE.parent/'uv_03'/image) as prior:
                    if prior.convert('RGB').tobytes()!=entry['image'].convert('RGB').tobytes():
                        entry['image'].save(Path(tmp)/image)
                        current['images'].append(image)
        assert sha(MAT)==digest
        write(Path(tmp)/'palette.json',current)
        pieces=prop(MODELS/'li_laser_beam.cmp')
        write(sample,[g.tolist() for g in pieces],None)
        subprocess.run([sys.executable,str(root/'tools/blender_workspace.py'),'--topic','ship_design',
                        '--script',str(script),'--',str(sample)],check=True)


if __name__=='__main__':
    if sys.argv[1:]==['--preview']:
        preview()
    else:
        run()
