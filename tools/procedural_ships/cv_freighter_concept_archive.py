"""Archive exact built-in imagegen calls and a local review gallery; no game writes."""
import argparse
import hashlib
import html
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image

from pi_freighter_concept_archive import ROOT, copy_checked, sha, write


def archive(round_name, record=None, family='star'):
    assert re.fullmatch(r'round_[0-9]{2}', round_name)
    assert family in ('star', 'bird')
    series = 'bird_freighter' if family == 'bird' else 'freighter'
    folder = ROOT / 'out/ship_design/cv_family' / series / 'concepts' / round_name
    storage = ROOT / 'out/ship_design/prompt_archive/cv_family' / series / round_name
    doc = ROOT / 'docs/ru/ship_design/prompt_archive' / f'cv_{series}_{round_name}.json'
    data = json.loads((folder / 'prompts.json').read_text(encoding='utf8'))
    selected_references = data.get('selected_references', {})
    reference_labels = {'normal': 'ОБЫЧНАЯ ВЕРСИЯ', 'pirate': 'ПИРАТСКАЯ ВЕРСИЯ'}
    for role, concept_id in selected_references.items():
        assert role in reference_labels
        assert any(r['id'] == concept_id and r['status'] == 'generated'
                   and not r.get('disposition', '').startswith('superseded')
                   for r in data['generations'])
    if record:
        concept_id, original = record
        row = next(r for r in data['generations'] if r['id'] == concept_id)
        assert row['status'] == 'prepared', 'Preserve prior art; create another entry for a correction.'
        original = Path(original).resolve()
        assert original.is_file() and original.suffix.lower() == '.png'
        row.update(status='generated', output=dict(original_path=original.as_posix(),
                   workspace_path=(folder / f'{concept_id}.png').as_posix()))
    refs = {}
    for ref in data['references']:
        saved = copy_checked(Path(ref['path']), storage / 'references' / f"{ref['order']:02d}_{Path(ref['path']).name}")
        refs[ref['path']] = dict(ref, archive=saved)
    review_file = folder / 'review.json'
    review = json.loads(review_file.read_text(encoding='utf8')) if review_file.exists() else None
    entries, cards, thumbs = [], [], []
    verified = set()

    def link(path, label=None):
        path = Path(path).resolve()
        return f'<a href="{path.as_uri()}">{html.escape(label or str(path))}</a>'

    for row in data['generations']:
        if row['status'] != 'generated':
            continue
        output = row['output']
        path = Path(output['workspace_path'])
        assert path.parent.resolve() == folder.resolve()
        saved = copy_checked(Path(output['original_path']), path)
        permanent = copy_checked(path, storage / 'outputs' / path.name)
        with Image.open(path) as im:
            size = list(im.size)
            im.verify()
        output.update(sha256=saved['sha256'], size=size, archive=permanent)
        ordered = [dict(refs[p], order=i+1) for i,p in enumerate(row['request']['referenced_image_paths'])]
        if review:
            row['review'] = review.get('variants', {}).get(row['id'], {})
        entry = dict(row, ordered_archived_references=ordered)
        entries.append(entry)
        write(folder / f"{row['id']}.json", entry)
        verified.add(permanent['path'])
        verified.update(r['archive']['path'] for r in ordered)
        if row.get('disposition', '').startswith('superseded'):
            continue
        ident = html.escape(row['id'])
        title = html.escape(row['title'])
        if row['id'] == data.get('preferred_id'):
            title += ' · ФАВОРИТ ПОЛЬЗОВАТЕЛЯ'
        for role, concept_id in selected_references.items():
            if row['id'] == concept_id:
                title += ' · ОРИЕНТИР: ' + reference_labels[role]
        cards.append(f'<article id="{ident}"><h2>{ident} — {title}</h2>'
                     f'<p>{html.escape(row["idea"])}</p><a href="{path.as_uri()}">'
                     f'<img loading="lazy" src="{path.as_uri()}" alt="{ident}: {title}"></a>'
                     '<p class="path">'+link(path)+'</p>'
                     f'<p class="motion">Идея движения: {html.escape(row["motion"])}</p></article>')
        thumbs.append(f'<a class="thumb" href="#{ident}"><img src="{path.as_uri()}" alt="{ident}">'
                      f'<strong>{ident}</strong><span>{title}</span></a>')
    write(folder / 'prompts.json', data)
    history = dict(data, generations=entries,
                   status=data.get('archive_status', 'Awaiting user review; no concept selected'))
    write(doc, history)
    write(storage / 'manifest.json', history)
    stamp = hashlib.sha256(json.dumps(history, ensure_ascii=False, sort_keys=True).encode('utf8')).hexdigest()[:12]
    snapshot = storage / 'history' / f'snapshot_{len(entries):02d}_{stamp}.json'
    if not snapshot.exists():
        write(snapshot, history)
    if review:
        write(storage / 'visual_review.json', review)
    page = '''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>
body{max-width:1600px;margin:auto;padding:28px;background:#1c252a;color:#edf0e7;font:17px/1.55 system-ui}
a{color:#d6c382}h1{line-height:1.15}h2{margin:0 0 12px}p{max-width:1100px}img{width:100%;height:auto;display:block}
.overview{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:28px 0}
.thumb{background:#2a353b;padding:12px;border-radius:7px;text-decoration:none}.thumb img{aspect-ratio:3/2;object-fit:contain}
.thumb strong,.thumb span{display:block}.thumb strong{margin-top:8px}article{background:#28343a;padding:20px;margin:24px 0;border-radius:8px;scroll-margin-top:16px}
.path{font:13px/1.5 monospace;overflow-wrap:anywhere}.motion{color:#b9c4c4;font-size:15px}
</style><h1>__TITLE__</h1>
<p>__INTRO__</p>
<p>На каждом листе — корабль целиком спереди и сзади в 3/4, профиль и вид сверху. __PREFERENCE__
Это ИИ-концепты: точность кабины, согласование проекций и ход механизмов требуют проверки при моделировании.</p>
__OVERVIEW____CARDS__<p>Встроенный image_gen; точные запросы и сохранённые референсы:</p>__LINKS__</html>'''
    gallery = data.get('gallery', {})
    title = gallery.get('title', 'Гражданский грузовик — CF01–CF05')
    intro = gallery.get('intro', 'Пять компоновок CSV; точные запросы и история сохранены.')
    page = page.replace('__TITLE__', html.escape(title)).replace('__INTRO__', html.escape(intro))
    preference = ('Предпочтительный вариант пользователя: '+data['preferred_id']+'.'
                  if data.get('preferred_id') else 'Выбора пока нет.')
    if selected_references:
        preference = 'Выбранные ориентиры: ' + '; '.join(
            concept_id + ' — ' + reference_labels[role].lower()
            for role, concept_id in selected_references.items()) + '.'
    page = page.replace('__PREFERENCE__', html.escape(preference))
    page = page.replace('__OVERVIEW__', '<nav class="overview">'+''.join(thumbs)+'</nav>')
    page = page.replace('__CARDS__', ''.join(cards)).replace('__LINKS__', ''.join(
        '<p class="path">'+link(p)+'</p>' for p in [folder/'README.md',folder/'prompts.json',doc]))
    (folder/'index.html').write_text(page, encoding='utf8')
    urls = re.findall(r'(?:href|src)="(file:[^"]+)"', page)
    assert all(Path(unquote(urlparse(url).path).lstrip('/')).exists() for url in urls)
    for row in entries:
        for item in [row['output']['archive']]+[ref['archive'] for ref in row['ordered_archived_references']]:
            assert sha(Path(item['path'])) == item['sha256']
    write(folder/'validation.json',dict(expected_images=data['expected_count'],generated_images=len(cards),
        total_generated_including_history=len(entries),archive_assets_verified=len(verified),gallery_links_checked=len(urls),
        selected=bool(selected_references),selected_references=selected_references,
        selection_scope=data.get('selection_scope'),preferred_id=data.get('preferred_id'),
        model_authored=False,installed=False))
    print(json.dumps(dict(gallery=str(folder/'index.html'),prompt_archive=str(doc),
                         generated_images=len(entries),verified_assets=len(verified))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('round', default='round_01', nargs='?')
    parser.add_argument('--record', nargs=2, metavar=('ID','ORIGINAL_PNG'))
    parser.add_argument('--family', choices=['star','bird'], default='star')
    args = parser.parse_args()
    archive(args.round, args.record, args.family)
