"""Check the released pairs against their working scenes and generate a local review."""
import csv
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

from debris_series import OUT, family, study
from debris_release import DEST
from debris_release_views import VIEWS
from debris_studies_check import triangles


def silhouette_check(path):
    """Project both LODs around the same pivot, including the empty spaces."""
    data = json.loads(path.read_text('utf8'))
    surfaces = []
    for level in ('LOD0','LOD1'):
        surfaces.append(np.concatenate([triangles(part) for part in data[level]]))
    xyz = surfaces[0].reshape(-1,3)
    assert np.allclose(xyz.min(0),-xyz.max(0))
    scores = {}
    for key in ('front','side','top','study','angle'):
        x,y,z = VIEWS[key]
        look = np.array((x,-z,y),float)
        look /= np.linalg.norm(look)
        right = np.cross((0,0,1),look)
        right /= np.linalg.norm(right)
        basis = np.stack((right,np.cross(right,look)))
        masks = []
        for mesh in surfaces:
            mask = Image.new('1',(512,512))
            draw = ImageDraw.Draw(mask)
            for face in mesh@basis.T*6.4+256:
                draw.polygon(face.reshape(-1).tolist(),fill=1)
            masks.append(np.asarray(mask))
        a,b = masks
        scores[key] = round(float((a&b).sum()/(a|b).sum()),4)
    return scores


def overview(rows):
    size = 260
    height = size+32
    page = Image.new('RGB',(6*(size+3)-3,8*(height+3)-3),'#344252')
    draw = ImageDraw.Draw(page)
    code = ImageFont.truetype('consolab.ttf',18)
    font = ImageFont.truetype('segoeui.ttf',15)
    for i,row in enumerate(rows):
        x,y = i%6*(size+3),i//6*(height+3)
        draw.rectangle((x,y,x+size-1,y+31),fill='#101720')
        draw.text((x+12,y+16),row['name'],font=code,anchor='lm',fill='#7cdecb')
        counts = ' / '.join(str(level['triangles']) for level in row['resources'])
        draw.text((x+size-12,y+15),counts+' тр.',font=font,anchor='rm',fill='#c9d8e9')
        with Image.open(OUT/'models'/row['name']/'study.png') as frame:
            page.paste(frame.resize((size,size),Image.Resampling.LANCZOS),(x,y+32))
    page.save(OUT/'all_48.png')


def main():
    report = json.loads((OUT/'release.json').read_text('utf8'))
    models = report['models']
    assert [row['name'] for row in models]==[f'D{n}' for n in range(97,145)]
    assert len({r['crc'] for m in models for r in m['resources']})==96
    library = Path(models[0]['source']['filename']).with_name('dyn_debris.mat')
    mat_hash = study.sha(library)
    package = set()
    rows = []
    inventory = []
    silhouettes = {}
    blank = Image.new('RGB',(512,512),(24,31,41))
    for row in models:
        name = row['name']
        n = int(name[1:])
        folder = OUT/'models'/name
        model = Path(row['model'])
        sur = Path(row['sur'])
        blend = folder/(name+'.blend')
        assert model==DEST/f'dyn_debris_d{n}.3db' and sur==model.with_suffix('.sur')
        assert study.sha(model)==row['sha256'] and study.sha(sur)==row['sur_sha256']
        package.update((model,sur))
        stats = row['stats']
        near,far = stats['near']['triangles'],stats['far']['triangles']
        assert max(stats['xyz'])==50 and near>far
        scene = json.loads((folder/'scene.json').read_text('utf8'))
        assert scene['id']==name and scene['reopened'] and study.sha(blend)==scene['sha256']
        assert study.sha(folder/'geometry.json')==scene['geometry_sha256']==row['geometry_sha256']
        silhouettes[name] = silhouette_check(folder/'geometry.json')
        assert study.sha(folder/'sur.json')==scene['sur_mesh_sha256']
        assert scene['triangles']==dict(LOD0=near,LOD1=far,collision=row['collision']['triangles'])
        record = json.loads((folder/'views.json').read_text('utf8'))
        assert record['model']==row['sha256'] and record['material']==mat_hash
        images = {}
        for key in VIEWS:
            frame = folder/(key+'.png')
            assert study.sha(frame)==record['frames'][key]
            with Image.open(frame) as image:
                assert image.size==blank.size
                bounds = ImageChops.difference(image,blank).getbbox()
                assert bounds and min(bounds[:2])>0 and max(bounds[2:])<512,(name,key,bounds)
            images[key] = frame.as_uri()
        start = 97+6*((n-97)//6)
        art = study.TOPIC/'concepts/series_02'/f'D{start}-D{start+5}.png'
        assert art.is_file()
        pos = f'{(n-start)%3*50}% {(n-start)//3*100}%'
        mat = row['source']['material']
        rows.append(dict(name=name,title=row['title'],images=images,art=art.as_uri(),pos=pos,
                         path=str(blend),url=blend.as_uri(),family=family(n)+1,stats=stats,mat=mat,
                         model=str(model),modelUrl=model.as_uri(),sur=str(sur),surUrl=sur.as_uri()))
        inventory.append([name,'ABCD'[family(n)],row['title'],*stats['xyz'],stats['radius'],
                          near,far,row['collision']['hulls'],row['collision']['triangles'],mat,
                          model,sur,blend,row['sha256'],row['sur_sha256'],scene['sha256']])
    assert len(package)==96 and set(DEST.iterdir())==package
    (OUT/'silhouettes.json').write_text(json.dumps(silhouettes,indent=2),encoding='utf8')
    with (OUT/'inventory.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream,delimiter=';')
        writer.writerow(['ID','Серия','Название','X','Y','Z','R','LOD0','LOD1','Объёмы SUR','Грани SUR',
                         'Материал','3DB','SUR','Blender','SHA256 3DB','SHA256 SUR','SHA256 Blender'])
        writer.writerows(inventory)
    overview(models)
    template = Path(__file__).with_name('debris_studies_gallery.html').read_text('utf8')
    template = template.replace('пробная серия 01','D97–D144').replace('ПРОБА 01','D97–D144')
    template = template.replace('поле камеры 67 м','поле камеры 74 м')
    html = template.replace('__MODELS__',json.dumps(rows,ensure_ascii=False))
    (OUT/'index.html').write_text(html,encoding='utf8')
    print('Checked',len(rows),'scenes,',len(package),'native files and',len(rows)*len(VIEWS),'views')


if __name__=='__main__':
    main()
