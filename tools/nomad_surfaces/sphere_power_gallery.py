"""Make an offline turntable directly from the saved 3DB groups and SUR wires."""
import base64
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import numpy as np

from sphere_power_site import TOPIC, ORIGIN, AXES, lod_mesh, sha


def gallery(out):
    manifest = json.loads((out/'manifest.json').read_text())
    textures = {}
    for material in manifest['materials'].values():
        path = out/'source'/material['dds']
        assert sha(path)==material['sha256']
        jpeg = subprocess.check_output(['ffmpeg','-loglevel','error','-i',str(path),'-frames:v','1',
            '-vf','scale=min(1024\\,iw):-1','-q:v','2','-f','mjpeg','pipe:1'])
        textures[material['crc']] = 'data:image/jpeg;base64,'+base64.b64encode(jpeg).decode()

    wire = np.load(out/'source/collision.npz')
    models = []
    for row in manifest['sections']:
        path = out/'assets'/row['model']
        assert sha(path)==row['sha256']
        assert sha(path.with_suffix('.sur'))==row['sur']['sha256']
        offset = row['position']-ORIGIN
        edges = (wire[row['name']]+offset)*AXES
        lines = base64.b64encode(edges.astype('<f4').tobytes()).decode()
        levels = []
        bounds = []
        for i in range(len(row['levels'])):
            groups,_,warnings = lod_mesh(path,selected_level=i)
            assert not warnings
            assert sum(len(g['corners']) for g in groups)==row['levels'][i]['triangles']
            parts = []
            for group in groups:
                material = group['material']
                assert material in textures
                t = np.array(group['corners'],dtype='<f4').reshape(-1,8)
                t[:,:3] = (t[:,:3]+offset)*AXES
                t[:,3:6] *= AXES
                parts.append(dict(material=material,data=base64.b64encode(t.tobytes()).decode()))
                bounds.extend([t[:,:3].min(0),t[:,:3].max(0)])
            levels.append(parts)
        models.append(dict(name=row['name'],pos=row['position'],levels=levels,lines=lines,
                           lo=np.min(bounds,0).tolist(),hi=np.max(bounds,0).tolist()))

    template = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    views = [p.stem for p in (out/'review').iterdir() if p.suffix in ('.png','.svg')]
    content = json.dumps(dict(models=models,textures=textures,views=views),separators=(',',':'))
    page = template.replace('__VERSION__',out.name[3:]).replace('/*MODEL*/',content)
    (out/'index.html').write_text(page,encoding='utf8')


def package(out):
    files = [out/name for name in ('placement.csv','manifest.json','USAGE.md')]
    manifest = json.loads((out/'manifest.json').read_text())
    for row in manifest['sections']:
        files.extend([out/'assets'/row['model'],out/'assets'/row['sur']['file']])
    archive = out/'sphere_kmb.zip'
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path,path.relative_to(out))
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist())==len(files) and z.testzip() is None
        for path in files:
            assert z.read(path.relative_to(out).as_posix())==path.read_bytes()
    print(archive,sha(archive))


if __name__=='__main__':
    out = TOPIC/f'gk_{int(sys.argv[1]):02d}'
    gallery(out)
    if '--package' in sys.argv:
        package(out)
