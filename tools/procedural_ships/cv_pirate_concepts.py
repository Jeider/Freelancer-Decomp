"""Save working Eagle concepts, exact prompts and a review gallery; no game writes."""
import argparse
import hashlib
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
TOPIC = ROOT / 'out/ship_design/cv_family/pir/bird'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def md_link(path):
    return f'[{path}]({path.as_posix()})'


def main(round_name):
    assert re.fullmatch(r'round_[0-9]{2}', round_name)
    FOLDER = TOPIC / 'concepts' / round_name
    DOC = ROOT / 'docs/ru/ship_design/prompt_archive' / f'cv_pir_bird_{round_name}.md'
    data = json.loads((FOLDER / 'prompts.json').read_text(encoding='utf8'))
    source_models = data.get('source_models', [
        dict(label='Eagle', path=data['source_model'], sha256=data['source_sha256'])])
    for source in source_models:
        assert sha(Path(source['path'])) == source['sha256']
    if data.get('parent_art'):
        assert sha(Path(data['parent_art'])) == data['parent_sha256']
    title = data.get('title', 'Eagle EP01 / EP02: точные запросы и поправка бокового вида')
    intro = data.get('intro', 'Обычные материалы Civilian, различия в корпусе, крыльях и корме.')
    gallery_note = data.get('gallery_note', 'На каждом листе весь корабль в четырёх видах, в полётном положении. Выбора пока нет. Точная геометрия стекла и ход механизмов проверяются при моделировании.')
    failed_generations = data.get('failed_generations', [])
    actual_calls = len(data['generations']) + len(failed_generations)
    lines = ['# ' + title, '',
             data['date'] + '. Встроенный image_gen.imagegen. Число фактических вызовов: ' + str(actual_calls) + '.',
             intro, '',
             'Обычные текстуры Civilian; меняется конструкция. Пиратский рескин и новая шероховатость не создавались.',
             gallery_note,
             'Исходные PNG сохранены без редактирования кодом.',
             'Seed, quality и размер не задавались параметрами; transparent_background=false. Размер листа задан словами в промпте.', '',
             'Журнал этапа: ' + md_link(FOLDER / 'README.md'), '']
    for source in source_models:
        lines += ['Источник ' + source['label'] + ': ' + md_link(Path(source['path'])),
                  'SHA256: `' + source['sha256'] + '`.', '']
    cards = []
    overview = []
    for row in data['generations']:
        output = row['output']
        original = Path(output['original_path'])
        target = FOLDER / (row['id'] + '.png')
        if target.exists():
            assert sha(target) == sha(original), target
        else:
            shutil.copy2(original, target)
        with Image.open(target) as im:
            size = list(im.size)
            im.verify()
        output.update(workspace_path=target.as_posix(), sha256=sha(target), size=size)
        row['status'] = 'generated'
        ordered = []
        for order, value in enumerate(row['request']['referenced_image_paths'], 1):
            ref = Path(value)
            ordered.append(dict(order=order, path=ref.as_posix(), sha256=sha(ref)))
        row['ordered_references'] = ordered
        (FOLDER / (row['id'] + '.json')).write_text(
            json.dumps(row, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        lines += ['## ' + row['id'] + ' — ' + row['title'], '', row['idea'], '',
                  'Статус: ' + row.get('user_note', row.get('disposition', 'ожидает выбора пользователя')) + '.', '',
                  'Результат: ' + md_link(target), 'Оригинал: ' + md_link(original),
                  'SHA256: `' + output['sha256'] + '`; размер: ' + str(size) + '.', '',
                  'Наблюдения: ' + row['review'], '', 'Референсы в фактическом порядке:', '']
        for ref in ordered:
            lines.append(str(ref['order']) + '. ' + md_link(Path(ref['path'])) + ' — `' + ref['sha256'] + '`.')
        lines += ['', 'Фактические аргументы вызова:', '', '```json',
                  json.dumps(row['request'], ensure_ascii=False, indent=2), '```', '',
                  'Точный текст prompt:', '', '```text', row['request']['prompt'], '```', '']
        if row.get('disposition', '').startswith('superseded'):
            continue
        display_id = row.get('display_id', row['id'])
        card_id = html.escape(display_id)
        note = '<p>' + html.escape(row['user_note']) + '</p>' if row.get('user_note') else ''
        overview.append('<a href="#' + card_id + '"><img loading="lazy" src="' + target.as_uri()
                        + '" alt="' + card_id + '"><strong>' + card_id + '</strong> — '
                        + html.escape(row['title']) + '</a>')
        back_link = '<p><a href="#overview">К обзору</a></p>' if data['expected_count'] >= 5 else ''
        cards.append('<article id="' + card_id + '"><h2>' + html.escape(display_id + ' — ' + row['title']) + '</h2>'
                     '<p>' + html.escape(row['idea']) + '</p>' + note + '<a href="' + target.as_uri() + '"><img loading="lazy" src="' + target.as_uri() + '" alt="' + row['id'] + '"></a>'
                     '<p class="path"><a href="' + target.as_uri() + '">' + html.escape(str(target)) + '</a></p>'
                     '<p>Идея движения: ' + html.escape(row['motion']) + '</p>' + back_link + '</article>')
    for failed in failed_generations:
        lines += ['## Неудачный вызов ' + failed['id'], '', failed['error'], '',
                  'Изображение не получено. Точные исходные аргументы:', '',
                  '```json', json.dumps(failed['request'], ensure_ascii=False, indent=2), '```', '',
                  'Точный текст prompt:', '', '```text', failed['request']['prompt'], '```', '']
    assert len(cards) == data['expected_count']
    data['status'] = data.get('review_status', 'awaiting_user_review')
    (FOLDER / 'prompts.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text('\n'.join(lines) + '\n', encoding='utf8')
    DOC.with_suffix('.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    overview_html = '<nav class="overview" id="overview">' + ''.join(overview) + '</nav>' if len(cards) >= 5 else ''
    page = ['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>' + html.escape(title) + '</title><style>body{max-width:1550px;margin:auto;padding:28px;background:#1c252a;color:#edf0e7;font:17px/1.6 system-ui}a{color:#d6c382}img{width:100%;height:auto}article{padding:20px;margin:28px 0;background:#28343a}.path{font:13px monospace;overflow-wrap:anywhere}.overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:24px 0}.overview a{padding:10px;background:#28343a;text-decoration:none}.overview img{display:block;aspect-ratio:3/2;object-fit:contain;margin-bottom:8px}article{scroll-margin-top:16px}</style>',
            '<h1>' + html.escape(title) + '</h1>',
            '<p>' + html.escape(intro) + '</p>',
            '<p>' + html.escape(gallery_note) + '</p>', overview_html, *cards]
    for path in [FOLDER / 'README.md', DOC, FOLDER / 'prompts.json']:
        page.append('<p class="path"><a href="' + path.as_uri() + '">' + html.escape(str(path)) + '</a></p>')
    page.append('</html>')
    content = '\n'.join(page)
    (FOLDER / 'index.html').write_text(content, encoding='utf8')
    urls = re.findall(r'(?:href|src)="(file:[^"]+)"', content)
    assert all(Path(unquote(urlparse(u).path).lstrip('/')).exists() for u in urls)
    report = dict(actual_calls=actual_calls, failed_calls=len(failed_generations),
                  generated_images=len(data['generations']), current_designs=len(cards), original_images_unchanged=True,
                  exact_requests_saved=True, gallery_links_checked=len(urls),
                  source_sha256=data['source_sha256'], source_models_checked=source_models,
                  parent_art_checked=bool(data.get('parent_art')), selected=data.get('selected', False),
                  exact_cockpit_geometry_checked=False, animation_checked=False,
                  new_model_authored=False, installed=False, global_archive_run=False)
    (FOLDER / 'validation.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    print(json.dumps(dict(gallery=str(FOLDER / 'index.html'), prompts=str(DOC), **report)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('round', nargs='?', default='round_01')
    main(parser.parse_args().round)
