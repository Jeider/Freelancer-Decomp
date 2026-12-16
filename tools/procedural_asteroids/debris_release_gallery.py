"""Check the released pairs against their working scenes and generate a local review."""
import csv
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

from debris_series import OUT, family, study
from debris_release_views import VIEWS
from debris_studies_check import triangles


def silhouette_check(path,camera=None):
    """Project both LODs around the same pivot, including the empty spaces."""
    data = json.loads(path.read_text('utf8'))
    surfaces = []
    for level in ('LOD0','LOD1'):
        surfaces.append(np.concatenate([triangles(part) for part in data[level]]))
    xyz = surfaces[0].reshape(-1,3)
    assert np.allclose(xyz.min(0),-xyz.max(0))
    scale = 320/data.get('length',50)
    scores = {}
    for key in ('front','side','top','study','angle'):
        x,y,z = VIEWS[key]
        look = np.array((x,-z,y),float)
        if camera and key=='study':
            look = np.array(camera,float)
        look /= np.linalg.norm(look)
        right = np.cross((0,0,1),look)
        right /= np.linalg.norm(right)
        basis = np.stack((right,np.cross(right,look)))
        masks = []
        for mesh in surfaces:
            mask = Image.new('1',(512,512))
            draw = ImageDraw.Draw(mask)
            for face in mesh@basis.T*scale+256:
                draw.polygon(face.reshape(-1).tolist(),fill=1)
            masks.append(np.asarray(mask))
        a,b = masks
        scores[key] = round(float((a&b).sum()/(a|b).sum()),4)
    return scores


