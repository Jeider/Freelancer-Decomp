"""Exercise the bar through Pythonlancer's in-memory plan, without publishing DATA."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from types import ModuleType

sys.modules['settings'] = ModuleType('settings')

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
OUT = ROOT / 'out/cargo_loading/route/trader'
BASE = 'rh_biz_01_base'
sys.path.insert(0, str(SOURCE))
from tools.data_folder import DataFolder
from managers.courier_owners import assign_registry, build_dialogues, parse, one
from story.rpg.script import RpgScript


def check_dialogue(content, script, owner):
    rows = parse(content)
    header = rows[0][1]
    assert one(header, 'courier_base') == owner['base']
    assert one(header, 'nickname') == owner['actor'] + '_dialog'
    assert one(header, 'scene_group') == script.name == 'rm0216'
    assert one(header, 'session_group') == owner['group']
    assert not script.data['rules']['reputation']['enabled']
    assert not {'reputation_faction', 'minimum_reputation', 'reputation_strict'} & header.keys()
    nodes = {}
    starts = []
    for kind, row in rows[1:]:
        assert len(row.get('fragment', [])) == 1
        assert one(row, 'fragment').startswith('rm0216_frag')
        line = {lang: one(row, 'text_' + lang) for lang in ('ru', 'en')}
        assert all(0 < len(text) <= 165 for text in line.values()), line
        if kind == 'dialognode':
            name = one(row, 'nickname')
            assert name not in nodes
            nodes[name] = dict(line, choices=[], escape=one(row, 'escape'))
        else:
            assert kind == 'dialogchoice'
            name = one(row, 'node')
            action = one(row, 'action')
            assert action in ('', 'start_train_courier')
            if action == 'start_train_courier':
                assert one(row, 'first_wagons') == '0'
                starts.append((name, one(row, 'goto')))
            if action:
                assert 'bad_reputation' not in row
                for key in ('busy', 'failed'):
                    assert one(row, key) == key
            nodes[name]['choices'].append(dict(line, target=one(row, 'goto'), action=action))
    assert starts == [('greeting', 'issued'), ('resume', 'issued')]
    for name in ('greeting', 'resume'):
        first = nodes[name]['choices'][0]
        assert first['ru'] == 'Хочу получить миссии'
        assert first['action'] == 'start_train_courier' and first['target'] == 'issued'
    assert 'offer' not in nodes and 'bad_reputation' not in nodes
    assert {c['target'] for c in nodes['issued']['choices']} == {'contracts', 'magnet', 'delivery', 'farewell'}
    assert 'Выбор транспорта' in nodes['issued']['ru'] and 'Select transport' in nodes['issued']['en']
    assert '800 метров' in nodes['delivery']['ru'] and '800 metres' in nodes['delivery']['en']
    assert one(header, 'start') == 'greeting'
    assert set(nodes) == set(script.data['nodes'])
    recordings = {row['pool']: script.line_name(row) for row in script.fragments}
    for name, node in nodes.items():
        source = script.data['nodes'][name]
        node['clip'] = recordings[source['pool']]
        if node['choices']:
            choices = script.data['choice_sets'][source['choices']]
            assert len(choices) == len(node['choices'])
            for option, key in zip(node['choices'], choices):
                choice = script.data['choices'][key]
                assert option['ru'] == choice['ru'] and option['en'] == choice['en']
                option['clip'] = recordings[choice['pool']]
    seen = set()
    todo = ['greeting']
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        node = nodes[name]
        assert node['escape'] in ('', 'resume')
        assert len(node['choices']) <= 4
        assert bool(node['choices']) == (name != 'farewell')
        for choice in node['choices']:
            todo.append(choice['target'])
            if choice['action']:
                todo.extend(['busy', 'failed'])
    assert seen == set(nodes)
    for name in ('greeting', 'resume', 'busy'):
        targets = {c['target'] for c in nodes[name]['choices']}
        assert {'hail', 'magnet', 'farewell'} <= targets
    for name, ru, en in [
        ('hail', '800 метров', '800 metres'), ('contracts', 'Грузовые контракты', 'Cargo contracts'),
        ('pickup', 'Получить груз', 'Collect cargo'), ('magnet', 'конец луча', 'tip of the beam'),
        ('mount', 'центр контейнера', 'centre of the container'), ('boarding', 'F3', 'F3'),
        ('delivery', 'Сдать груз', 'Deliver cargo'), ('disembark', 'Покинуть транспорт', 'Leave transport'),
        ('detach', 'зелёные рамки', 'Green brackets'), ('backhaul', 'Получить груз', 'Collect cargo'),
    ]:
        assert ru in nodes[name]['ru'] and en in nodes[name]['en'], name
    return nodes


def check_owners(files, report, script):
    dialogs = {}
    preview = None
    for owner in report:
        base = owner['base']
        actor = owner['actor']
        assert base not in dialogs
        assert owner['voice_group'] == script.name
        assert owner['voiced'] == len(script.fragments) and not owner['pending']
        contact = 'RPG/rh_biz_contact.ini' if base == BASE else f'RPG/courier/{base}.ini'
        encounter = files[contact].decode('utf-8')
        assert f'Location = {base}, Bar' in encounter
        assert f'dialog = RPG\\courier\\{base}_dialog.ini' in encounter
        assert f'actor = {actor}\n' in encounter
        session = files[f'SCRIPTS/RPG/{owner["group"]}/conversation.thn'].decode('utf-8')
        assert f'Actor="{actor}"' in session and 'RpgCamera_vendor' in session
        content = files[f'RPG/courier/{base}_dialog.ini']
        nodes = check_dialogue(content, script, owner)
        if base == BASE:
            preview = nodes
        for line in nodes.values():
            assert 'Бисмарк' not in line['ru'] and 'Bismarck' not in line['en']
        dialogs[base] = content
    assert preview is not None
    return dialogs, preview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', action='store_true', help='Exercise the new graph in the native bar harness')
    args = parser.parse_args()
    folder = DataFolder(root='D:/Games/FL_MOD')
    rpg = SOURCE / 'story/rpg'
    registry = json.loads((rpg / 'courier_owners.json').read_text(encoding='utf-8'))
    script = RpgScript.load(rpg / 'rm0216.json')
    assert len(script.recording_group().get_sounds()) == len(script.fragments)
    updated = assign_registry(SOURCE, [{'base': row['base']} for row in registry['bases']])
    assert updated['bases'] == registry['bases']
    catalog = folder.data_path('MISSIONS/TrainCourier/catalog.ini').read_bytes()
    files, report = build_dialogues(SOURCE, folder, registry, catalog, OUT, dry_run=True)
    planned, nodes = check_owners(files, report, script)
    assert set(planned) == {row['base'] for row in registry['bases']}
    OUT.mkdir(parents=True, exist_ok=True)
    template = Path(__file__).with_name('trader_preview.html').read_text(encoding='utf-8')
    data = json.dumps(nodes, ensure_ascii=False).replace('<', '\\u003c')
    preview = template.replace('/*GRAPH*/', data).replace('/*ASSETS*/', json.dumps(SOURCE.parent.as_uri()))
    (OUT / 'dialog.html').write_text(preview, encoding='utf-8')
    print(f'PASS: {len(nodes)} nodes, {len(script.fragments)} RU/EN lines, {len(planned)} traders.')
    print('Planned Bismarck dialogue:', hashlib.sha256(planned[BASE]).hexdigest())
    if args.native:
        sys.path.insert(0, str(ROOT / 'tools/train_courier'))
        import check_bar
        check_bar.main(report=OUT / 'native.json', planned_dialogs=planned)


if __name__ == '__main__':
    main()
