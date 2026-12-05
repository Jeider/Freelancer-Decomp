"""Check/build/install the Badlands upright field option; never launches the game."""
from pathlib import Path
import argparse,ast,importlib.util,json,os,shutil,subprocess,sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/graphics_settings/nebula_asteroid_mesh/handoff/upright'
BUILD=OUT/'build'
GAME=Path('D:/Games/FL_MOD')
PL=GAME/'Assets/Pythonlancer'
SOURCE=PL/'universe/content/asteroid_definition.py'
FILES=('Server.dll','Server.pdb','freelancer.exe','freelancer.pdb')
sys.path[:0]=[str(ROOT/'tools/graphics_settings'),str(ROOT/'tools/nebula_control')]
import audit_render as hidden
import check_asteroid_handoff as server
import check_asteroid_performance as client
spec=importlib.util.spec_from_file_location('upright_abi',ROOT/'tools/tractor_magnet/build.py')
abi=importlib.util.module_from_spec(spec);spec.loader.exec_module(abi)
abi.OUT,abi.BUILD,abi.FILES=OUT,BUILD,FILES
base=abi.base
base.OUT,base.BUILD=OUT,BUILD
hidden.OUT=OUT


def save(name,value):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(value,indent=2)+'\n')


def read(name):return json.loads((OUT/name).read_text())


def inputs():
    paths=[]
    for folder in ('src/Server','src/freelancer','src/include'):
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and
                     p.suffix.lower() in ('.h','.cpp','.inl','.vcxproj','.rc','.asm'))
    paths.extend([Path(__file__),ROOT/'tools/nebula_control/check_asteroid_handoff.cpp',
                  ROOT/'tools/nebula_control/check_asteroid_performance.cpp'])
    return {str(p):base.digest(p) for p in paths}


def stage():
    before=SOURCE.read_bytes();text=before.decode('utf-8');newline='\r\n' if '\r\n' in text else '\n'
    start=text.index("DYNAST_BADLANDS = '''");end=text.index("'''",start+len("DYNAST_BADLANDS = '''"))
    template=text[start:end]
    assert template.count('asteroid = mod_dbadlands_large')==2
    updated=template
    if 'upright' not in template:
        updated=template.replace('asteroid = mod_dbadlands_large','asteroid = mod_dbadlands_large'+newline+'upright = 1')
    assert updated.count('upright = 1')==2
    text=text[:start]+updated+text[end:]
    old="        if 'band_thickness' in d:"+newline+"            settings['band_thickness'] = d['band_thickness']"
    assert text.count(old)==1
    if "settings['upright'] = d['upright']" not in text:
        text=text.replace(old,old+newline+"        if 'upright' in d:"+newline+"            settings['upright'] = d['upright']")
    staged=OUT/'asteroid_definition.py';staged.write_bytes(text.encode('utf-8'))
    tree=ast.parse(text);selected=[node for node in tree.body if
        isinstance(node,ast.FunctionDef) and node.name=='_convert_server_field' or
        isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='DYNAST_BADLANDS' for t in node.targets)]
    scope={};exec(compile(ast.Module(body=selected,type_ignores=[]),str(staged),'exec'),scope)
    generated=scope['_convert_server_field'](scope['DYNAST_BADLANDS'],('mod_dbadlands_large',))
    assert generated.count('upright = 1')==4
    ordinary=scope['_convert_server_field']('[DynamicAsteroids]\nasteroid = rock\ncount = 20\n',('rock',))
    assert 'upright' not in ordinary
    save('configs.json',dict(files={str(SOURCE):dict(source=str(staged),before=base.digest(SOURCE),after=base.digest(staged))},
        source_generation_checked=True,full_generation_run=False))
    print('PASS Badlands template and server conversion in memory; no generated INI writes')


def publish_source():
    previous=read('configs.json')
    stage();entry=read('configs.json')['files'][str(SOURCE)]
    assert base.digest(SOURCE)==entry['before']
    staged=base.safe(Path(entry['source']),OUT)
    assert base.digest(staged)==entry['after']
    SOURCE.write_bytes(staged.read_bytes())
    assert base.digest(SOURCE)==entry['after']
    save('source_installed.json',dict(path=str(SOURCE),before=entry['before'],after=entry['after'],
         generation_run=False,data_written=False,binaries_installed=False))
    # Discard the rejected, uninstalled DATA patch from this task's package.
    for name,old in previous['files'].items():
        if Path(name).is_relative_to(GAME/'DATA'):
            path=base.safe(Path(old['source']),OUT/'package')
            assert base.digest(path)==old['after'];path.unlink()
    if (OUT/'prepared.json').exists():
        plan=read('prepared.json');assert not plan['installed']
        plan['files']={n:v for n,v in plan['files'].items() if Path(n) in {GAME/'bin'/f for f in FILES}}
        # The binaries are unchanged. Only the installer lost its DATA/source
        # deployment path; keep the original compilation/check evidence.
        script=str(Path(__file__).resolve())
        plan['installer_revision']=dict(before=plan['sources'][script],after=base.digest(Path(__file__)),
             reason='Source published separately; generated INI removed from installation')
        plan['sources'][script]=base.digest(Path(__file__))
        save('prepared.json',plan)
    print('PASS Pythonlancer source published; runtime package contains binaries only')


