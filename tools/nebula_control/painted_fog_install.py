"""Install the checked fog trial and retain its verified shader cache entries."""
import hashlib
import json
import os
import struct
import subprocess
import sys
from pathlib import Path
import painted_fog as trial


def main():
    task=trial.task
    task.base.idle()
    cached={}
    for path in task.base.cache_files(trial.PROBE/'cache'):
        data=path.read_bytes()
        magic,version,size,checksum,key=struct.unpack_from('<III32s64s',data)
        assert magic==0x43533952 and version==1 and size==len(data)-108
        assert key.decode('ascii')==path.stem
        assert hashlib.sha256(data[108:]).digest()==checksum
        assert data[-4:]==b'\xff\xff\x00\x00'
        cached[path.name]=data
    assert cached,'GPU checks must have populated the cache'
    # This installer already verifies binaries and then cleans task intermediates.
    subprocess.run([sys.executable,'-B',str(trial.ROOT/'tools/nebula_control/painted_fog.py'),'install'],
        check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    folder=task.base.safe(task.base.cache_path(),task.base.cache_path())
    folder.mkdir(parents=True,exist_ok=True)
    added={}
    for name,data in cached.items():
        target=task.base.safe(folder/name,folder)
        if target.exists():continue
        pending=task.base.safe(folder/(name+f'.{os.getpid()}.pending'),folder)
        try:
            with pending.open('xb') as stream:stream.write(data)
            try:pending.rename(target)
            except FileExistsError:continue
            assert target.read_bytes()==data
            added[name]=hashlib.sha256(data).hexdigest()
        finally:
            pending.unlink(missing_ok=True)
    receipt=trial.OUT/'installation.json'
    installed=json.loads(receipt.read_text())
    installed['shader_cache']=dict(directory=str(folder),added=added,
        existing=len(cached)-len(added),installer_sha256=task.base.digest(Path(__file__)))
    task.perf.save('installation.json',installed)
    # Keep the older Badlands receipt as history and point its current-file
    # verification at this checked successor, including the current cargo modules.
    parent=trial.OUT.parent/'installed.json'
    history=json.loads(parent.read_text())
    if history.get('compatible_installation'):
        history.setdefault('subsequent_compatible_installations',[]).append(history['compatible_installation'])
    files=dict(installed['guards'])
    files.update({path:value['after'] for path,value in installed['files'].items()})
    history['compatible_installation']=dict(receipt=str(receipt),sha256=task.base.digest(receipt),
        files=files,reason='Restore opaque painted fog after rejected cloud cutouts; current cargo modules retained')
    parent.write_text(json.dumps(history,indent=2)+'\n',encoding='utf-8')
    print('PASS added verified shader cache entries:',len(added))


if __name__=='__main__':
    main()
