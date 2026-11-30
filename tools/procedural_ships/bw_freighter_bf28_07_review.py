"""Local art/before/after gallery for the BF28/07 shape review."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/ship_design/bw_family/freighter/prototypes/bf28_07'
ART = '../../analysis/bf28_volume_04'


def main():
    rows = []
    for key, source, title in [
        ('front_quarter', 'front', 'Передний 3/4'),
        ('rear_quarter', 'rear_quarter', 'Задний 3/4'),
        ('side', 'side', 'Профиль: низ под кабиной и двигатели'),
        ('top', 'top', 'Верх: стреловидные крылья с широкими скосами'),
        ('rear', 'rear', 'Корма: плечи двигателей и пустые сопла'),
    ]:
        rows.append(f'''<section><h2>{title}</h2>
<figure class="art"><img src="{ART}/{source}_source.png"><figcaption>Выбранный BF28</figcaption></figure>
<div class="pair"><figure><img src="../bf28_06/{key}.png"><figcaption>/06 — до</figcaption></figure>
<figure><img src="{key}.png"><figcaption>/07 — после, та же камера</figcaption></figure></div></section>''')
    for key, title, description in [
        ('cabin_belly', 'Дно под кабиной', 'Более глубокий нижний скос и объёмный киль с корнем внутри корпуса.'),
        ('wing_volume', 'Толщина крыла', 'Корень, верхние скосы, узкая законцовка и переход к опоре двигателя.'),
        ('small_engine', 'Малый двигатель', 'Гранёные плечи, пояса оболочки и глубокое устье без решётки.'),
        ('main_engine', 'Главное сопло', 'Широкий кожух, воротник и более узкая наклонная оболочка сопла.'),
        ('underside', 'Вся нижняя сторона', 'Один общий объём. У крыльев есть полный низ; дополнительные вырезы не добавлены.'),
    ]:
        rows.append(f'<section><h2>{title}</h2><p>{description}</p><figure><img src="{key}.png"></figure></section>')
    page = '''<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BF28/07 — дно, крылья и двигатели</title><style>
body{max-width:1600px;margin:26px auto;padding:0 24px;background:#242b33;color:#e5e9ee;font:17px/1.5 system-ui}
h1{font-size:30px}h2{font-size:23px}p{max-width:1100px;color:#c1cbd5}a{color:#f2c479}
section{border-top:1px solid #48515c;margin-top:30px;padding-top:12px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
figure{margin:0;background:#454d57}figure.art{max-width:1000px;margin:0 auto 16px}img{width:100%;height:auto;display:block}
figcaption{padding:7px 12px}code{overflow-wrap:anywhere;font-size:14px}.note{border-left:3px solid #d5b06e;padding-left:16px}
@media(max-width:850px){.pair{grid-template-columns:1fr}}
</style><h1>BF28/07 — дно под кабиной, крылья и двигатели</h1>
<p>/06 оставлена основой. Нижняя часть носа получила глубину и скосы, крылья — толстый корень и тонкие края.
Пересобраны плечи двигателей и переходы к соплам, внутренние решётки удалены.</p>
<p class="note">Верхняя боковина и высота горба сохранены. Крышка по-прежнему отложена.
Это серая проверка формы без новых декоративных вырезов.</p>
<p><a href="bw_pir_freighter_bf28.blend">Открыть Blender</a> · <a href="README.md">Описание этапа и проверок</a></p>
'''+''.join(rows)+f'<p><code>{OUT / "bw_pir_freighter_bf28.blend"}</code></p></html>'
    (OUT / 'index.html').write_text(page, encoding='utf8')
    print(OUT / 'index.html')


if __name__ == '__main__':
    main()
