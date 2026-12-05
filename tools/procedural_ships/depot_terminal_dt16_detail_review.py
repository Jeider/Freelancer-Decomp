"""Review the actual native-textured DT16 revision 02 Blender renders."""
import hashlib
import json
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/depot_terminal/prototypes/dt16_02'


def main():
    report = json.loads((OUT/'validation.json').read_text('utf8'))
    assert report['reopened'] and report['vertical_station_intersections'] == 0
    assert hashlib.sha256((OUT/'depot_terminal_dt16_detail.blend').read_bytes()).hexdigest() == report['blend_sha256']
    views = [('front_detail','Передний фасад: скулы, кромки, технические ниши'),
             ('front_detail_clay','Тот же фасад без текстур'),
             ('tower_detail','Башня: шейка, пояс, наклонные рёбра и панели'),
             ('rear_native','Корма и днище'),
             ('top_native','План: 6 + 6 контейнерных мест'),
             ('side_native','Боковой вид')]
    cards = '\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in views)
    html = '''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Контейнерный терминал · DT16 / 02</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#e5e9ec;font:17px/1.5 system-ui,sans-serif}
main{max-width:1450px;margin:auto;padding:28px}h1{font-size:36px;margin:8px 0}h2{font-size:23px;margin-top:35px}
p{max-width:1050px;color:#c5cdd2}a{color:#abd7de}.hero{width:100%;display:block;border-radius:6px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}figure{margin:0;background:#252e37;border-radius:6px;overflow:hidden}
figure img{display:block;width:100%}figcaption{padding:10px 15px}.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:15px 0}
button{font:inherit;background:#34434e;color:#eef6fa;border:1px solid #718590;padding:8px 15px;border-radius:4px;cursor:pointer}
.stat{background:#252e37;padding:12px 18px;border-radius:4px}.muted{color:#99abb7;font-size:15px}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="muted">4 декабря 2026 · геометрия для ревью</div>
<h1>Контейнерный терминал · DT16 / 02</h1>
<p>Новая детализация по формам настоящих depot_lod и trading_outpost_lod: длинные скосы,
оформленные технические ниши, ступенчатые родные панели и глубокие кромки. Внутреннее оборудование
передано оригинальными текстурами. Нижний модуль сохраняет сетку и UV outpost.</p>
<div class="tools"><span class="stat">10 788 треугольников · outpost: 5 402</span>
<span class="stat">12 мест · контейнер 1:1</span><span class="stat">Ядро 35 м</span></div>
<div class="tools"><a href="depot_terminal_dt16_detail.blend">Blender-файл</a> · <a href="README.md">Журнал работы</a> ·
<button id="surface">Показать без текстур</button></div>
<a id="hero-link" href="front_native.png"><img id="hero" class="hero" src="front_native.png" alt="Новый терминал целиком"></a>
<p>Прямоугольные места расширены до 31,67 × 10,96 м. Реальный контейнер остаётся 30,07 × 9,96 × 9,96 м.
Колодцы закрыты дном и стенками. По согласованной игровой условности груз опускается и затем входит в стенку;
внутреннего тоннеля и реальной анимации механизма нет. Контейнеры на иллюстрации — отдельные статические образцы масштаба.</p>
<h2>Форма крупно и с других сторон</h2><div class="grid">'''+cards+'''</div>
<h2>Исходные модели</h2><p>Оригиналы задают стилистику; выбранный DT16 задаёт общую компоновку.</p>
<div class="grid"><figure><a href="../../references/user_core_cut_end.png"><img src="../../references/user_core_cut_end.png" loading="lazy" alt="Исходная разметка центральной части depot"></a><figcaption>Первоначальная идея: центральный узел depot, скулы с техническими полями</figcaption></figure>
<figure><a href="../../analysis/outpost_six_bays/native_upper_tower.png"><img src="../../analysis/outpost_six_bays/native_upper_tower.png" loading="lazy" alt="Родная башня outpost"></a><figcaption>Гранёные пояса и геометрические панели outpost</figcaption></figure></div>
<p class="muted">Рабочий Blender с упакованными текстурами, восемь групп станции и отдельная коллекция грузов.
Это ещё не игровой комплект: CMP, SUR, LOD и runtime терминала не выпускались. Финальное принятие формы — по ревью.</p>
<script>let clay=false;document.getElementById('surface').onclick=()=>{clay=!clay;const file=clay?'front_clay.png':'front_native.png';document.getElementById('hero').src=file;document.getElementById('hero-link').href=file;document.getElementById('surface').textContent=clay?'Показать родные текстуры':'Показать без текстур';};</script>
</main></html>'''
    class CheckLinks(HTMLParser):
        def handle_starttag(self, tag, attrs):
            for name,value in attrs:
                if name in ('href','src'):
                    assert (OUT/value).is_file(), value
    CheckLinks().feed(html)
    for name in ('front_clay',*[item[0] for item in views]):
        assert (OUT/(name+'.png')).is_file()
    (OUT/'index.html').write_text(html,encoding='utf8')
    print(OUT/'index.html')


if __name__ == '__main__':
    main()
