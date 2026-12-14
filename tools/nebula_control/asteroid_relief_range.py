"""High-quality physical asteroid tier promotion: hidden RP9 checks and install."""
from pathlib import Path
import argparse,json,shutil,struct,subprocess,sys

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools/base_interiors'),str(ROOT/'tools/graphics_settings'),str(Path(__file__).parent)]
import performance as perf
import audit_render as hidden
import check_asteroid_mesh as mesh
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition/high_relief'
BUILD,PROBE=OUT/'build',OUT/'probe'
perf.OUT,perf.BUILD,perf.PROBE=OUT,BUILD,PROBE
hidden.OUT=OUT
SHADERS=('surface_material.hlsl','solar_halo_visibility.hlsli','rock_relief.hlsli','rock_fog.hlsli','asteroid_simple.hlsl')
perf.SOURCES+=('src/include/graphics_policy.h','src/include/graphics_settings.h',
 'src/include/render/IRPRockNormals.h','src/freelancer/Client/procedural_asteroid_material.h',
 'DATA_EXTRA/SHADERS/surface_material.hlsl','tools/nebula_control/asteroid_relief_range.py',
 'tools/nebula_control/asteroid_relief_range_cases.inl','tools/nebula_control/asteroid_relief_quality_bridge.cpp',
 'tools/nebula_control/check_object_fog.cpp')

def hashes():return {n:perf.base.digest(ROOT/n) for n in perf.SOURCES}

def build():
    before=hashes();perf.build();assert hashes()==before,'Sources changed during build'

