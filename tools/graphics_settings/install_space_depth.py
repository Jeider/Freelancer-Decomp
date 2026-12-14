"""Prepare/install the verified space-depth trial; never launch or stop the game."""
from pathlib import Path
import json, os, re, subprocess, sys
import build_space_depth as build

ROOT,OUT,BUILD,base=build.ROOT,build.OUT,build.BUILD,build.base
GAME=Path('D:/Games/FL_MOD');PLAN=OUT/'install.json'
base.OUT,base.BUILD=OUT,BUILD

def verify_imports():
    compiler,env=base.compiler_env();cache={};dependencies={};count=0
    def dump(mode,p):return subprocess.check_output([str(compiler/'dumpbin.exe'),mode,str(p)],env=env,text=True)
    def exports(p):
        if p not in cache:cache[p]={n:int(o) for o,n in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)',dump('/exports',p),re.M)}
        return cache[p]
    replacements={n.lower():BUILD/'bin'/n for n in build.FILES if n.endswith(('.dll','.exe'))}
    for name in replacements.values():
        before,after=exports(GAME/'bin'/name.name),exports(name)
        assert all(after.get(n)==o for n,o in before.items()),name
        dependency=None
        for line in dump('/imports',name).splitlines():
            match=re.match(r'^    (\S+\.dll)\s*$',line,re.I)
            if match:dependency=match[1];continue
            match=re.match(r'^\s+[0-9A-F]+\s+(\?\S+|[A-Za-z_]\S*)\s*$',line)
            if not match or not dependency:continue
            p=replacements.get(dependency.lower(),GAME/'bin'/dependency)
            if not p.exists():continue # Windows/system imports are resolved by the OS.
            assert match[1] in exports(p),(name,dependency,match[1]);count+=1
            if p.parent==GAME/'bin':dependencies[str(p)]=base.digest(p)
    return dependencies,count

def verify_sources(checks):
    for name,h in checks['sources'].items():assert base.digest(ROOT/name)==h,name
    for name,h in checks['tools'].items():assert base.digest(ROOT/name)==h,name
    for name,h in checks['logs'].items():assert base.digest(OUT/(name+'.log'))==h,name
    for name,h in checks['binaries'].items():assert base.digest(BUILD/'bin'/name)==h,name

def prepare():
    checks=json.loads((OUT/'checks.json').read_text());assert checks['passed'];verify_sources(checks)
    dependencies,count=verify_imports()
    files={GAME/'bin'/n:BUILD/'bin'/n for n in build.FILES}
    for name in ('planet_atmosphere.hlsl','tradelane_corridor.hlsl'):
        files[GAME/'DATA_EXTRA/SHADERS'/name]=ROOT/'DATA_EXTRA/SHADERS'/name
    guards={str(GAME/n):base.digest(GAME/n) for n in (
        'bin/Shading.dll','bin/Server.dll','bin/Content.dll','bin/nomad_legacy_engine.ini',
        'DATA_EXTRA/SHADERS/surface_material.hlsl','DATA_EXTRA/SHADERS/nebula_volume.hlsl')}
    assert base.digest(Path(checks['lane_reference']['path']))==checks['lane_reference']['sha256']
    assert base.digest(GAME/'DATA_EXTRA/SHADERS/surface_material.hlsl')==checks['sources']['DATA_EXTRA/SHADERS/surface_material.hlsl']
    for name,h in checks['cache_files'].items():
        source=OUT/'probe/cache'/name;assert base.digest(source)==h
        target=base.cache_path()/name
        if target.exists():
            assert base.digest(target)==h,('Cache content collision',target)
        else:files[target]=source
    plan={'installed':False,'game_launched':False,'cache_cleared':False,
        'checks_sha256':base.digest(OUT/'checks.json'),'dependencies':dependencies,'verified_imports':count,
        'guards':guards,'embedded_animation_bytes':base.verify_resource(BUILD/'bin/freelancer.exe'),
        'installer_sha256':base.digest(Path(__file__)),
        'files':{str(p):{'source':str(s),'before':base.digest(p) if p.exists() else None,'after':base.digest(s)} for p,s in files.items()}}
    PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Ready: Common/RP9/client and symbols, two shaders, additive shader cache; {count} resolved imports. Game untouched.')

def cleanup_snapshot():
    result=[]
    for directory in (BUILD,OUT/'probe'):
        for folder,dirs,names in os.walk(base.safe(directory,OUT),followlinks=False):
            for name in dirs:base.safe(Path(folder)/name,directory)
            for name in names:
                p=base.safe(Path(folder)/name,directory)
                remove=p.suffix.lower() not in ('.log','.json','.def') if directory==BUILD else p.suffix.lower() in (
                    '.exe','.dll','.pdb','.obj','.ilk','.lib','.exp','.bin','.texture','.iobj','.ipdb','.pch')
                if remove:
                    s=p.stat();result.append((p,s.st_size,s.st_mtime_ns))
    return result

def apply():
    base.idle();plan=json.loads(PLAN.read_text());assert not plan['installed']
    assert base.digest(Path(__file__))==plan['installer_sha256']
    assert base.digest(OUT/'checks.json')==plan['checks_sha256']
    checks=json.loads((OUT/'checks.json').read_text());verify_sources(checks)
    for name,h in {**plan['dependencies'],**plan['guards']}.items():assert base.digest(Path(name))==h,name
    cleanup=cleanup_snapshot();before={};after={};cache=base.cache_path().resolve()
    for name,item in plan['files'].items():
        p=Path(name);base.safe(p,cache if p.resolve().is_relative_to(cache) else GAME)
        assert not p.resolve().is_relative_to((GAME/'DATA').resolve()),'DATA installation is not part of this task'
        source=base.safe(Path(item['source']),ROOT);assert base.digest(source)==item['after'],source
        actual=base.digest(p) if p.exists() else None
        # The running game may have populated the identical additive cache entry.
        if p.resolve().is_relative_to(cache) and actual==item['after']:continue
        assert actual==item['before'],p
        before[p]=p.read_bytes() if p.exists() else None;after[p]=source.read_bytes()
    base.idle();written=[]
    try:
        for p,data in after.items():
            p.parent.mkdir(parents=True,exist_ok=True)
            # Opening can fail if the user restarted the game; avoid rollback
            # attempts against a file whose write handle was never acquired.
            with p.open('wb') as stream:
                written.append(p);stream.write(data)
        for name,item in plan['files'].items():assert base.digest(Path(name))==item['after'],name
        for name,h in {**plan['dependencies'],**plan['guards']}.items():assert base.digest(Path(name))==h,name
        base.verify_resource(GAME/'bin/freelancer.exe')
    except BaseException:
        for p in reversed(written):
            if before[p] is None:p.unlink(missing_ok=True)
            else:p.write_bytes(before[p])
        raise
    before.clear();after.clear();plan['installed']=True;PLAN.write_text(json.dumps(plan,indent=2))
    removed=0
    for p,size,mtime in cleanup:
        base.safe(p,OUT);s=p.stat()
        assert (s.st_size,s.st_mtime_ns)==(size,mtime),('Output changed during installation',p)
        p.unlink();removed+=size
    plan['cleaned_bytes']=removed;PLAN.write_text(json.dumps(plan,indent=2))
    print(f'Installed and hash-verified; cleaned {removed/1024**2:.1f} MiB. No DATA writes, cache clear or game launch.')

if __name__=='__main__':apply() if '--apply' in sys.argv else prepare()
