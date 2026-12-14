"""Comparison sheet and local review gallery for the first four debris studies."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from debris_studies import OUT, TOPIC, sha

MODELS = {
    'D122': ('Смещённый полуобод', 'D121-D126', '50% 0%'),
    'D130': ('Вдавленная опора', 'D127-D132', '0% 100%'),
    'D136': ('Излом с внутренним ребром', 'D133-D138', '0% 100%'),
    'D139': ('Сложившийся пролёт', 'D139-D144', '0% 0%'),
}


def sheet(report, view, size, path):
    gap = 4
    height = size + 72
    page = Image.new('RGB',(size*2+gap,height*2+gap),'#364250')
    draw = ImageDraw.Draw(page)
    title = ImageFont.truetype('segoeuib.ttf',23 if size>600 else 19)
    code = ImageFont.truetype('consola.ttf',22 if size>600 else 19)
    for i,(name,model) in enumerate(MODELS.items()):
        x,y = i%2*(size+gap), i//2*(height+gap)
        row = report[name]
        count = row['stats']['far' if view=='distance' else 'near']['triangles']
        draw.rectangle((x,y,x+size-1,y+71),fill='#101720')
        draw.text((x+22,y+35),name,font=code,anchor='lm',fill='#7cdecb')
        draw.text((x+102,y+34),model[0],font=title,anchor='lm',fill='#e8f0f8')
        draw.text((x+size-22,y+35),f'{count} тр.',font=title,anchor='rm',fill='#b7c8db')
        with Image.open(OUT/name/(view+'.png')) as frame:
            page.paste(frame.resize((size,size),Image.Resampling.LANCZOS),(x,y+72))
    page.save(path)


def main():
    report = json.loads((OUT/'validation.json').read_text('utf8'))
    rows = []
    for name,(title,art,pos) in MODELS.items():
        row = report[name]
        path = Path(row['blend'])
        assert sha(path)==row['scene']['sha256']
        sheet_path = TOPIC/'concepts/series_02'/(art+'.png')
        assert sheet_path.is_file()
        images = {}
        for view,digest in row['render_sha256'].items():
            image = OUT/name/(view+'.png')
            assert sha(image)==digest
            images[view] = image.as_uri()
        rows.append(dict(name=name,title=title,images=images,art=sheet_path.as_uri(),pos=pos,
                         path=str(path),url=path.as_uri(),stats=row['stats'],mat=row['source']['material']))
    sheet(report,'study',720,OUT/'compare.png')
    for view in ('reverse','distance','clay'):
        sheet(report,view,525,OUT/(view+'_sheet.png'))
    template = Path(__file__).with_suffix('.html').read_text('utf8')
    html = template.replace('__MODELS__',json.dumps(rows,ensure_ascii=False))
    (OUT/'index.html').write_text(html,encoding='utf8')


if __name__=='__main__':
    main()
