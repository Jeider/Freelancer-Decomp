"""Restore magnet distances on both large satellites. Keep both model pairs and the client."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

from build_solar_satellite import BUILD, BIN, OUT, ROOT, sha, DATA
from solar_satellite_export import CACHE, OUT as MODEL
sys.path.insert(0,str(ROOT/'tools/shader_startup'))
from install_animation import idle,safe

GAME = DATA.parent
ENGINE = GAME/'bin'
FOLDER = Path('SOLAR/MISC/ACTIVATOR')
STATIC = [Path('SOLAR/solararch.ini')]


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def digest(blob):
    return hashlib.sha256(blob).hexdigest() if blob is not None else None


def section(path,old):
    # Match the exact previously installed sections, including manual sounds
    # and LODs. Keep every byte outside these sections as supplied by the user.
    previous = (OUT.parent/'integration_05'/path.name).read_bytes().strip()
    snippet = (OUT/path.name).read_bytes()
    assert snippet==(ROOT/'tools/solar_satellite'/path.name).read_bytes()
    eol = b'\r\n' if b'\r\n' in old else b'\n'
    section = eol.join(previous.splitlines())
    assert old.count(section)==1, path
    return old.replace(section,eol.join(snippet.strip().splitlines()),1)


def cleanup():
    # Only this task's isolated build. Do not visit any other station work.
    extensions = {'.exe','.dll','.pdb','.obj','.res','.lib','.exp','.iobj','.ipdb','.tlog',
                  '.recipe','.lastbuildstate','.rsp','.def'}
    scratch = safe(BUILD,CACHE)
    files = []
    for folder,children,names in os.walk(scratch,followlinks=False):
        for sub in children:
            safe(Path(folder)/sub,scratch)
        for name in names:
            path = safe(Path(folder)/name,scratch)
            if path.suffix.lower() in extensions:
                files.append(path)
    snapshot = [(p,p.stat()) for p in files]
    for path,before in snapshot:
        current = safe(path,CACHE).stat()
        assert (current.st_mtime_ns,current.st_size)==(before.st_mtime_ns,before.st_size), path
        path.unlink()
    print('Cleaned',len(files),'private compiler outputs')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    model = read(MODEL/'manifest.json')
    assert model['scale']==1.5
    original = read(OUT.parent/'integration_02/manifest.json')
    runtime = read(OUT/'runtime.json')
    assert not runtime['installed'] and Path(runtime['build'])==BIN
    assert runtime['imports']>0
    assert all(sha(Path(name))==value for name,value in runtime['sources'].items())
    assert all(sha(ENGINE/name)==value for name,value in runtime['dependencies'].items())
    assert not (OUT/'installation.json').exists()
    spec = importlib.util.spec_from_file_location('data_folder',GAME/'Assets/Pythonlancer/tools/data_folder.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    data = module.DataFolder(root=GAME)
    previous,staged = {},{}
    checks = (OUT/'physics.log').read_text()
    native = (MODEL/'native.log').read_text()
    assert 'PASS hub lip excluded' in checks
    assert 'PASS front beam from either side' in checks
    assert checks.count('-> magnet ->')==3 and 'PASS key IVP' in checks
    assert 'stops -90 and 90' in native and sha(BIN/'Common.dll') in checks
    assert 'PASS ordinary white, ultra green / sound / fuse' in checks
    assert native.count('PASS Root/HpRoot')==2 and native.count('PASS Root/HpFX01')==2
    preserved = {}
    for stem in ('solar_satellite_core','solar_satellite_generator'):
        for ext in ('.cmp','.sur'):
            old = safe(DATA/FOLDER/(stem+ext),DATA)
            preserved[str(old)] = sha(old)
            assert preserved[str(old)]==original['files'][old.name]['sha256']
            name = stem+'_big'+ext
            target = safe(DATA/FOLDER/name,DATA)
            assert target==data.data_path(FOLDER/name) and target.is_file(),target
            h = sha(target)
            assert h==model['files'][name]['sha256'] and h in checks and h in native
            preserved[str(target)] = h
    pod = DATA/'EQUIPMENT/select_equip.ini'
    assert pod.read_text(encoding='latin1').count((OUT/pod.name).read_text().strip())==1
    for path in STATIC:
        target = safe(DATA/path,DATA)
        assert target==data.data_path(path)
        previous[target] = target.read_bytes()
        staged[target] = section(path,previous[target])
    for name in ('Common.pdb','Server.pdb','Common.dll','Server.dll'):
        target = safe(ENGINE/name,ENGINE)
        previous[target] = target.read_bytes()
        assert digest(previous[target])==runtime['before'][name],target
        staged[target] = safe(BIN/name,BUILD).read_bytes()
        assert digest(staged[target])==runtime['files'][name],name
        if name=='Server.dll':
            assert b'SolarSatelliteUpdate' in staged[target]
        if name=='Common.dll':
            assert b'SetStarterAngle' in staged[target] and b'magnet_operating_sound' in staged[target]
            assert b'generator_remove_sound' in staged[target] and b'starter_grab_sound' in staged[target]
    for path in staged:
        print(path,len(staged[path]))
    if not args.apply:
        return

    idle()

    def write(path,content):
        if path.parent==ENGINE:
            path.write_bytes(content)
        else:
            data.sync_data_file(path.relative_to(DATA),content)

    changed = []
    try:
        for path,blob in staged.items():
            current = path.read_bytes() if path.exists() else None
            assert current==previous[path],path
            if current!=blob:
                changed.append(path)
                write(path,blob)
        for path,blob in staged.items():
            assert path.read_bytes()==blob,path
        for name,value in preserved.items():
            assert sha(Path(name))==value,name
    except BaseException:
        for path in reversed(changed):
            write(path,previous[path])
        raise
    runtime['preserved_models'] = preserved
    runtime['installed'] = True
    runtime['game_launched'] = False
    runtime['targets'] = {str(p):dict(before=digest(previous[p]),after=digest(staged[p])) for p in staged}
    (OUT/'installation.json').write_text(json.dumps(runtime,indent=2))
    previous.clear()
    staged.clear()
    print('PASS installation verified')
    cleanup()


if __name__=='__main__':
    main()
