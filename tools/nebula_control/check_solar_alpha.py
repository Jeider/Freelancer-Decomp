"""Read back actual shipyard alpha through RP9 in a standalone GPU fixture."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'tools/nebula_control')]
from repair_panel_normals import leaves
from build_asf_hq import compiler_env
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/fog_coverage/alpha'
BUILD=OUT/'build';PROBE=OUT/'probe'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    expected='--expect-bug' in sys.argv
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    compiler,env=compiler_env()
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache')
    env['TEMP']=env['TMP']=str(PROBE)
    if expected:env['SOLAR_ALPHA_EXPECT_BUG']='1'
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'DATA_EXTRA/SHADERS/surface_material.hlsl',shaders/'surface_material.hlsl')
    # Reuse hash-verified existing variants in this isolated test cache.
    prior=json.loads((OUT.parent/'solar_scope/checks.json').read_text())
    cache=PROBE/'cache';cache.mkdir(exist_ok=True)
    live=Path(os.environ['LOCALAPPDATA'])/'Freelancer-Decomp/RP9/ShaderCache'
    for name,h in prior['cache_files'].items():
        path=live/name
        if path.exists() and digest(path)==h and not (cache/name).exists():shutil.copy2(path,cache/name)
    mat=Path('D:/Games/FL_MOD/DATA/SOLAR/solar_mat_tink.mat')
    blob=next(b for n,_,b in leaves(mat.read_bytes())[1] if n.lower().endswith('/x_pnl_a.tga/mips'))
    (PROBE/'shipyard.dds').write_bytes(blob)
    prefix=(ROOT/'tools/nebula_control/check_object_fog.cpp').read_text().split(' for(float keep:')[0]
    prefix='#include "Material.h"\n'+prefix
    source=PROBE/'alpha.cpp';source.write_text(prefix+'\n#include "solar_alpha_cases.inl"\n}\n')
    objects=[str(BUILD/'obj/RP9'/(name+'.obj')) for name in ('RP9','RP9Ex','Mgsdb')]
    objects += [str(p) for p in (BUILD/'obj/Shading').glob('*.obj') if p.name!='Shading.obj']
    objects.append(str(PROBE/'shading_probe.obj'))
    cmd=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
        '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/DASTEROID_SPAWN_CHECK',
        '/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX','/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/Shading'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools/nebula_control'),
        str(source),'/Fo'+str(PROBE/'alpha.obj'),'/Fe'+str(PROBE/'bin/alpha.exe'),*objects,
        '/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
    suffix='before' if expected else 'after'
    # Both DLLs define DllMain; rename only the Shading entry point in the probe.
    shading=cmd[:cmd.index(str(source))]+['/c','/DDllMain=ShadingProbeDllMain',str(ROOT/'src/Shading/Shading.cpp'),'/Fo'+str(PROBE/'shading_probe.obj')]
    for name,args in [('shading_probe_build',shading),('build',cmd),(suffix,[str(PROBE/'bin/alpha.exe'),str(OUT/(suffix+'.png'))])]:
        with (OUT/(name+'.log')).open('wb') as log:
            result=subprocess.run(args,cwd=PROBE,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print((OUT/(name+'.log')).read_text(errors='replace')[-3500:],flush=True)
        result.check_returncode()
    if '--regression' in sys.argv:
        for name,content in (
            ('opaque_solar',prefix+'\n#include "solar_fog_cases.inl"\n}\n'),
            ('asteroid_regression',(ROOT/'tools/nebula_control/check_object_fog.cpp').read_text())):
            path=PROBE/(name+'.cpp');path.write_text(content)
            command=[a.replace(str(source),str(path)).replace(str(PROBE/'alpha.obj'),str(PROBE/(name+'.obj')))
                       .replace(str(PROBE/'bin/alpha.exe'),str(PROBE/'bin'/(name+'.exe'))) for a in cmd]
            command[1:1]=['/DSURFACE_SCATTER_CHECK','/DASTEROID_FOG_COVERAGE_CHECK']
            for step,args in [('build',command),('result',[str(PROBE/'bin'/(name+'.exe')),str(OUT/(name+'.png'))])]:
                log=OUT/(name+'_'+step+'.log')
                with log.open('wb') as stream:
                    result=subprocess.run(args,cwd=PROBE,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
                print(log.read_text(errors='replace')[-2400:],flush=True);result.check_returncode()
    (OUT/(suffix+'.json')).write_text(json.dumps({'passed':True,'expect_bug':expected,'game_launched':False,
        'regression':'--regression' in sys.argv,
        'renderer':digest(BUILD/'bin/RP9.dll'),'shading':digest(BUILD/'bin/Shading.dll'),'material':str(mat),'material_sha256':digest(mat),
        'texture_sha256':hashlib.sha256(blob).hexdigest(),'sources':{n:digest(ROOT/n) for n in
        ('src/Shading/Material.cpp','src/RP9/RP9Ex.cpp','DATA_EXTRA/SHADERS/surface_material.hlsl','tools/nebula_control/solar_alpha_cases.inl','tools/nebula_control/check_solar_alpha.py')}},indent=2))
if __name__=='__main__':main()
