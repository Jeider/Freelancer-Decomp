"""One-off D07 installation. Launch with -I -B. The generated system is read only."""
from datetime import datetime
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sphere_power_install import (DATA, GAME, SOURCE, SOLAR, SYSTEM, ASSETS, safe, load_tool, sha)
from sphere_sun_export import OUT, NAME, OLD, LIBRARY, build


RECEIPT = OUT/'installation.json'
MANIFEST = OUT/'manifest.json'
CATALOG_SHA = 'ff96a487a0f21421b7807a6a1fd9b2308bdc8d37a5440299202ae3012c32b24c'
SOURCE_SHA = 'eae8c2ec0d33bb621a6561fdc4136dcbec869ac455d79a72ae82d3bc35375419'
BLEND_SHA = '8f532f17111ebe1df5cc477c6ded21a58db838cd40e22e68de2199faf08e2876'


def block(text):
    return text.replace('\n','\r\n').encode('ascii')


NEW_SOLAR = block(r'''[Solar]
nickname = sph_sun_emitter
ids_name = 10911
ids_info = 10912
type = NON_TARGETABLE
DA_archetype = solar\misc\dyson\sph_sun_emitter.3db
material_library = solar\Solar_mat_dyson.mat
LODranges = 0, 6000, 12500, 30000
mass = 10000.000000
solar_radius = 100
shape_name = NNM_SM_MINING
hit_pts = 999999961690316250000000000000000000.000000

''')

BEFORE = block('''[Object]
nickname = sphere_core_d07
pos = -21000, 0, 2000
rotate = 0, 0, 90
archetype = nomad_sphere_core
loadout = nomad_sphere_sun

''')
AFTER = BEFORE.replace(b'archetype = nomad_sphere_core',b'archetype = sph_sun_emitter')
BOX = block('''[Object]
nickname = sphere_core_box_B17
pos = -20000, 0, 2000
rotate = 0, 0, 90
archetype = nomad_sphere_small_block

''')
NEXT = block('[Object]\nnickname = sphere_core_box_S03\n')


def check_sources(catalog,source):
    assert catalog.count(NEW_SOLAR)==1 and catalog.lower().count(b'nickname = sph_sun_emitter')==1
    assert sha(catalog.replace(NEW_SOLAR,b''))==CATALOG_SHA
    assert source.count(AFTER)==1 and source.count(NEXT)==1 and b'sphere_core_box_b17' not in source.lower()
    assert sha(source.replace(AFTER,BEFORE).replace(NEXT,BOX+NEXT))==SOURCE_SHA
    active = source.split(block('[Object]\nnickname = divider\n'))[0]
    assert AFTER in active and active.count(b'nickname = sphere_power_')==16
    loader = load_tool('system_template',
        '8e3d874e9fa4e71b188e41941f3d10bd249d089ab31326673dc9ed445e4738c0')
    parsed = loader.SystemTemplateLoader.parse_template(source.decode('ascii').splitlines(keepends=True))
    template = loader.SystemTemplate('sphere_dev',parsed)
    assert template.get_item_archetype('sphere_core_d07')==NAME
    assert template.get_item_pos('sphere_core_d07')==(-21000,0,2000)
    assert template.get_item_rotate('sphere_core_d07')==(0,0,90)
    for name in ['sphere_core_d08','sphere_core_d09']:
        assert template.get_item_archetype(name)=='nomad_sphere_core'


def prepare():
    assert not RECEIPT.exists() and not MANIFEST.exists()
    before = {rel:safe(DATA/rel).read_bytes() for rel in (SOLAR,SOURCE)}
    assert sha(before[SOLAR])==CATALOG_SHA and sha(before[SOURCE])==SOURCE_SHA
    assert sha((OUT/(NAME+'.blend')).read_bytes())==BLEND_SHA
    assert sha((OUT/'authoring.json').read_bytes())=='0f51d55eab82fcf57421fdd18601609cdaa7bdda5f367749e10afb03847b69e1'
    raw,surface,report = build()
    assert report['ranges']==(0,6000,12500,30000)
    files = {ASSETS/(NAME+'.3db'):raw,ASSETS/(NAME+'.sur'):surface}
    marker = block('[Solar]\nnickname = nomad_sphere_big_block\n')
    assert before[SOLAR].count(marker)==1 and before[SOURCE].count(BOX+NEXT)==1
    files[SOLAR] = before[SOLAR].replace(marker,NEW_SOLAR+marker)
    files[SOURCE] = before[SOURCE].replace(BEFORE,AFTER).replace(BOX+NEXT,NEXT)
    check_sources(files[SOLAR],files[SOURCE])
    folder = load_tool('data_folder',
        'eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d').DataFolder(root=GAME)
    for rel in files:
        assert folder.data_path(rel)==safe(DATA/rel)
        if rel not in before:
            assert not (DATA/rel).exists(),rel
    assert SYSTEM not in files
    return folder,files,before,report


def install(folder,files,before,report):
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
            folder.sync_data_file(rel,content)
            assert dest.read_bytes()==content
        for rel,content in files.items():
            assert safe(DATA/rel).read_bytes()==content,rel
        check_sources((DATA/SOLAR).read_bytes(),(DATA/SOURCE).read_bytes())
        assert sha((DATA/SYSTEM).read_bytes())==active
        assert sha(OLD.read_bytes())==report['previous_core']
        assert sha(LIBRARY.read_bytes())==report['library']
        MANIFEST.write_text(json.dumps(report,indent=2),encoding='utf8')
        receipt = dict(timestamp=datetime.now().astimezone().isoformat(),
                       generated_system_unchanged=active,manifest=sha(MANIFEST.read_bytes()),
                       files={str(DATA/rel):dict(before=sha(before[rel]) if rel in before else None,
                              after=sha(content)) for rel,content in files.items()})
        RECEIPT.write_text(json.dumps(receipt,indent=2),encoding='utf8')
    except BaseException:
        for rel in reversed(writes):
            dest = safe(DATA/rel)
            if not dest.exists() or not files[rel].startswith(dest.read_bytes()):
                continue
            if rel in before:
                folder.sync_data_file(rel,before[rel])
                assert dest.read_bytes()==before[rel]
            else:
                folder.remove_data_file(rel)
                assert not dest.exists()
        raise
    print('Installed and verified',len(files),'files. System unchanged:',active)


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit('Run python -I -B with verification enabled')
    if sys.argv[1:]==['install']:
        install(*prepare())
    elif sys.argv[1:]==['check']:
        folder,files,before,report = prepare()
        print('Checked',list(map(str,files)))
    else:
        raise SystemExit('Expected check or install')
