"""Restore the basic sun disc beneath retained nebula fog; leave optical rays alone."""
from pathlib import Path
import argparse, json, subprocess, sys
import early_disc as task
ROOT=task.ROOT;OUT=ROOT/'out/graphics_settings/sun_halo/disc_handoff'
task.OUT=OUT;task.BUILD=OUT/'build';task.PROBE=OUT/'probe'
task.base.OUT,task.base.BUILD=OUT,task.BUILD
task.SOURCES=('src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/solar_nebula_transition.h',
 'src/freelancer/Client/space_scene_obj_draw.cpp','src/freelancer/Client/nebula_volume.cpp',
 'tools/sun_halo/early_disc.py','tools/sun_halo/disc_handoff.py',
 'tools/sun_halo/disc_handoff_stub.inl','tools/sun_halo/disc_handoff_cases.inl','tools/sun_halo/early_disc_cases.inl')

def check():
 task.PROBE.mkdir(parents=True,exist_ok=True)
 before=(OUT/'baseline_source.cpp').read_text(encoding='utf-8')
 after=(ROOT/task.SOURCES[0]).read_text(encoding='utf-8')
 assert task.base.digest(OUT/'baseline_source.cpp')==task.read('baseline.json')['source_sha256']
 preserved=('float SolarNebulaThrough(', 'float SolarVisualImmersion(', 'float SolarStructuredStrength(',
  'void FStarSphere::Draw(', 'void FStarSphere::DrawFlare(', 'float StarSphereAttachedEffectVisibility(',
  'void StarSphereDrawNebulaHalo(', 'void StarGlowDrawBillboard(', 'void StarSphereDrawNebulaBillboard(')
 for name in preserved:assert task.function(before,name)==task.function(after,name),name
 head=(ROOT/'tools/sun_halo/disc_handoff_stub.inl').read_text()
 model='''
struct FStarSphere {
 OwnerType* Owner=&owner;FStarGlowDesc* StarGlow=&glow;FStarGlowDesc* StarCenter=&disc;float Radius=20;
 void DrawSimple(void*);void DrawBillboard(void*,float,float);
};
'''
 code=head
 for name,src in [('Before',before),('After',after)]:
  code+='\nnamespace '+name+' {\n'+model+task.block(src)
  code+='''
float GSolarGlowFade=1;bool GSolarPostHalo=false,GbSolarPostBurnthrough=false,GbNebulaSolarBillboardPass=false;
void StarGlowDrawBillboard(FStarGlowDesc* Desc,float const*,float Scale,float const*,float const*,float Alpha,bool=true){Record(Desc,Alpha*GSolarGlowFade,Scale);}
'''
  if name=='After':code+=task.function(src,'bool SolarDiscBehindRetainedFog(')
  for fn in ('void FStarSphere::DrawBillboard(', 'void FStarSphere::DrawSimple(', 'void StarSphereDrawNebulaBillboard('):
   code+='\n'+task.function(src,fn)
  code+='\n}\n'
 code+=(ROOT/'tools/sun_halo/disc_handoff_cases.inl').read_text()
 (task.PROBE/'routes.cpp').write_text(code)
 # Reuse the response regression separately; it exercises the actual unchanged
 # transmission functions, including zero-delay configuration in a fresh process.
 # That fixture uses one shared mock solar type for both namespaces.
 response=head+model+'\nnamespace Before {\n'+task.block(before)+'}\nnamespace After {\n'+task.block(after)+'}\n'
 response+=(ROOT/'tools/sun_halo/early_disc_cases.inl').read_text()
 (task.PROBE/'response.cpp').write_text(response)
 compiler,env=task.base.compiler_env()
 runs=[('routes_compile',[str(compiler/'cl.exe'),'/nologo','/EHsc','/MT','/O2','/std:c++17',
  '/I'+str(ROOT/'src/freelancer/Client'),'routes.cpp','/Feroutes.exe']),
  ('result',[str(task.PROBE/'routes.exe')]),
  ('response_compile',[str(compiler/'cl.exe'),'/nologo','/EHsc','/MT','/O2','/std:c++17',
  '/I'+str(ROOT/'src/freelancer/Client'),'response.cpp','/Feresponse.exe']),
  ('response',[str(task.PROBE/'response.exe')]),('zero_delay',[str(task.PROBE/'response.exe'),'zero'])]
 for name,args in runs:
  with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run(args,cwd=task.PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  print((OUT/(name+'.log')).read_text(errors='replace')[-4500:],flush=True);r.check_returncode()
 task.save('checks.json',{'passed':True,'sources':task.hashes(),'game_launched':False,
  'preserved_functions':preserved,'log':task.base.digest(OUT/'result.log'),
  'zero_delay_log':task.base.digest(OUT/'zero_delay.log'),'response_log':task.base.digest(OUT/'response.log')})

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('check','build','prepare','install'))
 action=p.parse_args().action
 check() if action=='check' else getattr(task,action)()
