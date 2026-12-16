"""Render the native pairs with the shared MAT after reading both mesh levels."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from debris_series import OUT, study
from debris_views import lod_mesh, mipmaps, view

HERO = (.51,.54,1.)
VIEWS = {'study':HERO,'angle':(-.83,.65,1.),'clay':HERO,'distance':HERO,
         'front':(0,0,1),'side':(1,0,0),'top':(0,1,.00001),'bottom':(0,-1,.00001),
         'back':(0,0,-1),'reverse':(-.65,-.38,-1.)}


def render(job):
    row,views = job
    folder = Path(row['folder']) if 'folder' in row else OUT/'models'/row['name']
    path = Path(row['model'])
    assert row['sha256']==study.sha(path)
    source = row['source']
    mid = int(source['id'],16)
    library = Path(source['filename']).with_name('dyn_debris.mat')
    maps = {mid:mipmaps(library,mid)}
    record = dict(model=row['sha256'],material=study.sha(library),frames={})
    report = folder/'views.json'
    if report.is_file():
        old = json.loads(report.read_text('utf8'))
        if old['model']==record['model'] and old['material']==record['material']:
            record['frames'] = old['frames']
    levels = [lod_mesh(path,i)[0][0] for i in [0,1]]
    cameras = VIEWS.copy()
    if 'camera' in row:
        x,y,z = row['camera']
        direction = (x,z,-y)
        cameras.update(study=direction,distance=direction,clay=direction,
                       reverse=(-x,-z,y),scale=(-.72,.53,1.))
    for key in views:
        camera = cameras[key]
        g = levels[int(key=='distance')]
        faces = g['corners']
        front = faces[:,0,3:6]@camera>0
        scene = [dict(g,corners=faces[front])]
        size,extent = 512,66.6
        if 'length' in row:
            size = 768 if key in ['study','distance','reverse','clay'] else 576
            extent = 226.8 if key in ['scale','front','top','side'] else None
        image = view(scene,maps,camera,size,clay=key=='clay',fixed_extent=extent)
        frame = folder/(key+'.png')
        image.save(frame,compress_level=2)
        record['frames'][key] = study.sha(frame)
    report.write_text(json.dumps(record,indent=2),encoding='utf8')


def sheet(models,start,mode,out=OUT):
    size = 402
    height = size+42
    window = Image.new('RGB',(size*3+6,height*2+3),'#3b5163')
    draw = ImageDraw.Draw(window)
    label = ImageFont.truetype('segoeui.ttf',16)
    code = ImageFont.truetype('consolab.ttf',18)
    for i in range(6):
        x,y = i%3*(size+3),i//3*(height+3)
        row = models[start+i-int(models[0]['name'][1:])]
        draw.rectangle((x,y,x+size-1,y+41),fill='#101720')
        draw.text((x+12,y+21),row['name'],font=code,anchor='lm',fill='#7cdecb')
        title = row['title']
        counts = ' / '.join(str(level['triangles']) for level in row['resources'])
        width = size-69-22-draw.textlength(counts,font=label)
        if draw.textlength(title,font=label)>width:
            while draw.textlength(title+'…',font=label)>width:
                title = title[:-1]
            title = title.rstrip()+'…'
        draw.text((x+69,y+20),title,font=label,anchor='lm',fill='#edf3fa')
        draw.text((x+size-10,y+21),counts,font=label,anchor='rm',fill='#afc4db')
        with Image.open(out/'models'/row['name']/(mode+'.png')) as frame:
            window.paste(frame.resize((size,size),Image.Resampling.LANCZOS),(x,y+42))
    window.save(out/f'D{start}-D{start+5}_{mode}.png')


def main():
    report = json.loads((OUT/'release.json').read_text('utf8'))
    rows = report['models']
    views = [k for k in sys.argv if k in VIEWS] or list(VIEWS)
    selected = [k for k in sys.argv if k.startswith('D')]
    jobs = [(r,views) for r in rows if not selected or r['name'] in selected]
    with ProcessPoolExecutor(max_workers=5) as pool:
        list(pool.map(render,jobs))
    for start in range(97,145,6):
        for mode in ('study','reverse','distance','clay'):
            if mode in views:
                sheet(rows,start,mode)
    print('Rendered',len(jobs),views)


if __name__=='__main__':
    main()
