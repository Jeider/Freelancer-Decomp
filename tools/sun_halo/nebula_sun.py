"""Restore the authored wide halo, reveal the native body, occlude planets behind the halo."""
from pathlib import Path
import argparse,ctypes,json,os,subprocess,sys
ctypes.windll.kernel32.SetErrorMode(0x0001|0x0002|0x8000)
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'tools/graphics_settings'),str(ROOT/'tools/shader_startup'),str(ROOT/'tools/nebula_control')]
import build_space_depth as shared
import early_disc
base=shared.base;GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/graphics_settings/sun_halo/planet_occlusion';BUILD=OUT/'build';PROBE=OUT/'probe'
base.OUT,base.BUILD=OUT,BUILD
FILES=('RP9.dll','RP9.pdb','freelancer.exe','freelancer.pdb')
SHADERS=('planet_surface.hlsl','planet_atmosphere.hlsl','solar_halo_visibility.hlsli')
SOURCES=('src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/star_sphere.h',
 'src/freelancer/Client/space_scene_obj_draw.cpp','src/freelancer/Client/solar_nebula_transition.h',
 'src/freelancer/Client/nebula_volume.cpp','src/include/render/IRPPlanetSurface.h',
 'src/RP9/RP9.h','src/RP9/RP9.cpp','src/RP9/RP9Ex.cpp','src/RP9/RP9Ex.h',
 'src/RP9/RP9AtmosphereScene.inl','src/RP9/RP9ShaderManifest.h',
 *('DATA_EXTRA/SHADERS/'+n for n in SHADERS),
 'tools/sun_halo/nebula_sun.py','tools/sun_halo/nebula_sun_cases.inl','tools/sun_halo/planet_halo_gpu.inl')
DEPTH_FIX=False
FADE_FIX=False
POSITION_FIX=False
def hashes():return {n:base.digest(ROOT/n) for n in SOURCES}
def save(n,d):OUT.mkdir(parents=True,exist_ok=True);(OUT/n).write_text(json.dumps(d,indent=2))
def read(n):return json.loads((OUT/n).read_text())
def build():
 shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,FILES,SOURCES
 shared.PROJECTS=(('RP9','RP9.dll'),('freelancer','freelancer.exe'))
 shared.main()
def run(name,args,env):
 with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run([str(x) for x in args],cwd=PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
 print((OUT/(name+'.log')).read_text(errors='replace')[-4000:],flush=True);r.check_returncode()
def policy():
 PROBE.mkdir(parents=True,exist_ok=True)
 scene=(ROOT/'src/freelancer/Client/space_scene_obj_draw.cpp').read_text(encoding='utf-8')
 nebula=(ROOT/'src/freelancer/Client/cli_nebula.cpp').read_text(encoding='utf-8')
 code=(ROOT/'tools/sun_halo/planet_visibility_stub.inl').read_text()
 code+=early_disc.function(nebula,'float FNebulaEffect::ZoneExteriorFactor(')
 code+=early_disc.function(scene,'bool IsRevealPlanet(')+early_disc.function(scene,'float PlanetOpacity(')
 (PROBE/'planet_visibility.inl').write_text(code)
 compiler,env=base.compiler_env()
 run('reveal_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17','/I'+str(ROOT/'src/include'),'/I'+str(PROBE),ROOT/'tools/sun_halo/planet_appearance_cases.cpp','/Fereveal.exe'],env)
 run('reveal',[PROBE/'reveal.exe'],env)
