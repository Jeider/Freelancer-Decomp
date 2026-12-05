"""Local DT16 review page: actual Blender renders and three cargo poses."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'out/ship_design/depot_terminal/prototypes/dt16_01'


def main():
    report=json.loads((OUT/'validation.json').read_text('utf8'))
    assert report['reopened'] and report['visual_aabb_intersections_with_hull']==0
    images=[('front_clay','Общий вид — форма'),('rear_clay','Снизу и сзади'),
        ('side_clay','Профиль'),('top_clay','План — две тройки на каждом борту'),
        ('front_native_materials','Черновые родные материалы'),('lower_native','Нижний модуль outpost — точная сетка и UV'),
        ('channel_section','Разрез внутренних каналов')]
    for name,_ in images:
        assert (OUT/(name+'.png')).is_file(), name
    cards='\n'.join(f'<figure><a href="{name}.png"><img src="{name}.png" loading="lazy" alt="{label}"></a><figcaption>{label}</figcaption></figure>' for name,label in images)
    html='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>DT16 — размерный прототип 01</title><style>
*{box-sizing:border-box}body{margin:0;background:#171d24;color:#e4e9ec;font:17px/1.5 system-ui,sans-serif}
main{max-width:1320px;margin:auto;padding:30px}h1{font-size:35px;margin-bottom:8px}h2{margin-top:42px}
a{color:#a7d8df}p{max-width:950px;color:#c5cdd2}.tag{color:#b4d2bc}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
figure{margin:0;background:#242d36;border-radius:8px;overflow:hidden}figure img{width:100%;display:block}figcaption{padding:10px 15px}
.hero{width:100%;border-radius:8px}.cargo{max-width:1000px}input{width:100%;margin:16px 0}table{border-collapse:collapse}td{padding:8px 18px;border-bottom:1px solid #3b4650}
@media(max-width:700px){main{padding:14px}.grid{grid-template-columns:1fr}h1{font-size:28px}}
</style><main><div class="tag">4 декабря 2026 · первая рабочая геометрия</div>
<h1>DT16 · контейнерный терминал</h1><p>Размеры и путь груза построены вокруг настоящего pod_rawmats, без изменения его масштаба.
Форма ещё на ревью; новые UV корпуса и башни черновые. Нижний модуль — родная сетка trading_outpost_lod,
передний обод — геометрия depot_lod.</p>
<p><a href="depot_terminal_dt16.blend">Открыть Blender</a> · <a href="../../concepts/round_09/DT16.png">Выбранный арт DT16</a> · <a href="README.md">Журнал этапа</a></p>
<a href="front_clay.png"><img class="hero" src="front_clay.png" alt="Объёмный макет DT16"></a>
<table><tr><td>Контейнер</td><td>30,068 × 9,959 × 9,959 м · масштаб 1:1</td></tr>
<tr><td>Места</td><td>6 приёмных + 6 выдающих · по 3+3</td></tr>
<tr><td>Корпус</td><td>178,14 × 123,75 × 20 м · пробная компоновка</td></tr>
<tr><td>Передача груза</td><td>18 м вниз, затем 32,12 м внутрь; выдача в обратном порядке</td></tr>
<tr><td>Нижний узел</td><td>1012 исходных треугольников и родные UV; только равномерный масштаб</td></tr></table>
<h2>Проверка движения</h2><p>Ползунок показывает три состояния из Blender. В самом файле движение непрерывное:
кадры 1–181. Контейнеры остаются отдельными объектами. Станция неподвижна.</p>
<div class="cargo"><input id="phase" type="range" min="0" max="2" step="1" value="0" aria-label="Этап передачи груза">
<p id="caption">Приём: груз над ячейками. Выдача: груз внутри корпуса.</p><img class="hero" id="cargo" src="cargo_1.png" alt="Состояние контейнеров"></div>
<p>Путь свободен от пересечений с основным корпусом. Но в конечном внутреннем положении груз ещё виден
через ячейку с некоторых ракурсов: исчезновение объекта пока не включено. Полное скрытие требует дальнейшего решения.</p>
<h2>Ракурсы и разрез</h2><div class="grid">'''+cards+'''</div>
<p>Это офлайн-прототип. CMP/SUR/LOD и игровая система 6+6 ещё не экспортированы; файлы игры не менялись.</p>
<script>const frames=[1,61,181];const captions=['Приём: груз над ячейками. Выдача: груз внутри корпуса.','Оба борта: контейнеры опущены в колодцы.','Приём: груз внутри корпуса. Выдача: груз поднят к ячейкам.'];
document.getElementById('phase').oninput=e=>{const n=Number(e.target.value);document.getElementById('cargo').src='cargo_'+frames[n]+'.png';document.getElementById('caption').textContent=captions[n];};</script></main></html>'''
    (OUT/'index.html').write_text(html,encoding='utf8')
    print(OUT/'index.html')


if __name__=='__main__':
    main()
