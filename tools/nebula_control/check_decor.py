"""Standalone indexed asteroid rendering; does not start Freelancer."""
from pathlib import Path
import json,subprocess,os
import check_asteroid_mesh as mesh
ROOT=mesh.ROOT;OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/lod/decor';PROBE=OUT/'probe'
SOURCES=['src/freelancer/Client/far_rocks.cpp','src/freelancer/Client/asteroid_billboard.cpp',
 'src/freelancer/Client/asteroid_indexed_geometry.h',
 'src/freelancer/Client/asteroid_decor_data.h','src/freelancer/Client/asteroid_lod_policy.h',
 'src/freelancer/Client/asteroid_lod_batches.inl','src/RP9/RP9MeshInstances.h','src/RP9/RP9Ex.cpp',
 'src/RP9/RP9Ex.h','src/RP9/RP9.h','src/include/render/IRenderPipelineEx.h',
 'DATA_EXTRA/SHADERS/asteroid_simple.hlsl','DATA_EXTRA/SHADERS/far_rocks.hlsl',
 'tools/nebula_control/check_decor.cpp','tools/nebula_control/check_decor.py']
SOURCES+=['tools/nebula_control/check_decor_buffers.cpp']
def main():
 PROBE.mkdir(parents=True,exist_ok=True);compiler,env=mesh.compiler_env()
 env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
 env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH'];env['TEMP']=env['TMP']=str(PROBE)
 sources={p:mesh.digest(ROOT/p) for p in SOURCES}
 mat=mesh.DATA/'SOLAR/ASTEROIDS_MOD/om15/ast_om15.mat'
 library=mesh.leaves(mat.read_bytes())[1]
 texture_name=next(b.rstrip(b'\0').decode('ascii') for n,_,b in library if n.lower().endswith('/dt_name'))
 texture=next(b for n,_,b in library if n.lower().endswith('/'+texture_name.lower()+'/mips') or n.lower().endswith('/'+texture_name.lower()+'/mip0'))
 tex=PROBE/'om15.texture';tex.write_bytes(texture)
 exe=PROBE/'check.exe'
 cmd=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8','/DNOMINMAX','/D_CRT_SECURE_NO_WARNINGS',
  '/Isrc/RP9','tools/nebula_control/check_decor.cpp','/Fo'+str(PROBE/'check.obj'),'/Fe'+str(exe),
  '/link','d3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib']
 for name,args in [('build_probe',cmd),('result',[str(exe),str(ROOT/'DATA_EXTRA/SHADERS')+'/',str(PROBE/'cache'),str(tex),str(OUT/'preview')])]:
  with (OUT/(name+'.log')).open('wb') as stream:r=subprocess.run(args,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  print((OUT/(name+'.log')).read_text(errors='replace')[-5000:]);r.check_returncode()
 objects=[str(OUT/'build/obj/RP9'/(n+'.obj')) for n in ('RP9','RP9Ex','Mgsdb')]
 api_exe=PROBE/'buffers.exe'
 api_cmd=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
  '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
  '/Isrc/RP9','/Isrc/include','tools/nebula_control/check_decor_buffers.cpp','/Fo'+str(PROBE/'buffers.obj'),'/Fe'+str(api_exe),*objects,
  '/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib',
  'dacom.lib','ddraw.lib','version.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
 for name,args in [('build_buffers',api_cmd),('result_buffers',[str(api_exe)])]:
  with (OUT/(name+'.log')).open('wb') as stream:r=subprocess.run(args,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  print((OUT/(name+'.log')).read_text(errors='replace')[-3000:]);r.check_returncode()
 assert sources=={p:mesh.digest(ROOT/p) for p in SOURCES}
 (OUT/'checks.json').write_text(json.dumps({'passed':True,'game_launched':False,'sources':sources,
  'assets':{str(mat):mesh.digest(mat)},'geometry':mesh.digest(OUT/'geometry.json'),
  'cache_files':{p.name:mesh.digest(p) for p in (PROBE/'cache').glob('*.bin')}},indent=2))
if __name__=='__main__':main()
