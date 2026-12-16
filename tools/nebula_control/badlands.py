"""Check, build and install Badlands for rh_mnh and rh_kgb; never launch the game."""
from pathlib import Path
import argparse
import csv
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/graphics_settings/nebula_badlands'
BUILD = OUT / 'build'
CHECK = OUT / 'check'
GAME = Path('D:/Games/FL_MOD')
BINARIES = ('freelancer.exe', 'freelancer.pdb', 'RP9.dll', 'RP9.pdb')
ASSETS = ('DATA_EXTRA/SHADERS/nebula_volume.hlsl', 'DATA_EXTRA/SHADERS/nebula_badlands.hlsl',
          'DATA_EXTRA/SHADERS/nebula_sun_rays.hlsl',
          'DATA_EXTRA/VOLUMETRIC/badlands_lines.bin')
CONFIG = 'DATA_EXTRA/VOLUMETRIC/volumetric.ini'
BEGIN = b'; BEGIN RH_MNH BADLANDS'
END = b'; END RH_MNH BADLANDS'
FIELDS = ('gen_rh_mnh_neb1_nebula', 'gen_rh_mnh_neb2_nebula', 'gen_rh_kgb_neb2_nebula')
sys.path[:0] = [str(ROOT/'tools'), str(Path(__file__).parent)]
from graphics_settings import audit_render as hidden
import badlands_preview as preview
spec = importlib.util.spec_from_file_location('badlands_abi', ROOT/'tools/tractor_magnet/build.py')
abi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(abi)
base = abi.base
abi.OUT, abi.BUILD, abi.FILES = OUT, BUILD, BINARIES
base.OUT, base.BUILD = OUT, BUILD
hidden.OUT = OUT


def save(name, value):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(value, indent=2)+'\n', encoding='utf-8')


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf-8'))


