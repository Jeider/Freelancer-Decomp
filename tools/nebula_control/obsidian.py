"""Badlands volcanic glass: real-asset GPU check, hidden build and guarded installation."""
from pathlib import Path
import argparse,json,os,shutil,sys
import object_fade as trial

task=trial.task
ROOT=trial.ROOT
OUT=trial.OUT.parent/'obsidian'
BUILD,PROBE=OUT/'build',OUT/'probe'
for module in (trial,task,task.probe,task.perf,task.base):
    module.OUT,module.BUILD,module.PROBE=OUT,BUILD,PROBE
task.probe.hidden.OUT=OUT
task.FILES=('RP9.dll','RP9.pdb','Shading.dll','Shading.pdb','freelancer.exe','freelancer.pdb')
task.SHADERS=('surface_material.hlsl','rock_relief.hlsli','asteroid_simple.hlsl')
task.perf.SOURCES=tuple(sorted({
    p.relative_to(ROOT).as_posix() for folder in ('src/RP9','src/Shading','src/include','src/freelancer')
    for p in (ROOT/folder).rglob('*') if p.suffix.lower() in ('.h','.cpp','.inl','.rc','.vcxproj')
}|{'tools/nebula_control/obsidian.py','tools/nebula_control/obsidian_checks.inl',
   'tools/nebula_control/object_fade_cases.inl','tools/nebula_control/check_object_fog.cpp',
   'tools/nebula_control/asteroid_relief_quality_bridge.cpp',
   *('DATA_EXTRA/SHADERS/'+n for n in task.probe.SHADERS)}))


def build():
    PROBE.mkdir(parents=True,exist_ok=True)
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,1),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before=task.probe.hashes()
    task.perf.run('runtime_build',[sys.executable,'-B',ROOT/'tools/shader_startup/build.py','--build-dir',BUILD],os.environ.copy())
    binary=BUILD/'bin';obj=BUILD/'obj/Shading';obj.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy();env['LIB']=str(binary)+';'+env.get('LIB','')
    task.perf.run('shading_build',[
        'C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe',
        ROOT/'src/Shading/Shading.vcxproj','/t:Build','/p:Configuration=Release','/p:Platform=Win32',
        '/p:PlatformToolset=v145','/p:FreelancerRp9=1','/p:FreelancerDlss5=1','/p:FreelancerRpgWorld=1',
        '/p:Dx8SdkDir=C:/DXSDK','/p:Dx9SdkDir=C:/DXSDK_Jun10','/p:BuildProjectReferences=false',
        '/p:FlASanOutDir='+str(binary),'/p:OutDir='+str(binary)+'/',
        '/p:IntDir='+str(obj)+'/', '/m:4','/nr:false','/v:minimal','/nologo'],env)
    shared=task.perf.shared
    shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,task.FILES,task.perf.SOURCES
    shared.PROJECTS=(('RP9','RP9.dll'),('Shading','Shading.dll'),('freelancer','freelancer.exe'))
    sys.argv.append('--pin-only');shared.main()
    assert before==task.probe.hashes(),'Sources changed during build'


def check():
    PROBE.mkdir(parents=True,exist_ok=True)
    source=OUT.parent/'object_composite/timing/badlands_candidate.csv_camera0.png'
    target=OUT/'timing'/source.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    inputs=trial.assets()
    (PROBE/'obsidian_cases.inl').write_text('#define OBSIDIAN_CHECK\n#include "object_fade_cases.inl"\n')
    task.probe.check(False,str(PROBE/'obsidian_cases.inl').replace('\\','/'),gpu_timeout=1500)
    checks=task.perf.read('checks.json');checks['assets'].update(inputs)
    deps,count=task.base.verify_imports(('RP9.dll','Shading.dll','freelancer.exe'))
    checks.update(dependencies=deps,imports=count,embedded_bytes=task.base.verify_resource(BUILD/'bin/freelancer.exe'))
    task.perf.save('checks.json',checks)


def install():
    task.install()
    receipt=OUT/'installation.json';installed=task.perf.read('installation.json')
    parent=OUT.parent/'installed.json';history=json.loads(parent.read_text())
    if history.get('compatible_installation'):
        history.setdefault('subsequent_compatible_installations',[]).append(history['compatible_installation'])
    files=dict(installed['guards']);files.update({p:v['after'] for p,v in installed['files'].items()})
    history['compatible_installation']=dict(receipt=str(receipt),sha256=task.base.digest(receipt),
        files=files,reason='Badlands opaque obsidian material; current fog and sun fade preserved')
    parent.write_text(json.dumps(history,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action;OUT.mkdir(parents=True,exist_ok=True)
    task.probe.hidden.run_hidden(action,__file__)
    (globals()[action] if action in ('build','check','install') else getattr(task,action))()
