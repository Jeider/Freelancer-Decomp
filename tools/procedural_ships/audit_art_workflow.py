"""Audit working concept rounds and named recipes without rewriting any source or gallery."""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
from statistics import median
from urllib.parse import unquote, urlsplit

from PIL import Image


ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'out/ship_design'
DOC = ROOT / 'docs/ru/ship_design/prompt_archive'
FAMILIES = {
    'cv_family/pir/bird': 'cv_pir_bird',
    'cv_family/freighter': 'cv_freighter',
    'cv_family/bird_freighter': 'cv_bird_freighter',
    'pi_family/freighter': 'pi_family_freighter',
    'pi_family/blood': 'pi_blood_family',
    'depot_terminal': 'depot_terminal',
}
# The older packs describe design proposals, including proposals never generated.
LEGACY = {
    'rh_fighter': 'rh_fighter_F14',
    'rh_freighter': 'rh_freighter_Q13',
    'li_elite': 'li_elite_L66',
    'bw_family': 'bw_family_B04',
    'bw_family/freighter': 'bw_freighter_BF28',
    'bh_family/freighter': 'bh_freighter_BHF20',
    'bh_family/pirate': 'bh_pirate_BHP13',
}


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


@lru_cache(maxsize=None)
def digest(path):
    if not path.is_file():
        return None
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


class Gallery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = []
        self.cards = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            self.ids.append(values['id'])
        if tag == 'article':
            self.cards += 1
        for key in ('href', 'src'):
            if values.get(key):
                self.links.append(values[key])


def check_gallery(path, issues):
    page = Gallery()
    if not path.is_file():
        issues.append('Missing gallery')
        return 0, 0
    page.feed(path.read_text(encoding='utf-8-sig'))
    if len(set(page.ids)) != len(page.ids):
        issues.append('Duplicate HTML id')
    for link in page.links:
        url = urlsplit(link)
        if url.scheme not in ('file', ''):
            continue
        target = path
        if url.path:
            name = unquote(url.path)
            target = Path(name.lstrip('/')) if url.scheme else path.parent / name
        if not target.is_file():
            issues.append('Missing link ' + link)
        elif url.fragment and target == path and unquote(url.fragment) not in page.ids:
            issues.append('Missing anchor ' + link)
    return page.cards, len(page.links)


def audit_round(folder, prefix, artifacts):
    data = read(folder / 'prompts.json')
    doc = DOC / f'{prefix}_{folder.name}.json'
    saved = read(doc) if doc.is_file() else {}
    records = {row['id']: row for row in saved.get('generations', [])}
    markdown = doc.with_suffix('.md')
    md_text = markdown.read_text(encoding='utf-8-sig') if markdown.is_file() else ''
    issues = []
    counts = Counter(rounds=1, recorded_failures=len(data.get('failed_generations', [])))
    models = data.get('source_models', [])
    if not models and data.get('source_model') and data.get('source_sha256'):
        models = [dict(path=data['source_model'], sha256=data['source_sha256'])]
    source_checks = [dict(path=m['path'], recorded=m['sha256'], current=digest(Path(m['path'])))
                     for m in models]
    if data.get('parent_art') and digest(Path(data['parent_art'])) != data.get('parent_sha256'):
        issues.append('Parent image missing or different')
    rows = data['generations']
    if len(records) != len(rows) or set(records) != {row['id'] for row in rows}:
        issues.append('ID set or count differs between working and documentation records')
    cards, links = check_gallery(folder / 'index.html', issues)
    counts['gallery_links'] = links
    counts['gallery_cards'] = cards
    lengths = []
    cache_inputs = []
    primary_inputs = Counter()
    for row in rows:
        ident = row['id']
        if row.get('status') != 'generated':
            issues.append(ident + ' has no generated status')
            continue
        counts['success_rows'] += 1
        if row.get('superseded_by') or row.get('disposition', '').startswith('superseded'):
            counts['superseded'] += 1
        request = row['request']
        if sorted(request) == ['prompt', 'referenced_image_paths', 'transparent_background']:
            counts['three_request_fields'] += 1
        prompt = request['prompt']
        lengths.append(len(prompt))
        receipt = records.get(ident, {})
        if not prompt.strip() or request != receipt.get('request'):
            issues.append(ident + ' request mismatch')
        if prompt in md_text:
            counts['exact_prompt_in_companion_md'] += 1
        output = row['output']
        path = Path(output['workspace_path'])
        key = digest(path)
        if not key or key != output['sha256'] or key != receipt.get('output', {}).get('sha256'):
            issues.append(ident + ' output hash missing or different')
        else:
            counts['verified_outputs'] += 1
            artifacts[key].append(ident)
            try:
                with Image.open(path) as image:
                    if image.format != 'PNG' or list(image.size) != output.get('size'):
                        issues.append(ident + ' format or dimensions differ')
                    image.verify()
            except (ValueError, SyntaxError, OSError) as exc:
                issues.append(ident + ' PNG ' + str(exc))
        origin = Path(output['original_path'])
        if not origin.is_file():
            counts['origin_unavailable'] += 1
        elif digest(origin) != key:
            issues.append(ident + ' original differs')
        if output.get('archive'):
            counts['output_copy_declared'] += 1
        ordered = receipt.get('ordered_references', receipt.get('ordered_archived_references', []))
        refs = request.get('referenced_image_paths', [])
        if refs:
            primary_inputs[Path(refs[0]).name] += 1
        if [item['path'] for item in ordered] != refs or not refs:
            issues.append(ident + ' input list differs or is missing')
        for n, item in enumerate(ordered, 1):
            counts['input_occurrences'] += 1
            ref = Path(item['path'])
            expected = item.get('sha256') or item.get('archive', {}).get('sha256')
            if item.get('order') != n:
                issues.append(ident + ' input order ' + str(n))
            if not expected or digest(ref) != expected:
                issues.append(ident + ' changed or unavailable input ' + str(ref))
            if '/generated_images/' in ref.as_posix().lower():
                cache_inputs.append((ident, n, expected))
        if row.get('review'):
            counts['review_field'] += 1
    counts['cache_input_occurrences'] = len(cache_inputs)
    counts['design_slots'] = data.get('design_count', data.get('expected_count', cards))
    expected_cards = len(rows) if prefix == 'depot_terminal' else counts['design_slots']
    if cards != expected_cards:
        issues.append(f'Gallery has {cards} cards, expected {expected_cards}')
    if data.get('selected_ids'):
        ids = data['selected_ids']
        selected = [r['id'] for r in rows if r.get('selected')]
        if ids != selected or ids != saved.get('selected_ids') or not data.get('selected'):
            issues.append('Selected set differs')
    return dict(path=folder.as_posix(), counts=dict(counts), issues=issues,
                median_prompt_chars=median(lengths) if lengths else 0,
                primary_inputs=dict(primary_inputs), source_checks=source_checks,
                status=data.get('status'), cache_inputs=cache_inputs)


