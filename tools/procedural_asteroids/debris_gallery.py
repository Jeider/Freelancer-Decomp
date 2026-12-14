"""Build the local debris contact catalogue from the audited inventory and native views."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path

from debris_views import PRIMARY, PREVIEWS, OUT

NOTES = {
    'dyn_debris_1': 'A · Вал с разорванными ободами',
    'dyn_debris_2': 'B · Открытый барабан на опоре',
    'dyn_debris_3': 'C · Согнутая секция с разрывом',
    'dyn_debris_4': 'D · Многоярусная рама',
    'debris_large01': 'Дальний план · обшивка',
    'debris_large02': 'Дальний план · излом листа',
    'debris_large03': 'Дальний план · панель с фермой',
    'debris_box_2025': 'Добыча · основа D и 29 ящиков',
}
IDEAS = {
    'br_debris_eng': 'Раструб с обрывом крепления',
    'depot_debris02': 'Сектор ворот с толстой кромкой',
    'space_tanks_2dmg': 'Остаток подвески с торцом бака',
    'br_debris_hull03': 'Разошедшиеся слои обшивки',
    'debris_engine_g': 'Кольцо и смещённая ось',
    'debris_frame_h': 'Две массы на перемычке',
    'space_tankl4_dmg': 'Остаток магистрали с баками',
    'utility_dmga': 'Торец грузового модуля',
}
TOPICS = ['В полях', 'Образцы для новых форм', 'Обломки и фрагменты', 'Добыча и контейнеры',
          'Корабли и станции', 'Декорации и конструкции', 'Совпадения с основными моделями']


def link(path):
    path = Path(path)
    return f'<a class="path" href="{path.as_uri()}">{escape(str(path))}</a>'


def group(row, same):
    path = Path(row['path'])
    name = path.stem
    if name in PRIMARY:
        return (0, PRIMARY.index(name))
    if name in IDEAS:
        return (1, list(IDEAS).index(name))
    if any(n in PRIMARY for n in same):
        return (6, name)
    if 'box' in name or 'pod_' in name or name == 'mining_debris':
        return (3, name)
    if 'asteroids' in row['path'] or name.startswith(('space_module_', 'utility_', 'dyson_debris')):
        return (2, name)
    if name.startswith(('batch_', 'bd_', 'tlr_')):
        return (5, name)
    return (4, name)


def picture(path, title):
    assert path.is_file(), path
    url = path.as_uri()
    return f'<a href="{url}" title="{escape(str(path))}"><img loading="lazy" src="{url}" alt="{escape(title)}"></a>'


def card(row, same, scaled):
    path = Path(row['path'])
    name = path.stem
    tags = ['all']
    if name in PRIMARY:
        tags.append('main')
    if name in IDEAS:
        tags.append('ideas')
    if row['effects']:
        tags.append('fx')
    if row['placements']:
        tags.append('placed')
    if not row['records']:
        tags.append('loose')
    if same or scaled:
        tags.append('similar')
    caption = NOTES.get(name) or IDEAS.get(name)
    count = sum(row['placements'].values())
    if not caption:
        if count:
            caption = f'Размещений в системах · {count}'
        elif row['effects']:
            caption = 'Фрагмент из описания взрыва'
        elif row['records']:
            caption = 'Есть в определениях'
        else:
            caption = 'Файл без найденной записи'
    level = '1' if name == 'debris_box_lod' else '0'
    dimensions = row.get('level1_dimensions', row['dimensions'])
    size = ' × '.join(f'{v:g}' for v in (round(x, 1) for x in dimensions))
    triangles = ' / '.join(str(n) for n in row['lods'].values())
    sur = 'SUR рядом' if row['sur'] else 'Без соседнего SUR'
    image = PREVIEWS / (path.name + '.png')
    if name == 'debris_box_lod':
        image = PREVIEWS / (path.name + '.lod1.png')
        caption = 'Показан LOD1 · на LOD0 служебная грань'
    detail = [link(path), f'<p>LOD · {triangles} треуг.<br>{sur}</p>']
    if row['sur']:
        collision = row['collision']
        detail.append(link(collision['path']))
        detail.append(f"<p>SUR · частей {collision['parts']}, оболочек {collision['hulls']}, граней {collision['faces']}</p>")
    if row['uses']:
        detail.append('<b>В системах и полях</b><p>' + '<br>'.join(f'{key} × {n}' for key,n in row['uses'].items()) + '</p>')
    if row['placements']:
        detail.append('<p>' + ' · '.join(f'{s} × {n}' for s,n in sorted(row['placements'].items())) + '</p>')
    if same:
        detail.append('<b>Та же сетка LOD0</b><p>' + ', '.join(same) + '</p>')
    if scaled:
        detail.append('<b>Сходится после приведения к одному размеру</b><p>' + ', '.join(scaled) + '</p>')
    if row['records']:
        detail.append('<b>Архетипы и Simple</b><p>' + '<br>'.join(escape(r['nickname']) for r in row['records']) + '</p>')
    if row['effects']:
        detail.append('<b>Ссылки из Explosion</b><p>' + '<br>'.join(row['effects']) + '</p>')
    if name.startswith(('debris_engine_', 'debris_frame_')):
        detail.append('<p>Для превью взята библиотека ast_debris2.mat по записи Simple. У din_debris указана другая MAT.</p>')
    detail.append('<b>Материалы превью</b>')
    for lib in sorted({m['library'] for m in row['materials'] if m['library']}):
        detail.append(link(lib))
    detail.append('<p>' + '<br>'.join(escape(m['name'] or m['id']) + ' • ' + escape(m['texture'] or 'без текстуры')
                                      for m in row['materials']) + '</p>')
    detail.append('<b>Превью</b>' + link(image))
    if name in PRIMARY:
        second = PREVIEWS / (path.name + '.shape.png')
        detail.extend(['<p>Обратная сторона без текстур</p>', picture(second, name), link(second)])
    return f'''<article data-tags="{' '.join(tags)}">
      {picture(image, name)}
      <div class="info"><h3>{escape(path.name)}</h3><div class="cap">{escape(caption)}</div>
      <p class="meta">{size} м<br>{row['lods'][level]} треуг. LOD{level} · {sur}</p>
      <details><summary>Сетка, материалы и пути</summary>{''.join(detail)}</details></div>
    </article>'''


def main():
    report = json.loads((OUT / 'inventory.json').read_text(encoding='utf-8'))
    visible = [m for m in report['models'] if m['lods']]
    assert len({Path(m['path']).name for m in visible}) == len(visible)
    sets = defaultdict(list)
    for m in visible:
        sets[m['shape_mm']].append(Path(m['path']).stem)
        sets[m['shape_scaled']].append(Path(m['path']).stem)
    groups = defaultdict(list)
    for m in visible:
        key = Path(m['path']).stem
        same = [n for n in sets[m['shape_mm']] if n != key]
        scaled = [n for n in sets[m['shape_scaled']] if n != key and n not in same]
        topic, position = group(m, same)
        groups[topic].append((position, card(m, same, scaled)))
    content = []
    for index, title in enumerate(TOPICS):
        cards = ''.join(c for _, c in sorted(groups[index]))
        content.append(f'<section><h2>{title}</h2><div class="grid">{cards}</div></section>')
    page = Path(__file__).with_name('debris_gallery.html').read_text(encoding='utf-8')
    page = page.replace('@CARDS@', '\n'.join(content)).replace('@TOTAL@', str(len(visible)))
    page = page.replace('@SHEET@', link(OUT / 'overview.png')).replace('@JSON@', link(OUT / 'inventory.json'))
    (OUT / 'index.html').write_text(page, encoding='utf-8')
    print([len(groups[n]) for n in range(len(TOPICS))], len(visible))


if __name__ == '__main__':
    main()
