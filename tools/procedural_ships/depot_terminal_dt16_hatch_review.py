"""Verify the DT16/06 working source and make its local review gallery."""
import hashlib
import json
import shutil
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_06'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    blend=OUT/'depot_terminal_dt16_hatch.blend'
    assert sha(blend)==report['blend_sha256']
    previous=Path(report['source'])
    assert sha(previous)==report['previous_blend_sha256']
    donor=report['gas_miner_source']
    assert sha(Path(donor['path']))==donor['sha256']
    assert report['reopened'] and report['packed_textures']
    assert report['vertical_station_intersections']==0
    assert report['hull_nonmanifold_edges']==0
    assert report['uv_metric']['max_anisotropy']<1.015
    assert report['station_triangles']<=report['triangle_limit']
    assert report['hatch']['native_uv_unchanged']
    assert report['controls_unchanged'] and not report['tower']['cargo_moved']
    assert report['tower']['rotation_degrees']==180
    assert sha(OUT/'cargo_places.json')==sha(previous.parent/'cargo_places.json')
    references={}
    for source,name in [('6pteDZ','user_gas_miner_hatch'),('sLDZca','user_tower_placement')]:
        path=Path(f'C:/Users/Freel/AppData/Local/Temp/codex-clipboard-{source}.png')
        saved=TOPIC/'analysis/gas_miner_hatch'/f'{name}.png'
        if path.is_file() and not saved.is_file():shutil.copyfile(path,saved)
        assert saved.is_file()
        references[name]=sha(saved)
    views=[('top_layout','Башня сзади, передний край снизу на этом виде'),
        ('side_layout','Боковой вид: перед слева, башня справа'),
        ('tower_detail','Разворот башни и обычные станционные панели'),
        ('front_hatch','Закрытый технологический люк по gas_miner'),
        ('hatch_oblique','Родные вентиляционные полосы и UV'),
        ('hatch_clay','Посадка кольца без текстур'),
        ('rear_native','Обратный торец')]
    cards='\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Терминал · DT16 / 06</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#edf1f3;font:17px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:28px}h1{font-size:36px}p{max-width:1100px;color:#c5cdd2}a{color:#abd7de}
.hero{width:100%;display:block}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
figure{margin:0;background:#252e37}figure img{display:block;width:100%}figcaption{padding:10px 15px}
.files{overflow-wrap:anywhere}.muted{color:#99abb7;font-size:15px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="muted">4 декабря 2026 · рабочая модель для ревью</div>
<h1>Терминал · DT16 / 06</h1>
<p>Башня перенесена к противоположному краю и развёрнута на 180°. На её стенках
теперь обычная станционная обшивка. Круглые узлы получили вентиляционный обод
и закрытые створки gas_miner с сохранённой родной развёрткой.</p>
<p>9 195 треугольников · 12 мест · контейнеры и колодцы на прежних местах</p>
<p class="files"><a href="depot_terminal_dt16_hatch.blend">D:\\work\\Freelancer-Decomp\\out\\ship_design\\depot_terminal\\prototypes\\dt16_06\\depot_terminal_dt16_hatch.blend</a></p>
<p><a href="README.md">Журнал изменений и проверок</a> · <a href="validation.json">Численные проверки</a> ·
<a href="../../analysis/gas_miner_hatch/user_tower_placement.png">Схема размещения</a> ·
<a href="../../analysis/gas_miner_hatch/user_gas_miner_hatch.png">Пример люка</a></p>
<a href="front_native.png"><img class="hero" src="front_native.png" alt="Общий вид DT16/06"></a>
<h2>Компоновка и детали</h2><div class="grid">'''+cards+'''</div>
<p>492 положения опускания контейнеров без пересечений. Нижний модуль сохраняет
родную сетку и UV outpost. Сохранённый Blender переоткрыт, текстуры упакованы.</p>
<p class="muted">Офлайн-прототип. Новые правки ожидают художественного ревью.
Финальный архив и игровой экспорт не выполнялись.</p></main></html>'''
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for name,value in attrs:
                if name in ('href','src'):assert (OUT/value).is_file(),value
    Links().feed(html)
    (OUT/'index.html').write_text(html,encoding='utf8')
    manifest={'blend_sha256':sha(blend),'previous_blend_unchanged':sha(previous),
        'gas_miner_sha256':donor['sha256'],'user_references':references,
        'renders':{path.name:sha(path) for path in OUT.glob('*.png')},
        'review':'Textured front/rear, tower, top/side layout and hatch clay inspected; awaiting user artistic acceptance.'}
    (OUT/'review_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(OUT/'index.html')


if __name__=='__main__':main()
