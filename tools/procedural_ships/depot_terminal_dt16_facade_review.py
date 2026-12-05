"""Check the DT16/05 working files and publish their local review gallery."""
import hashlib
import json
import shutil
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TOPIC=ROOT/'out/ship_design/depot_terminal'
OUT=TOPIC/'prototypes/dt16_05'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    blend=OUT/'depot_terminal_dt16_facade.blend'
    assert sha(blend)==report['blend_sha256']
    assert report['reopened'] and report['packed_textures']
    assert report['vertical_station_intersections']==0
    assert report['hull_nonmanifold_edges']==0
    assert report['uv_metric']['max_anisotropy']<1.015
    assert report['station_triangles']<=report['triangle_limit']
    for source in list(report['geometry_sources'].values())+list(report['reference_sources'].values()):
        assert sha(Path(source['path']))==source['sha256'],source['path']
    previous=OUT.parent/'dt16_04/depot_terminal_dt16_panels.blend'
    assert sha(previous)==report['previous_blend_sha256']
    scheme=Path('C:/Users/Freel/AppData/Local/Temp/codex-clipboard-bS2WH8.png')
    saved=TOPIC/'analysis/facade_mast/user_facade_scheme.png'
    if scheme.is_file() and not saved.is_file():shutil.copyfile(scheme,saved)
    assert saved.is_file()
    views=[('front_scheme','Передняя панель по схеме'),
        ('front_clay','Форма без текстур'),
        ('front_detail','Утопленные поля и широкие рёбра'),
        ('front_detail_clay','Глубина и соединение рёбер'),
        ('circle_detail','Цельная крышка в круглом гнезде'),
        ('mast_detail','Антенна по smallstation'),
        ('rear_native','Задний торец'),
        ('top_native','Крыша и контейнерные колодцы'),
        ('belly_native','Днище и исходный нижний модуль')]
    cards='\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Терминал · DT16 / 05</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#edf1f3;font:17px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:28px}h1{font-size:36px}p{max-width:1100px;color:#c5cdd2}a{color:#abd7de}
.hero{width:100%;display:block}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
figure{margin:0;background:#252e37}figure img{display:block;width:100%}figcaption{padding:10px 15px}
.files{overflow-wrap:anywhere}.muted{color:#99abb7;font-size:15px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="muted">4 декабря 2026 · рабочая модель для ревью</div>
<h1>Терминал · DT16 / 05</h1>
<p>Сплошной внешний обод, большие технические поля и разветвлённые рёбра по схеме.
Оконные корпуса утоплены за рамой. Центр кольца пересобран в одну закрытую крышку;
башню завершает родная конструкция антенны smallstation.</p>
<p>9 471 треугольник · 12 мест · контейнер 1:1 · глубина полей 4,8 м</p>
<p class="files"><a href="depot_terminal_dt16_facade.blend">D:\\work\\Freelancer-Decomp\\out\\ship_design\\depot_terminal\\prototypes\\dt16_05\\depot_terminal_dt16_facade.blend</a></p>
<p><a href="README.md">Журнал изменений и проверок</a> · <a href="validation.json">Численные проверки</a> ·
<a href="../../analysis/facade_mast/user_facade_scheme.png">Исходная схема пользователя</a></p>
<a href="front_native.png"><img class="hero" src="front_native.png" alt="Общий вид DT16/05"></a>
<h2>Форма и крупные планы</h2><div class="grid">'''+cards+'''</div>
<p>492 положения опускания контейнеров без пересечений. Нижний модуль сохраняет
родную сетку и UV outpost. Сохранённый Blender переоткрыт, текстуры упакованы.</p>
<p class="muted">Офлайн-прототип. Художественное принятие ожидается. Игровые файлы,
общие MAT и Pythonlancer не менялись. Финальный архив не создавался.</p></main></html>'''
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for name,value in attrs:
                if name in ('href','src'):assert (OUT/value).is_file(),value
    Links().feed(html)
    (OUT/'index.html').write_text(html,encoding='utf8')
    manifest={'blend_sha256':sha(blend),'previous_blend_unchanged':sha(previous),
        'verified_native_sources':True,'user_scheme_sha256':sha(saved),
        'renders':{path.name:sha(path) for path in OUT.glob('*.png')},
        'review':'Offline textured front/rear/details/mast/top/belly and clay frame reviewed; awaiting user artistic acceptance.'}
    (OUT/'review_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(OUT/'index.html')


if __name__=='__main__':main()
