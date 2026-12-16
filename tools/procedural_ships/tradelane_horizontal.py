"""Read the current ring pair for the horizontal core design study. No game writes."""
from pathlib import Path
import json
import shutil
import subprocess

import numpy as np

import tradelane_audit as tl
from li_elite import read_tree, walk

OUT = tl.OUT.parent / 'core_01/refs'


def run():
    assert shutil.disk_usage(tl.ROOT).free > 2 * 1024**3
    OUT.mkdir(parents=True, exist_ok=True)
    row, scene, mats = tl.read(tl.CURRENT)
    right = next(j for j in row['constructs'] if j['name'] == 'tlr1_lod1')
    x, y, z = right['origin']
    angle = -np.arctan2(y, x)
    c, s = np.cos(angle), np.sin(angle)
    rot = np.array([[c,-s,0], [s,c,0], [0,0,1]])
    refs = dict(source=row['source'], sha256=row['sha256'], degrees=float(np.degrees(angle)),
                origins={}, rotors=[], textures={})
    for j in row['constructs']:
        pos = rot @ j['origin']
        assert np.allclose(pos[1:], 0)
        refs['origins'][j['name']] = pos.tolist()
    for group in scene:
        if not group['part'].startswith('tlr'):
            continue
        a = group['corners'].copy()
        a[:,:,:3] = a[:,:,:3] @ rot.T
        a[:,:,3:6] = a[:,:,3:6] @ rot.T
        material = mats[group['material']]
        refs['rotors'].append(dict(part=group['part'][:-4], material=material['name'],
                                    corners=a.tolist()))
    assert sum(len(g['corners']) for g in refs['rotors']) == 2112
    for lib in ['solar_mat_tlr.mat', 'solar_mat_misc01.mat']:
        _, nodes = read_tree((tl.src.DATA/'SOLAR'/lib).read_bytes())
        for path, leaf in walk(nodes):
            if not path.lower().endswith('/mips'):
                continue
            name = path.split('/')[-2].lower()
            for mat in mats.values():
                if mat['name'] not in ['TLR_mat1','TLR_mat4','STADTL2_256']:
                    continue
                if mat['texture'] == name:
                    assert leaf.blob.startswith(b'DDS ')
                    target = OUT / (mat['name'] + '.dds')
                    target.write_bytes(leaf.blob)
                    if mat['name'] == 'TLR_mat1':
                        # The original 128-pixel DXT1 stream fails when reopened in Blender.
                        png = target.with_suffix('.png')
                        if not png.exists():
                            subprocess.run(['ffmpeg','-v','error','-n','-i',str(target),
                                            '-frames:v','1',str(png)],check=True)
                        target = png
                    refs['textures'][mat['name']] = target.name
    assert len(refs['textures']) == 3
    (OUT / 'horizontal.json').write_text(json.dumps(refs) + '\n', encoding='utf8')
    print(refs['degrees'], refs['origins'], refs['textures'])


if __name__ == '__main__':
    run()
