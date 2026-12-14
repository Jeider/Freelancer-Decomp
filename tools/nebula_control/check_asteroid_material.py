"""Validate smooth procedural-rock relief using production RP9 and installed Ku models."""
from pathlib import Path
import json,shutil,struct,subprocess
import check_asteroid_mesh as mesh
ROOT=mesh.ROOT
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/material_transition'
BUILD=OUT/'build';PROBE=OUT/'probe'
SOURCES=['src/freelancer/Client/procedural_asteroid_material.h','src/freelancer/Client/server_asteroid_fade.h',
 'src/freelancer/Client/space_scene_obj_draw.cpp','src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h',
 'src/include/render/IRPLocalShadows.h','DATA_EXTRA/SHADERS/surface_material.hlsl',
 'tools/nebula_control/check_asteroid_material.py','tools/nebula_control/asteroid_material_cases.inl']

def main():
    compiler,env=mesh.compiler_env();PROBE.mkdir(parents=True,exist_ok=True)
    sdk=Path('C:/Program Files (x86)/Windows Kits/10/Include')
    version=sorted(p for p in sdk.iterdir() if (p/'um/Windows.h').exists())[-1]
    env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';'+str(version/'winrt')+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH']
    env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    (PROBE/'bin').mkdir(parents=True,exist_ok=True)
    shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/'DATA_EXTRA/SHADERS/surface_material.hlsl',shaders/'surface_material.hlsl')
    shutil.copy2(Path('D:/Games/FL_MOD/bin/nomad_legacy_engine.ini'),PROBE/'bin/nomad_legacy_engine.ini')
    sources={p:mesh.digest(ROOT/p) for p in SOURCES}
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
    source=(ROOT/'tools/nebula_control/check_object_fog.cpp').read_text()
    source='#include <fstream>\n#include <string>\n#include "procedural_asteroid_material.h"\n#include "server_asteroid_fade.h"\n#define MESH_DIR "'+PROBE.as_posix()+'/"\n'+source[:source.index(' for(float keep:')]+ '\n#include "asteroid_material_cases.inl"\n}\n'
    (PROBE/'route.cpp').write_text(source)
    objects=[str(BUILD/'obj/RP9'/(n+'.obj')) for n in ('RP9','RP9Ex','Mgsdb')]
    cmd=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
        '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/DASTEROID_SPAWN_CHECK',
        '/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX','/Isrc/RP9','/Isrc/include','/Isrc/freelancer/Client','/Itools/nebula_control',str(PROBE/'route.cpp'),
        '/Fo'+str(PROBE/'route.obj'),'/Fe'+str(PROBE/'bin/route.exe'),*objects,'/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),
        'd3d9.lib','user32.lib','gdi32.lib','dacom.lib','ddraw.lib','version.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
    for name,run in [('build_probe',cmd),('result',[str(PROBE/'bin/route.exe'),str(OUT/'preview.png')])]:
        with (OUT/(name+'.log')).open('wb') as log:
            r=subprocess.run(run,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        print((OUT/(name+'.log')).read_text(errors='replace')[-4500:],flush=True);r.check_returncode()
    assert sources=={p:mesh.digest(ROOT/p) for p in SOURCES}
    (OUT/'checks.json').write_text(json.dumps({'passed':True,'game_launched':False,'sources':sources,'assets':assets,
        'cache':{p.name:mesh.digest(p) for p in (PROBE/'cache').glob('*.bin')},
        'binaries':{n:mesh.digest(BUILD/'bin'/n) for n in ('RP9.dll','RP9.pdb','freelancer.exe','freelancer.pdb')}},indent=2))
if __name__=='__main__':main()