def overview(rows,out=OUT,mode='study'):
    size = 260
    height = size+32
    page = Image.new('RGB',(6*(size+3)-3,len(rows)//6*(height+3)-3),'#344252')
    draw = ImageDraw.Draw(page)
    code = ImageFont.truetype('consolab.ttf',18)
    font = ImageFont.truetype('segoeui.ttf',15)
    for i,row in enumerate(rows):
        x,y = i%6*(size+3),i//6*(height+3)
        draw.rectangle((x,y,x+size-1,y+31),fill='#101720')
        draw.text((x+12,y+16),row['name'],font=code,anchor='lm',fill='#7cdecb')
        counts = ' / '.join(str(level['triangles']) for level in row['resources'])
        draw.text((x+size-12,y+15),counts+' тр.',font=font,anchor='rm',fill='#c9d8e9')
        with Image.open(out/'models'/row['name']/(mode+'.png')) as frame:
            page.paste(frame.resize((size,size),Image.Resampling.LANCZOS),(x,y+32))
    page.save(out/f'all_{len(rows)}.png')


def main():
    industrial = 'industrial' in sys.argv
    out = study.TOPIC/'release_02' if industrial else OUT
    dest = out/'DATA/SOLAR/ASTEROIDS_MOD/DEBRIS'
    numbers = range(145,205) if industrial else range(97,145)
    concepts = study.TOPIC/'concepts'/('series_03' if industrial else 'series_02')
    sizes = {key:512 for key in VIEWS}
    if industrial:
        import debris_large_review as pilot
        sizes = dict(study=768,clay=768,distance=768,reverse=768,
                     scale=576,front=576,side=576,top=576)
    report = json.loads((out/'release.json').read_text('utf8'))
    models = report['models']
    assert [row['name'] for row in models]==[f'D{n}' for n in numbers]
    assert len({r['crc'] for m in models for r in m['resources']})==2*len(models)
    library = Path(models[0]['source']['filename']).with_name('dyn_debris.mat')
    mat_hash = study.sha(library)
    package = set()
    rows = []
    inventory = []
    silhouettes = {}
    scenes = {}
    blank = {s:Image.new('RGB',(s,s),(24,31,41)) for s in set(sizes.values())}
    for row in models:
        name = row['name']
        n = int(name[1:])
        folder = out/'models'/name
        model = Path(row['model'])
        sur = Path(row['sur'])
        blend = folder/(name+'.blend')
        assert model==dest/f'dyn_debris_d{n}.3db' and sur==model.with_suffix('.sur')
        assert study.sha(model)==row['sha256'] and study.sha(sur)==row['sur_sha256']
        package.update((model,sur))
        stats = row['stats']
        near,far = stats['near']['triangles'],stats['far']['triangles']
        assert max(stats['xyz'])==row.get('length',50) and near>far
        assert [r['triangles'] for r in row['resources']]==[near,far]
        scene = json.loads((folder/'scene.json').read_text('utf8'))
        assert scene['id']==name and scene['reopened'] and study.sha(blend)==scene['sha256']
        assert study.sha(folder/'geometry.json')==scene['geometry_sha256']==row['geometry_sha256']
        silhouettes[name] = silhouette_check(folder/'geometry.json',row.get('camera'))
        assert study.sha(folder/'sur.json')==scene['sur_mesh_sha256']
        assert scene['triangles']==dict(LOD0=near,LOD1=far,collision=row['collision']['triangles'])
        record = json.loads((folder/'views.json').read_text('utf8'))
        assert record['model']==row['sha256'] and record['material']==mat_hash
        images = {}
        for key,size in sizes.items():
            frame = folder/(key+'.png')
            assert study.sha(frame)==record['frames'][key]
            with Image.open(frame) as image:
                assert image.size==(size,size)
                bounds = ImageChops.difference(image,blank[size]).getbbox()
                assert bounds and min(bounds[:2])>0 and max(bounds[2:])<size,(name,key,bounds)
            images[key] = frame.as_uri()
        if industrial:
            assert study.sha(folder/'beauty.png')==scene['beauty_sha256']
            images.update(pilot.images(folder,['beauty']))
            assert row['length']==(200 if row['family']%2 else 100)
            assert max(stats['xyz'][1:])<=100
            assert scene['gpu']['backend'] in ('OPTIX','CUDA')
            if name in pilot.BUILD:
                original = json.loads((pilot.OUT/name/'geometry.json').read_text('utf8'))
                current = json.loads((folder/'geometry.json').read_text('utf8'))
                for key in ('LOD0','LOD1','source','center','scale'):
                    assert original[key]==current[key],(name,key)
        scenes[name] = scene
        start = n-(n-numbers.start)%6
        art = concepts/f'D{start}-D{start+5}.png'
        assert art.is_file()
        pos = f'{(n-start)%3*50}% {(n-start)//3*100}%'
        mat = row['source']['material']
        group = row['family'] if industrial else family(n)+1
        rows.append(dict(name=name,title=row['title'],images=images,art=art.as_uri(),pos=pos,
                         path=str(blend),url=blend.as_uri(),family=group,stats=stats,mat=mat,
                         model=str(model),modelUrl=model.as_uri(),sur=str(sur),surUrl=sur.as_uri()))
        inventory.append([name,group if industrial else 'ABCD'[group-1],row['title'],*stats['xyz'],stats['radius'],
                          near,far,row['collision']['hulls'],row['collision']['triangles'],mat,
                          model,sur,blend,row['sha256'],row['sur_sha256'],scene['sha256']])
    assert len(package)==2*len(models) and set(dest.iterdir())==package
    (out/'silhouettes.json').write_text(json.dumps(silhouettes,indent=2),encoding='utf8')
    with (out/'inventory.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream,delimiter=';')
        writer.writerow(['ID','Серия','Название','X','Y','Z','R','LOD0','LOD1','Объёмы SUR','Грани SUR',
                         'Материал','3DB','SUR','Blender','SHA256 3DB','SHA256 SUR','SHA256 Blender'])
        writer.writerows(inventory)
    overview(models,out,'beauty' if industrial else 'study')
    template = Path(__file__).with_name('debris_studies_gallery.html').read_text('utf8')
    if industrial:
        rows[0]['families'] = ['Все 60','Валы','Ступицы','Развилки','Углы рам','Мосты',
                               'Маховики','Магистрали','Кожухи','Верфь','Шлюзовые рамы']
        rows[0]['reference'] = dict(name='Труба',title='dyn_debris_1',stats=dict(xyz=[106.4,106,220.7]),
                                    images=pilot.images(pilot.OUT/'pipe',pilot.COMMON))
        template = template.replace('пробная серия 01','D145–D204').replace('ПРОБА 01','СЕРИЯ 03 · D145–D204')
        template = template.replace('Максимальный габарит 50 м · поле камеры 67 м',
                                    'Сверху — труба и шесть моделей группы в общем масштабе · 252 м')
        template = template.replace('aspect-ratio:1.5;background-size','aspect-ratio:1;background-size')
        checks = sum(len(v) for m in models for v in m['collision']['probes'].values())
        summary = dict(offline=True,salt=report['salt'],native_files=len(package),traces=checks,
                       material_sha256=mat_hash,scenes=scenes)
        (out/'validation.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    else:
        template = template.replace('пробная серия 01','D97–D144').replace('ПРОБА 01','D97–D144')
        template = template.replace('поле камеры 67 м','поле камеры 74 м')
    html = template.replace('__MODELS__',json.dumps(rows,ensure_ascii=False))
    (out/'index.html').write_text(html,encoding='utf8')
    print('Checked',len(rows),'scenes,',len(package),'native files and',len(rows)*len(rows[0]['images']),'views')


if __name__=='__main__':
    main()
