"""Compile the SM3 preview, and provide exactly the same geometry to the GL viewer."""
import base64
import csv
import json
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import numpy as np
from PIL import Image

from trial_shapes import OUT,WORK,VIEW,MODELS,retail,FIRST,REVISED,FIELDS,SHARP
import field_shapes
import trial_export as export
import retail_plan as plan
from study import compiler_env
from refine import encode_vertices
from trial_check import collision

HERE = Path(__file__).parent.resolve()
GPU = OUT/'gpu'
ROOT = plan.ROOT


def build():
    compiler,env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] = str(sdk/'Include')+';'+env['INCLUDE']
    env['LIB'] = str(sdk/'Lib/x86')+';'+env['LIB']
    cmd = [str(compiler/'cl.exe'),'/nologo','/EHsc','/O2','/std:c++17','/utf-8',
           '/D_CRT_SECURE_NO_WARNINGS',str(HERE/'trial_gpu.cpp'),'/Fetrial_gpu.exe',
           '/link','user32.lib','d3d9.lib','d3dx9.lib']
    subprocess.run(cmd,env=env,cwd=WORK,check=True)


def base64data(data):
    return base64.b64encode(data).decode('ascii')


def collect():
    records = json.loads((WORK/'editor.json').read_text(encoding='utf-8'))
    if REVISED or FIELDS:
        first = json.loads((FIRST/'manifest.json').read_text(encoding='utf-8'))
        previous = {m['key']:m for m in first['models']}
    mats,maps = export.materials()
    layers = (plan.CURRENT.parent/'DATA_EXTRA/TEXTURES/ice_layers.dds').read_bytes()
    textures = {'layers':layers}
    stream = io.BytesIO()
    def send(data):
        stream.write(struct.pack('<I',len(data)))
        stream.write(data)
    send(layers)
    only = sys.argv[sys.argv.index('--only')+1:] if '--only' in sys.argv else []
    assert set(only).issubset(MODELS)
    for row in records:
        key = row['key']
        draw = not only or key in only
        source = retail(key)
        paths = [source,plan.CURRENT/plan.MODELS/source.name,export.DEST/source.name]
        if SHARP:
            paths[1] = OUT.parent/'models'/source.name
            assert export.sha(paths[1])==row['current_sha256']
        assert export.sha(paths[-1])==row['sha256']
        if REVISED or (FIELDS and key in previous):
            paths.append(FIRST/'models'/source.name)
            assert export.sha(paths[-1])==previous[key]['sha256']
            row['previous'] = previous[key]['triangles']
        models = [export.read(file) for file in paths]
        assert len({m[1][0] for m in models})==1
        attr = mats[models[0][1][0]][1]
        if FIELDS:
            row['family'] = key.rsplit('_',1)[0]
            row['title'] = field_shapes.LABELS[row['family']]
            row['note'] = field_shapes.NOTES[row['family']]
            if SHARP:
                row['sharp'] = True
                if key.startswith('badlands_'):
                    row['note'] = 'Длинные плоскости тёмного стекла сходятся к острым вершинам. На отдельных кромках видны короткие сколы.'
                else:
                    row['note'] = 'У панциря тонкая острая кромка и широкая изогнутая поверхность. Небольшие отломы сосредоточены по краям.'
        diffuse = attr['Dt_name'].lower()
        # The existing rock grain modulates crust temperature only on new lava.
        detail = attr.get('Bt_name','rock_detail.tga').lower()
        row['diffuse'],row['grain'] = diffuse,detail
        row['streams'] = []
        if draw:
            send((key+' '+row['style']+'\0').encode())
        radius = max(np.linalg.norm(v[f.ravel(),:3],axis=1).max() for h,d,v,f in models)
        hull = collision(source.with_suffix('.sur')).reshape(-1,3)@VIEW.T/radius
        row['sur'] = base64data(hull.astype('<f4').tobytes())
        for h,desc,v,f in models:
            x = v[f.ravel()].copy()
            if h[4]==0x112:
                x = np.c_[x,x[:,6:8]]
            if h[4] in (0x112,0x212):
                x = np.c_[x,np.tile([1,0,0,1],(len(x),1))]
            if FIELDS and (len(row['streams'])==2 or SHARP):
                if row['finish']:
                    field_shapes.unpack(x[:,10:])
                elif row['style']!='CRUST':
                    x[:,10:] = [1,0,0,1]
            x[:,:3] = x[:,:3]@VIEW.T/radius
            x[:,3:6] = x[:,3:6]@VIEW.T
            assert np.isfinite(x).all()
            if draw and len(row['streams'])<3:
                send(encode_vertices(x,0x252))
            row['streams'].append(base64data(x.astype('<f4').tobytes()))
        for name in (diffuse,detail):
            textures[name] = maps[name]
            if draw:
                send(maps[name])
    send(b'')
    decoded = {}
    for name,payload in textures.items():
        with Image.open(io.BytesIO(payload)) as im:
            decoded[name] = [im.width,im.height,base64data(im.convert('RGBA').tobytes())]
    with (OUT/'cubes.csv').open(encoding='utf-8-sig') as file:
        fields = list(csv.DictReader(file))
    with (OUT/'geometry.csv').open(encoding='utf-8-sig') as file:
        geometry = {r['name']:r for r in csv.DictReader(file)}
    with (plan.OUT/'cubes.csv').open(encoding='utf-8-sig') as file:
        slots = {(r['set'],r['file']): r['slots'].split() for r in csv.DictReader(file)}
    for row in records:
        affected = [f for f in fields if row['name'] in slots[f['source'],f['file']]]
        row['peak'] = max(int(f['trial']) for f in affected)
        row['audit'] = geometry[row['name']]
    return stream.getvalue(),dict(records=records,textures=decoded,fields=FIELDS)


