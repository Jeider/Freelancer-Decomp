"""Publish the reviewed animated CMP only, once, against the previous installed pair."""
import datetime
import importlib.util
import json
from pathlib import Path
import sys
import types

sys.path.insert(0,str(Path(__file__).resolve().parent))
from li_pir_elite_publish_04 import API,DATA,FOLDER,GAME,SOURCE,TOPIC,read,safe,sha_file,digest

OUT=TOPIC/'ingame_02'
NAME='li_pir_elite.cmp'
OLD='7a237ec20c8aafce440102779b412d41e8e9f8bee5ba3d58c3d2f2b22518317a'
NEW='55892bdf1ff0bf1c06eca0f1192fc1f8ff77f0dc70895472c351f39cffaa9055'


def check_pairs(files,protected):
    for name,value in files.items():
        assert name==Path(name).name
        safe(SOURCE/name,SOURCE)
        safe(DATA/FOLDER/name,DATA/FOLDER)
        assert sha_file(SOURCE/name)==sha_file(DATA/FOLDER/name)==value,name
    for name,value in protected.items():
        path=Path(name)
        safe(path,GAME)
        assert sha_file(path)==value,name


def run(install):
    receipt=OUT/'installation.json'
    assert not receipt.exists()
    previous=read(TOPIC/'ingame_01/installation.json')
    files=previous['files']
    protected=previous['protected']
    assert files[NAME]==OLD and len(files)==12
    assert sha_file(API)==protected[str(API)]
    check_pairs(files,protected)
    safe(OUT/NAME,OUT)
    payload=(OUT/NAME).read_bytes()
    model=read(OUT/'manifest.json')
    verified=read(OUT/'verified.json')
    scene=read(OUT/'blender.json')
    assert model['source_cmp']==OLD
    assert digest(payload)==model['animated']['sha256']==verified['cmp']==scene['cmp']==NEW
    assert sha_file(OUT/'li_pir_elite_ingame_02.blend')==scene['scene']
    assert sha_file(OUT/'controls.json')==scene['controls']
    assert verified['hp']==56 and verified['states']==96
    assert set(verified['changed'])=={'HpEngine01','HpEngine02','HpEngineGlow'}
    assert verified['native_wire'][0]['cmp']==NEW and verified['native_wire'][0]['edges']==190
    if not install:
        print('Checked 12 pairs and approved flight CMP',NEW)
        return
    sys.modules['settings']=types.ModuleType('settings')
    spec=importlib.util.spec_from_file_location('li_elite_folder',API)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder=module.DataFolder(root=GAME)
    relative=FOLDER/NAME
    live=folder.data_path(relative)
    source=SOURCE/NAME
    assert live==DATA/relative
    old=live.read_bytes()
    assert digest(old)==OLD and source.read_bytes()==old
    written=False
    try:
        source.write_bytes(payload)
        assert source.read_bytes()==payload
        safe(live,DATA/FOLDER)
        assert live.read_bytes()==old
        written=True
        folder.sync_data_file(relative,payload)
        files[NAME]=NEW
        check_pairs(files,protected)
        record=dict(installed=datetime.datetime.now().astimezone().isoformat(),
                    data=str(live),source=str(source),before=OLD,cmp=NEW,
                    files=files,protected=protected,verified_pairs=len(files),
                    data_api='DataFolder.sync_data_file',generated_ini_written=False)
        with receipt.open('x',encoding='utf8') as stream:
            json.dump(record,stream,indent=2)
            stream.write('\n')
    except BaseException:
        if written:
            folder.sync_data_file(relative,old)
            assert live.read_bytes()==old
        source.write_bytes(old)
        assert source.read_bytes()==old
        raise
    print('Installed and verified',NEW,live,source)


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in (['--check'],['--install']):
        raise SystemExit('Use --check')
    run(sys.argv[1]=='--install')