def check(shaders_installed=True,cases='asteroid_relief_range_cases.inl',gpu_timeout=180):
    built=perf.read('build.json');assert built['sources']==hashes()
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    for name in SHADERS:
        if shaders_installed:
            assert perf.base.digest(ROOT/'DATA_EXTRA/SHADERS'/name)==perf.base.digest(perf.GAME/'DATA_EXTRA/SHADERS'/name)
        shutil.copy2(ROOT/'DATA_EXTRA/SHADERS'/name,shaders/name)
    shutil.copy2(perf.GAME/'bin/nomad_legacy_engine.ini',PROBE/'bin/nomad_legacy_engine.ini')
    assets={};mat=mesh.DATA/'SOLAR/ASTEROIDS_MOD/ku_tgk/ast_ku_tgk.mat';assets[str(mat)]=mesh.digest(mat)
    library=mesh.leaves(mat.read_bytes())[1]
    textures={mesh.crc(n.split('/')[-2]):b.rstrip(b'\0').decode('ascii') for n,_,b in library if n.lower().endswith('/dt_name')}
    for letter in 'abc':
        path=mesh.DATA/f'SOLAR/ASTEROIDS_MOD/ku_tgk/ast_ktgk_nrml_{letter}.3db';assets[str(path)]=mesh.digest(path)
        nodes=mesh.leaves(path.read_bytes())[1];blob=next(b for n,_,b in nodes if n.lower().endswith('/vmeshdata'))
        _,descriptors,groups=mesh.triangles(blob);assert len(groups)==1
        name=textures[descriptors[0][0]]
        texture=next(b for n,_,b in library+nodes if n.lower().endswith('/'+name.lower()+'/mips') or n.lower().endswith('/'+name.lower()+'/mip0'))
        (PROBE/(letter+'.bin')).write_bytes(struct.pack('<I',len(groups[0]))+b''.join(groups[0]))
        (PROBE/(letter+'.texture')).write_bytes(texture)
    compiler,env=perf.base.compiler_env()
    sdk=Path('C:/Program Files (x86)/Windows Kits/10/Include')
    version=sorted(p for p in sdk.iterdir() if (p/'um/Windows.h').exists())[-1]
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';'+str(version/'winrt')+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';'+str(perf.GAME/'bin')+';'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    flags=['/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX']
    perf.run('quality_compile',[compiler/'cl.exe',*flags,'/LD','/I'+str(ROOT/'src/include'),
        ROOT/'tools/nebula_control/asteroid_relief_quality_bridge.cpp','/Fo'+str(PROBE/'quality.obj'),
        '/Fe'+str(PROBE/'bin/Common.dll'),'/link','/EXPORT:PortGraphicsRenderValue',
        '/EXPORT:SetReliefQuality'],env)
    source=(ROOT/'tools/nebula_control/check_object_fog.cpp').read_text()
    prefix='#include <fstream>\n#include <string>\n#include "procedural_asteroid_material.h"\n#include "RP9ShaderManifest.h"\n'
    prefix+=f'#define SHADER_ROOT "{(ROOT/"DATA_EXTRA/SHADERS").as_posix()}/"\n'
    prefix+=f'#define MESH_DIR "{PROBE.as_posix()}/"\n#define QUALITY_BRIDGE "{PROBE.as_posix()}/bin/Common.dll"\n'
    (PROBE/'route.cpp').write_text(prefix+source[:source.index(' for(float keep:')]+f'\n#include "{cases}"\n}}\n')
    perf.run('probe_compile',[compiler/'cl.exe',*flags,'/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/DASTEROID_SPAWN_CHECK',
        *['/I'+str(ROOT/n) for n in ('src/RP9','src/include','src/freelancer/Client','tools/nebula_control')],
        PROBE/'route.cpp','/Fo'+str(PROBE/'route.obj'),'/Fe'+str(PROBE/'bin/route.exe'),
        *[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')],
        '/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib'],env)
    with (OUT/'gpu.log').open('wb') as log:
        subprocess.run([str(PROBE/'bin/route.exe'),str(OUT/'comparison.png')],cwd=PROBE,
            env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=gpu_timeout,check=True)
    print((OUT/'gpu.log').read_text(errors='replace')[-3500:],flush=True)
    assert built['sources']==hashes()
    perf.base.BUILD=BUILD;deps,count=perf.base.verify_imports(('RP9.dll',))
    perf.save('checks.json',dict(passed=True,build=perf.base.digest(OUT/'build.json'),sources=hashes(),
        assets=assets,dependencies=deps,imports=count,game_launched=False,gpu_log=perf.base.digest(OUT/'gpu.log')))

def prepare():
    c=perf.read('checks.json');assert c['passed'] and c['sources']==hashes()
    for n,h in c['dependencies'].items():assert perf.base.digest(perf.GAME/'bin'/n)==h,n
    for n,h in c['assets'].items():assert perf.base.digest(Path(n))==h,n
    perf.prepare();plan=perf.read('install.json')
    paths=[p for p in (perf.GAME/'bin').iterdir() if p.suffix.lower() in ('.dll','.exe','.pdb','.ini') and p.name not in perf.FILES]
    paths+=list((perf.GAME/'DATA_EXTRA/SHADERS').glob('*.hlsl'))+list((perf.GAME/'DATA_EXTRA/SHADERS').glob('*.hlsli'))
    paths+=[Path(n) for n in c['assets']]
    plan['guards']={str(p):perf.base.digest(p) for p in paths}
    plan.update(game_launched=False,settings_changed=False,shaders_changed=False,cache_cleared=False)
    perf.save('install.json',plan)

def verify():
    plan=perf.read('install.json');assert plan['installed']
    for n,v in plan['files'].items():assert perf.base.digest(perf.GAME/'bin'/n)==v['after'],n
    for n,h in plan['guards'].items():assert perf.base.digest(Path(n))==h,n
    print('PASS installed RP9 and symbols; all guarded client, DLLs, shaders, assets and settings preserved')

def install():
    plan=perf.read('install.json');assert perf.read('checks.json')['sources']==hashes()
    for n,h in plan['guards'].items():assert perf.base.digest(Path(n))==h,n
    for n,h in perf.read('checks.json')['dependencies'].items():assert perf.base.digest(perf.GAME/'bin'/n)==h,n
    perf.install();verify()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action;hidden.run_hidden(action,__file__);globals()[action]()
