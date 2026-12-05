"""Restore opaque painted fog after the rejected cloud cutout experiment."""
from pathlib import Path
import argparse
import json
import asteroid_visual_transition as task

ROOT=task.ROOT
OUT=ROOT/'out/graphics_settings/nebula_badlands/painted_fog_restore'
BUILD,PROBE=OUT/'build',OUT/'probe'
for module in (task,task.probe,task.perf,task.base):
    module.OUT,module.BUILD=OUT,BUILD
    module.PROBE=PROBE
task.probe.hidden.OUT=OUT
task.SHADERS+=('rock_fog.hlsli',)
task.perf.SOURCES=tuple(sorted(set(task.perf.SOURCES)|{
    p.relative_to(ROOT).as_posix() for folder in ('src/freelancer','src/RP9','src/include')
    for p in (ROOT/folder).rglob('*') if p.suffix.lower() in ('.h','.cpp','.inl','.rc','.vcxproj')
}|{'DATA_EXTRA/SHADERS/rock_fog.hlsli','tools/nebula_control/painted_fog.py',
   'tools/nebula_control/cloud_reveal_cases.inl','tools/nebula_control/cloud_solar_cases.inl',
   'tools/nebula_control/solar_fog_cases.inl','tools/nebula_control/cloud_asteroid_checks.inl',
   'tools/nebula_control/painted_fog_cases.inl'}))


def check():
    try:
        task.probe.check(False,'painted_fog_cases.inl',gpu_timeout=1200)
    finally:
        if (OUT/'gpu.log').exists():
            print((OUT/'gpu.log').read_text(errors='replace')[-3500:],flush=True)
    checks=task.perf.read('checks.json')
    dependencies,count=task.base.verify_imports(('RP9.dll','freelancer.exe'))
    checks.update(dependencies=dependencies,imports=count,
        embedded_bytes=task.base.verify_resource(BUILD/'bin/freelancer.exe'))
    task.perf.save('checks.json',checks)


def prepare():
    # Imports alone do not prove compatibility of the private cargo route ABI.
    receipt=ROOT/'out/cargo_loading/installed.json'
    cargo=json.loads(receipt.read_text(encoding='utf-8'))
    for path,entry in cargo['files'].items():
        target=task.GAME/'bin'/path
        if target.name.lower() in ('common.dll','server.dll','content.dll'):
            assert task.base.digest(target)==entry['after'],target
    for path,digest in cargo['sources'].items():
        source=Path(path)
        if source.parent==ROOT/'src/include' and source.name.startswith('cargo_'):
            assert task.base.digest(source)==digest,path
    task.prepare()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('build','check','prepare','install','verify'))
    action=parser.parse_args().action
    task.probe.hidden.run_hidden(action,__file__)
    (globals()[action] if action in ('check','prepare') else getattr(task,action))()
