"""Distant Badlands decoration fade: hidden renderer fixture, no game launch."""
from pathlib import Path
import argparse,json,os,shutil,sys
import object_fade as trial

task=trial.task
ROOT=trial.ROOT
OUT=trial.OUT/'edge'
BUILD,PROBE=OUT/'build',OUT/'probe'
for module in (trial,task,task.probe,task.perf,task.base):
    module.OUT,module.BUILD,module.PROBE=OUT,BUILD,PROBE
task.probe.hidden.OUT=OUT
task.FILES=('freelancer.exe','freelancer.pdb')
task.SHADERS=('nebula_object_fade.hlsl','object_fog_visibility.hlsli','nebula_sun_rays.hlsl')
task.perf.SOURCES=tuple(sorted({
    p.relative_to(ROOT).as_posix() for folder in ('src/RP9','src/include','src/freelancer')
    for p in (ROOT/folder).rglob('*') if p.suffix.lower() in ('.h','.cpp','.inl','.rc','.vcxproj')
}|{'tools/nebula_control/object_fade_edge.py','tools/nebula_control/object_fade_edge_cases.inl',
   'tools/nebula_control/object_fade_cases.inl','tools/nebula_control/check_object_fog.cpp',
   'tools/nebula_control/badlands_shafts_gpu.cpp',
   'tools/nebula_control/badlands_shafts_lifetime.cpp',
   *('DATA_EXTRA/SHADERS/'+n for n in set(task.SHADERS)|set(task.probe.SHADERS))}))

def build():
    PROBE.mkdir(parents=True,exist_ok=True)
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,1),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before=task.probe.hashes()
    shared=task.perf.shared
    shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,task.FILES,task.perf.SOURCES
    shared.PROJECTS=(('freelancer','freelancer.exe'),)
    shared.main()
    assert before==task.probe.hashes()

def check():
    # Reuse the accepted image and real mesh extraction, without new renders.
    source=OUT.parent/'timing/badlands_candidate.csv_camera0.png'
    target=OUT/'timing'/source.name;target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,target);PROBE.mkdir(parents=True,exist_ok=True)
    inputs=trial.assets()
    (PROBE/'edge_cases.inl').write_text('#define OBJECT_FADE_SKIP_WARMUP\n#define OBJECT_FADE_EDGE_CHECK\n#include "object_fade_cases.inl"\n')
    task.probe.check(False,str(PROBE/'edge_cases.inl').replace('\\','/'),gpu_timeout=600)
    compiler,env=task.base.compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    task.perf.run('shafts_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17',
        '/DNOMINMAX','/D_CRT_SECURE_NO_WARNINGS','/I'+str(ROOT/'src/RP9'),
        ROOT/'tools/nebula_control/badlands_shafts_gpu.cpp','/Fo'+str(PROBE/'shafts.obj'),
        '/Fe'+str(PROBE/'shafts.exe'),'/link','user32.lib','d3d9.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
    task.perf.run('shafts_gpu',[PROBE/'shafts.exe',str(ROOT/'DATA_EXTRA/SHADERS')+'/'],env)
    # Compile the actual client binding and visibility lifetime with engine I/O stubs.
    source=(ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    def function(signature):
        start=source.index(signature);opening=source.index('{',start);level=1;end=opening+1
        while level:
            level+=(source[end]=='{')-(source[end]=='}');end+=1
        return source[start:end]+'\n'
    (PROBE/'shaft_selection.inl').write_text(function('float NebulaVolume::SunShaftStrength(')+function('float NebulaVolume::SunHaloOpacity('))
    (PROBE/'object_visibility.inl').write_text(function('FRPExTexture* NebulaVolume::ObjectFadeVisibility('))
    task.perf.run('lifetime_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17',
        '/DNOMINMAX','/I'+str(PROBE),'/I'+str(ROOT/'src/freelancer/Client'),
        ROOT/'tools/nebula_control/badlands_shafts_lifetime.cpp','/Fo'+str(PROBE/'lifetime.obj'),
        '/Fe'+str(PROBE/'lifetime.exe')],env)
    task.perf.run('lifetime',[PROBE/'lifetime.exe'],env)
    checks=task.perf.read('checks.json')
    checks['assets'].update(inputs)
    deps,count=task.base.verify_imports(('freelancer.exe',))
    checks.update(dependencies=deps,imports=count,embedded_bytes=task.base.verify_resource(BUILD/'bin/freelancer.exe'),
        shafts_log=task.base.digest(OUT/'shafts_gpu.log'))
    task.perf.save('checks.json',checks)

def install():
    task.install()
    receipt=OUT/'installation.json';installed=task.perf.read('installation.json')
    parent=OUT.parent.parent/'installed.json';history=json.loads(parent.read_text())
    if history.get('compatible_installation'):
        history.setdefault('subsequent_compatible_installations',[]).append(history['compatible_installation'])
    files=dict(installed['guards']);files.update({p:v['after'] for p,v in installed['files'].items()})
    history['compatible_installation']=dict(receipt=str(receipt),sha256=task.base.digest(receipt),
        files=files,reason='Distant decoration fade: visibility-weighted sun shafts and quantization-safe depth matching')
    parent.write_text(json.dumps(history,indent=2)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action;OUT.mkdir(parents=True,exist_ok=True)
    task.probe.hidden.run_hidden(action,__file__)
    (globals()[action] if action in ('build','check','install') else getattr(task,action))()