def run(name, args, env=None, cwd=ROOT):
    with (OUT/(name+'.log')).open('wb') as log:
        result = subprocess.run([str(x) for x in args], cwd=cwd, env=env,
            stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    text = (OUT/(name+'.log')).read_text(encoding='utf-8', errors='replace')
    print(text[-6500:], flush=True)
    result.check_returncode()


def sources():
    files = list((ROOT/'src/freelancer').rglob('*')) + list((ROOT/'src/RP9').rglob('*'))
    files += list((ROOT/'src/include').rglob('*')) + list((ROOT/'DATA_EXTRA/SHADERS').rglob('*'))
    files += list(Path(__file__).parent.glob('badlands*'))
    files += [ROOT/CONFIG, ROOT/'src/Directory.Build.props', ROOT/'src/Freelancer.Diagnostics.props']
    return {str(p): base.digest(p) for p in files if p.is_file() and
            p.suffix.lower() in ('.h','.cpp','.hlsl','.hlsli','.inl','.py','.vcxproj','.asm','.rc','.ini','.props')}


def function(source, signature):
    start = source.index(signature)
    pos = source.index('{',start)
    depth = 1
    end = pos+1
    while depth:
        depth += (source[end]=='{') - (source[end]=='}')
        end += 1
    return source[start:end]+'\n'


def config_block():
    data = (ROOT/CONFIG).read_bytes()
    assert data.count(BEGIN)==1 and data.count(END)==1
    return data[data.index(BEGIN):data.index(END)+len(END)]+b'\n'


def merge_config(data):
    block = config_block()
    if BEGIN in data:
        assert data.count(BEGIN)==1 and data.count(END)==1
        return data[:data.index(BEGIN)]+block.rstrip(b'\n')+data[data.index(END)+len(END):]
    assert not re.search(rb'^\s*name\s*=\s*badlands\s*$',data,re.M|re.I)
    for field in FIELDS:
        assert not re.search(rb'^\s*file\s*=\s*'+field.encode('ascii')+rb'\s*$',data,re.M|re.I)
    return data+b'\n'+block


def cook():
    reference = OUT/'reference/exclusion_lines_new_exclusion_LNSsideA.png'
    report = read('reference/sources.json')
    selected = next(v for v in report if Path(v['source']).name=='exclusion_lines_new.3db')
    assert base.digest(Path(selected['source']))==selected['sha256'], 'Lines source changed'
    preview.bake(reference)
    payload = (OUT/'lines_volume.bin').read_bytes()
    assert len(payload)==128**3*4
    path = ROOT/ASSETS[-1]
    path.write_bytes(struct.pack('<4I',0x31444c42,128,128,128)+payload)


def check():
    CHECK.mkdir(parents=True, exist_ok=True)
    cook()
    before = sources()
    save('checks.json', dict(passed=False))
    source = (ROOT/'src/freelancer/Client/nebula_volume.cpp').read_text(encoding='utf-8-sig')
    signatures = ('bool LoadBadlandsField(', 'bool EnsureBadlandsResources(', 'int Wrap(',
                  'void SampleNoiseVolume(', 'void CoverageRemap(')
    (CHECK/'badlands_production.inl').write_text(''.join(function(source,s) for s in signatures))
    (CHECK/'header.bin').write_bytes(struct.pack('<4I',0x31444c42,0xffffffff,128,128))
    (CHECK/'truncated.bin').write_bytes(struct.pack('<4I',0x31444c42,128,128,128)+b'\0'*8)
    (CHECK/'extra.bin').write_bytes((ROOT/ASSETS[-1]).read_bytes()+b'extra')
    compiler, env = base.compiler_env()
    env['INCLUDE'] += ';C:/DXSDK_Jun10/Include'
    common = [compiler/'cl.exe','/nologo','/std:c++17','/EHsc','/MT','/O2','/utf-8',
              '/D_CRT_SECURE_NO_WARNINGS','/DNOMINMAX']
    run('native_compile', common+[ROOT/'tools/nebula_control/badlands.cpp',
        '/I'+str(CHECK), '/Fo'+str(CHECK/'native.obj'), '/Fe'+str(CHECK/'native.exe')],env)
    run('native_check',[CHECK/'native.exe',ROOT/ASSETS[-1],CHECK],env)
    run('shader_compile',common+['/I'+str(ROOT/'src/RP9'),
        ROOT/'tools/nebula_control/badlands_shaders.cpp', '/Fo'+str(CHECK/'shaders.obj'),
        '/Fe'+str(CHECK/'shaders.exe'), '/link','d3d9.lib','user32.lib',
        'C:/DXSDK_Jun10/Lib/x86/d3dx9.lib'],env)
    run('shader_check',[CHECK/'shaders.exe',str(ROOT/'DATA_EXTRA/SHADERS')+'/',CHECK/'cache'],env)
    # The scoped config append must leave every installed byte outside our own block intact.
    installed = (GAME/CONFIG).read_bytes()
    merged = merge_config(installed)
    assert merge_config(merged)==merged
    if BEGIN not in installed:
        assert merged[:len(installed)]==installed
    from exclusion_volume_all import sections
    block = config_block().decode('ascii')
    overrides = [v for n,v in sections(block) if n=='nebulaoverride']
    assert len(overrides)==len(FIELDS)
    assert 'minimum_quality = 2' in block
    for field in FIELDS:
        assert {'file':field, 'style':'badlands'} in overrides
        assert (GAME/'DATA/SOLAR/NEBULA_MOD/GENERATED'/(field+'.ini')).is_file()
    assert sources()==before, 'Sources changed during checks'
    save('checks.json',dict(passed=True,sources=before,asset=base.digest(ROOT/ASSETS[-1]),
                           game_launched=False,generated_ini_changed=False))
    print('PASS native loader/cache, CPU density sampling, all nebula shaders and scoped profile config',flush=True)


def build(client_only=False):
    proof = read('checks.json')
    assert proof['passed'] and proof['sources']==sources()
    assert proof['asset']==base.digest(ROOT/ASSETS[-1])
    scatter = read('shafts/checks.json')
    assert scatter['passed'] and scatter['sources']==sources(), 'Shaft checks are stale'
    quality = read('quality/measurement.json')
    assert quality['config_sha256']==base.digest(ROOT/CONFIG), 'Quality settings changed after measurement'
    peak = {case['id']:max(float(row['median_ms']) for row in csv.DictReader(io.StringIO(case['csv'])))
            for case in quality['cases']}
    halo = read('shafts/gpu.json')
    added = halo['high_ms']
    assert peak['badlands_candidate']+added<=peak['walker'], 'Shafts exceed measured Walker budget'
    free = shutil.disk_usage(ROOT).free
    print('Free GiB:', round(free/1024**3,2),flush=True)
    assert free>4*1024**3
    binaries = BINARIES[:2] if client_only else BINARIES
    targets = ['bin/'+n for n in binaries]+list(ASSETS)+[CONFIG]
    before = {n:base.digest(GAME/n) if (GAME/n).exists() else None for n in targets}
    command = [sys.executable,'-B',ROOT/'tools/shader_startup/build.py','--build-dir',BUILD]
    if client_only: command.append('--client-only')
    run('build',command)
    compiler, env = base.compiler_env()
    modules = (('freelancer.exe','freelancer'),) if client_only else (('freelancer.exe','freelancer'),('RP9.dll','RP9'))
    pinned = {n:abi.pin_exports(n,p,compiler,env) for n,p in modules}
    dependencies, count = base.verify_imports(tuple(n for n,p in modules))
    base.verify_resource(BUILD/'bin/freelancer.exe')
    assert sources()==proof['sources'], 'Sources changed during compilation'
    assert before=={n:base.digest(GAME/n) if (GAME/n).exists() else None for n in targets}, 'Installed inputs changed'
    after = {n:base.digest(BUILD/n) if n.startswith('bin/') else base.digest(ROOT/n)
             for n in targets if n!=CONFIG}
    guards = {str(p):base.digest(p) for p in (GAME/'bin').iterdir() if p.is_file() and
              p.name not in binaries and p.suffix.lower() in ('.dll','.exe','.pdb','.ini')}
    save('prepared.json',dict(files={n:dict(before=before[n],after=after.get(n)) for n in targets},
        sources=proof['sources'],asset=proof['asset'],checks=base.digest(OUT/'checks.json'),
        guards=guards,dependencies=dependencies,preserved_exports=pinned,verified_imports=count,
        shaft_checks=base.digest(OUT/'shafts/checks.json'),
        quality_measurement=base.digest(OUT/'quality/measurement.json'),
        peak_median_ms=peak,added_halo_ms=added,
        game_launched=False,generated_ini_changed=False))
    print('PASS built '+('client' if client_only else 'client/RP9')+' with compatible exports/imports',flush=True)


def build_client():
    build(client_only=True)


def verify():
    plan = read('installed.json')
    compatible = plan.get('compatible_installation')
    expected = {}
    if compatible:
        assert base.digest(Path(compatible['receipt']))==compatible['sha256']
        expected = {Path(path):digest for path,digest in compatible['files'].items()}
    for relative, hashes in plan['files'].items():
        assert base.digest(GAME/relative)==expected.get(GAME/relative,hashes['after']),relative
    for path,digest in plan['guards'].items():
        assert base.digest(Path(path))==expected.get(Path(path),digest),path
    print('PASS installed binaries/symbols, Badlands assets/config and guarded modules',flush=True)


def quality():
    import badlands_quality
    badlands_quality.measure()


def tune():
    import badlands_quality
    badlands_quality.measure(sweep=True)


def settings():
    # This authored renderer config is independent of generated Pythonlancer DATA.
    # Replace only our marked block; keep the rest of the user's live settings byte for byte.
    target = base.safe(GAME/CONFIG,GAME)
    old = target.read_bytes()
    plan = read('installed.json')
    before = base.digest(target)
    assert before==plan['files'][CONFIG]['after'], 'Installed config changed since our receipt'
    for relative in ASSETS:
        assert base.digest(GAME/relative)==plan['files'][relative]['after'],relative
    new = merge_config(old)
    proof = read('quality/measurement.json')
    assert proof['config_sha256']==base.digest(ROOT/CONFIG), 'Quality settings changed after measurement'
    peak = {}
    for case in proof['cases']:
        peak[case['id']] = max(float(row['median_ms']) for row in csv.DictReader(io.StringIO(case['csv'])))
    assert peak['badlands_candidate']<=peak['walker'], 'Candidate exceeds measured Walker budget'
    if new==old:
        print('Badlands quality settings already installed',flush=True)
        return
    from exclusion_volume_all import sections
    old_profile = next(v for n,v in sections(old.decode('utf-8-sig'))
                       if n=='nebulastyle' and v.get('name')=='badlands')
    new_profile = next(v for n,v in sections(new.decode('utf-8-sig'))
                       if n=='nebulastyle' and v.get('name')=='badlands')
    changes = {key:dict(before=old_profile.get(key),after=value) for key,value in new_profile.items()
               if old_profile.get(key)!=value}
    assert new_profile['minimum_quality']=='2', 'Low must retain the retail renderer'
    assert target.read_bytes()==old, 'Config changed during preparation'
    try:
        target.write_bytes(new)
        assert target.read_bytes()==new,target
    except BaseException:
        target.write_bytes(old)
        raise
    update = dict(before=before,after=base.digest(target),
                  config_sha256=proof['config_sha256'],measurement=base.digest(OUT/'quality/measurement.json'),
                  changed=changes,peak_median_ms=peak)
    plan.setdefault('settings_updates',[]).append(update)
    plan['files'][CONFIG]['after'] = update['after']
    save('installed.json',plan)
    print('PASS installed Badlands quality only; other profiles, binaries and generated INI unchanged',flush=True)


def shader():
    # Compatible HLSL-only correction. The current three-pass client hot-reloads it.
    # Never use this path for a changed renderer interface or shader manifest.
    relative = 'DATA_EXTRA/SHADERS/nebula_sun_rays.hlsl'
    plan = read('installed.json')
    current = sources()
    # Unrelated work can be present in the checkout without being installed.
    # Verify the installed modules below and pin the source of this shader's
    # actual caller, constants, resources and compilation manifest.
    contract = ('src/freelancer/Client/render_ex.cpp','src/freelancer/Client/render_ex.h',
                     'src/freelancer/Client/nebula_sun_rays.inl',
                     'src/freelancer/Client/star_sphere.cpp','src/freelancer/Client/nebula_volume.cpp',
                     'src/RP9/RP9ShaderManifest.h')
    for source in contract:
        path = str(ROOT/source)
        assert current[path]==plan['sources'][path], 'Shader contract changed: '+path
    # Cargo work can install a newer client between shader-only corrections.
    # Accept only its verified receipt and the exact same compiled shader contract;
    # keep the original binary provenance, recording the subsequent installation.
    if base.digest(GAME/'bin/freelancer.exe')!=plan['files']['bin/freelancer.exe']['after']:
        receipt = ROOT/'out/cargo_loading/installed.json'
        cargo = json.loads(receipt.read_text(encoding='utf-8'))
        expected = {}
        for source in contract:
            path = str(ROOT/source)
            assert cargo['sources'][path]==current[path], 'Installed client contract changed: '+path
        for name,value in cargo['files'].items():
            path = base.safe(GAME/'bin'/name,GAME)
            assert base.digest(path)==value['after'],path
            expected[str(path)] = value['after']
        # The other task's receipt is mutable after its next installation.
        # Keep the JSON evidence used here, not another copy of its binaries.
        archived = OUT/'compatible_cargo_installation.json'
        archived.write_bytes(receipt.read_bytes())
        plan['compatible_installation'] = dict(receipt=str(archived),source_receipt=str(receipt),
                                              sha256=base.digest(archived),files=expected)
        save('installed.json',plan)
    verify()
    proof = read('checks.json')
    shaft = read('shafts/checks.json')
    assert proof['passed'] and proof['sources']==current
    assert shaft['passed'] and shaft['sources']==current
    quality = read('quality/measurement.json')
    assert quality['config_sha256']==base.digest(ROOT/CONFIG)
    peak = {case['id']:max(float(row['median_ms']) for row in csv.DictReader(io.StringIO(case['csv'])))
            for case in quality['cases']}
    cost = read('shafts/gpu.json')['high_ms']
    assert peak['badlands_candidate']+cost<=peak['walker'], 'Shafts exceed measured Walker budget'
    target = base.safe(GAME/relative,GAME)
    pending = base.safe(target.with_suffix('.hlsl.pending'),GAME)
    assert not pending.exists(), 'Another shader update is pending'
    old = target.read_bytes()
    new = (ROOT/relative).read_bytes()
    assert base.digest(target)==plan['files'][relative]['after']
    try:
        pending.write_bytes(new)
        pending.replace(target)
        assert target.read_bytes()==new
    except BaseException:
        pending.write_bytes(old)
        pending.replace(target)
        raise
    change = dict(before=plan['files'][relative]['after'],after=base.digest(target),
        checks=base.digest(OUT/'shafts/checks.json'),high_ms=cost,game_launched=False)
    plan.setdefault('shader_updates',[]).append(change)
    plan['files'][relative]['after'] = change['after']
    plan['sources'][str(ROOT/relative)] = change['after']
    save('installed.json',plan)
    verify()
    for folder in (CHECK,CHECK/'cache',OUT/'shafts'):
        for path in base.safe(folder,OUT).iterdir():
            if path.is_file() and path.suffix.lower() in ('.exe','.obj','.pdb','.ilk','.bin'):
                base.safe(path,OUT).unlink()
    print('PASS installed compatible shaft HLSL only; normal in-game hot reload can apply it',flush=True)


def install():
    base.idle()
    plan = read('prepared.json')
    assert plan['sources']==sources() and plan['checks']==base.digest(OUT/'checks.json')
    # Concurrent cargo work changed the packet version without changing exported names.
    # Import ordinals alone cannot prove this client and the installed server agree.
    cargo = json.loads((ROOT/'out/cargo_loading/installed.json').read_text(encoding='utf-8'))
    bridge = str(ROOT/'src/include/cargo_route_bridge.h')
    assert cargo['files']['Server.dll']['after']==base.digest(GAME/'bin/Server.dll'), 'Server changed since cargo installation receipt'
    assert cargo['sources'][bridge]==plan['sources'][bridge], 'Install the matching cargo server before this client'
    assert plan['asset']==base.digest(ROOT/ASSETS[-1])
    for path,digest in plan['guards'].items():
        assert base.digest(Path(path))==digest,path
    old, new = {}, {}
    for relative, hashes in plan['files'].items():
        target = base.safe(GAME/relative,GAME)
        data = target.read_bytes() if target.exists() else None
        assert (base.digest(target) if data is not None else None)==hashes['before'],relative
        old[target] = data
        if relative==CONFIG:
            new[target] = merge_config(data)
        else:
            source = BUILD/relative if relative.startswith('bin/') else ROOT/relative
            assert base.digest(source)==hashes['after'],relative
            new[target] = source.read_bytes()
    written = []
    base.idle()
    try:
        for path,data in new.items():
            written.append(path)
            path.write_bytes(data)
        for path,data in new.items():
            assert path.read_bytes()==data,path
    except BaseException:
        for path in reversed(written):
            if old[path] is None: path.unlink()
            else: path.write_bytes(old[path])
        raise
    for relative, hashes in plan['files'].items():
        hashes['after'] = base.digest(GAME/relative)
    old.clear();new.clear()
    save('installed.json',plan)
    verify()
    # Validate all paths before removing only this task's intermediates and package copies.
    pending = []
    for folder in (BUILD,CHECK):
        for directory,dirs,files in os.walk(base.safe(folder,OUT),followlinks=False):
            for name in dirs: base.safe(Path(directory)/name,folder)
            for name in files:
                path = base.safe(Path(directory)/name,folder)
                if path.suffix.lower() in ('.log','.json','.def','.cpp','.h','.inl','.cmd'):continue
                stat = path.stat()
                pending.append((path,stat.st_size,stat.st_mtime_ns))
    removed = 0
    for path,size,mtime in pending:
        stat = path.stat()
        assert (stat.st_size,stat.st_mtime_ns)==(size,mtime),path
        path.unlink();removed+=size
    for name in ('scatter.exe','scatter.obj','scatter.pdb','scatter.ilk','glow2.tga'):
        path = base.safe(OUT/'scatter'/name,OUT)
        if path.exists():
            removed+=path.stat().st_size
            path.unlink()
    for name in ('lifetime.exe','lifetime.obj','gpu.exe','gpu.obj'):
        path = base.safe(OUT/'shafts'/name,OUT)
        if path.exists():
            removed+=path.stat().st_size
            path.unlink()
    plan['cleaned_bytes']=removed
    save('installed.json',plan)
    print('Cleaned task build/check intermediates MiB:',round(removed/1024**2,1),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','asteroids','build','build_client','install','verify','quality','settings','tune','scatter','shafts','shader'))
    action = parser.parse_args().action
    hidden.run_hidden(action,__file__)
    if action=='scatter':
        import badlands_scatter
        badlands_scatter.check()
    elif action=='shafts':
        import badlands_shafts
        badlands_shafts.check()
    elif action=='asteroids':
        import check_asteroid_performance
        check_asteroid_performance.main()
    else:
        globals()[action]()
