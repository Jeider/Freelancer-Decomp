"""Read the two offline BHF20 prototypes with EngBase and compare poses to Blender."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from bh_freighter_bhf20_cmp import OUT, read, sha
from archive_authoring_controls import extract

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env

GAME = Path('D:/Games/FL_MOD')
CACHE = ROOT/'out/ship_design/tool_cache/bhf20_native'
INI = CACHE.parent/'bw_freighter_native/dacom.ini'


def validate(path,animated,env):
    variant = 'animated' if animated else 'review'
    source = sha(path)
    controls = extract(path)
    check = subprocess.run([str(CACHE/'check.exe'),str(INI),str(path),variant],
                           cwd=CACHE,env=env,capture_output=True,timeout=30)
    (CACHE/(variant+'.log')).write_bytes(check.stdout+check.stderr)
    check.check_returncode()
    assert source==sha(path)
    names = []
    hp = []
    motion = read(OUT/'motion.json')['transforms']
    for side in ('port_sidepanel_lod1','starboard_sidepanel_lod1'):
        if side in controls['components'].values():
            motion[side] = motion['Root']
    poses = {}
    dll = GAME/'bin/EngBase.dll'
    lines = check.stdout.decode().splitlines()
    assert lines[0].lower()=='engbase '+str(dll).lower()
    for line in lines[1:]:
        kind,payload = line.split(' ',1)
        if kind=='PART':
            names.append(payload)
        elif kind=='HP':
            hp.append(tuple(payload.lower().split()))
        elif kind=='ACTION':
            frames = poses[payload] = {}
        elif kind=='POSE':
            frame,name,values = payload.split(' ',2)
            v = np.fromstring(values,sep=' ')
            matrix = np.column_stack((v[:9].reshape(3,3),v[9:]))
            frames.setdefault(int(frame),{})[name] = matrix
    assert sorted(names)==sorted(motion)
    expected = [(h['owner'].lower(),h['name'].lower()) for h in controls['hardpoints']]
    assert sorted(hp)==sorted(expected)
    # Native playback keeps the last state of joints omitted from the next script.
    starts = {'rest':48 if animated else 0}
    if animated:
        starts.update({'Sc_launch extend':60,'Sc_open baydoor':120,'Sc_extend wing':0})
    assert list(poses)==list(starts)
    errors = {}
    for action,frames in poses.items():
        end = {'rest':0,'Sc_launch extend':168}.get(action,48)
        assert sorted(frames)==list(range(end+1))
        worst = 0.
        for t,parts in frames.items():
            assert set(parts)==set(motion)-{'Root'}
            for name,m in parts.items():
                sample = starts[action]+t
                if action=='Sc_launch extend':
                    sample = 60+max(0,t-120)
                if action=='Sc_extend wing' and name.startswith('baydoor'):
                    sample = 168
                worst = max(worst,float(np.max(np.abs(m-motion[name][sample]))))
        errors[action] = worst
        assert worst<.00005,(action,worst)
    print(path.name,len(hp),errors)
    return dict(file=str(path),sha256=source,parts=names,hardpoints=len(hp),owners_checked=True,
                frames={k:len(v) for k,v in poses.items()},max_transform_error=errors)


def main():
    directory = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else OUT
    CACHE.mkdir(parents=True,exist_ok=True)
    compiler,env = compiler_env()
    env['INCLUDE'] = str(ROOT/'src/include')+';'+env['INCLUDE']
    env['LIB'] = str(ROOT/'bin')+';'+env['LIB']
    env['PATH'] = str(GAME/'bin')+';'+env['PATH']
    subprocess.run([str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
        str(Path(__file__).with_suffix('.cpp')),'/Fecheck.exe','/link','DALib.lib','dacom.lib'],
        cwd=CACHE,env=env,check=True)
    dll = GAME/'bin/EngBase.dll'
    checks = [validate(Path(f['path']),f['animated'],env) for f in read(directory/'manifest.json')['exports']]
    report = dict(engbase=str(dll),dll_sha256=sha(dll),checks=checks)
    (directory/'native_check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
