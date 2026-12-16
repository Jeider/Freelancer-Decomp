"""One-off update of three existing LI_PIR_ELITE model files after the first flight review."""
import datetime
import importlib.util
import json
from pathlib import Path
import sys
import types

sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_pir_elite_publish_04 import (
    API, DATA, FOLDER, GAME, MAT, NAME, OUT as RELEASE, PROTECTED, SHIP,
    SIMPLE, SOURCE, TEMPLATE, TOPIC, UV, digest, read, safe, sha_file,
)

OUT = TOPIC/'ingame_01'
FILES = ('li_pir_elite.cmp','li_pir_elite_dmg_spoiler.3db','li_pir_elite_dmg_engine02.3db')


def check():
    assert not (OUT/'installation.json').exists()
    previous=read(RELEASE/'manifest.json')['assets']
    report=read(OUT/'manifest.json')
    scene=read(OUT/'blender.json')
    verified=read(OUT/'verified.json')
    assert set(report['assets'])==set(FILES) and len(previous)==12
    assert report['source_cmp']==previous[FILES[0]]
    assert sha_file(MAT)==report['source_mat']
    assert sha_file(API)==read(RELEASE/'installation.json')['protected'][str(API)]
    assert sha_file(UV/'li_pir_elite_uv03_open.cmp')==report['review']['sha256']
    assert sha_file(OUT/'li_pir_elite_ingame_01.blend')==scene['scene']
    assert scene['reopened'] and scene['hp_checked']==verified['hp']==56
    assert verified['states']==96 and verified['wire']==178
    assert scene['cmp']==verified['cmp']==verified['native']['sha256']==report['assets'][FILES[0]]
    assert sha_file(OUT/'controls.json')==scene['controls']
    assert report['levels']==verified['levels']==sha_file(OUT/'levels.json')
    protected={}
    for path in (*PROTECTED,SHIP,TEMPLATE,SIMPLE):
        safe(path,GAME)
        protected[str(path)]=sha_file(path)
    for name,value in previous.items():
        assert name==Path(name).name and name.startswith(NAME)
        safe(SOURCE/name,SOURCE)
        safe(DATA/FOLDER/name,DATA/FOLDER)
        assert sha_file(SOURCE/name)==sha_file(DATA/FOLDER/name)==value,name
    payloads={}
    for name in FILES:
        path=OUT/'assets'/name
        safe(path,OUT)
        payloads[name]=path.read_bytes()
        assert digest(payloads[name])==report['assets'][name]!=previous[name]
    plan=dict(data=str(DATA/FOLDER),assets=str(SOURCE),before={n:previous[n] for n in FILES},
              changed=report['assets'],files=previous|report['assets'],protected=protected,
              scene=scene['scene'],generated_ini_written=False)
    return plan,payloads


def install():
    plan,payloads=check()
    sys.modules['settings']=types.ModuleType('settings')
    spec=importlib.util.spec_from_file_location('li_elite_folder',API)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder=module.DataFolder(root=GAME)
    previous={}
    written={}
    try:
        for name,blob in payloads.items():
            path=SOURCE/name
            safe(path,SOURCE)
            old=path.read_bytes()
            assert digest(old)==plan['before'][name]
            previous[path]=old
            path.write_bytes(blob)
            assert path.read_bytes()==blob
        for name,blob in payloads.items():
            relative=FOLDER/name
            path=folder.data_path(relative)
            safe(path,DATA/FOLDER)
            assert path==DATA/relative
            old=path.read_bytes()
            assert digest(old)==plan['before'][name]
            written[relative]=old
            folder.sync_data_file(relative,blob)
            assert path.read_bytes()==blob
        for name,value in plan['files'].items():
            assert sha_file(SOURCE/name)==sha_file(DATA/FOLDER/name)==value
        for path,value in plan['protected'].items():
            assert sha_file(Path(path))==value
        plan.update(installed=datetime.datetime.now().astimezone().isoformat(),
                    data_api='DataFolder.sync_data_file',verified_pairs=len(plan['files']))
        with (OUT/'installation.json').open('x',encoding='utf8') as stream:
            json.dump(plan,stream,indent=2)
            stream.write('\n')
    except BaseException:
        for relative,old in reversed(written.items()):
            folder.sync_data_file(relative,old)
            assert folder.data_path(relative).read_bytes()==old
        for path,old in reversed(previous.items()):
            path.write_bytes(old)
            assert path.read_bytes()==old
        raise
    print('Verified',plan['verified_pairs'],'pairs, updated',list(written), 'MAT and INI unchanged')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:]==['--install']:
        install()
    elif sys.argv[1:]==['--check']:
        print(check()[0]['changed'])
    else:
        raise SystemExit('Use --check')
