"""Hidden renderer build/check/install for base performance; never launches the game."""
from pathlib import Path
import argparse,ctypes,json,os,re,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/base_interiors/performance';BUILD=OUT/'build';PROBE=OUT/'probe'
sys.path[:0]=[str(ROOT/'tools/graphics_settings'),str(ROOT/'tools/shader_startup')]
import build_space_depth as shared
base=shared.base;GAME=Path('D:/Games/FL_MOD')
FILES=('RP9.dll','RP9.pdb')
SOURCES=tuple(str(p.relative_to(ROOT)).replace('\\','/') for p in (ROOT/'src/RP9').glob('*') if p.suffix in ('.h','.cpp','.inl'))
def save(name,data):OUT.mkdir(parents=True,exist_ok=True);(OUT/name).write_text(json.dumps(data,indent=2))
def read(name):return json.loads((OUT/name).read_text())
def build():
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,2),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    subprocess.run([sys.executable,'-B',ROOT/'tools/shader_startup/build.py','--renderer-only','--build-dir',BUILD],cwd=ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    shared.OUT,shared.BUILD,shared.FILES,shared.SOURCES=OUT,BUILD,FILES,SOURCES
    shared.PROJECTS=(('RP9','RP9.dll'),)
    sys.argv.append('--pin-only');shared.main()
def run(name,args,env):
    with (OUT/(name+'.log')).open('wb') as f:r=subprocess.run([str(x) for x in args],cwd=PROBE,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=180)
    print((OUT/(name+'.log')).read_text(errors='replace')[-3500:],flush=True);r.check_returncode()
def check():
    manifest=read('build.json')
    for n,h in manifest['sources'].items():assert base.digest(ROOT/n)==h,n
    PROBE.mkdir(parents=True,exist_ok=True);(PROBE/'bin').mkdir(exist_ok=True)
    sd=PROBE/'DATA_EXTRA/SHADERS';sd.mkdir(parents=True,exist_ok=True)
    for p in (ROOT/'DATA_EXTRA/SHADERS').iterdir():
        if p.is_file():shutil.copy2(p,sd/p.name)
    maps=PROBE/'DATA_EXTRA/ROOM_MATERIALS';maps.mkdir(parents=True,exist_ok=True)
    hair=(ROOT/'src/RP9/RP9FullHairMaterials.h').read_text()
    entries=re.findall(r'\{\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)"',hair)
    assert len(entries)>9
    for name in {*[entry[2] for entry in entries],'nomad_city_the_n_city.png','nomad_city_n_city2.png','alien_nomad_surface.png'}:
        (maps/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(GAME/'DATA_EXTRA/ROOM_MATERIALS'/name,maps/name)
    shutil.copy2(GAME/'DATA_EXTRA/ROOM_MATERIALS/finishes.ini',maps/'finishes.ini')
    text=(ROOT/'tools/room_materials/check_route.cpp').read_text().replace('src/obj/room_materials/gpu_diagnostics.log','gpu_diagnostics.log')
    (PROBE/'check.cpp').write_text(text)
    compiler,env=base.compiler_env()
    env['INCLUDE']=';'.join(x for x in env['INCLUDE'].split(';') if 'DXSDK' not in x.upper())+';C:/DXSDK_Jun10/Include'
    env['PATH']=str(GAME/'bin')+';'+env['PATH'];env['FREELANCER_SHADER_CACHE_DIR']=str(PROBE/'cache');env['TEMP']=env['TMP']=str(PROBE)
    before=OUT/'breton_relief_before.cpp'
    if before.exists():
        sys.path.insert(0,str(ROOT/'tools/sun_halo'));import early_disc
        after=early_disc.function((ROOT/'src/RP9/RP9RoomMaterials.inl').read_text(),'static int BretonBarRelief(')
        (PROBE/'selector_before.inl').write_text(before.read_text().replace('BretonBarRelief(','Before('))
        (PROBE/'selector_after.inl').write_text(after.replace('BretonBarRelief(','After('))
        run('selector_compile',[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/D_ITERATOR_DEBUG_LEVEL=1','/I'+str(PROBE),ROOT/'tools/base_interiors/check_relief_selector.cpp','/Fobin/selector.obj','/Febin/selector.exe'],env)
        run('selector',[PROBE/'bin/selector.exe'],env)
    args=[compiler/'cl.exe','/nologo','/EHsc','/MD','/O2','/std:c++17','/DRP_DIRECT3D9','/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX','/DFREELANCER_DLSS5',
          '/I'+str(ROOT/'src/RP9'),'/I'+str(ROOT/'src/include'),'/I'+str(ROOT/'tools/room_materials'),'check.cpp','/Fobin/check.obj','/Febin/check.exe',
          *[BUILD/'obj/RP9'/(n+'.obj') for n in ('RP9','RP9Ex','Mgsdb')],'/link','/LTCG','/LIBPATH:'+str(ROOT/'bin'),'dacom.lib','d3d9.lib','ddraw.lib','version.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib','C:/DXSDK_Jun10/Lib/x86/DxErr.lib','legacy_stdio_definitions.lib','user32.lib']
    args.append('gdi32.lib')
    run('check_compile',args,env);run('check_gpu',[PROBE/'bin/check.exe'],env)
    save('checks.json',{'build':base.digest(OUT/'build.json'),'gpu_log':base.digest(OUT/'check_gpu.log')})
def prepare():
    m=read('build.json');c=read('checks.json');assert c['build']==base.digest(OUT/'build.json')
    for n,h in m['sources'].items():assert base.digest(ROOT/n)==h,n
    files={}
    for n in FILES:
        assert base.digest(BUILD/'bin'/n)==m['binaries'][n]
        files[n]={'before':base.digest(GAME/'bin'/n),'after':m['binaries'][n]}
    save('install.json',{'installed':False,'files':files,'build':base.digest(OUT/'build.json'),'checks':base.digest(OUT/'checks.json')})
    print('Prepared '+', '.join(FILES)+'; no assets, settings or game launch')
def install():
    m=read('install.json');assert not m['installed'];base.idle()
    assert m['build']==base.digest(OUT/'build.json') and m['checks']==base.digest(OUT/'checks.json')
    old={};new={};written=[]
    for n,v in m['files'].items():
        dst=base.safe(GAME/'bin'/n,GAME);src=base.safe(BUILD/'bin'/n,OUT)
        assert base.digest(dst)==v['before'] and base.digest(src)==v['after'],n
        old[dst]=dst.read_bytes();new[dst]=src.read_bytes()
    base.idle()
    try:
        for p,data in new.items():
            with p.open('wb') as f:written.append(p);f.write(data)
        for n,v in m['files'].items():assert base.digest(GAME/'bin'/n)==v['after'],n
    except BaseException:
        for p in reversed(written):p.write_bytes(old[p])
        raise
    old.clear();new.clear();m['installed']=True;save('install.json',m)
    pending=[]
    for folder in (BUILD,PROBE):
        for root,dirs,files in os.walk(base.safe(folder,OUT),followlinks=False):
            for n in dirs:base.safe(Path(root)/n,folder)
            for n in files:
                p=base.safe(Path(root)/n,folder)
                if p.suffix.lower() not in ('.log','.json','.def','.cpp','.hlsl','.hlsli'):
                    s=p.stat();pending.append((p,s.st_size,s.st_mtime_ns))
    total=0
    for p,size,mtime in pending:
        s=p.stat();assert (s.st_size,s.st_mtime_ns)==(size,mtime);p.unlink();total+=size
    m['cleaned_bytes']=total;save('install.json',m);print('Installed and verified; cleaned MiB:',round(total/1024**2,1))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('build','check','prepare','install'));action=p.parse_args().action
    ctypes.windll.kernel32.SetErrorMode(0x0001|0x0002|0x8000)
    if not os.environ.get('FL_BASE_PERF_DESKTOP'):
        from ctypes import wintypes as W
        u=ctypes.WinDLL('user32',use_last_error=True);u.CreateDesktopW.argtypes=(W.LPCWSTR,W.LPCWSTR,ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.c_void_p);u.CreateDesktopW.restype=W.HANDLE;u.CloseDesktop.argtypes=(W.HANDLE,)
        name='FreelancerBasePerf_'+str(os.getpid());desktop=u.CreateDesktopW(name,None,None,0,0x01ff,None)
        if not desktop:raise ctypes.WinError(ctypes.get_last_error())
        env=os.environ.copy();env['FL_BASE_PERF_DESKTOP']=name;s=subprocess.STARTUPINFO();s.lpDesktop=name;OUT.mkdir(parents=True,exist_ok=True);log=OUT/(action+'_hidden.log')
        try:
            with log.open('wb') as f:r=subprocess.run([sys.executable,'-B',Path(__file__).resolve(),action],cwd=ROOT,env=env,startupinfo=s,creationflags=subprocess.CREATE_NO_WINDOW,timeout=1800,stdout=f,stderr=subprocess.STDOUT)
        finally:u.CloseDesktop(desktop)
        print(log.read_text(errors='replace')[-5000:]);raise SystemExit(r.returncode)
    globals()[action]()
if __name__=='__main__':main()
