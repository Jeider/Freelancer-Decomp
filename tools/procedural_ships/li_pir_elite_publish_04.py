"""One-off UV 03 release. Read-only ShiparchManagerV2 review, separate publication."""
import datetime
import difflib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
NAME = 'li_pir_elite'
TOPIC = ROOT / 'out/ship_design/li_elite' / NAME
OUT = TOPIC / 'release_04'
UV = TOPIC / 'uv_03'
GAME = Path('D:/Games/FL_MOD')
PY = GAME / 'Assets/Pythonlancer'
DATA = GAME / 'DATA'
FOLDER = Path('SHIPS/LIBERTY/LI_PIR_ELITE')
SOURCE = PY / 'assets/ships/liberty' / NAME
API = PY / 'tools/data_folder.py'
SHIP = PY / 'world/ship.py'
TEMPLATES = PY / 'templates/hardcoded_inis/shiparch'
BASE = TEMPLATES / 'playerships/li_elite.ini'
TEMPLATE = TEMPLATES / 'playerships/li_pir_elite.ini'
SIMPLE = TEMPLATES / 'simples/pir_nmd.ini'
LIVE = DATA / 'SHIPS/shiparch.ini'
MAT = DATA / 'SHIPS/LIBERTY/li_pir_playerships.mat'
PROTECTED = (LIVE, MAT, API, BASE, PY / 'managers/shiparch.py', DATA / 'fx/envmapbasic.mat')
RANGES = '0, 180, 550, 10000'
CMP = 'c5f7b7690b7de9844ee80daaaa7450c865fa97fdc8c646b4b76a3571863daee0'
NICK = 'li_elite_pir'


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read(path):
    return json.loads(path.read_text('utf8'))


def source_changes():
    ship = SHIP.read_bytes()
    marker = b'class PirateDefender(Defender):'
    newline = b'\r\n' if marker+b'\r\n' in ship else b'\n'
    assert ship.count(marker)==1 and marker+newline+b'    VISUAL = VIS_PIRATE' in ship
    updated = ship.replace(marker, marker + newline + b"    SHIPARCH_TEMPLATE = 'li_pir_elite'")
    compile(updated, str(SHIP), 'exec')
    template = BASE.read_bytes()
    assert template.count(b'li{{ prefix }}_')==3
    assert template.count(b'dmg_obj = li_elite_dmg_')==5
    template = template.replace(b'li{{ prefix }}_',b'li_pir_')
    template = template.replace(b'dmg_obj = li_elite_dmg_', b'dmg_obj = li_pir_elite_dmg_')
    template = template.replace(b'0, 1000, 5000, 10000',RANGES.encode())
    parts = SIMPLE.read_bytes().split(b'[Simple]')
    changed = 0
    for i, block in enumerate(parts):
        if b'nickname = li{{ prefix }}_elite_dmg_' in block:
            assert block.count(b'LODranges = 0, 500, 2000')==1
            parts[i] = block.replace(b'0, 500, 2000',
                b"{% if prefix == '_pir' %}0, 180, 550, 10000{% else %}0, 500, 2000{% endif %}")
            changed += 1
    assert changed==5
    return {TEMPLATE:template, SIMPLE:b'[Simple]'.join(parts), SHIP:updated}


def render(mode):
    # No settings reads or writes are allowed, even from imported modules.
    def readonly(event,args):
        if event=='open':
            if 'settings' in str(args[0]).lower() or args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT):
                raise PermissionError('Shiparch review is isolated and read-only')
    sys.addaudithook(readonly)
    sys.modules['settings'] = types.ModuleType('settings')
    sys.path.insert(0,str(PY))
    from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader
    from managers.ids import IDsManager
    from managers.jinja_manager import JinjaTemplateManager
    from managers.shiparch import ShiparchManagerV2
    from world.ship import PirateDefender

    core = types.SimpleNamespace(write=False, build_folder=None, misc_equip=None)
    core.ids = IDsManager(core)
    core.tpl_manager = JinjaTemplateManager()
    sources = [FileSystemLoader(str(PY/'templates'))]
    if mode=='proposed':
        assert PirateDefender.SHIPARCH_TEMPLATE is None
        PirateDefender.SHIPARCH_TEMPLATE = NAME
        changes = source_changes()
        sources.insert(0,DictLoader({p.relative_to(PY/'templates').as_posix():changes[p].decode('utf8')
                                     for p in (TEMPLATE,SIMPLE)}))
    core.tpl_manager.environment.loader = ChoiceLoader(sources)
    manager = ShiparchManagerV2(core)
    for ship in manager.ships:
        ship.used = True
    assert PirateDefender.get_archetype()==NICK
    assert PirateDefender.SHIPARCH_TEMPLATE==(None if mode=='baseline' else NAME)
    sys.stdout.buffer.write(manager.get_shiparch_content().encode('utf-8'))


