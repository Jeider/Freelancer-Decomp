"""Verify the saved DT16/04 review artifacts and build their local gallery."""
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_04'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    blend=OUT/'depot_terminal_dt16_panels.blend'
    assert sha(blend)==report['blend_sha256']
    assert report['reopened'] and report['packed_textures']
    assert report['vertical_station_intersections']==0
    assert report['hull_nonmanifold_edges']==0
    assert report['uv_metric']['max_anisotropy']<1.015
    assert report['station_triangles']<=report['triangle_limit']
    for source in list(report['geometry_sources'].values())+list(report['reference_sources'].values()):
        assert sha(Path(source['path']))==source['sha256'],source['path']
    previous=OUT.parent/'dt16_03/depot_terminal_dt16_convex.blend'
    assert sha(previous)=='a36c66c7d0c8135bb1252f42af0c5416e169e8ee0f76fc73acbd829c380f6fbb'
    views=[('roof_detail','Крупные блоки крыши и квадратный масштаб UV'),
           ('well_detail','Колодцы: одна плиточная поверхность, без накладных стенок'),
           ('side_detail','Борт: простые повторяющиеся родные пояса'),
           ('rear_native','Задний круглый узел на торце корпуса'),
           ('top_native','Раскладка материалов и выступов сверху'),
           ('belly_native','Днище: крупные панели и уступы'),
           ('belly_detail','Нижние выступы крупно'),
           ('belly_clay','Днище без текстур: настоящая геометрия')]
    cards='\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Терминал · DT16 / 04</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#edf1f3;font:17px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:28px}h1{font-size:36px;margin:8px 0}h2{font-size:24px}
p{max-width:1100px;color:#c5cdd2}a{color:#abd7de}.hero{width:100%;display:block;border-radius:6px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}figure{margin:0;background:#252e37;border-radius:6px;overflow:hidden}
figure img{display:block;width:100%}figcaption{padding:10px 15px}.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:15px 0}
button{font:inherit;background:#34434e;color:#eef6fa;border:1px solid #718590;padding:8px 15px;border-radius:4px;cursor:pointer}
.stat{background:#252e37;padding:12px 18px;border-radius:4px}.muted{color:#99abb7;font-size:15px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="muted">4 декабря 2026 · рабочая версия для ревью</div>
<h1>Терминал · DT16 / 04</h1>
<p>Крупные выступы со скосами на крыше и днище, простой бортовой пояс по образцу outpost,
плиточные колодцы и второй круглый узел. Родные светлые, голубые, серые и оливковые материалы.
Крышки выступов сохраняют пропорции выбранных участков текстуры; развёртка скатов следует их длине.</p>
<div class="tools"><span class="stat">7 900 треугольников</span><span class="stat">Резерв до 32 412</span>
<span class="stat">12 мест · контейнер 1:1</span></div>
<p>После удаления лишних облицовок итоговая сетка стала легче. Размер выступов увеличен:
основные корпуса шириной около 20–27 м, высотой 1,8–5,5 м. Число полигонов не является целью.</p>
<div class="tools"><a href="depot_terminal_dt16_panels.blend">Редактируемый Blender</a> · <a href="README.md">Журнал</a> ·
<a href="validation.json">Проверки</a> · <button id="surface">Показать без текстур</button></div>
<a id="hero-link" href="front_native.png"><img id="hero" class="hero" src="front_native.png" alt="Терминал DT16/04"></a>
<h2>Крупные планы</h2><div class="grid">'''+cards+'''</div>
<p>492 положения опускания контейнеров проверены без пересечений. Новые поля UV: максимальная
разница масштаба по осям около 0,14%. Нижний модуль сохраняет сетку и UV настоящего outpost.
Численные проверки не заменяют художественную оценку; новая версия пока не принята пользователем.</p>
<p class="muted">Рабочие исходники и опыт сохранены. CMP/SUR/LOD, настоящая анимация и установка на этом этапе не выполнялись.
Материалы в игре не менялись. Финальный архив не создавался.</p>
<script>let clay=false;document.getElementById('surface').onclick=()=>{clay=!clay;const f=clay?'front_clay.png':'front_native.png';document.getElementById('hero').src=f;document.getElementById('hero-link').href=f;document.getElementById('surface').textContent=clay?'Показать текстуры':'Показать без текстур';};</script>
</main></html>'''
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for name,value in attrs:
                if name in ('href','src'):assert (OUT/value).is_file(),value
    Links().feed(html)
    assert (OUT/'front_clay.png').is_file()
    (OUT/'index.html').write_text(html,encoding='utf8')
    manifest={'blend_sha256':sha(blend),'previous_blend_unchanged':sha(previous),
        'verified_native_sources':True,'renders':{path.name:sha(path) for path in OUT.glob('*.png')},
        'review':'Textured overall/front/rear/side/wells/roof/belly and clay geometry inspected offline.'}
    (OUT/'review_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(OUT/'index.html')


if __name__=='__main__':
    main()
