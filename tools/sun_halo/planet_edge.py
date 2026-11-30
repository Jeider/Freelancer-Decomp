"""Check/install only the shared planet halo-ordering shader correction."""
from pathlib import Path
import ctypes,json,os,subprocess,sys
import nebula_sun as common
ROOT=common.ROOT;OUT=ROOT/'out/graphics_settings/sun_halo/planet_occlusion/atmosphere_offset'
PROBE=OUT/'probe';GAME=common.GAME;base=common.base
SHADERS=common.SHADERS
SOURCES=tuple('DATA_EXTRA/SHADERS/'+n for n in SHADERS)+('tools/sun_halo/planet_edge.py','tools/sun_halo/planet_edge_gpu.cpp')
def hashes():return {n:base.digest(ROOT/n) for n in SOURCES}
def save(n,d):OUT.mkdir(parents=True,exist_ok=True);(OUT/n).write_text(json.dumps(d,indent=2))
def run(label,args,env):
 with (OUT/(label+'.log')).open('wb') as f:
  r=subprocess.run(list(map(str,args)),cwd=PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=120)
 print((OUT/(label+'.log')).read_text(errors='replace')[-3500:],flush=True);r.check_returncode()
def check():
 import shutil
 assert shutil.disk_usage(ROOT).free>512*1024**2
 PROBE.mkdir(parents=True,exist_ok=True);before=hashes()
 for n in SHADERS[:2]:(PROBE/n).write_bytes((ROOT/'DATA_EXTRA/SHADERS'/n).read_bytes())
 (PROBE/'before.hlsli').write_bytes((OUT/'baseline/solar_halo_visibility.hlsli').read_bytes())
 (PROBE/'after.hlsli').write_bytes((ROOT/'DATA_EXTRA/SHADERS/solar_halo_visibility.hlsli').read_bytes())
 sys.path.insert(0,str(ROOT/'tools'));from generate_station_lods import read_tree,child
 txm=GAME/'DATA/FX/sun.txm';lib=child(read_tree(txm.read_bytes())[1][0],'texture library')
 (PROBE/'glow2.tga').write_bytes(child(child(lib,'glow2'),'MIP0').blob)
 d=json.loads((OUT/'draws.json').read_text());shell=max(d['atmosphere_samples'],key=len)[-1]
 halo=next(r['halos'] for r in d['draws'] if any(r['halos'][24:27]));p=shell['Projection'];v=shell['Viewport']
 constants=[*shell['Pixel'][:4],*halo[:4],v[2],v[3],p[0],p[5],halo[24],0,0,0]
 (PROBE/'capture.txt').write_text(' '.join(map(str,constants)))
 compiler,env=base.compiler_env();env['INCLUDE']+=';C:/DXSDK_Jun10/Include'
 env['PATH']='C:/Windows/SysWOW64;'+env['PATH'];env['TEMP']=env['TMP']=str(PROBE)
 run('compile',[compiler/'cl.exe','/nologo','/EHsc','/MT','/O2','/std:c++17','/DNOMINMAX',ROOT/'tools/sun_halo/planet_edge_gpu.cpp','/Feedge.exe','/link','d3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
 run('gpu',[PROBE/'edge.exe'],env)
 assert before==hashes()
 save('checks.json',{'passed':True,'sources':before,'gpu_log':base.digest(OUT/'gpu.log'),'capture':base.digest(OUT/'draws.json'),'constants':constants,'game_launched':False})
def prepare():
 c=json.loads((OUT/'checks.json').read_text());assert c['passed'] and c['sources']==hashes() and c['gpu_log']==base.digest(OUT/'gpu.log')
 previous=json.loads((OUT.parent/'depth/install.json').read_text());assert previous['installed']
 files={str(GAME/'DATA_EXTRA/SHADERS'/n):{'source':str(ROOT/'DATA_EXTRA/SHADERS'/n),'before':base.digest(GAME/'DATA_EXTRA/SHADERS'/n),'after':base.digest(ROOT/'DATA_EXTRA/SHADERS'/n)} for n in SHADERS}
 guards={p:base.digest(Path(p)) for p in previous['guards'] if p not in files}
 for p in previous['files']:guards[p]=base.digest(Path(p))
 save('install.json',{'installed':False,'sources':hashes(),'checks':base.digest(OUT/'checks.json'),'guards':guards,'files':files,'game_launched':False,'shader_cache_changed':False})
 print('Ready: 3 shader sources only; binaries, halo art/strength and DATA preserved')
def install():
 # Shader files are read at renderer startup. Replacing these files while the
 # current game is running does not patch its compiled shaders or process.
 p=json.loads((OUT/'install.json').read_text());assert not p['installed'] and p['sources']==hashes() and p['checks']==base.digest(OUT/'checks.json')
 for n,h in p['guards'].items():assert base.digest(Path(n))==h,n
 old={};written=[]
 for n,v in p['files'].items():
  f=base.safe(Path(n),GAME/'DATA_EXTRA/SHADERS');assert base.digest(f)==v['before'];assert base.digest(Path(v['source']))==v['after'];old[f]=f.read_bytes()
 try:
  for n,v in p['files'].items():
   f=Path(n);written.append(f);f.write_bytes(Path(v['source']).read_bytes())
  for n,v in p['files'].items():assert base.digest(Path(n))==v['after'],n
  for n,h in p['guards'].items():assert base.digest(Path(n))==h,n
 except BaseException:
  for f in reversed(written):f.write_bytes(old[f])
  raise
 old.clear();p['installed']=True
 cleaned=0
 for folder,dirs,files in os.walk(base.safe(PROBE,OUT),followlinks=False):
  for n in dirs:base.safe(Path(folder)/n,PROBE)
  for n in files:
   f=base.safe(Path(folder)/n,PROBE)
   if f.suffix.lower() in ('.exe','.obj','.pdb','.dll','.lib','.exp','.tga'):
    cleaned+=f.stat().st_size;f.unlink()
 p['cleaned_bytes']=cleaned;save('install.json',p);print('Installed and verified shader files; restart required; game process untouched')
def main():
 import argparse
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=('check','prepare','install'));action=parser.parse_args().action
 if not os.environ.get('FL_SUN_HALO_HIDDEN_DESKTOP'):
  from ctypes import wintypes as w
  api=ctypes.WinDLL('user32',use_last_error=True);api.CreateDesktopW.argtypes=(w.LPCWSTR,w.LPCWSTR,ctypes.c_void_p,w.DWORD,w.DWORD,ctypes.c_void_p);api.CreateDesktopW.restype=w.HANDLE
  api.CloseDesktop.argtypes=(w.HANDLE,)
  name='FreelancerPlanetEdge_'+str(os.getpid());desktop=api.CreateDesktopW(name,None,None,0,0x1ff,None)
  if not desktop:raise ctypes.WinError(ctypes.get_last_error())
  env=os.environ.copy();env['FL_SUN_HALO_HIDDEN_DESKTOP']=name;startup=subprocess.STARTUPINFO();startup.lpDesktop=name
  OUT.mkdir(parents=True,exist_ok=True);log=OUT/(action+'_hidden.log')
  try:
   with log.open('wb') as f:r=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),action],cwd=ROOT,env=env,startupinfo=startup,creationflags=subprocess.CREATE_NO_WINDOW,stdout=f,stderr=subprocess.STDOUT,timeout=180)
  finally:api.CloseDesktop(desktop)
  print(log.read_text(errors='replace')[-4000:],flush=True);raise SystemExit(r.returncode)
 globals()[action]()
if __name__=='__main__':main()
