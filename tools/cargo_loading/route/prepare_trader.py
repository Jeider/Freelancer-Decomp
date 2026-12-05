"""Prepare the four-section bar offer and correct the existing employer nickname."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
OUT = ROOT / 'out/cargo_loading/route/pythonlancer'


def main():
    files = {}

    def stage(name, text):
        original, target = SOURCE / name, OUT / name
        if target.suffix == '.py':
            ast.parse(text)
        else:
            json.loads(text)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8', newline='')
        files[name] = dict(before=hashlib.sha256(original.read_bytes()).hexdigest() if original.exists() else None,
                           after=hashlib.sha256(target.read_bytes()).hexdigest())

    name = 'universe/content/cargo_routes.py'
    stage(name, (SOURCE / name).read_text(encoding='utf-8').replace('rh_tr_grp', 'tr_grp_rh'))
    trader = dict(base='rh_biz_01_base', choice=dict(
        ru='Пустой состав: четыре секции, восемь контейнерных мест.',
        en='Empty train: four sections, eight container slots.', first_wagons=4), pools={
        'licensed_offer': dict(ru='Могу выдать локомотив с четырьмя пустыми секциями. Маршрут выберете у грузового терминала возле планеты. Подведите состав к отметке и запросите швартовку по связи.',
                              en='I can assign you a locomotive with four empty sections. Choose your route at the cargo terminal near the planet. Bring the train to the marker and hail the terminal to request mooring.'),
        'choose_2': dict(ru='Беру состав с четырьмя секциями.', en='I will take the four-section train.'),
        'issued': dict(ru='Состав ждёт у терминала. Восемь контейнерных мест пусты. Сам контракт примете в космосе после швартовки.',
                       en='The train is waiting near the terminal with eight empty container slots. Accept the contract in space after mooring.'),
        'delivery': dict(ru='Пришвартуйте поезд у указанного терминала. По связи запросите сдачу груза, вылетите на своём корабле и перенесите контейнеры магнитом в зоны приёма справа.',
                         en='Moor the train at the indicated terminal. Hail it to authorize delivery, launch in your own ship, and move the containers into the receiving bays on the right using your magnet.')})
    stage('story/rpg/cargo_route_trader.json', json.dumps(trader, ensure_ascii=False, indent=2) + '\n')
    name = 'managers/courier_owners.py'
    text = (SOURCE / name).read_text(encoding='utf-8')
    marker = '    entries=[]; report=[]\n'
    assert text.count(marker) == 1
    text = text.replace(marker, marker + "    route_trader = json.loads((project/'story/rpg/cargo_route_trader.json').read_text(encoding='utf-8'))\n")
    marker = "        data['binding']['vendor']=entry['actor'];data['vendor_posture']=entry['posture']\n"
    assert text.count(marker) == 1
    text = text.replace(marker, marker + '''        if base == route_trader['base']:
            data['choice_sets']['wagons'] = ['choose_2']
            data['choices']['choose_2'].update(route_trader['choice'])
            for fragment in data['fragments']:
                if fragment['pool'] in route_trader['pools']:
                    fragment.update(route_trader['pools'][fragment['pool']])
''')
    text = text.replace("current={r['id']:r for r in source.fragments}", "current={r['id']:r for r in script.fragments}")
    stage(name, text)
    (OUT / 'trader_changes.json').write_text(json.dumps(files, indent=2) + '\n')
    print('Prepared 3 Pythonlancer sources; no generation or DATA writes.')


if __name__ == '__main__':
    main()
