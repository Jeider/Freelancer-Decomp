"""Preserve exact built-in imagegen calls for the blood Titan fighter family."""
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image

from pi_freighter_concept_archive import ROOT, copy_checked, sha, write


def main(round_name, record=None):
    assert re.fullmatch(r'round_[0-9]{2}', round_name)
    folder = ROOT / 'out/ship_design/pi_family/blood/concepts' / round_name
    archive = ROOT / 'out/ship_design/prompt_archive/pi_family/blood' / round_name
    doc = ROOT / 'docs/ru/ship_design/prompt_archive' / f'pi_blood_family_{round_name}.json'
    data = json.loads((folder / 'prompts.json').read_text(encoding='utf8'))
    if record:
        concept_id, source = record
        assert re.fullmatch(r'BT[0-9]{2}', concept_id)
        row = next(x for x in data['generations'] if x['id'] == concept_id)
        assert row['status'] == 'prepared', 'Create another entry instead of overwriting a prior image.'
        source = Path(source).resolve()
        assert source.is_file() and source.suffix.lower() == '.png'
        row['output'] = dict(original_path=source.as_posix(), workspace_path=(folder / f'{concept_id}.png').as_posix())
        row['status'] = 'generated'
    refs = []
    for ref in data['references']:
        saved = copy_checked(Path(ref['path']), archive / 'references' / f"{ref['order']:02d}_{Path(ref['path']).name}")
        refs.append(dict(ref, archive=saved))
    by_path = {x['path']: x for x in refs}
    review_path = folder / 'review.json'
    review = json.loads(review_path.read_text(encoding='utf8')) if review_path.exists() else None
    entries, cards, overview_cards = [], [], []
    for row in data['generations']:
        if row['status'] != 'generated':
            continue
        output = row['output']
        path = Path(output['workspace_path'])
        assert path.parent.resolve() == folder.resolve()
        saved = copy_checked(Path(output['original_path']), path)
        permanent = copy_checked(path, archive / 'outputs' / path.name)
        with Image.open(path) as im:
            size = list(im.size)
            im.verify()
        output.update(sha256=saved['sha256'], size=size, archive=permanent)
        if review:
            row['review'] = dict(review['common'], **review['variants'].get(row['id'], {}), scope=review['scope'])
        ordered = [dict(by_path[p], order=i + 1) for i, p in enumerate(row['request']['referenced_image_paths'])]
        entries.append(dict(row, ordered_archived_references=ordered))
        if not row.get('disposition', '').startswith('superseded'):
            subject_label = html.escape(', '.join(data.get('subjects', ['fighter', 'elite', 'elite2'])))
            cards.append(f'<article id="{row["id"]}"><h2>{row["id"]} — {html.escape(row["title"])}</h2>'
                         f'<a href="{path.as_uri()}"><img loading="lazy" src="{path.as_uri()}" alt="{row["id"]}: {subject_label}"></a>'
                         f'<p class="path"><a href="{path.as_uri()}">{html.escape(str(path))}</a></p></article>')
            overview_cards.append(f'<a class="overview-card" href="{(folder / "index.html").as_uri()}#{row["id"]}">'
                                  f'<img loading="lazy" src="{path.as_uri()}" alt="{row["id"]}">'
                                  f'<strong>{row["id"]}</strong> {html.escape(row["title"])}</a>')
    write(folder / 'prompts.json', data)
    history = dict(data, generations=entries, schema_version=1, status='Awaiting user review; no fighter concept selected')
    write(doc, history)
    write(archive / 'manifest.json', history)
    snapshot = archive / 'history' / f'snapshot_{len(entries):02d}.json'
    if not snapshot.exists():
        write(snapshot, history)
    if review:
        write(archive / 'visual_review.json', review)
    page = '''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Кровавые Титаны — два семейных направления</title><style>body{max-width:1800px;margin:auto;padding:28px;background:#20252b;color:#ece8df;font:17px/1.6 system-ui}a{color:#c2dce5}img{width:100%;height:auto;display:block}article{padding:20px;margin:24px 0;background:#2a3037;border-radius:8px}.path{font:13px/1.5 monospace;overflow-wrap:anywhere}</style>
<h1>Кровавые Титаны — два семейных направления</h1>
<p>Две пробные концепции всей линейки: fighter, elite, elite2. Каждый корабль показан целиком спереди и сзади в 3/4 и сверху, в раскрытой полётной позе.</p>
<p>BT03 — ступенчатые плечи и строгие кили. BT04 — ломаное крыло и смещённые кормовые посадки двигателей. Это уточнения BT01/BT02: возврат родной кабины и пропущенного верхнего киля elite2. Предыдущие листы сохранены в истории. Классы различаются конструкцией и толщиной объёмов.</p>
<p>TF38 предварительно выбран отдельно как грузовик. Его скосы, углубления и панели связывают семейство; длинный грузовой корпус и четыре малых плавника не становятся обязательными для истребителей.</p>
<p>Это ИИ-арты. Совпадение родного меша кабины, согласование проекций и полный ход анимаций проверяются при моделировании. Новый истребительный вариант пока не выбран.</p>__CARDS__
<p>Встроенный image_gen; точные промпты, параметры и референсы:</p>__LINKS__</html>'''
    if data.get('gallery'):
        gallery = data['gallery']
        page = re.sub(r'<title>.*?</title>', '<title>' + html.escape(gallery['title']) + '</title>', page)
        heading = (f'<h1>{html.escape(gallery["title"])}</h1>'
                   f'<p>{html.escape(gallery["intro"])}</p>'
                   f'<p>{html.escape(gallery["details"])}</p>'
                   '<p>ИИ-концепты для выбора формы. Точное сохранение исходной кабины, '
                   'согласование проекций и механика проверяются при моделировании. Нового выбора нет.</p>')
        page = re.sub(r'<h1>.*?__CARDS__', heading + '__CARDS__', page, flags=re.S)
    overview = ''
    if data['expected_count'] > 4:
        page = page.replace('</style>', '.overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:16px;margin:24px 0}.overview-card{display:block;padding:10px;background:#2a3037;text-decoration:none;font-size:14px;border-radius:8px}.overview-card strong{display:block;margin-top:8px}.overview-card img{aspect-ratio:3/2;object-fit:contain}article{scroll-margin-top:20px}</style>')
        overview = (f'<p>Готово листов: {len(cards)} из {data["expected_count"]}. Нажмите номер или миниатюру, чтобы перейти к большому листу.</p>'
                    '<nav class="overview" aria-label="Обзор вариантов">' + ''.join(overview_cards) + '</nav>')
    page = page.replace('__CARDS__', overview + ''.join(cards)).replace('__LINKS__', ''.join(
        f'<p class="path"><a href="{p.as_uri()}">{html.escape(str(p))}</a></p>'
        for p in [folder / 'prompts.json', doc, folder / 'README.md']))
    (folder / 'index.html').write_text(page, encoding='utf8')
    urls = re.findall(r'(?:href|src)="(file:[^"]+)"', page)
    assert all(Path(unquote(urlparse(url).path).lstrip('/')).exists() for url in urls)
    verified = set()
    for row in entries:
        for item in [row['output']['archive']] + [x['archive'] for x in row['ordered_archived_references']]:
            assert sha(Path(item['path'])) == item['sha256']
            verified.add(item['path'])
    write(folder / 'validation.json', dict(generated_images=len(cards), expected_images=data['expected_count'],
        total_generated_including_history=len(entries), superseded_historical_images=len(entries)-len(cards),
        permanent_assets_verified=len(verified), gallery_links_checked=len(urls), selected=False,
        model_authored=False, installed=False))
    print(json.dumps(dict(gallery=str(folder / 'index.html'), prompt_archive=str(doc),
                          generated_images=len(entries), verified_assets=len(verified))))


if __name__ == '__main__':
    record = (sys.argv[3], sys.argv[4]) if len(sys.argv) == 5 and sys.argv[2] == '--record' else None
    main(sys.argv[1] if len(sys.argv) > 1 else 'round_01', record)
