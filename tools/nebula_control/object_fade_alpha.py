"""Check shared X-brace alpha classification and the installed Badlands composite."""
from pathlib import Path
import argparse,json,os,shutil,subprocess,sys
import object_fade as trial

task=trial.task
ROOT,BUILD,PROBE=trial.ROOT,trial.BUILD,trial.PROBE
OUT=trial.OUT/'alpha'
for module in (task,task.perf,task.base):module.OUT=OUT
task.probe.hidden.OUT=OUT
task.FILES=('Shading.dll','Shading.pdb')
task.SHADERS=()
task.perf.SOURCES=tuple(sorted({
    p.relative_to(ROOT).as_posix() for folder in ('src/Shading','src/RP9','src/include')
    for p in (ROOT/folder).rglob('*') if p.suffix.lower() in ('.h','.cpp','.inl','.rc','.vcxproj')
}|{'tools/nebula_control/object_fade_alpha.py','tools/nebula_control/object_fade_alpha_cases.inl',
    'tools/nebula_control/asteroid_visual_transition.py',
    'tools/nebula_control/check_object_fog.cpp',
    *('DATA_EXTRA/SHADERS/'+n for n in task.probe.SHADERS)}))


def build():
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before=task.probe.hashes()
    task.perf.run('renderer_build',[sys.executable,'-B',ROOT/'tools/shader_startup/build.py',
        '--renderer-only','--build-dir',BUILD],os.environ.copy())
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
    shared.PROJECTS=(('Shading','Shading.dll'),)
    sys.argv.append('--pin-only');shared.main()
    assert task.probe.hashes()==before,'Sources changed during build'


def check():
    built=task.perf.read('build.json');assert built['sources']==task.probe.hashes()
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaderdir=PROBE/'DATA_EXTRA/SHADERS';shaderdir.mkdir(parents=True,exist_ok=True)
    for n in task.probe.SHADERS:
        source=ROOT/'DATA_EXTRA/SHADERS'/n
        assert task.base.digest(source)==task.base.digest(task.GAME/'DATA_EXTRA/SHADERS'/n),n
        shutil.copy2(source,shaderdir/n)
    material=task.GAME/'DATA/SOLAR/Solar_mat_TLR.mat'
    data=next(b for n,_,b in task.probe.mesh.leaves(material.read_bytes())[1]
        if n.lower().endswith('/x_pnl_a.tga/mips'))
    (PROBE/'brace.dds').write_bytes(data)
    compiler,env=task.base.compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';'+str(task.GAME/'bin')+';'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    original=(ROOT/'tools/nebula_control/check_object_fog.cpp').read_text()
    source=PROBE/'alpha.cpp'
    source.write_text('#include "Material.h"\n'+original.split(' for(float keep:')[0]+
        '\n#include "object_fade_alpha_cases.inl"\n}\n')
    flags=['/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8','/DRP_DIRECT3D9',
        '/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/DASTEROID_SPAWN_CHECK',
        '/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
        *['/I'+str(ROOT/n) for n in ('src/RP9','src/Shading','src/include','tools/nebula_control')]]
    task.perf.run('shading_probe',[compiler/'cl.exe',*flags,'/c','/DDllMain=ShadingProbeDllMain',
        ROOT/'src/Shading/Shading.cpp','/Fo'+str(PROBE/'shading_probe.obj')],env)
    objects=[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')]
    objects += [p for p in (BUILD/'obj/Shading').glob('*.obj') if p.name!='Shading.obj']
    objects.append(PROBE/'shading_probe.obj')
    task.perf.run('alpha_compile',[compiler/'cl.exe',*flags,source,'/Fo'+str(PROBE/'alpha.obj'),
        '/Fe'+str(PROBE/'bin/alpha.exe'),*objects,'/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),
        'd3d9.lib','user32.lib','gdi32.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib'],env)
    task.perf.run('alpha_gpu',[PROBE/'bin/alpha.exe',OUT/'comparison.png'],env)
    deps,count=task.base.verify_imports(('Shading.dll',))
    assert task.probe.hashes()==built['sources']
    task.perf.save('checks.json',dict(passed=True,sources=built['sources'],
        build=task.base.digest(OUT/'build.json'),assets={str(material):task.base.digest(material)},
        dependencies=deps,imports=count,game_launched=False))


def install():
    task.install(cleanup_root=trial.OUT)
    receipt=OUT/'installation.json';installed=task.perf.read('installation.json')
    parent=trial.OUT.parent/'installed.json';history=json.loads(parent.read_text())
    if history.get('compatible_installation'):
        history.setdefault('subsequent_compatible_installations',[]).append(history['compatible_installation'])
    files=dict(installed['guards']);files.update({p:v['after'] for p,v in installed['files'].items()})
    history['compatible_installation']=dict(receipt=str(receipt),sha256=task.base.digest(receipt),
        files=files,reason='Shared X-brace cutout classification; installed object composite preserved')
    parent.write_text(json.dumps(history,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action;OUT.mkdir(parents=True,exist_ok=True)
    task.probe.hidden.run_hidden(action,__file__)
    (globals()[action] if action in ('build','check','install') else getattr(task,action))()
