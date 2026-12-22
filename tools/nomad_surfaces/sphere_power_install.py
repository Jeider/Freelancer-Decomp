"""Install the approved Sphere static resources and edit only their two source files.

Run with -I -B. The generated system is read only. The normal universe build
belongs to the user. No Pythonlancer startup or build module is imported.
"""
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat
import subprocess
import sys


GAME = Path('D:/Games/FL_MOD')
DATA = GAME/'DATA'
TOOLS = GAME/'Assets/Pythonlancer/tools'
OUT = Path(__file__).resolve().parents[2]/'out/stations/sphere_dyson/power_block/gk_04'
ASSETS = Path('SOLAR/MISC/DYSON')
SOLAR = Path('SOLAR/solararch.ini')
SOURCE = Path('UNIVERSE/SPECIAL/SPHERE/sphere_dev.ini')
SYSTEM = SOURCE.with_name('sphere.ini')
RECEIPT = OUT/'installation.json'
RANGES = [0,6000,12500,30000]
MANIFEST_SHA = '4d16d5338e380cf3e3819d02fd41364ad8458c5aac20311139daf832ecd07338'
TEMPLATE_SHA = 'f1747459c0bf4581e3586d8020d9d9636da7497d34c75bbc4c4a57474a3a1a78'
SOLAR_SHA = 'f5afb8f1e1ee6dcf26d84962df7053cff99369cf384d0a1d7a4d6f0be56f2a62'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe(path):
    assert path.is_absolute() and path.resolve()==path
    for part in (path,*path.parents):
        if part.exists():
            assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,part
    return path


def load_tool(name,digest):
    path = safe(TOOLS/(name+'.py'))
    assert sha(path.read_bytes())==digest,path
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def definitions(rows):
    # Keep the existing NON_TARGETABLE generator class, IDs and common MAT.
    solars = []
    objects = []
    for row in rows:
        name = row['name']
        pos = ', '.join(map(str,row['position']))
        ranges = ', '.join(map(str,RANGES))
        solars.append(rf'''[Solar]
nickname = {name}
ids_name = 10911
ids_info = 10912
type = NON_TARGETABLE
DA_archetype = solar\misc\dyson\{name}.3db
material_library = solar\Solar_mat_dyson.mat
LODranges = {ranges}
mass = 10000.000000
solar_radius = 100
shape_name = NNM_SM_MINING
hit_pts = 999999961690316250000000000000000000.000000

''')
        objects.append(f'''[Object]
nickname = sphere_power_{name[4:]}
pos = {pos}
rotate = 0, 0, 0
archetype = {name}

''')
    return tuple(''.join(group).replace('\n','\r\n').encode('ascii') for group in (solars,objects))


def check_template(rows,source):
    loader = load_tool('system_template',
        '8e3d874e9fa4e71b188e41941f3d10bd249d089ab31326673dc9ed445e4738c0')
    prefix,tail = source.split(b'[Object]\r\nnickname = divider\r\n')
    assert b'nickname = sphere_laboratory01\r\n' in tail
    assert b'nickname = sphere_shield_gen' not in prefix.lower()
    assert prefix.lower().count(b'nickname = sphere_power_')==len(rows)
    text = source.decode('ascii').splitlines(keepends=True)
    parsed = loader.SystemTemplateLoader.parse_template(text)
    template = loader.SystemTemplate('sphere_dev',parsed)
    for row in rows:
        key = 'sphere_power_'+row['name'][4:]
        assert template.get_item_archetype(key)==row['name']
        assert template.get_item_pos(key)==tuple(row['position'])
        assert template.get_item_rotate(key)==(0,0,0)


