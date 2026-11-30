"""Install the approved static miner assets/runtime and Pythonlancer SOURCES.

Generated systems and empathy.ini are left to the user's Pythonlancer build.
Without --install this only validates and prints the exact write set.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import check_miner_package as checks
import prepare_miner_cargo as migration

spec=importlib.util.spec_from_file_location('cargo_runtime_build',Path(__file__).with_name('build.py'))
runtime=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)

ROOT=migration.ROOT
OUT=migration.OUT
GAME=migration.GAME
PL=migration.PL
STATIC_DATA={
    'SHIPS/UTILITY/MINING/mining_with_panels.cmp',
    'SHIPS/UTILITY/MINING/mining_with_panels.sur',
    'SOLAR/DOCKABLE/gas_miner_b_lod.cmp',
    'SOLAR/loadouts.ini',
    'EQUIPMENT/comm_equip.ini',
}
PYTHON_SOURCES={
    'universe/content/main_objects.py', 'universe/faction.py',
    'universe/systems/ku_tgk.py', 'universe/systems/li_cal.py',
    'universe/systems/om15.py', 'universe/systems/tau37.py',
}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install',action='store_true')
    args=parser.parse_args()
    checks.main()
    package=json.loads((OUT/'migration.json').read_text())
    build=json.loads((runtime.OUT/'prepared.json').read_text())
    verified=json.loads((OUT/'package_checked.json').read_text())
    selected=[]
    deferred=[]
    for item in package['changes']:
        target=Path(item['target'])
        if item['kind']=='DATA':
            relative=target.relative_to(GAME/'DATA').as_posix()
            if relative not in STATIC_DATA:
                deferred.append(item)
                continue
        else:
            assert target.relative_to(PL).as_posix() in PYTHON_SOURCES,target
        selected.append(item)
    assert len(selected)==11 and len(deferred)==10
    for name,value in build['files'].items():
        assert name in runtime.FILES
        selected.append(dict(kind='runtime',target=str(GAME/'bin'/name),
                             staged=str(runtime.BUILD/'bin'/name),**value))
    for item in selected:
        target=Path(item['target'])
        allowed=GAME/'DATA' if item['kind']=='DATA' else PL if item['kind']=='Pythonlancer' else GAME/'bin'
        runtime.base.safe(target,allowed)
        runtime.base.safe(item['staged'],ROOT/'out/cargo_loading')
        assert checks.sha(target)==item['before']
        assert checks.sha(item['staged'])==item['after']
        print(item['kind']+': '+str(target))
    if not args.install:
        print('Ready: 5 static DATA files, 6 Pythonlancer sources, 8 runtime/symbol files. Generated DATA deferred.')
        return

    runtime.base.idle()
    data=migration.DataFolder(root=GAME)
    old={Path(item['target']):Path(item['target']).read_bytes() for item in selected}
    written=[]

    def write(item,content):
        target=Path(item['target'])
        if item['kind']=='DATA':
            data.sync_data_file(target.relative_to(GAME/'DATA'),content)
        else:
            target.write_bytes(content)

    try:
        runtime.base.idle()
        for item in selected:
            target=Path(item['target'])
            assert checks.sha(target)==item['before'],'Changed before write: '+str(target)
            written.append(item)
            write(item,Path(item['staged']).read_bytes())
        for item in selected:
            assert checks.sha(item['target'])==item['after'],item['target']
        for item in deferred:
            assert checks.sha(item['target'])==item['before'],'Generated DATA must remain unchanged'
        for path,value in verified['protected_inputs'].items():
            assert checks.sha(path)==value,'Protected input changed: '+path
        runtime.base.verify_resource(GAME/'bin/freelancer.exe')
    except BaseException:
        for item in reversed(written):
            write(item,old[Path(item['target'])])
        raise
    old.clear()
    record=dict(installed=True,files=selected,deferred_generated_data=deferred,
                protected_inputs=verified['protected_inputs'],game_launched=False,
                native=json.loads((runtime.OUT/'native_checked.json').read_text()),
                reputation=json.loads((OUT/'reputation/checked.json').read_text()),
                generation=json.loads((OUT/'generation_checked.json').read_text()),
                build=build,models=json.loads((OUT/'models.json').read_text()))
    (OUT/'installed.json').write_text(json.dumps(record,indent=2),encoding='utf-8')

    # Only this task's verified, installed packages and compiler outputs.
    # Keep pinned authoring sources, scripts, reports and deferred generated INIs.
    cleaned=runtime.base.cleanup()
    for folder in (OUT/'assets',OUT/'reputation',runtime.OUT/'native',
                   runtime.OUT/'miner_panel_fix/assets',runtime.OUT/'miner_panel_fix/native'):
        for path in folder.iterdir():
            if path.suffix.lower() not in ('.cmp','.sur','.3db','.exe','.obj','.lib','.exp','.pdb','.ilk','.iobj','.ipdb'):
                continue
            checked=runtime.base.safe(path,folder)
            cleaned+=checked.stat().st_size
            checked.unlink()
    stage_data=migration.DataFolder(root=migration.STAGE)
    for path in (migration.STAGE/'DATA').rglob('*'):
        if not path.is_file() or path.suffix.lower() not in ('.cmp','.sur','.3db'):
            continue
        checked=runtime.base.safe(path,migration.STAGE/'DATA')
        cleaned+=checked.stat().st_size
        stage_data.remove_data_file(checked.relative_to(migration.STAGE/'DATA'))
    record['cleaned_bytes']=cleaned
    (OUT/'installed.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print('Installed and verified; generated DATA untouched; cleaned',cleaned,'bytes')


if __name__=='__main__':main()