def render(stream):
    GPU.mkdir(exist_ok=True)
    env = dict(os.environ)
    env['PATH'] = str(ROOT/'bin')+';'+env['PATH']
    args = [str(WORK/'trial_gpu.exe'),str(HERE/'trial_surface.hlsl')]
    if SHARP:
        args.append('--sharp')
    subprocess.run(args,cwd=GPU,input=stream,env=env,check=True,timeout=420)


def check():
    checks = {}
    for key in MODELS:
        labels = ['retail','current','trial','clay','wire','side','back','night']
        if SHARP:
            labels.extend(['old_clay','retail_clay','side_clay'])
        if key.startswith('lava'):
            labels.append('later')
        frames = {}
        for label in labels:
            path = GPU/(key+'_'+label+'.png')
            with Image.open(path) as image:
                data = np.asarray(image)
            assert data.shape==(640,640,4) and (data[:,:,3]==255).all()
            visible = (data!=data[0,0]).any(2)
            assert visible.sum()>500 and not visible[[0,-1]].any() and not visible[:,[0,-1]].any(),path
            frames[label] = data[:,:,:3]
        assert not np.array_equal(frames['trial'],frames['night'])
        checks[key] = dict(frames=len(frames))
        if key.startswith('lava'):
            bright = frames['night'][:,:,0]>115
            diff = (frames['night']!=frames['later']).any(2)
            print(key,'hot',bright.sum(),'changes',diff.sum())
            assert bright.sum()>150 and diff.sum()>100
            checks[key].update(hot=int(bright.sum()),changes=int(diff.sum()))
    (OUT/'gpu_checks.json').write_text(json.dumps(checks,indent=2))
    print(sum(r['frames'] for r in checks.values()),'GPU checks passed')


if __name__=='__main__':
    if '--build' in sys.argv:
        build()
    stream,scene = collect()
    if '--gpu' in sys.argv:
        render(stream)
        check()
    (OUT/'scene.js').write_text('const scene='+json.dumps(scene,separators=(',',':'))+';',encoding='utf-8')
    template = HERE/'trial_viewer.html'
    if FIELDS:
        (OUT/'viewer.html').write_bytes(template.read_bytes())
        cards = [{k:v for k,v in row.items() if k not in ('streams','sur')} for row in scene['records']]
        (OUT/'catalog.js').write_text('const models='+json.dumps(cards)+';',encoding='utf-8')
        gallery = HERE/'field_gallery.html'
        if gallery.exists():
            (OUT/'index.html').write_bytes(gallery.read_bytes())
    elif template.exists():
        (OUT/'index.html').write_bytes(template.read_bytes())
