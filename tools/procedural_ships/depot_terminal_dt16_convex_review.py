"""Local gallery for the saved and reopened DT16/03 working model."""
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_03'


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    blend=OUT/'depot_terminal_dt16_convex.blend'
    assert hashlib.sha256(blend.read_bytes()).hexdigest()==report['blend_sha256']
    assert report['reopened'] and report['packed_textures']
    assert report['vertical_station_intersections']==0
    assert report['station_triangles']<=report['triangle_limit']
    views=[('tower_detail','Башня: два оконных пояса рубки, боковые этажи, окантовки'),
           ('front_profile','Поперечный выпуклый профиль'),
           ('front_detail','Фасад как торец общей оболочки'),
           ('front_detail_clay','Форма фасада без текстур'),
           ('rear_native','Тот же объём продолжается до кормы'),
           ('top_native','12 колодцев, прорезанных через оболочку'),
           ('side_native','Продольный вид')]
    cards='\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    refs='\n'.join(f'<figure><a href="../../analysis/convex_hull/{name}.png"><img src="../../analysis/convex_hull/{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in [
        ('outpost_body','Реальный trading_outpost: панельная раскладка корпуса'),
        ('large_control','Реальный station_large_a: контрольная башня и оконные пояса'),
        ('large_center','Реальный station_large_a: технические поля и фигурные накладки')])
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Терминал · DT16 / 03</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#e8eef0;font:17px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:28px}h1{font-size:36px;margin:8px 0}h2{font-size:24px}
p{max-width:1100px;color:#c5cdd2}a{color:#abd7de}.hero{width:100%;display:block;border-radius:6px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}figure{margin:0;background:#252e37;border-radius:6px;overflow:hidden}
figure img{display:block;width:100%}figcaption{padding:10px 15px}.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:15px 0}
button{font:inherit;background:#34434e;color:#eef6fa;border:1px solid #718590;padding:8px 15px;border-radius:4px;cursor:pointer}
.stat{background:#252e37;padding:12px 18px;border-radius:4px}.muted{color:#99abb7;font-size:15px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="muted">4 декабря 2026 · рабочая версия для ревью</div>
<h1>Терминал · DT16 / 03</h1>
<p>Выпуклая оболочка проходит от круглого фасада до заднего торца.
Контейнерные колодцы прорезаны через её скаты; кромки повторяют профиль корпуса.
Панельные поля используют родные атласы и оттенки outpost.
Башня получила окна по образцу контрольного узла большой станции.</p>
<div class="tools"><span class="stat">'''+f'{report["station_triangles"]:,}'.replace(',',' ')+''' треугольника</span>
<span class="stat">Лимит 21 608</span><span class="stat">6 + 6 мест · груз 1:1</span></div>
<div class="tools"><a href="depot_terminal_dt16_convex.blend">Blender-файл</a> · <a href="README.md">Журнал</a> ·
<button id="surface">Показать без текстур</button></div>
<a id="hero-link" href="front_native.png"><img id="hero" class="hero" src="front_native.png" alt="Выпуклый корпус терминала"></a>
<p>Без внутренних транспортных тоннелей и настоящих анимаций. Контейнер опускается до дна,
затем по игровой условности входит в стенку и исчезает. На изображениях — статические образцы масштаба.</p>
<h2>Ракурсы и детали</h2><div class="grid">'''+cards+'''</div>
<h2>Изученные исходные модели</h2><div class="grid">'''+refs+'''</div>
<p class="muted">Редактируемая сцена с упакованными текстурами. Нижний узел сохраняет исходные сетку и UV outpost.
Это этап формы и UV; CMP/SUR/LOD, игровая интеграция и финальный архив не выполнялись.</p>
<script>let clay=false;document.getElementById('surface').onclick=()=>{clay=!clay;const f=clay?'front_clay.png':'front_native.png';document.getElementById('hero').src=f;document.getElementById('hero-link').href=f;document.getElementById('surface').textContent=clay?'Показать текстуры':'Показать без текстур';};</script>
</main></html>'''
    class Links(HTMLParser):
        def handle_starttag(self,tag,attrs):
            for name,value in attrs:
                if name in ('href','src'):assert (OUT/value).is_file(),value
    Links().feed(html)
    assert (OUT/'front_clay.png').is_file()
    (OUT/'index.html').write_text(html,encoding='utf8')
    print(OUT/'index.html')


if __name__=='__main__':
    main()
