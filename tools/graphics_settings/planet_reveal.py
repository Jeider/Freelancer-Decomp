"""Build, check and install the later planet reveal in generated nebulae."""
from pathlib import Path
import argparse, json, os, subprocess, sys
import build_space_depth as shared
ROOT=shared.ROOT;GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/graphics_settings/space_depth/planet_reveal';BUILD=OUT/'build';PROBE=OUT/'probe'
base=shared.base;base.OUT,base.BUILD=OUT,BUILD
FILES=('RP9.dll','RP9.pdb','freelancer.exe','freelancer.pdb')
SHADERS=('planet_surface.hlsl','planet_atmosphere.hlsl')
SOURCES=(*shared.SOURCES,'src/freelancer/Client/planet_nebula_reveal.h',
 'src/freelancer/Client/solar_nebula_transition.h','DATA_EXTRA/SHADERS/planet_surface.hlsl',
 'tools/graphics_settings/planet_reveal.py','tools/graphics_settings/planet_reveal_gpu.inl',
 'tools/graphics_settings/space_depth_probe.cpp','tools/graphics_settings/build_space_depth.py')
def hashes():return {p:base.digest(ROOT/p) for p in SOURCES}
def save(n,data):
 OUT.mkdir(parents=True,exist_ok=True);(OUT/n).write_text(json.dumps(data,indent=2))
def read(n):return json.loads((OUT/n).read_text())
def verify_build_sources(built):
 # Probe/installer edits do not require recompiling unchanged engine objects.
 current=hashes()
 for n,h in built['sources'].items():
  if not n.startswith('tools/'):assert current[n]==h,n
def build():
 shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,FILES,SOURCES
 shared.PROJECTS=(('RP9','RP9.dll'),('freelancer','freelancer.exe'))
 shared.main()

