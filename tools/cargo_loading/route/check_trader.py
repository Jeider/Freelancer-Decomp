"""Render one trader's dialogue in memory using Pythonlancer's actual planner."""
import json
from pathlib import Path
import sys

SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
sys.path.insert(0, str(SOURCE))
from tools.data_folder import DataFolder
from managers.courier_owners import plan, parse, one


def main():
    folder = DataFolder(root='D:/Games/FL_MOD')
    registry = json.loads((SOURCE / 'story/rpg/courier_owners.json').read_text(encoding='utf-8'))
    registry['bases'] = [entry for entry in registry['bases'] if entry['base'] == 'rh_biz_01_base']
    assert len(registry['bases']) == 1
    files, _ = plan(SOURCE, folder, registry, folder.data_path('MISSIONS/TrainCourier/catalog.ini').read_bytes())
    dialogue = parse(files['RPG/courier/rh_biz_01_base_dialog.ini'])
    choices = [row for kind, row in dialogue if kind == 'dialogchoice' and one(row, 'node') == 'offer']
    assert len(choices) == 1 and one(choices[0], 'first_wagons') == '4'
    assert 'eight container slots' in one(choices[0], 'text_en')
    assert not choices[0].get('fragment'), 'Old spoken wagon count must not play'
    for kind, row in dialogue:
        if kind == 'dialognode' and one(row, 'nickname') in ('offer', 'issued', 'delivery'):
            assert not row.get('fragment'), 'Old instructions must not play for the new contract'
    print('PASS: actual Bismarck dialogue planner: one four-section offer; stale speech excluded; no DATA writes.')


if __name__ == '__main__':
    main()
