"""Standalone GPU checks for atmosphere depth, shadow routing and lane brightness."""
from pathlib import Path
import json, os, shutil, subprocess, sys
import build_space_depth as build
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/graphics_settings/space_depth'
BUILD=OUT/'build';PROBE=OUT/'probe'
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env

def record_checks():
    compiled=json.loads((OUT/'build.json').read_text())
    assert compiled['sources']==build.source_hashes()
    assert compiled['binaries']=={n:build.base.digest(BUILD/'bin'/n) for n in build.FILES}
    assert compiled['rp9_objects']=={n:build.base.digest(BUILD/'obj/RP9'/(n+'.obj')) for n in compiled['rp9_objects']}
    for name,marker in [('atmosphere','PASS production RP9 atmosphere:'),
                        ('shadow','PASS: player 8K/full filter'),
                        ('lane','PASS all four qualities and six lane palettes:')]:
        log=(OUT/(name+'.log')).read_text()
        assert marker in log and 'FAIL' not in log,name
        # Logs must describe the current fixture and actual RP9 object code.
        inputs=[ROOT/'tools/graphics_settings'/('space_depth_probe.cpp' if name=='atmosphere' else
                'lane_brightness_probe.cpp' if name=='lane' else '../player_shadow_quality/check_route.cpp')]
        if name!='lane':inputs += [BUILD/'obj/RP9'/(n+'.obj') for n in compiled['rp9_objects']]
        assert max(p.stat().st_mtime_ns for p in inputs)<=(OUT/(name+'.log')).stat().st_mtime_ns,name
    report={**compiled,'passed':True,'game_launched':False,
        'logs':{n:build.base.digest(OUT/(n+'.log')) for n in ('atmosphere','shadow','lane')},
        'tools':{str(p.relative_to(ROOT)):build.base.digest(p) for p in [Path(__file__),
            ROOT/'tools/graphics_settings/space_depth_probe.cpp',ROOT/'tools/graphics_settings/lane_brightness_probe.cpp',
            ROOT/'tools/player_shadow_quality/check_route.cpp',ROOT/'tools/check_tradelane_render.cpp']},
        'lane_reference':{'path':'D:/Games/FL_MOD/DATA_EXTRA/SHADERS/tradelane_corridor.hlsl',
            'sha256':build.base.digest(Path('D:/Games/FL_MOD/DATA_EXTRA/SHADERS/tradelane_corridor.hlsl'))},
        'cache_files':{p.name:build.base.digest(p) for p in build.base.cache_files(PROBE/'cache')},
        'scope':'Hidden D3D9 HAL fixtures using production RP9 objects and real shaders; no in-game visual or performance claim'}
    (OUT/'checks.json').write_text(json.dumps(report,indent=2))
    print('PASS verification recorded against current production objects and binaries')

def main():
    compiler,env=compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache')
    env['TEMP']=env['TMP']=str(PROBE)
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    for name in ('planet_atmosphere.hlsl','surface_material.hlsl','tradelane_corridor.hlsl'):
        shutil.copy2(ROOT/'DATA_EXTRA/SHADERS'/name,shaders/name)
    objects=[str(BUILD/'obj/RP9'/(n+'.obj')) for n in ('RP9','RP9Ex','Mgsdb')]
    common=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
        '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
        '/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools')]
    libraries=['/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
    def run(name,args):
        log=OUT/(name+'.log')
        with log.open('wb') as stream:r=subprocess.run(args,cwd=PROBE,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print(log.read_text(errors='replace')[-4500:],flush=True);r.check_returncode()
    for name,source in [('atmosphere',ROOT/'tools/graphics_settings/space_depth_probe.cpp')]:
        exe=PROBE/'bin'/(name+'.exe')
        run(name+'_build',common+[str(source),'/Fo'+str(PROBE/(name+'.obj')),'/Fe'+str(exe)]+objects+libraries)
        run(name,[str(exe)])
    shadow=(ROOT/'tools/player_shadow_quality/check_route.cpp').read_text()
    shadow=shadow.replace('{1u,3u,35u,67u,129u}','{1u,3u,35u,67u,129u,8195u,8227u,8259u}')
    shadow=shadow.replace('const bool localStatic=(flags&2u)==0;', 'const bool localStatic=(flags&2u)==0 || (flags&8192u)!=0;')
    shadow=shadow.replace('if(flags==35)', 'if((flags&~8192u)==35)').replace('if(flags==67)','if((flags&~8192u)==67)')
    shadow=shadow.replace('// The moving map carries ships', '''
 Require(render(8195)==station,"large dynamic hull samples 8K near shadows");
 e->ShadowResolution[0]=4096;e->ShadowResolution[1]=2048;begin(8195);
 Require(constant(60,1)==1.f/4096 && constant(95,0)==1.f/2048,"medium 4K near / 2K far constants");pipe->ExSurfaceEnd();
 e->ShadowResolution[0]=8192;e->ShadowResolution[1]=4096;
 // The moving map carries ships''')
    shadow=shadow.replace('unsigned distant=render(1);','unsigned distant=render(1);Require(render(8195)==distant,"large dynamic hull fades to far map");')
    shadow=shadow.replace('unsigned transition=render(1);','unsigned transition=render(1);Require(render(8195)==transition,"large hull gradual cascade transition");')
    source=PROBE/'shadow.cpp';source.write_text(shadow)
    exe=PROBE/'bin/shadow.exe'
    run('shadow_build',common+[str(source),'/Fo'+str(PROBE/'shadow.obj'),'/Fe'+str(exe)]+objects+libraries)
    run('shadow',[str(exe)])
    exe=PROBE/'bin/lane.exe'
    run('lane_build',common+[str(ROOT/'tools/graphics_settings/lane_brightness_probe.cpp'),'/Fo'+str(PROBE/'lane.obj'),'/Fe'+str(exe)]+libraries)
    run('lane',[str(exe),str(shaders/'tradelane_corridor.hlsl'),'D:/Games/FL_MOD/DATA_EXTRA/SHADERS/tradelane_corridor.hlsl'])
    print('PASS atmosphere, shadow and lane production fixtures')
    record_checks()

if __name__=='__main__':record_checks() if '--record-existing' in sys.argv else main()
