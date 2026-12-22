"""One shader include, checked on D3D9. Leave global rock settings and maps intact."""
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image
from ku_tgk_1a import safe,sha, GAME

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/space_arch_chunks/review/ku_tgk'
FILE = Path('DATA_EXTRA/SHADERS/rock_relief.hlsli')
OLD = '05b97dc33409012f31e2b57ccbd4a32bf993bf8ae365f14efba91db09db9d190'
NEW = '5a7fa96f5c1b83443787c7dcc33ce0963daffaff11dcc5ced038e6ba67b2bd87'


def read_light(name):
    with Image.open(OUT/(name+'_light.png')) as frame:
        return np.asarray(frame)[:,:,0]


def check():
    stats = json.loads((OUT/'comparison.json').read_text())
    assert stats['statistics']['current']['correlation']>.95
    assert sha((ROOT/FILE).read_bytes())==NEW
    for name in ('surface_material.hlsl','rock_fog.hlsli'):
        assert (ROOT/FILE.parent/name).read_bytes()==(GAME/FILE.parent/name).read_bytes()
    assert (OUT/'profiles.txt').read_text().count('verified HIT')==24
    assert np.array_equal(read_light('flat'),read_light('preview_flat'))
    assert np.array_equal(read_light('trial_flat'),read_light('preview_trial_flat'))
    def dark(name):
        light = read_light(name)
        return float(np.mean(np.hstack([light[t-400:b-400,l-704:r-704].ravel()
                                       for l,t,r,b in stats['regions']])==0))
    measured = {k:dark(k) for k in ('flat','current','preview_current','trial','preview_trial')}
    assert measured['preview_current']<.10<measured['current']
    return measured


def install():
    measured = check()
    target = safe(GAME/FILE)
    before = target.read_bytes()
    after = safe(ROOT/FILE).read_bytes()
    assert sha(before)==OLD and sha(after)==NEW
    assert not (OUT/'shader_installation.json').exists()
    processes = subprocess.check_output(['tasklist','/FO','CSV','/NH']).lower()
    for name in (b'freelancer.exe',b'flserver.exe',b'freelancer_window.exe'):
        if b'"'+name+b'"' in processes:
            raise RuntimeError('Running: '+name.decode())
    assert target.read_bytes()==before
    try:
        target.write_bytes(after)
        assert target.read_bytes()==after
    except BaseException:
        if after.startswith(target.read_bytes()):
            target.write_bytes(before)
            assert target.read_bytes()==before
        raise
    report = dict(path=str(target),before=OLD,after=NEW,dark=measured,game_launched=False)
    (OUT/'shader_installation.json').write_text(json.dumps(report,indent=2))
    print(report)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Checks require normal Python mode')
    if sys.argv[1:]==['install']:
        install()
    else:
        print(check())