def generate(mode):
    return subprocess.check_output([sys.executable,'-I','-B',__file__,'--render',mode])


def validate(text):
    blocks = {}
    groups = []
    current = None
    for line in text.decode('utf8').splitlines():
        if line.startswith('['):
            section = line.strip()
            fields = {}
            if section=='[CollisionGroup]' and current==NICK:
                groups.append(fields)
            elif section!='[CollisionGroup]':
                current = None
        elif '=' in line:
            key, value = (x.strip() for x in line.split('=',1))
            if key.lower()=='nickname':
                current = value
                if current==NICK or current.startswith(NAME+'_dmg_'):
                    assert current not in blocks
                    blocks[current]=fields
            fields.setdefault(key.lower(),[]).append(value)
    assert len(groups)==5 and len(blocks)==6
    model = blocks[NICK]
    assert model['da_archetype']==[str(FOLDER / (NAME+'.cmp')).lower()]
    assert model['lodranges']==[RANGES] and model['bay_door_anim']==['Sc_open baydoor']
    library = r'ships\liberty\li_pir_playerships.mat'
    assert model['material_library']==[library,r'fx\envmapbasic.mat']
    controls = read(OUT/'controls.json')
    hp = {h['name']:h for h in controls['hardpoints']}
    caps = read(OUT/'manifest.json')['caps']
    assert {g['obj'][0].lower() for g in groups}=={p.lower() for p in caps}
    result = {}
    for g in groups:
        part = next(p for p in caps if p.lower()==g['obj'][0].lower())
        dp = g['dmg_hp'][0]
        assert hp[dp]['owner']=='Root' and dp not in result
        assert 'group_dmg_hp' not in g and 'group_dmg_obj' not in g
        simple = blocks[g['dmg_obj'][0]]
        file = Path(caps[part]['path']).name
        assert file==NAME+'_dmg_'+dp[2:].lower()+'.3db'
        assert simple['da_archetype']==[str(FOLDER/file).lower()]
        assert simple['lodranges']==[RANGES] and simple['material_library']==[library]
        result[dp] = file
    return result


def safe(path,root):
    assert path.is_relative_to(root) and path!=root and path.resolve()==path
    for part in (*reversed(path.parents),path):
        if part.exists() and part.lstat().st_file_attributes & 0x400:
            raise ValueError('Reparse point: '+str(part))


def prepare():
    assert not (OUT/'installation.json').exists()
    for path in (TEMPLATE,SHIP,SIMPLE,*PROTECTED):
        safe(path,GAME)
    assert not TEMPLATE.exists()
    changes = source_changes()
    report = read(OUT/'manifest.json')
    assert report['assets'][NAME+'.cmp']==CMP
    assert sha_file(OUT/'li_pir_elite_04.blend')==read(OUT/'blender.json')['scene']
    assert read(OUT/'verified.json')['states']==96
    for path,expected in report['source'].items():
        assert sha_file(Path(path))==expected
    files = {}
    payloads = {}
    for name,expected in report['assets'].items():
        assert name==Path(name).name and name.startswith(NAME) and Path(name).suffix in ('.cmp','.sur','.3db')
        path = (OUT/NAME if name==NAME+'.cmp' else UV/'assets')/name
        safe(path,TOPIC)
        blob = path.read_bytes()
        assert digest(blob)==expected
        src = SOURCE/name
        dst = DATA/FOLDER/name
        safe(src,SOURCE)
        safe(dst,DATA/FOLDER)
        assert not src.exists() and dst.is_file()
        if name in (NAME+'.cmp',NAME+'.sur'):
            assert sha_file(dst)==sha_file(TOPIC.parent/'references/li_pir_elite_original'/name)
        changes[src]=blob
        payloads[name]=blob
        files[name]=dict(before=sha_file(dst),sha256=expected)
    assert len(files)==12
    plan = dict(name=NAME,nickname=NICK,files=files,data=str(DATA/FOLDER),assets=str(SOURCE),
                before={str(p):sha_file(p) for p in (SHIP,SIMPLE)},
                sources={str(p):digest(b) for p,b in changes.items()},
                protected={str(p):sha_file(p) for p in PROTECTED})
    return plan,changes,payloads