def check():
 built=read('build.json')
 for n,h in built['sources'].items():
  if not n.startswith('tools/'):assert base.digest(ROOT/n)==h,n
 for n,h in built['binaries'].items():assert base.digest(BUILD/'bin'/n)==h,n
 PROBE.mkdir(parents=True,exist_ok=True)
 old=(ROOT/'out/graphics_settings/sun_halo/boundary_capture/fix/baseline_source.cpp').read_text(encoding='utf-8')
 src=(ROOT/SOURCES[0]).read_text(encoding='utf-8')
 for f in (('void StarSphereDrawNebulaHalo(',) if not DEPTH_FIX else ())+('void FStarSphere::DrawBillboard(','void StarGlowDrawBillboard(',
           'void SpinesDraw(','void FStarSphere::DrawFlare(','float StarSphereAttachedEffectVisibility('):
  assert early_disc.function(old,f)==early_disc.function(src,f),'must preserve '+f
 if DEPTH_FIX:
  halo=early_disc.function(src,'void StarSphereDrawNebulaHalo(')
  halo=halo.replace('void* Cam, float SceneFar','void* Cam')
  halo=halo.replace('    // Flush geometry while its normal depth range is still active. Test each\n    // halo at its sun\'s depth: faded planets behind it still write depth, but\n    // must not cut dark holes in the glow. Closer opaque objects still occlude.',
   '    // Flush geometry while its normal depth range is still active, then draw\n    // only into clear-depth pixels. This lights the background fog without\n    // washing out opaque silhouettes or depending on the sun\'s world distance.')
  halo=halo.replace('    DALib::Pipeline->SetRenderState(D3DRS_ZFUNC, D3DCMP_LESSEQUAL);','    DALib::Pipeline->SetDepthRange(1.0f, 1.0f);\n    DALib::Pipeline->SetRenderState(D3DRS_ZFUNC, D3DCMP_LESSEQUAL);')
  halo=halo.replace('        const float HaloDepth = SolarHaloSceneDepth(Depth, Camera->GetZNear(), SceneFar, SavedMin, SavedMax);\n        DALib::Pipeline->SetDepthRange(HaloDepth, HaloDepth);\n','')
  assert halo==early_disc.function(old,'void StarSphereDrawNebulaHalo('),'only halo depth may change'
 stub=(ROOT/'tools/sun_halo/native_visibility_stub.inl').read_text()
 code=stub+'struct FStarSphere{OwnerType* Owner=&owner;};\n'+early_disc.block(src)
 code+=early_disc.function(src,'float SolarNativeBodyFade(')+'\n'+early_disc.function(src,'float SolarOpticsStrength(')+'\n'+early_disc.function(src,'float SolarStructuredStrength(')
 code+=(ROOT/'tools/sun_halo/nebula_sun_cases.inl').read_text();(PROBE/'body.cpp').write_text(code)
 compiler,env=base.compiler_env()
 run('cpu_compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17','/I'+str(ROOT/'src/freelancer/Client'),'body.cpp','/Febody.exe'],env)
 run('cpu',[PROBE/'body.exe'],env)
 if FADE_FIX:policy()
 env['INCLUDE']=';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper())+';C:/DXSDK_Jun10/Include'
 env['PATH']=str(ROOT/'bin')+';'+str(GAME/'bin')+';'+env['PATH'];env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
 (PROBE/'bin').mkdir(exist_ok=True);sd=PROBE/'DATA_EXTRA/SHADERS';sd.mkdir(parents=True,exist_ok=True)
 for n in SHADERS:(sd/n).write_bytes((ROOT/'DATA_EXTRA/SHADERS'/n).read_bytes())
 for n in SHADERS[:2]:
  flat=(sd/n).read_text().replace('#include "solar_halo_visibility.hlsli"',(sd/SHADERS[2]).read_text())
  (PROBE/('flat_'+n)).write_text(flat)
 sys.path.insert(0,str(ROOT/'tools'));from generate_station_lods import read_tree,child
 txm=GAME/'DATA/FX/sun.txm';lib=child(read_tree(txm.read_bytes())[1][0],'texture library')
 (PROBE/'glow2.tga').write_bytes(child(child(lib,'glow2'),'MIP0').blob)
 source=(ROOT/'tools/graphics_settings/space_depth_probe.cpp').read_text()
 source=source.replace(' auto* Api=Direct3DCreate9', '''
 for(auto file:{"flat_planet_atmosphere.hlsl","flat_planet_surface.hlsl"})for(auto profile:{"vs_3_0","ps_3_0"}){
  ID3DXBuffer *code=nullptr,*msg=nullptr;HRESULT hr=D3DXCompileShaderFromFileA(file,nullptr,nullptr,profile[0]=='v'?"VSMain":"PSMain",profile,0,&code,&msg,nullptr);
  if(msg){printf("%s %s: %s\\n",file,profile,(char*)msg->GetBufferPointer());msg->Release();}C(hr);if(code)code->Release();
 }
 puts("Direct shader compilation passed");
 auto* Api=Direct3DCreate9''')
 source='#include <crtdbg.h>\n#include <cstdlib>\n#include <cstdarg>\n#include "RP9ShaderManifest.h"\n'+source
 source=source.replace('int main()', '''static void __cdecl QuietDump(int flags,const char* format,...){
  va_list args;va_start(args,format);vfprintf(stderr,format,args);va_end(args);fputc('\\n',stderr);fflush(stderr);
 }
 int main()''')
 source=source.replace(' setvbuf(stdout,nullptr,_IONBF,0);', '''
 _set_error_mode(_OUT_TO_STDERR);
 FDUMP=&QuietDump;
 _set_abort_behavior(0,_WRITE_ABORT_MSG|_CALL_REPORTFAULT);
 _CrtSetReportMode(_CRT_WARN,_CRTDBG_MODE_FILE);_CrtSetReportFile(_CRT_WARN,_CRTDBG_FILE_STDERR);
 _CrtSetReportMode(_CRT_ERROR,_CRTDBG_MODE_FILE);_CrtSetReportFile(_CRT_ERROR,_CRTDBG_FILE_STDERR);
 _CrtSetReportMode(_CRT_ASSERT,_CRTDBG_MODE_FILE);_CrtSetReportFile(_CRT_ASSERT,_CRTDBG_FILE_STDERR);
 _set_invalid_parameter_handler([](const wchar_t* expression,const wchar_t* function,const wchar_t* file,unsigned line,uintptr_t){
  fwprintf(stderr,L"Invalid parameter: %ls / %ls / %ls:%u\\n",expression?expression:L"",function?function:L"",file?file:L"",line);fflush(stderr);ExitProcess(4);
 });
 setvbuf(stdout,nullptr,_IONBF,0);''')
 source=source.replace(' auto* P=new FDirectX9();', '''
 std::vector<Rp9Startup::FJob> jobs;std::string manifestError;
 R(Rp9Startup::Build("D:/Games/FL_MOD/DATA_EXTRA/SHADERS/",jobs,manifestError),manifestError.c_str());
 int checked=0;
 for(auto job:jobs)if(job.Name=="planet_surface.hlsl"||job.Name=="planet_atmosphere.hlsl"){
  R(job.UseInclude,"startup manifest supports shared planet halo include");
  FILE* f=fopen(("DATA_EXTRA/SHADERS/"+job.Name).c_str(),"rb");R(f!=nullptr,"candidate shader");
  job.Text.clear();char buffer[4096];size_t n;while((n=fread(buffer,1,sizeof(buffer),f)))job.Text.append(buffer,n);fclose(f);
  std::vector<unsigned char> code;std::string messages;bool hit=false;
  C(Rp9Startup::Compile(job,"DATA_EXTRA/SHADERS/",code,messages,hit));
  C(Rp9Startup::Compile(job,"DATA_EXTRA/SHADERS/",code,messages,hit,true));R(hit,"startup cache hit");++checked;
 }
 R(checked==6,"all planet surface and atmosphere startup entries tested");
 puts("PASS startup manifest: all 6 planet entries compile and reuse cache");
 auto* P=new FDirectX9();''')
 marker=' // Actual receiver constants:'
 source=source.replace(marker,(ROOT/'tools/sun_halo/planet_halo_gpu.inl').read_text()+'\n'+marker)
 if FADE_FIX:
  source=source.replace('bool ReverseChunks=false;','bool ReverseChunks=false;float TestOpacity=1;')
  source=source.replace('C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;',
   'C(P->SetPlanetOpacity(TestOpacity));C(P->SetPlanetAtmosphere(&A));P->StreamCache_.Fvf=D3DFVF_XYZ;')
  source=source.replace('  C(P->CompositePlanetAtmospheres());','  C(P->SetPlanetOpacity(1));C(P->CompositePlanetAtmospheres());')
  source=source.replace(marker,(ROOT/'tools/sun_halo/planet_appearance_gpu.inl').read_text()+'\n'+marker)
 if DEPTH_FIX:
  source='#include "'+str(ROOT/'src/freelancer/Client/solar_halo_depth.h').replace('\\','/')+'"\n'+source
  source=source.replace(marker,(ROOT/'tools/sun_halo/planet_halo_depth_gpu.inl').read_text()+'\n'+marker)
 # Direct fixture writes must keep RP9's device cache coherent between surface
 # and atmosphere draws; otherwise it skips rebinding their different FVF.
 source=source.replace('D->SetFVF(', 'Rp9SetFvf(D,').replace('D->SetRenderState(', 'Rp9SetRenderState(D,')
 source=source.replace('P->RenderStates_.MarkDirty(Id,Value);C(Rp9SetRenderState(D,D3DRENDERSTATETYPE(Id),Value));',
                       'C(P->RenderStates_.Apply(D,Id,Value));')
 source=source.replace(' State(D3DRS_CULLMODE,', ' State(D3DRS_SRCBLEND,D3DBLEND_ONE);State(D3DRS_DESTBLEND,D3DBLEND_ZERO);State(D3DRS_BLENDOP,D3DBLENDOP_ADD);\n State(D3DRS_CULLMODE,',1)
 (PROBE/'halo.cpp').write_text(source)
 common=[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/utf-8','/DRP_DIRECT3D9','/DFREELANCER_DLSS5','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX',
  '/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools'),'halo.cpp','/Fe'+str(PROBE/'bin/halo.exe')]
 objects=[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')]
 libs=['/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'d3d9.lib','user32.lib','gdi32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','dacom.lib','ddraw.lib','version.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib']
 run('gpu_compile',common+objects+libs,env);run('gpu',[PROBE/'bin/halo.exe'],env)
 save('checks.json',{'passed':True,'sources':hashes(),'binaries':built['binaries'],'logs':{n:base.digest(OUT/(n+'.log')) for n in (('cpu','gpu','reveal') if FADE_FIX else ('cpu','gpu'))},
  'wide_halo_exactly_restored':True,'game_launched':False,'sun_texture':base.digest(txm)})
def prepare():
 c=read('checks.json');b=read('build.json');assert c['passed'] and c['sources']==hashes()
 for n,h in b['sources'].items():
  if not n.startswith('tools/'):assert base.digest(ROOT/n)==h,n
 for n,h in b['binaries'].items():assert base.digest(BUILD/'bin'/n)==h,n
 for n,h in c['logs'].items():assert base.digest(OUT/(n+'.log'))==h,n
 clientOnly=DEPTH_FIX and not FADE_FIX
 deps,count=base.verify_imports(('freelancer.exe',) if clientOnly else ('RP9.dll','freelancer.exe'))
 files={GAME/'bin'/n:BUILD/'bin'/n for n in (('freelancer.exe','freelancer.pdb') if clientOnly else FILES)}
 if not clientOnly:files.update({GAME/'DATA_EXTRA/SHADERS'/n:ROOT/'DATA_EXTRA/SHADERS'/n for n in SHADERS})
 previous='out/graphics_settings/sun_halo/planet_occlusion/atmosphere_offset/install.json' if FADE_FIX else 'out/graphics_settings/sun_halo/planet_occlusion/install.json' if DEPTH_FIX else 'out/graphics_settings/sun_halo/boundary_capture/fix/install.json'
 if POSITION_FIX:previous='out/graphics_settings/sun_halo/planet_occlusion/appearance_fade/install.json'
 prev=json.loads((ROOT/previous).read_text())
 guards={p:base.digest(Path(p)) for p in prev['guards'] if Path(p) not in files}
 if DEPTH_FIX:
  for p in prev['files']:
   if Path(p) not in files:guards[p]=base.digest(Path(p))
 save('install.json',{'installed':False,'sources':hashes(),'checks':base.digest(OUT/'checks.json'),'build':base.digest(OUT/'build.json'),
  'guards':guards,'dependencies':deps,'verified_imports':count,'game_launched':False,'data_changed':False,
  'files':{str(p):{'source':str(s),'before':base.digest(p) if p.exists() else None,'after':base.digest(s)} for p,s in files.items()}})
 print('Ready: client + symbols; installed RP9/shaders/DATA preserved' if clientOnly else 'Ready: client/RP9 + symbols + planet shaders; wide halo, cloud look and DATA preserved')
def install():
 base.idle();p=read('install.json');assert not p['installed'] and p['sources']==hashes() and p['checks']==base.digest(OUT/'checks.json') and p['build']==base.digest(OUT/'build.json')
 for f,h in p['guards'].items():assert base.digest(Path(f))==h,f
 for n,h in p['dependencies'].items():assert base.digest(GAME/'bin'/n)==h,n
 old={};new={};written=[]
 for n,v in p['files'].items():
  f=base.safe(Path(n),GAME);s=base.safe(Path(v['source']),ROOT)
  assert f.parent in (GAME/'bin',GAME/'DATA_EXTRA/SHADERS')
  assert (base.digest(f) if f.exists() else None)==v['before'] and base.digest(s)==v['after']
  old[f]=f.read_bytes() if f.exists() else None;new[f]=s.read_bytes()
 base.idle()
 try:
  for f,data in new.items():
   with f.open('wb') as stream:written.append(f);stream.write(data)
  for f,v in p['files'].items():assert base.digest(Path(f))==v['after']
  for f,h in p['guards'].items():assert base.digest(Path(f))==h
  base.verify_resource(GAME/'bin/freelancer.exe')
 except BaseException:
  for f in reversed(written):
   if old[f] is None:f.unlink()
   else:f.write_bytes(old[f])
  raise
 old.clear();new.clear();p['installed']=True;save('install.json',p)
 pending=[]
 for folder in (BUILD,PROBE):
  for directory,dirs,files in os.walk(base.safe(folder,OUT),followlinks=False):
   for n in dirs:base.safe(Path(directory)/n,folder)
   for n in files:
    f=base.safe(Path(directory)/n,folder)
    if (folder==BUILD and f.suffix.lower() not in ('.log','.json','.def')) or (folder==PROBE and f.suffix.lower() in ('.exe','.obj','.pdb','.dll','.lib','.exp','.ilk','.bin','.tga','.cso')):
     s=f.stat();pending.append((f,s.st_size,s.st_mtime_ns))
 total=0
 for f,size,mtime in pending:
  s=f.stat();assert (s.st_size,s.st_mtime_ns)==(size,mtime);f.unlink();total+=size
 p['cleaned_bytes']=total;save('install.json',p);print(f'Installed and hash verified; {total/1024**2:.1f} MiB cleaned; game not launched')
def main():
 global DEPTH_FIX,FADE_FIX,POSITION_FIX,OUT,BUILD,PROBE,SOURCES
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('build','check','policy','prepare','install'));p.add_argument('--depth',action='store_true');p.add_argument('--fade',action='store_true');p.add_argument('--position',action='store_true');args=p.parse_args();action=args.action
 POSITION_FIX=args.position;FADE_FIX=args.fade or POSITION_FIX;DEPTH_FIX=args.depth or FADE_FIX
 if DEPTH_FIX:
  OUT=OUT/('position_fade' if POSITION_FIX else 'appearance_fade' if FADE_FIX else 'depth');BUILD=OUT/'build';PROBE=OUT/'probe';base.OUT,base.BUILD=OUT,BUILD
  SOURCES+=('src/freelancer/Client/solar_halo_depth.h','src/freelancer/Client/hud_skills.cpp','tools/sun_halo/planet_halo_depth_gpu.inl')
 if FADE_FIX:
  SOURCES+=('src/include/nebula_visibility.h','src/freelancer/Client/cli_nebula.cpp','src/freelancer/Client/space_scene_obj_draw.h','src/freelancer/Client/client_gameobj.cpp','tools/sun_halo/planet_appearance_cases.cpp','tools/sun_halo/planet_visibility_stub.inl','tools/sun_halo/planet_appearance_gpu.inl')
 # CREATE_NO_WINDOW suppresses consoles, but not engine/CRT MessageBox calls.
 # Put this task's build/test process tree on an unshown desktop as well. Never
 # switch the user's desktop, and never change global error-dialog settings.
 if not os.environ.get('FL_SUN_HALO_HIDDEN_DESKTOP'):
  from ctypes import wintypes
  api=ctypes.WinDLL('user32',use_last_error=True)
  api.CreateDesktopW.argtypes=(wintypes.LPCWSTR,wintypes.LPCWSTR,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p)
  api.CreateDesktopW.restype=wintypes.HANDLE
  api.CloseDesktop.argtypes=(wintypes.HANDLE,);api.CloseDesktop.restype=wintypes.BOOL
  name='FreelancerSunCheck_'+str(os.getpid());desktop=api.CreateDesktopW(name,None,None,0,0x01ff,None)
  if not desktop:raise ctypes.WinError(ctypes.get_last_error())
  env=os.environ.copy();env['FL_SUN_HALO_HIDDEN_DESKTOP']=name
  startup=subprocess.STARTUPINFO();startup.lpDesktop=name
  OUT.mkdir(parents=True,exist_ok=True);log=OUT/(action+'_hidden.log')
  try:
   with log.open('wb') as stream:
    result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),action,*(['--position'] if POSITION_FIX else ['--fade'] if FADE_FIX else ['--depth'] if DEPTH_FIX else [])],cwd=ROOT,env=env,
     startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW,timeout=1800,stdout=stream,stderr=subprocess.STDOUT)
  finally:api.CloseDesktop(desktop)
  print(log.read_text(errors='replace')[-5000:],flush=True)
  raise SystemExit(result.returncode)
 globals()[action]()
if __name__=='__main__':main()