def check():
 built=read('build.json');verify_build_sources(built)
 for n,h in built['binaries'].items():assert base.digest(BUILD/'bin'/n)==h
 compiler,env=base.compiler_env()
 env['INCLUDE']=';'.join(p for p in env['INCLUDE'].split(';') if 'DXSDK' not in p.upper())+';C:/DXSDK_Jun10/Include'
 env['PATH']=str(ROOT/'bin')+';D:/Games/FL_MOD/bin;'+env['PATH']
 env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
 (PROBE/'bin').mkdir(parents=True,exist_ok=True)
 shaders=PROBE/'DATA_EXTRA/SHADERS';shaders.mkdir(parents=True,exist_ok=True)
 for n in SHADERS:(shaders/n).write_bytes((ROOT/'DATA_EXTRA/SHADERS'/n).read_bytes())
 surface=(shaders/SHADERS[0]).read_text();air=(shaders/SHADERS[1]).read_text()
 def coverage(s):return s[s.index('float PlanetBayerDigit'):s.index('row_major float4x4')]
 assert coverage(surface)==coverage(air),'Surface and atmosphere masks differ'
 code=(ROOT/'tools/graphics_settings/space_depth_probe.cpp').read_text()
 code=code.replace('bool ReverseChunks=false;','bool ReverseChunks=false;float TestVisibility=1;')
 code=code.replace('C(P->BeginPlanetAtmosphereScene(1,100));\n  if(Occluder)',
  'C(P->BeginPlanetAtmosphereScene(1,100));C(P->SetPlanetVisibility(TestVisibility));\n  if(Occluder)')
 code=code.replace('C(P->SetPlanetAtmosphere(nullptr));\n  C(P->CompositePlanetAtmospheres());',
  'C(P->SetPlanetAtmosphere(nullptr));C(P->SetPlanetVisibility(1));\n  C(P->CompositePlanetAtmospheres());')
 code=code.replace('Read->Release();Target->Release();',
  (ROOT/'tools/graphics_settings/planet_reveal_gpu.inl').read_text()+'\nRead->Release();Target->Release();')
 (PROBE/'gpu.cpp').write_text(code)
 cpu=r'''
#include "planet_nebula_reveal.h"
#include <cassert>
#include <cstdio>
int main(){
 for(int fps : {30,60,144}) {
  PlanetNebulaReveal s;assert(s.Update(1,true,1,0,3)==0);
  float old=0;
  for(int i=1;i<=fps*3+1;++i){float v=s.Update(1,true,0,double(i)/fps,3);
   assert(v>=old && v<=1);old=v;
   if(i==fps)assert(v>.25f && v<.27f);
  }assert(old>.999f);
  assert(s.Update(2,true,0,4,3)==1); // system change must not carry fog
  assert(s.Update(2,false,1,4.1,3)==1); // low/off
  assert(s.Update(3,true,.25f,5,3)==0);
  assert(s.Update(3,true,0,5,3)==0); // repeated render same tick
  assert(s.Update(3,true,0,100,3)<.01f); // hitch is capped
  assert(s.Update(3,true,0,1,3)==1); // timer reset
 }
 PlanetNebulaReveal s;assert(s.Update(1,true,.5f,0,0)==0);
 assert(s.Update(1,true,0,1,0)==1);
 assert(s.Update(1,true,1,1.1,3)<1);assert(s.Update(1,true,1,1.2,3)<.5f);
 float old=0;
 for(int i=25;i>=0;--i){PlanetNebulaReveal t;float v=t.Update(1,true,i*.01f,0,3);assert(v>=old);old=v;}
 assert(old==1);puts("PASS authored boundary curve, 30/60/144 FPS, exit/re-entry, pause/hitch, system reset, low/off");
}
'''
 (PROBE/'cpu.cpp').write_text(cpu)
 common=[str(compiler/'cl.exe'),'/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8',
  '/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
  '/DATMOSPHERE_STABILITY_CHECK','/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),
  '/I'+str(ROOT/'src/freelancer/Client'),'/I'+str(ROOT/'tools')]
 objects=[str(BUILD/'obj/RP9'/(n+'.obj')) for n in ('RP9','RP9Ex','Mgsdb')]
 libs=['/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib',
  'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','dacom.lib','ddraw.lib','version.lib',
  'C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
 for name in ('cpu','gpu'):
  exe=PROBE/'bin'/(name+'.exe')
  args=common+[str(PROBE/(name+'.cpp')),'/Fo'+str(PROBE/(name+'.obj')),'/Fe'+str(exe)]+(objects+libs if name=='gpu' else [])
  for suffix,command in [('_build',args),('',[str(exe)])]:
   log=OUT/(name+suffix+'.log')
   with log.open('wb') as f:r=subprocess.run(command,cwd=PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
   print(log.read_text(errors='replace')[-4500:],flush=True);r.check_returncode()
 verify_build_sources(built)
 save('checks.json',{'passed':True,'sources':hashes(),'binaries':built['binaries'],
  'logs':{n:base.digest(OUT/(n+'.log')) for n in ('cpu','gpu')},'game_launched':False})

def prepare():
 checks,built=read('checks.json'),read('build.json')
 assert checks['passed'] and checks['sources']==hashes();verify_build_sources(built)
 for n,h in built['binaries'].items():assert base.digest(BUILD/'bin'/n)==h
 for n,h in checks['logs'].items():assert base.digest(OUT/(n+'.log'))==h
 deps,count=base.verify_imports()
 files={GAME/'bin'/n:BUILD/'bin'/n for n in FILES}
 files.update({GAME/'DATA_EXTRA/SHADERS'/n:ROOT/'DATA_EXTRA/SHADERS'/n for n in SHADERS})
 previous=json.loads((ROOT/'out/graphics_settings/sun_halo/early_disc/install.json').read_text())
 guards={p:base.digest(Path(p)) for p in previous['guards'] if Path(p) not in files}
 save('install.json',{'installed':False,'sources':hashes(),'checks':base.digest(OUT/'checks.json'),
  'guards':guards,'dependencies':deps,'verified_imports':count,'game_launched':False,'data_changed':False,
  'embedded_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
  'files':{str(p):{'source':str(s),'before':base.digest(p),'after':base.digest(s)} for p,s in files.items()}})
 print(f'Ready: client/RP9/symbols and two shaders; {count} imports; DATA and cloud/sun shaders preserved')

def install():
 base.idle();plan=read('install.json');assert not plan['installed']
 assert plan['sources']==hashes() and plan['checks']==base.digest(OUT/'checks.json')
 for p,h in plan['guards'].items():assert base.digest(Path(p))==h,p
 for n,h in plan['dependencies'].items():assert base.digest(GAME/'bin'/n)==h,n
 old={};new={};written=[]
 for n,v in plan['files'].items():
  p=base.safe(Path(n),GAME);s=base.safe(Path(v['source']),ROOT)
  assert p.parent in (GAME/'bin',GAME/'DATA_EXTRA/SHADERS')
  assert base.digest(p)==v['before'] and base.digest(s)==v['after'],n
  old[p]=p.read_bytes();new[p]=s.read_bytes()
 base.idle()
 try:
  for p,data in new.items():
   with p.open('wb') as f:written.append(p);f.write(data)
  for n,v in plan['files'].items():assert base.digest(Path(n))==v['after'],n
  for p,h in plan['guards'].items():assert base.digest(Path(p))==h,p
  base.verify_resource(GAME/'bin/freelancer.exe')
 except BaseException:
  for p in reversed(written):p.write_bytes(old[p])
  raise
 old.clear();new.clear();plan['installed']=True;save('install.json',plan)
 pending=[]
 for directory in (BUILD,PROBE):
  for path,dirs,names in os.walk(base.safe(directory,OUT),followlinks=False):
   for n in dirs:base.safe(Path(path)/n,directory)
   for n in names:
    p=base.safe(Path(path)/n,directory)
    remove=p.suffix.lower() not in ('.log','.json','.def') if directory==BUILD else p.suffix.lower() in ('.exe','.obj','.pdb','.lib','.exp','.ilk','.bin','.dll','.iobj','.ipdb')
    if remove:s=p.stat();pending.append((p,s.st_size,s.st_mtime_ns))
 total=0
 for p,size,mtime in pending:
  s=p.stat();assert(s.st_size,s.st_mtime_ns)==(size,mtime);p.unlink();total+=size
 plan['cleaned_bytes']=total;save('install.json',plan)
 print(f'Installed and verified; {total/1024**2:.1f} MiB task binaries removed; game not launched')

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('build','check','prepare','install'))
 globals()[parser.parse_args().action]()