def check():
    before=inputs();stage()
    server.OUT=OUT/'server';server.main()
    client.OUT=OUT/'client';client.main()
    assert before==inputs(),'Source changed during checks'
    save('checks.json',dict(passed=True,sources=before,configs=base.digest(OUT/'configs.json'),game_launched=False))


def build():
    proof=read('checks.json');assert proof['passed'] and proof['sources']==inputs()
    print('Free GiB:',round(shutil.disk_usage(ROOT).free/1024**3,2),flush=True)
    assert shutil.disk_usage(ROOT).free>4*1024**3
    before={n:base.digest(GAME/'bin'/n) for n in FILES}
    with (OUT/'build.log').open('wb') as log:
        result=subprocess.run([sys.executable,'-B',ROOT/'tools/shader_startup/build.py','--client-only','--server',
                               '--build-dir',BUILD],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:print((OUT/'build.log').read_text(errors='replace')[-7000:]);result.check_returncode()
    compiler,env=base.compiler_env()
    exports={name:abi.pin_exports(name,project,compiler,env) for name,project in
             (('Server.dll','Server'),('freelancer.exe','freelancer'))}
    dependencies,count=abi.verify_imports(compiler,env)
    embedded=base.verify_resource(BUILD/'bin/freelancer.exe')
    assert before=={n:base.digest(GAME/'bin'/n) for n in FILES}
    assert proof['sources']==inputs(),'Sources changed during build'
    configs=read('configs.json');assert proof['configs']==base.digest(OUT/'configs.json')
    payload={str(GAME/'bin'/n):dict(source=str(BUILD/'bin'/n),before=before[n],after=base.digest(BUILD/'bin'/n)) for n in FILES}
    guards=list((GAME/'bin').iterdir())+list((GAME/'DATA_EXTRA/SHADERS').iterdir())
    guards=[p for p in guards if p.is_file() and str(p) not in payload and
            p.suffix.lower() in ('.dll','.exe','.pdb','.ini','.hlsl','.hlsli')]
    save('prepared.json',dict(files=payload,sources=inputs(),checks=base.digest(OUT/'checks.json'),
         guards={str(p):base.digest(p) for p in guards},dependencies=dependencies,preserved_exports=exports,
         verified_imports=count,embedded_bytes=embedded,installed=False,game_launched=False))
    print('PASS client/Server build, exports:',exports,'imports:',count,flush=True)


def verify():
    plan=read('installed.json')
    for name,value in plan['files'].items():assert base.digest(Path(name))==value['after'],name
    for name,value in plan['guards'].items():assert base.digest(Path(name))==value,name
    print('PASS installed hashes and guarded modules/settings/shaders')


def install():
    base.idle();plan=read('prepared.json');assert plan['sources']==inputs()
    assert plan['checks']==base.digest(OUT/'checks.json')
    for name,value in plan['guards'].items():assert base.digest(Path(name))==value,name
    allowed={GAME/'bin'/n for n in FILES}
    old={};new={}
    for name,entry in plan['files'].items():
        path=Path(name);assert path in allowed;base.safe(path,GAME)
        source=base.safe(Path(entry['source']),OUT)
        assert base.digest(path)==entry['before'] and base.digest(source)==entry['after'],name
        old[path]=path.read_bytes();new[path]=source.read_bytes()
    base.idle();written=[]
    try:
        for path,data in new.items():written.append(path);path.write_bytes(data)
        for name,entry in plan['files'].items():assert base.digest(Path(name))==entry['after'],name
    except BaseException:
        for path in reversed(written):path.write_bytes(old[path])
        raise
    old.clear();new.clear();plan['installed']=True;save('installed.json',plan);verify()
    removed=0
    for folder in (BUILD,OUT/'server/probe',OUT/'client/client_probe'):
        pending=[]
        for directory,dirs,files in os.walk(base.safe(folder,OUT),followlinks=False):
            for name in dirs:base.safe(Path(directory)/name,folder)
            for name in files:
                path=base.safe(Path(directory)/name,folder)
                if path.suffix.lower() in ('.log','.json','.def','.cpp','.inl'):continue
                st=path.stat();pending.append((path,st.st_size,st.st_mtime_ns))
        for path,size,stamp in pending:
            st=path.stat();assert (st.st_size,st.st_mtime_ns)==(size,stamp)
            path.unlink();removed+=size
    plan['cleaned_bytes']=removed;save('installed.json',plan)
    print('Cleaned temporary MiB:',round(removed/1024**2,1))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','build','install','verify','publish_source'))
    action=parser.parse_args().action;hidden.run_hidden(action,__file__);globals()[action]()
