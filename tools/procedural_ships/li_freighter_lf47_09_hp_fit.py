"""Offline static fit of Liberty game props on the three revised LF47/09 locations."""
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from li_freighter_lf47_09_ingame import audit
from li_freighter_lf47_09_hp import (
    DONOR, RELEASE, OUT, SHIP_FILE, SITES, TOP, PAIR, bc, contact, mesh, read, write, sha)

ROOT = Path(__file__).resolve().parents[2]
MODELS = DONOR.parents[3]/'EQUIPMENT/MODELS/WEAPONS'


def prop(path):
    nodes = bc.native.tree(path)[1]
    frames = audit.transforms(nodes)[0]
    libs = {mesh.crc(p.split('/')[-2]):audit.decode(n.blob) for p,n in mesh.walk(nodes)
            if p.lower().endswith('/vmeshdata')}
    groups = []
    for p,n in mesh.walk(nodes):
        key = p.lower()
        if '/hpconnect/' in key and n.name in ('Orientation','Position'):
            r,t = frames[p.split('/')[2].lower()]
            values = np.frombuffer(n.blob,'<f4')
            if n.name=='Position':
                origin = r@values+t
            else:
                axes = r@values.reshape(3,3)
        if key.endswith('/vmeshref') and ('multilevel' not in key or '/level0/' in key):
            r,t = frames[p.split('/')[2].lower()]
            for group in audit.extract(n.blob,libs):
                groups.append(group['corners'][...,:3]@r.T+t)
    return [(g-origin)@axes for g in groups]


def main():
    report = read(OUT/'manifest.json')
    assert sha(SHIP_FILE)==report['animated']['sha256']
    points = bc.native.hardpoints(bc.native.tree(SHIP_FILE)[1])
    level = read(RELEASE/'levels.json')['ship'][0]
    checks = {}
    scene = {}
    for model in ['li_plasma_blaster','li_heavy_ion_blaster','li_laser_beam','li_thrustgun','li_auto_cannon']:
        path = MODELS/(model+'.cmp')
        pieces = prop(path)
        coords = np.unique(np.concatenate(pieces).reshape(-1,3),axis=0)
        base = coords[coords[:,1]<coords[:,1].min()+.01]
        samples = {}
        for site in SITES:
            marker = points[site.lower()]
            rot = marker['orientation']
            pos = marker['position']
            gaps = [contact(level,site,pt)['gap'] for pt in base@rot.T+pos]
            samples[site] = dict(vertices=len(gaps),min_gap=min(gaps),max_gap=max(gaps))
            if (site in PAIR and model=='li_plasma_blaster') or (site==TOP and model=='li_thrustgun'):
                assert max(map(abs,gaps))<.001
                scene[site] = [(group@rot.T+pos).tolist() for group in pieces]
        checks[model] = dict(path=str(path),sha256=sha(path),lod0=samples)
    assert scene.keys()==SITES.keys()
    write(OUT/'fit_check.json',dict(cmp=sha(SHIP_FILE),models=checks),2)
    if '--check' in sys.argv:
        return
    # Keep these illustrative meshes out of the working Blend and all ship assets.
    cache = ROOT/'out/ship_design/tool_cache/blender'
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        file = Path(temp)/'fit.json'
        write(file,scene,0)
        script = Path(__file__).resolve().with_name('li_freighter_lf47_09_hp_blender.py')
        subprocess.run([sys.executable,str(ROOT/'tools/blender_workspace.py'),'--topic','ship_design',
                        '--script',str(script),'--','--fit',str(file)],check=True)


if __name__=='__main__':
    main()
