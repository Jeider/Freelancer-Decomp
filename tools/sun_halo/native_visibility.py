"""Separate native solar sprites from enhanced optical extinction; bounded build/install."""
from pathlib import Path
import argparse,subprocess
import early_disc as task
ROOT=task.ROOT;OUT=ROOT/'out/graphics_settings/sun_halo/native_visibility'
task.OUT=OUT;task.BUILD=OUT/'build';task.PROBE=OUT/'probe';task.base.OUT=OUT;task.base.BUILD=task.BUILD
task.SOURCES=('src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/solar_nebula_transition.h',
 'src/freelancer/Client/space_scene_obj_draw.cpp','src/freelancer/Client/nebula_volume.cpp',
 'tools/sun_halo/early_disc.py','tools/sun_halo/native_visibility.py',
 'tools/sun_halo/native_visibility_stub.inl','tools/sun_halo/native_visibility_cases.inl',
 'tools/sun_halo/native_visibility_gpu.cpp','tools/sun_halo/early_disc_cases.inl')

def check():
 task.PROBE.mkdir(parents=True,exist_ok=True)
 before=(OUT/'baseline_source.cpp').read_text(encoding='utf-8')
 after=(ROOT/task.SOURCES[0]).read_text(encoding='utf-8')
 assert task.base.digest(OUT/'baseline_source.cpp')==task.read('baseline.json')['source_sha256']
 preserved=('float SolarNebulaThrough(', 'float SolarVisualImmersion(', 'float SolarStructuredStrength(',
  'void FStarSphere::Draw(', 'void FStarSphere::DrawFlare(', 'float StarSphereAttachedEffectVisibility(',
  'void StarSphereDrawNebulaBillboard(')
 for name in preserved:assert task.function(before,name)==task.function(after,name),name
 head=(ROOT/'tools/sun_halo/native_visibility_stub.inl').read_text()
 model='''
struct FStarSphere {
 OwnerType* Owner=&owner;FStarGlowDesc* StarGlow=&glow;FStarGlowDesc* StarCenter=&disc;void* SunBody=(void*)1;float Radius=3000;
 void DrawSimple(void*);void DrawBillboard(void*,float,float);
};
struct FStarSphereListNode {FStarSphereListNode* Next;FStarSphereListNode* Prev;FStarSphere* Sphere;};
struct FStarSphereList {FStarSphereListNode* Sentinel;};
FStarSphereListNode sentinel{},node{};FStarSphereList list{&sentinel};
FStarSphereList* StarSphereList(){return &list;}
void SetSun(FStarSphere* s){sentinel.Next=&node;node.Next=&sentinel;node.Sphere=s;}
'''
 code=head
 for name,source in [('Before',before),('After',after)]:
  code+='\nnamespace '+name+' {\n'+model+task.block(source)
  code+='\nfloat GSolarGlowFade=1;bool GSolarPostHalo=false,GbSolarPostBurnthrough=false,GbNebulaSolarBillboardPass=false,GbSolarBasicSpritePass=false;\n'
  code+=task.function(source,'bool SolarDiscBehindRetainedFog(')+'\n'
  if name=='After':code+=task.function(source,'void DrawBasicSolarBillboard(')+'\n'
  for fn in ('float SolarOpticsStrength(', 'void StarGlowDrawBillboard(', 'void FStarSphere::DrawBillboard(',
             'void FStarSphere::DrawSimple(', 'void StarSphereDrawNebulaBillboard(', 'void StarSphereDrawNebulaHalo('):
   code+='\n'+task.function(source,fn)
  code+='\n}\n'
 code+=(ROOT/'tools/sun_halo/native_visibility_cases.inl').read_text()
 (task.PROBE/'routes.cpp').write_text(code)
 response=head+'struct FStarSphere{OwnerType* Owner=&owner;};\nnamespace Before{'+task.block(before)+'}\nnamespace After{'+task.block(after)+'}\n'
 response+=(ROOT/'tools/sun_halo/early_disc_cases.inl').read_text()
 (task.PROBE/'response.cpp').write_text(response)
 compiler,env=task.base.compiler_env()
 def compile(name):return [str(compiler/'cl.exe'),'/nologo','/EHsc','/MT','/O2','/std:c++17','/I'+str(ROOT/'src/freelancer/Client'),name+'.cpp','/Fe'+name+'.exe']
 for name,args in [('routes_compile',compile('routes')),('result',[str(task.PROBE/'routes.exe')]),
                   ('response_compile',compile('response')),('response',[str(task.PROBE/'response.exe')]),
                   ('zero_delay',[str(task.PROBE/'response.exe'),'zero'])]:
  with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run(args,cwd=task.PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  print((OUT/(name+'.log')).read_text(errors='replace')[-5000:],flush=True);r.check_returncode()
 task.save('checks.json',{'passed':True,'sources':task.hashes(),'game_launched':False,
  'preserved_functions':preserved,'log':task.base.digest(OUT/'result.log'),
  'zero_delay_log':task.base.digest(OUT/'zero_delay.log'),'response_log':task.base.digest(OUT/'response.log')})

def gpu():
 checks=task.read('checks.json');assert checks['sources']==task.hashes()
 compiler,env=task.base.compiler_env()
 args=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MT','/O2','/std:c++17',
  str(ROOT/'tools/sun_halo/native_visibility_gpu.cpp'),'/Fegpu.exe','/link','d3d9.lib','user32.lib']
 for name,cmd in [('gpu_compile',args),('gpu_result',[str(task.PROBE/'gpu.exe')])]:
  with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run(cmd,cwd=task.PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
  print((OUT/(name+'.log')).read_text(errors='replace')[-4000:],flush=True);r.check_returncode()
 checks['gpu_log']=task.base.digest(OUT/'gpu_result.log');checks['capture']=task.base.digest(task.PROBE/'blend_inputs.csv');task.save('checks.json',checks)

def prepare():
 c=task.read('checks.json');assert c['gpu_log']==task.base.digest(OUT/'gpu_result.log')
 assert c['capture']==task.base.digest(task.PROBE/'blend_inputs.csv')
 task.prepare()

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('check','gpu','build','prepare','install'))
 action=p.parse_args().action
 globals()[action]() if action in ('check','gpu','prepare') else getattr(task,action)()
