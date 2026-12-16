"""Read the Dixie files through the standalone EngBase probe. No client or server."""
import os
from pathlib import Path
import subprocess
import numpy as np
from archive_authoring_controls import extract
from li_freighter_lf47 import OUT, ORIGINS, DOORS, SLIDES, MAT, DONOR, RHINO, audit
from li_freighter_lf47_cmp import read, save, sha

CACHE = OUT.parents[2]/'tool_cache'
PROBE = CACHE/'bhf20_native/check.exe'
INI = CACHE/'bw_freighter_native/dacom.ini'
DLL = audit.GAME/'bin/EngBase.dll'


def native(export,motion):
    path = Path(export['path'])
    assert sha(path)==export['sha256']
    animated = export['animated']
    variant = 'animated' if animated else 'review'
    env = dict(os.environ)
    env['PATH'] = str(DLL.parent)+';'+env['PATH']
    check = subprocess.run([str(PROBE),str(INI),str(path),variant],cwd=OUT,
                           env=env,capture_output=True,timeout=30)
    (OUT/(variant+'_native.log')).write_bytes(check.stdout+check.stderr)
    check.check_returncode()
    lines = check.stdout.decode().splitlines()
    assert lines[0].lower()=='engbase '+str(DLL).lower()
    parts = []
    hp = []
    poses = {}
    for line in lines[1:]:
        kind,payload = line.split(' ',1)
        if kind=='PART':
            parts.append(payload)
        elif kind=='HP':
            hp.append(tuple(payload.lower().split()))
        elif kind=='ACTION':
            frames = poses[payload] = {}
        elif kind=='POSE':
            frame,name,values = payload.split(' ',2)
            v = np.fromstring(values,sep=' ')
            matrix = np.column_stack((v[:9].reshape(3,3),v[9:]))
            frames.setdefault(int(frame),{})[name] = matrix
    assert sorted(parts)==sorted(ORIGINS)
    donor = extract(DONOR)['hardpoints']
    assert sorted(hp)==sorted((h['owner'].lower(),h['name'].lower()) for h in donor)
    lengths = {'rest':1}
    if animated:
        lengths.update({'Sc_launch extend':169,'Sc_open baydoor':49,'Sc_extend wing':49})
    assert list(poses)==list(lengths)
    errors = {}
    for action,frames in poses.items():
        assert sorted(frames)==list(range(lengths[action]))
        worst = 0.
        for t,matrices in frames.items():
            assert set(matrices)==set(ORIGINS)-{'Root'}
            for name,m in matrices.items():
                target = np.column_stack((np.eye(3),ORIGINS[name]))
                if name in motion:
                    if action=='rest':
                        sample = 48 if animated else 0
                    elif action=='Sc_launch extend':
                        sample = 60+t
                    elif action=='Sc_open baydoor':
                        sample = 228+t
                    elif name in DOORS:
                        # The mixer retains joints omitted from the next script.
                        sample = 276
                    else:
                        sample = t
                    target = motion[name][sample]
                error = float(np.max(np.abs(m-target)))
                assert error<.00005,(action,t,name,error,m,target)
                worst = max(worst,error)
        errors[action] = worst
    print(path.name,len(hp),errors)
    return dict(file=str(path),sha256=sha(path),parts=parts,hardpoints=len(hp),
                owners_checked=True,frames=lengths,max_transform_error=errors)


def inspection():
    data = read('geometry.json')
    hp = {h['name']:np.array(h['values']['Position']) for h in read('controls.json')['hardpoints']}
    triangles = []
    labels = []
    for obj in data['objects']:
        if obj['owner'] in DOORS:
            continue
        for name,t in obj['triangles']:
            triangles.append(np.asarray(t)[:,:3]+ORIGINS[obj['owner']])
            labels.append(obj['label'])
    a,b,c = np.asarray(triangles).transpose(1,0,2)
    e,f = b-a,c-a

    def ray(start,direction,only_front=False):
        h = np.cross(direction,f)
        det = (e*h).sum(1)
        inv = 1/np.where(abs(det)>1e-10,det,1)
        s = start-a
        u = inv*(s*h).sum(1)
        q = np.cross(s,e)
        v = inv*(q@direction)
        t = inv*(q*f).sum(1)
        valid = det>1e-10 if only_front else abs(det)>1e-10
        hits = np.where((t>0)&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)&valid)[0]
        index = hits[np.argmin(t[hits])]
        return labels[index],t[index]

    cockpit = []
    for dx in [-.8,-.25,0,.25,.8]:
        for dy in [-.16,0,.16]:
            hit,distance = ray(hp['HpCockpit'],[dx,dy,-1])
            cockpit.append(hit)
            assert hit in ('Rhino glazing','Rhino frame'),(dx,dy,hit)
    for x in (-.35,0,.35):
        assert ray([x,3.,-10.83],[0,0,1],True)[0]=='Cockpit bulkhead'
    floor = 0
    jambs = 0
    for x in np.linspace(-1.37,1.37,17):
        for z in np.linspace(-3.82,2.02,41):
            hit,distance = ray([x,6,z],[0,-1,0],True)
            # The fixed shoulder returns to x=1.32 over the 1.40-wide half hold.
            # Confirm the jamb above and sample its floor from below that lip.
            if abs(x)>1.32:
                assert hit.startswith('Shoulder ') and 6-distance>3.32
                jambs += 1
                hit,distance = ray([x,2.88,z],[0,-1,0],True)
                distance += 6-2.88
            assert hit=='Cargo hold' and abs(6-distance-1.30)<.00001
            floor += 1
    for direction in [[1,0,0],[-1,0,0],[0,0,1],[0,0,-1]]:
        assert ray([0,2.4,-.9],direction,True)[0]=='Cargo hold'
    source,mats,_ = audit.load(dict(model=str(RHINO),materials=[str(MAT)]))
    glazing = next(g['corners'] for g in source if mats[g['material']]['name']=='L_glass')
    actual = next(o for o in data['objects'] if o['label']=='Rhino glazing')
    assert np.array_equal(glazing.astype('<f4'),np.array([t for name,t in actual['triangles']],'<f4'))
    return dict(native_glass_exact=len(glazing),forward_samples=cockpit,bulkhead_rays=3,
                floor_rays=floor,under_lip_rays=jambs,wall_rays=4,doors_omitted_for_interior_rays=True)


def main():
    manifest = read('manifest.json')
    review = read('review.json')
    assert manifest['blend']==review['blend_sha256']==sha(OUT/'li_pir_freighter.blend')
    assert manifest['geometry']==sha(OUT/'geometry.json') and not review['intersections']
    motion = read('motion.json')
    assert review['motion_sha256']==sha(OUT/'motion.json')
    assert set(motion)==set(DOORS+SLIDES)
    checks = [native(export,motion) for export in manifest['exports']]
    report = dict(engbase=str(DLL),dll_sha256=sha(DLL),probe=str(PROBE),probe_sha256=sha(PROBE),
                  checks=checks,inspection=inspection(),game_launched=False)
    save('native_check.json',report)


if __name__=='__main__':
    main()