def source_changes(rows,solar,source):
    # These are the hand-maintained solar catalog and the direct story
    # template, not the generated sphere.ini loaded by universe.ini.
    assert sha(solar)==SOLAR_SHA, 'Review current solararch.ini edits'
    assert sha(source)==TEMPLATE_SHA, 'Review current sphere_dev.ini edits'
    solars,objects = definitions(rows)
    marker = b'[Solar]\r\nnickname = nomad_sphere_big_block\r\n'
    assert solar.count(marker)==1
    catalog = solar.replace(marker,solars+marker)
    assert catalog.replace(solars,b'')==solar
    for row in rows:
        key = b'nickname = '+row['name'].encode('ascii')+b'\r\n'
        assert catalog.lower().count(key)==1
    start = source.index(b'[Object]\r\nnickname = sphere_shield_gen01\r\n')
    end = source.index(b'[Object]\r\nnickname = sphere_ast_airlock01\r\n',start)
    old = source[start:end]
    assert old.count(b'[Object]')==7 and old.count(b'archetype = nomad_sphere_generator')==7
    assert end<source.index(b'nickname = divider\r\n')
    result = source[:start]+objects+source[end:]
    assert result.replace(objects,old)==source
    check_template(rows,result)
    return catalog,result


def prepare():
    raw = (OUT/'manifest.json').read_bytes()
    assert sha(raw)==MANIFEST_SHA
    manifest = json.loads(raw)
    assert manifest['levels']==RANGES
    rows = manifest['sections']
    assert len(rows)==16
    assert sha((DATA/'SOLAR/Solar_mat_dyson.mat').read_bytes())==manifest['library_sha256']
    files = {}
    for row in rows:
        assert re.fullmatch('sph_[kmb]_[a-z]+',row['name'])
        assert row['rotate']==[0,0,0]
        assert len(row['levels'])==3
        for ext,expected in [('.3db',row['sha256']),('.sur',row['sur']['sha256'])]:
            name = row['name']+ext
            content = safe(OUT/'assets'/name).read_bytes()
            assert sha(content)==expected,name
            assert not safe(DATA/ASSETS/name).exists(),name
            files[ASSETS/name] = content
    assert len(files)==32
    # Publish the template last so all its dependencies are already available.
    before = {rel:safe(DATA/rel).read_bytes() for rel in (SOLAR,SOURCE)}
    files[SOLAR],files[SOURCE] = source_changes(rows,before[SOLAR],before[SOURCE])
    folder = load_tool('data_folder',
        'eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d').DataFolder(root=GAME)
    for rel in files:
        assert folder.data_path(rel)==safe(DATA/rel)
    assert SYSTEM not in files
    return folder,files,before


def install():
    assert not RECEIPT.exists()
    live,files,before = prepare()
    running = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    for name in (b'freelancer.exe',b'freelancer_window.exe',b'flserver.exe'):
        if b'"'+name+b'"' in running:
            raise RuntimeError('Running: '+name.decode())
    active = sha((DATA/SYSTEM).read_bytes())
    writes = []
    try:
        for rel,content in files.items():
            dest = safe(DATA/rel)
            if rel in before:
                assert dest.read_bytes()==before[rel],dest
            else:
                assert not dest.exists(),dest
            writes.append(rel)
            live.sync_data_file(rel,content)
            assert dest.read_bytes()==content,dest
        for rel,content in files.items():
            assert safe(DATA/rel).read_bytes()==content
        assert sha((DATA/SYSTEM).read_bytes())==active
        report = dict(timestamp=datetime.now().astimezone().isoformat(),
                      generated_system_unchanged=active,ranges=RANGES,manifest=MANIFEST_SHA,
                      files={str(DATA/rel):dict(before=sha(before[rel]) if rel in before else None,
                             after=sha(content)) for rel,content in files.items()})
        RECEIPT.write_text(json.dumps(report,indent=2),encoding='utf8')
    except BaseException:
        for rel in reversed(writes):
            dest = safe(DATA/rel)
            if not dest.exists():
                continue
            current = dest.read_bytes()
            if not files[rel].startswith(current):
                continue
            if rel in before:
                live.sync_data_file(rel,before[rel])
                assert dest.read_bytes()==before[rel]
            else:
                live.remove_data_file(rel)
                assert not dest.exists()
        raise
    print('Verified',len(files),'files. Generated system unchanged:',active)


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit('Run python -I -B with verification enabled')
    if sys.argv[1:]==['install']:
        install()
    elif sys.argv[1:]==['check']:
        folder,files,before = prepare()
        print('Validated',len(files),'targets and 16 template bindings')
        for rel in before:
            print(rel,sha(before[rel]),'->',sha(files[rel]))
    else:
        raise SystemExit('Expected check or install')
