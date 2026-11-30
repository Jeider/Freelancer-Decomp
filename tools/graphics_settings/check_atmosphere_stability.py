"""Reproduce/check repeated native sphere patches against production RP9 code."""
from pathlib import Path
import json, os, subprocess, sys
import build_space_depth as shared

ROOT=shared.ROOT;OUT=shared.OUT/'atmosphere_stability';BUILD=OUT/'build';PROBE=OUT/'probe'
base=shared.base
SOURCES=('src/RP9/RP9.cpp','src/RP9/RP9.h','src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h',
    'src/RP9/RP9AtmosphereScene.inl','DATA_EXTRA/SHADERS/planet_atmosphere.hlsl',
    'tools/graphics_settings/space_depth_probe.cpp','tools/graphics_settings/check_atmosphere_stability.py')

def hashes():return {n:base.digest(ROOT/n) for n in SOURCES}

def main():
    baseline='--baseline' in sys.argv;name='before' if baseline else 'after';sources=hashes()
    compiler,env=base.compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    (shaders/'planet_atmosphere.hlsl').write_bytes((ROOT/'DATA_EXTRA/SHADERS/planet_atmosphere.hlsl').read_bytes())
    objects=[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')]
    objhash={str(p.relative_to(OUT)):base.digest(p) for p in objects}
    command=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
        '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
        '/DATMOSPHERE_STABILITY_CHECK','/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools')]
    if baseline:command.append('/DATMOSPHERE_EXPECT_BUG')
    exe=PROBE/'bin'/(name+'.exe')
    command += [str(ROOT/'tools/graphics_settings/space_depth_probe.cpp'),'/Fo'+str(PROBE/(name+'.obj')),
        '/Fe'+str(exe),*map(str,objects),'/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
    for suffix,args in [('_build',command),('',[str(exe)])]:
        log=OUT/(name+suffix+'.log')
        with log.open('wb') as stream:
            result=subprocess.run(args,cwd=PROBE,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print(log.read_text(errors='replace')[-3500:],flush=True);result.check_returncode()
    assert sources==hashes()
    report={'passed':True,'baseline_bug_expected':baseline,'game_launched':False,'sources':sources,'objects':objhash,
        'log_sha256':base.digest(OUT/(name+'.log')),'cache_files':{p.name:base.digest(p) for p in base.cache_files(PROBE/'cache')}}
    (OUT/(name+'.json')).write_text(json.dumps(report,indent=2))

if __name__=='__main__':main()
