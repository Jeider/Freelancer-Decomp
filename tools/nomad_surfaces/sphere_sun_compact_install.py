"""Install the compact D07 once, from the verified first release. Run with -I -B."""
from datetime import datetime
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sphere_power_install import DATA, GAME, SOURCE, SOLAR, SYSTEM, ASSETS, safe, load_tool, sha
from sphere_sun_export import OUT as PREVIOUS, NAME, OLD, LIBRARY, build

OUT = PREVIOUS.parent/'emitter_02'
MANIFEST = OUT/'manifest.json'
RECEIPT = OUT/'installation.json'
MODEL = ASSETS/(NAME+'.3db')
SURFACE = ASSETS/(NAME+'.sur')
LOADOUTS = Path('SOLAR/loadouts.ini')
SUN = (b'[Loadout]\r\nnickname = nomad_sphere_sun\r\n'
       b'equip = alien_micro_sun, HpFx02\r\n')
BUBBLE = b'equip = alien_power_bubble, HpFx01\r\n'


def prepare():
    assert not RECEIPT.exists() and not MANIFEST.exists()
    assert sha((PREVIOUS/'manifest.json').read_bytes())=='c7b38182e3c2e1231b9f9dad370a25d90b991db03052eb837872cbcf47c56879'
    previous = json.loads((PREVIOUS/'manifest.json').read_text())
    before = {rel:safe(DATA/rel).read_bytes() for rel in (MODEL,SURFACE,LOADOUTS)}
    assert sha(before[MODEL])==previous['sha256']
    assert sha(before[SURFACE])==previous['sur']['sha256']
    loads = before[LOADOUTS]
    assert sha(loads)=='ac1e82b8ea98ca2b998286e87b21d3d1a2a9bbd2929dbf33a9ed30972465288a'
    assert loads.count(SUN)==1 and loads.count(SUN+BUBBLE+b'\r\n')==1
    updated = loads.replace(SUN+BUBBLE,SUN)
    assert updated.replace(SUN,SUN+BUBBLE)==loads

    assert sha((OUT/'authoring.json').read_bytes())=='a0be18236b7dd37943b973ab5ea2e29f0e91cda3b710bdc4e5b707fb06827d86'
    assert sha((OUT/'fit.json').read_bytes())=='9406782e3c9607cfde9225e109e9763b182341793e8fa8fd89d4a3d2f0c51b42'
    fit = json.loads((OUT/'fit.json').read_text())
    assert fit['geometry']==sha((OUT/'authoring.npz').read_bytes())
    raw,surface,report = build(OUT,PREVIOUS/(NAME+'.blend'))
    assert report['source']==previous['working'] and report['fixed']==previous['fixed']
    assert report['sur']['leaves']==13 and report['salt']!=previous['salt']
    assert report['ranges']==(0,6000,12500,30000)
    assert set(report['materials'])==set(previous['materials'])
    files = {MODEL:raw,SURFACE:surface,LOADOUTS:updated}
    unchanged = {
        SYSTEM:fit['system'],
        SOURCE:'78a6077b8f94a612a33ae8dcb44625bb24edd02a8eec8ab3ce5e65ef4d8f7d09',
        SOLAR:'2737225f7093524497b6c06db6eb4aa8d01503a5d744230352565873a8e4125b',
        Path('FX/MOD/gf_alien_light.ale'):fit['effects']['sun'],
        Path('FX/MOD/gf_alien_power.ale'):fit['effects']['glow'],
        OLD.relative_to(DATA):report['previous_core'],
        LIBRARY.relative_to(DATA):report['library'],
    }
    for rel,digest in unchanged.items():
        assert rel not in files and sha(safe(DATA/rel).read_bytes())==digest,rel
    folder = load_tool('data_folder',
        'eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d').DataFolder(root=GAME)
    for rel in files:
        assert folder.data_path(rel)==safe(DATA/rel)
    return folder,files,before,report,unchanged


def install(folder,files,before,report,unchanged):
    writes = []
    try:
        for rel,content in files.items():
            dest = safe(DATA/rel)
            assert dest.read_bytes()==before[rel],dest
            writes.append(rel)
            folder.sync_data_file(rel,content)
            assert dest.read_bytes()==content
        for rel,content in files.items():
            assert safe(DATA/rel).read_bytes()==content,rel
        for rel,digest in unchanged.items():
            assert sha(safe(DATA/rel).read_bytes())==digest,rel
        MANIFEST.write_text(json.dumps(report,indent=2),encoding='utf8')
        receipt = dict(timestamp=datetime.now().astimezone().isoformat(),
                       generated_system_unchanged=unchanged[SYSTEM],manifest=sha(MANIFEST.read_bytes()),
                       unchanged={str(DATA/rel):value for rel,value in unchanged.items()},
                       files={str(DATA/rel):dict(before=sha(before[rel]),after=sha(content))
                              for rel,content in files.items()})
        RECEIPT.write_text(json.dumps(receipt,indent=2),encoding='utf8')
    except BaseException:
        for rel in reversed(writes):
            dest = safe(DATA/rel)
            if dest.exists() and files[rel].startswith(dest.read_bytes()):
                folder.sync_data_file(rel,before[rel])
                assert dest.read_bytes()==before[rel]
        raise
    print('Installed and verified',len(files),'files. System unchanged:',unchanged[SYSTEM])


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit('Run python -I -B with verification enabled')
    if sys.argv[1:]==['install']:
        install(*prepare())
    elif sys.argv[1:]==['check']:
        folder,files,before,report,unchanged = prepare()
        print('Checked',list(map(str,files)))
    else:
        raise SystemExit('Expected check or install')
