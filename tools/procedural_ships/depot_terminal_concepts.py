"""Preserve exact built-in concept calls and publish a local terminal gallery."""
import argparse
import hashlib
import html
import json
from pathlib import Path

from PIL import Image

from pi_freighter_concept_archive import ROOT, copy_checked, write


TOPIC = ROOT / 'out/ship_design/depot_terminal'


def archive(record=None, round_name='round_01'):
    assert round_name in ('round_01', 'round_02', 'round_03', 'round_04', 'round_05', 'round_06', 'round_07', 'round_08', 'round_09')
    ROUND = TOPIC / 'concepts' / round_name
    ARCHIVE = ROOT / 'out/ship_design/prompt_archive/depot_terminal' / round_name
    DOC = ROOT / 'docs/ru/ship_design/prompt_archive' / ('depot_terminal_' + round_name + '.json')
    data = json.loads((ROUND / 'prompts.json').read_text(encoding='utf8'))
    title = data.get('title', 'Торговый терминал DT01 / DT02')
    description = data.get('description', 'Горизонтальное ядро depot; два симметричных плоских терминала с открытыми сверху ячейками. Один корабельный док спереди в центре между ними. Различаются верхушка и оформление дока.')
    function_note = data.get('function_note', 'Приём: вниз, затем внутрь. Выдача: из корпуса в ячейку, затем вверх для захвата. Три ячейки на сторону — пробное изображение сценария заказа; вместимость ещё не выбрана.')
    if record:
        ident, original = record
        row = next(r for r in data['generations'] if r['id'] == ident)
        assert row['status'] == 'prepared', 'Preserve prior results; add a correction entry.'
        source = Path(original).resolve()
        assert source.is_file() and source.suffix.lower() == '.png'
        row['status'] = 'generated'
        row['output'] = dict(original_path=source.as_posix(),
                             workspace_path=(ROUND / (ident + '.png')).as_posix())
    references = {}
    for ref in data['references']:
        copied = copy_checked(Path(ref['path']), ARCHIVE / 'references' / (f"{ref['order']:02d}_" + Path(ref['path']).name))
        references[ref['path']] = dict(ref, archive=copied)
    entries = []
    for row in data['generations']:
        if row['status'] != 'generated':
            continue
        output = row['output']
        path = Path(output['workspace_path'])
        assert path.parent == ROUND
        workspace = copy_checked(Path(output['original_path']), path)
        saved = copy_checked(path, ARCHIVE / 'outputs' / path.name)
        with Image.open(path) as im:
            size = list(im.size)
            im.verify()
        output.update(sha256=workspace['sha256'], size=size, archive=saved)
        entry = dict(row, ordered_archived_references=[dict(references[p], order=i + 1)
                     for i, p in enumerate(row['request']['referenced_image_paths'])])
        entries.append(entry)
        write(ROUND / (row['id'] + '.json'), entry)
    data['status'] = 'generated_awaiting_review' if len(entries) == data['expected_count'] else 'generation_in_progress'
    if data.get('review_status'):
        data['status'] = data['review_status']
    write(ROUND / 'prompts.json', data)
    history = dict(data, generations=entries)
    write(DOC, history)
    write(ARCHIVE / 'manifest.json', history)
    stamp = hashlib.sha256(json.dumps(history, ensure_ascii=False, sort_keys=True).encode('utf8')).hexdigest()[:12]
    snapshot = ARCHIVE / 'history' / (f'snapshot_{len(entries):02d}_' + stamp + '.json')
    if not snapshot.exists():
        write(snapshot, history)
    prompt_md = DOC.with_suffix('.md')
    decision = data.get('user_decision', {}).get('summary',
        'Пользователь задал схему; художественный выбор между результатами ещё не сделан.')
    lines = ['# ' + title + ': точные промпты', '',
             data['date'] + '. Встроенный image_gen.imagegen. Успешных записанных вызовов: ' + str(len(entries)) + '.',
             decision,
             'Переданы только prompt, referenced_image_paths и transparent_background=false.',
             'Размер, seed, quality и число внутренних проходов инструментом не задавались.', '',
             '## Реестр изображений', '',
             'Фактический порядок входов приведён отдельно для каждого вызова.', '']
    for ref in data['references']:
        path = Path(ref['path'])
        archived = references[ref['path']]['archive']
        lines += [f'{ref["order"]}. [{path}]({path.as_posix()}) — {ref["role"]}',
                  f'   SHA256: `{archived["sha256"]}`.']
    for row in entries:
        output = row['output']
        lines += ['', f'## {row["id"]} — {row["title"]}', '', row['idea'], '',
                  f'Исходный результат: `{output["original_path"]}`.',
                  f'Рабочая копия: [{output["workspace_path"]}]({output["workspace_path"]}).',
                  f'SHA256: `{output["sha256"]}`; PNG {output["size"][0]} × {output["size"][1]}.', '',
                  '### Точный переданный prompt', '', '```text', row['request']['prompt'], '```', '',
                  '### Фактический порядок referenced_image_paths', '', '```json',
                  json.dumps(row['request']['referenced_image_paths'], ensure_ascii=False, indent=2),
                  '```', '', '`transparent_background`: `false`.']
        if row.get('review'):
            lines += ['', '### Проверка результата', '', row['review']]
    prompt_md.write_text('\n'.join(lines) + '\n', encoding='utf8')
    page = ['<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            '<title>' + html.escape(title) + '</title><style>body{max-width:1450px;margin:auto;padding:28px;background:#1b242c;color:#e5e9ec;font:17px/1.6 system-ui}a{color:#b6d2d7}img{width:100%;height:auto}article{padding:20px;margin:26px 0;background:#28333c;border-radius:8px}.path{font:13px/1.5 monospace;overflow-wrap:anywhere}</style>',
            '<h1>' + html.escape(title) + '</h1>',
            '<p>' + html.escape(description) + '</p>',
            '<p>' + html.escape(function_note) + '</p>']
    if data.get('user_decision'):
        page.append('<p><strong>' + html.escape(decision) + '</strong></p>')
    selected_id = data.get('user_decision', {}).get('id')
    for row in sorted(entries, key=lambda item: (bool(item.get('superseded_by')), item['id'] != selected_id, item.get('corrects', item['id']))):
        path = Path(row['output']['workspace_path'])
        if row.get('superseded_by'):
            page.append('<details><summary>История: ' + html.escape(row['id']) +
                        ', исправлен в ' + html.escape(row['superseded_by']) + '</summary>')
        page.extend([f'<article id="{row["id"]}"><h2>{row["id"]} — {html.escape(row["title"])}</h2>',
                     '<p>' + html.escape(row['idea']) + '</p>',
                     f'<a href="{path.as_uri()}"><img src="{path.as_uri()}" alt="{row["id"]}"></a>',
                     f'<p class="path">{html.escape(str(path))}</p>'])
        if row.get('review'):
            page.append('<p>' + html.escape(row['review']) + '</p>')
        page.append('</article>')
        if row.get('superseded_by'):
            page.append('</details>')
    page.append('<p>История ИИ-концептов; актуальный статус указан выше. Согласованность проекций и механика не подтверждены моделью.</p>')
    brief = TOPIC / ('DESIGN_BRIEF.md' if round_name == 'round_01' else 'CURRENT_DESIGN.md')
    for path in (brief, ROUND / 'README.md', prompt_md, DOC):
        page.append(f'<p class="path"><a href="{path.as_uri()}">{html.escape(str(path))}</a></p>')
    page.append('</html>')
    (ROUND / 'index.html').write_text('\n'.join(page), encoding='utf8')
    print(json.dumps(dict(generated=len(entries), gallery=str(ROUND / 'index.html'), archive=str(DOC))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', nargs=2, metavar=('ID', 'ORIGINAL_PNG'))
    parser.add_argument('--round', default='round_01', choices=['round_01','round_02','round_03','round_04','round_05','round_06','round_07','round_08','round_09'])
    args = parser.parse_args()
    archive(args.record, args.round)
