"""Standalone EngBase loader, without Freelancer or FLServer."""
import os
from pathlib import Path
import subprocess
import numpy as np
from li_pir_elite_release import WORK,TOPIC,SHIP,REVIEW,ORIGINS,DOORS,SLIDES,audit,sha,read,save
from li_pir_elite_cmp import ANGLE

CACHE=TOPIC.parent/'tool_cache'
PROBE=CACHE/'bhf20_native/check.exe'
INI=CACHE/'bw_freighter_native/dacom.ini'
DLL=audit.GAME/'bin/EngBase.dll'


def check(path,animated,folder=WORK):
    variant='animated' if animated else 'review'
    env=dict(os.environ)
    env['PATH']=str(DLL.parent)+';'+env['PATH']
    run=subprocess.run([str(PROBE),str(INI),str(path),variant],cwd=folder,
                       env=env,capture_output=True,timeout=30)
    (folder/(variant+'_native.log')).write_bytes(run.stdout+run.stderr)
    run.check_returncode()
    lines=run.stdout.decode().splitlines()
    assert lines[0].lower()=='engbase '+str(DLL).lower()
    parts=[]
    hp=[]
    poses={}
    for line in lines[1:]:
        kind,payload=line.split(' ',1)
        if kind=='PART':
            parts.append(payload)
        elif kind=='HP':
            hp.append(tuple(payload.lower().split()))
        elif kind=='ACTION':
            frames=poses[payload]={}
        elif kind=='POSE':
            frame,name,values=payload.split(' ',2)
            v=np.fromstring(values,sep=' ')
            matrix=np.column_stack((v[:9].reshape(3,3),v[9:]))
            frames.setdefault(int(frame),{})[name]=matrix
    assert sorted(parts)==sorted(ORIGINS)
    source=read(folder/'controls.json')['hardpoints']
    assert sorted(hp)==sorted((h['owner'].lower(),h['name'].lower()) for h in source)
    lengths={'rest':1}
    if animated:
        lengths.update({'Sc_launch extend':169,'Sc_open baydoor':13,'Sc_extend wing':49})
    assert {k:len(v) for k,v in poses.items()}==lengths
    worst=0.
    for action,frames in poses.items():
        for frame,matrices in frames.items():
            fold=float(animated)
            angle=0.
            if action=='Sc_launch extend':
                fold=min(1.,(168-frame)/48)
            elif action=='Sc_open baydoor':
                fold=0.
                angle=ANGLE*frame/12
            elif action=='Sc_extend wing':
                fold=frame/48
                angle=ANGLE
            assert set(matrices)==set(ORIGINS)-{'Root'}
            for name,m in matrices.items():
                target=np.column_stack((np.eye(3),ORIGINS[name]))
                if name in DOORS:
                    s=np.sin(angle)*(1-2*DOORS.index(name))
                    c=np.cos(angle)
                    target[:2,:2]=[[c,-s],[s,c]]
                key=name
                while key in SLIDES:
                    key,d=SLIDES[key]
                    target[:,3]-=np.array(d)*fold
                error=float(np.max(abs(m-target)))
                assert error<.00005,(action,frame,name,error,m,target)
                worst=max(worst,error)
    print(path.name,len(parts),len(hp),lengths,worst)
    return dict(sha256=sha(path),parts=parts,hardpoints=len(hp),frames=lengths,error=worst)


if __name__=='__main__':
    save('native.json',dict(probe=sha(PROBE),dll=sha(DLL),review=check(REVIEW,False),animated=check(SHIP,True)),2)