def sha_file(path):
    return digest(path.read_bytes())


def review():
    plan,changes,files = prepare()
    baseline = generate('baseline')
    proposed = generate('proposed')
    result = validate(proposed)
    pairs = [(a,b) for a,b in zip(baseline.splitlines(),proposed.splitlines(),strict=True) if a!=b]
    assert len(pairs)==11
    for a,b in pairs:
        assert (a.startswith(b'dmg_obj = li_elite_dmg_') and b==a.replace(b'li_elite_',b'li_pir_elite_')) or (
                a in (b'LODranges = 0, 1000, 5000, 10000',b'LODranges = 0, 500, 2000')
                and b==b'LODranges = '+RANGES.encode()),(a,b)
    diff = []
    for path in (SHIP,TEMPLATE,SIMPLE):
        old = path.read_text('utf8') if path.exists() else ''
        new = changes[path].decode('utf8').replace('\r\n','\n')
        label = path.relative_to(PY).as_posix()
        diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),'a/'+label,'b/'+label))
    (OUT/'pythonlancer.diff').write_text(''.join(diff),'utf8',newline='\n')
    plan['baseline']=digest(baseline)
    plan['proposed']=digest(proposed)
    plan['groups']=result
    (OUT/'plan.json').write_text(json.dumps(plan,indent=2)+'\n','utf8')
    print('Reviewed',NICK,len(pairs),'lines',result,len(files),'assets')


def publish():
    reviewed = read(OUT/'plan.json')
    plan,changes,payloads = prepare()
    assert all(reviewed[key]==value for key,value in plan.items())
    assert digest(generate('baseline'))==reviewed['baseline']
    sys.modules['settings'] = types.ModuleType('settings')
    spec = importlib.util.spec_from_file_location('li_elite_data_folder',API)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = module.DataFolder(root=GAME)
    previous = {}
    written = {}
    try:
        # Publish Pythonlancer first. Check the real template selection
        # and all five wound archetypes before the separate DATA transfer.
        for path in [p for p in changes if p!=SHIP]+[SHIP]:
            safe(path,PY)
            if str(path) in plan['before']:
                old = path.read_bytes()
                assert digest(old)==plan['before'][str(path)]
                previous[path]=old
                path.write_bytes(changes[path])
            else:
                path.parent.mkdir(exist_ok=True,parents=True)
                with path.open('xb') as stream:
                    previous[path]=None
                    stream.write(changes[path])
            assert path.read_bytes()==changes[path]
        result = generate('published')
        assert digest(result)==reviewed['proposed'] and validate(result)==reviewed['groups']
        for name,blob in payloads.items():
            relative = FOLDER/name
            path = folder.data_path(relative)
            safe(path,DATA/FOLDER)
            assert path==DATA/relative
            old = path.read_bytes()
            assert digest(old)==plan['files'][name]['before']
            written[relative]=old
            folder.sync_data_file(relative,blob)
            assert path.read_bytes()==blob
        for path,expected in plan['protected'].items():
            assert sha_file(Path(path))==expected
        for path,expected in plan['sources'].items():
            assert sha_file(Path(path))==expected
        for name,row in plan['files'].items():
            assert sha_file(DATA/FOLDER/name)==sha_file(SOURCE/name)==row['sha256']
        reviewed.update(installed=datetime.datetime.now().astimezone().isoformat(),
                        verified_data=len(written),verified_pythonlancer=len(previous),
                        generated_ini_written=False,data_api='DataFolder.sync_data_file')
        with (OUT/'installation.json').open('x',encoding='utf8') as stream:
            json.dump(reviewed,stream,indent=2)
            stream.write('\n')
    except BaseException:
        for relative,old in reversed(written.items()):
            folder.sync_data_file(relative,old)
            assert folder.data_path(relative).read_bytes()==old
        for path,old in reversed(previous.items()):
            if old is None:
                path.unlink()
            else:
                path.write_bytes(old)
                assert path.read_bytes()==old
        raise
    print('Verified',len(previous),'Pythonlancer files,',len(written),'DATA assets, generated INIs unchanged')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:]==['--publish-uv03']:
        publish()
    elif sys.argv[1:]==['--review']:
        review()
    elif sys.argv[1:2]==['--render'] and sys.argv[2] in ('baseline','proposed','published'):
        render(sys.argv[2])
    else:
        raise SystemExit('Use --review')
