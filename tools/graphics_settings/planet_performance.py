"""Planet material/atmosphere initialization: hidden native checks, RP9-only install."""
from pathlib import Path
import argparse,json,os,shutil,sys,subprocess
ROOT=Path(__file__).resolve().parents[2]
sys.stdout.reconfigure(encoding='utf-8')
sys.path[:0]=[str(ROOT/'tools/base_interiors'),str(ROOT/'tools/graphics_settings')]
import performance as perf
import audit_render as hidden
OUT=ROOT/'out/graphics_settings/space_depth/performance'
BUILD,PROBE=OUT/'build',OUT/'probe'
perf.OUT,perf.BUILD,perf.PROBE=OUT,BUILD,PROBE
hidden.OUT=OUT
EXTRA=('src/include/render/IRPPlanetSurface.h','src/include/render/IRPPlanetAtmosphere.h',
       'DATA_EXTRA/SHADERS/planet_atmosphere.hlsl','DATA_EXTRA/SHADERS/planet_surface.hlsl',
       'DATA_EXTRA/SHADERS/solar_halo_visibility.hlsli',
       'tools/graphics_settings/planet_performance.py','tools/graphics_settings/check_planet_performance.cpp',
       'tools/graphics_settings/space_depth_probe.cpp')
perf.SOURCES+=EXTRA
def hashes():return {n:perf.base.digest(ROOT/n) for n in perf.SOURCES}
def build():
    before=hashes();perf.build();assert before==hashes(),'Sources changed during build'
def measure(label):
    built=perf.read('build.json');assert built['sources']==hashes()
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    for name in ('planet_atmosphere.hlsl','planet_surface.hlsl','solar_halo_visibility.hlsli'):
        shutil.copy2(ROOT/'DATA_EXTRA/SHADERS'/name,shaders/name)
    (PROBE/'bin/nomad_legacy_engine.ini').write_text('[Render]\nplanet_atmosphere = 1\nplanet_surface = 1\n')
    compiler,env=perf.base.compiler_env();env['PYTHONIOENCODING']='utf-8'
    env['INCLUDE']=';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper())+';C:/DXSDK_Jun10/Include'
    env['INCLUDE']+=';C:/Program Files (x86)/Windows Kits/10/Include/10.0.26100.0/winrt'
    env['PATH']=str(perf.GAME/'bin')+';'+env['PATH'];env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache')
    env['TMP']=env['TEMP']=str(PROBE)
    for kind,file in [('cpu','check_planet_performance.cpp'),('gpu','space_depth_probe.cpp')]:
        exe=PROBE/'bin'/f'{label}_{kind}.exe'
        args=[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
          '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
          '/DATMOSPHERE_STABILITY_CHECK','/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools'),
          *(['/DPLANET_OPTIMIZED'] if label!='baseline' else []),ROOT/'tools/graphics_settings'/file,
          '/Fo'+str(PROBE/(label+'_'+kind+'.obj')),'/Fe'+str(exe),
          *[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')],
          '/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'dacom.lib','d3d9.lib','ddraw.lib','version.lib',
          'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib','user32.lib','gdi32.lib']
        perf.run(label+'_'+kind+'_compile',args,env)
        perf.run(label+'_'+kind,[exe],env)
    shutil.copy2(PROBE/'atmosphere.png',OUT/(label+'_atmosphere.png'))
    return [x for x in (OUT/(label+'_cpu.log')).read_text().splitlines() if x.startswith('STATE ')]
def baseline():
    assert not (OUT/'baseline_cpu.log').exists(),'Keep baseline evidence'
    archive=OUT/'original';archive.mkdir(parents=True,exist_ok=True)
    for name in ('RP9Ex.cpp','RP9Ex.h','RP9AtmosphereScene.inl'):
        shutil.copy2(ROOT/'src/RP9'/name,archive/name)
    build();measure('baseline');shutil.copy2(OUT/'build.json',OUT/'baseline_build.json')
def check():
    actual=measure('optimized')
    expected=[x for x in (OUT/'baseline_cpu.log').read_text().splitlines() if x.startswith('STATE ')]
    assert actual==expected and actual,'Material outputs changed'
    assert (OUT/'baseline_atmosphere.png').read_bytes()==(OUT/'optimized_atmosphere.png').read_bytes(),'Atmosphere image changed'
    perf.base.BUILD=BUILD
    deps,count=perf.base.verify_imports(('RP9.dll',))
    perf.save('checks.json',dict(passed=True,build=perf.base.digest(OUT/'build.json'),
        sources=hashes(),dependencies=deps,imports=count,game_launched=False,
        logs={n:perf.base.digest(OUT/n) for n in ('optimized_cpu.log','optimized_gpu.log')}))
    print('PASS identical material states and atmosphere image; runtime/cache/lifecycle checks passed')
def prepare():
    c=perf.read('checks.json');assert c['passed'] and c['sources']==hashes()
    for n,h in c['dependencies'].items():assert perf.base.digest(perf.GAME/'bin'/n)==h,n
    perf.prepare()
    plan=perf.read('install.json')
    guard=[perf.GAME/'bin'/n for n in ('freelancer.exe','freelancer.pdb','Common.dll','Common.pdb','Server.dll','Content.dll','Shading.dll','nomad_legacy_engine.ini')]
    guard+=list((perf.GAME/'DATA_EXTRA/SHADERS').glob('*.hlsl'))
    plan['guards']={str(p):perf.base.digest(p) for p in guard};perf.save('install.json',plan)
def verify():
    p=perf.read('install.json');assert p['installed']
    for n,v in p['files'].items():assert perf.base.digest(perf.GAME/'bin'/n)==v['after'],n
    for n,h in p['guards'].items():assert perf.base.digest(Path(n))==h,n
    print('PASS installed RP9 and preserved client, dependencies, settings and shaders')
def install():
    p=perf.read('install.json');assert perf.read('checks.json')['sources']==hashes()
    for n,h in p['guards'].items():assert perf.base.digest(Path(n))==h,n
    perf.install();verify()
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('action',choices=('baseline','build','check','prepare','install','verify'))
    action=a.parse_args().action;hidden.run_hidden(action,__file__);globals()[action]()