def selected_recipe(topic, name):
    folder = ART / topic
    selection = read(folder / 'selection.json')
    recipe = read(DOC / 'selected' / (name + '.json'))
    image = folder / selection['art']
    pack = read(image.parent / 'prompts.json')
    ident = selection['concept_id']
    row = next(item for item in pack['variants'] if item['id'] == ident)
    notes = []
    image_hash = digest(image)
    if not image_hash or image_hash != selection['art_sha256'] or image_hash != recipe['selected_output']['sha256']:
        notes.append('Selection hash differs')
    if recipe['prompt'] != row['prompt']:
        notes.append('Recipe differs from variant prompt')
    if hashlib.sha256(recipe['prompt'].encode('utf8')).hexdigest() != recipe['prompt_sha256']:
        notes.append('Recipe prompt hash differs')
    for item in recipe['references']:
        if digest(Path(item['original_path'])) != item['sha256']:
            notes.append('Working reference differs ' + item['original_path'])
    extra = {}
    for entry in [selection.get('rear_view'), selection.get('view_supplement'), *selection.get('alternative_concepts', [])]:
        if entry and 'art' in entry:
            key = digest(folder / entry['art'])
            extra[entry['concept_id']] = bool(key and key == entry.get('art_sha256'))
    log = image.parent / 'generation_results.json'
    history = read(log) if log.is_file() else []
    calls = history.get('calls', []) if isinstance(history, dict) else history
    steps = []
    for call in calls:
        if call.get('id') == ident:
            steps.append(dict(kind=call.get('kind', call.get('generation_mode')),
                              prompt_file=call.get('prompt_file', call.get('final_prompt_file')),
                              output=call.get('output', call.get('destination'))))
    model = selection.get('source_model')
    source = None
    if model and selection.get('source_sha256'):
        source = dict(path=model, recorded=selection['source_sha256'], current=digest(Path(model)))
    return dict(id=ident, selected_image=image.as_posix(), sha256=image_hash, issues=notes,
                supplemental_image_matches=extra, recorded_steps=steps, source_check=source)


def prompt_comparison(topic, round_name, skip=()):
    data = read(ART / topic / 'concepts' / round_name / 'prompts.json')
    rows = data.get('generations', data.get('variants', []))
    sample = [r.get('request', r) for r in rows if r['id'] not in skip]
    prompts = [r['prompt'] for r in sample]
    return dict(topic=topic, round=round_name, excluded=skip, count=len(sample),
                shared_prefix_chars=len(os.path.commonprefix(prompts)),
                median_chars=median(len(p) for p in prompts),
                primary_inputs=dict(Counter(Path(r['referenced_image_paths'][0]).name for r in sample)))


def main():
    report = dict(working_rounds={}, legacy_selected={}, legacy_inventory={}, duplicate_hashes={})
    artifacts = defaultdict(list)
    for topic, prefix in FAMILIES.items():
        folders = (ART / topic / 'concepts').glob('round_*/prompts.json')
        rounds = [audit_round(file.parent, prefix, artifacts) for file in sorted(folders)]
        counts = Counter()
        for result in rounds:
            counts.update(result['counts'])
        report['working_rounds'][topic] = dict(totals=dict(counts), rounds=rounds)
    report['duplicate_hashes'] = {key: ids for key, ids in artifacts.items() if len(ids) > 1}
    for topic, pack in report['working_rounds'].items():
        for result in pack['rounds']:
            result['cache_inputs'] = [dict(id=ident, position=n, hash=key, working_matches=artifacts.get(key, []))
                                      for ident, n, key in result['cache_inputs']]
    for topic, name in LEGACY.items():
        report['legacy_selected'][name] = selected_recipe(topic, name)
    for topic in ['rh_fighter', 'rh_freighter', 'li_elite', 'bw_family', 'bh_family', 'bh_family/pirate']:
        files = sorted((ART / topic / 'concepts').glob('round_*/prompts.json'))
        report['legacy_inventory'][topic] = dict(packs=len(files), variant_rows=sum(len(read(p)['variants']) for p in files))
    report['prompt_samples'] = [
        prompt_comparison('cv_family/pir/bird', 'round_12'),
        prompt_comparison('cv_family/pir/bird', 'round_12', skip=('EP34',)),
        prompt_comparison('li_elite', 'round_22'),
        prompt_comparison('pi_family/blood', 'round_03'),
    ]
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == '__main__':
    main()
