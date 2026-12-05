"""Prepare reviewable Pythonlancer source changes; never generate or sync DATA."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
OUT = ROOT / 'out/cargo_loading/route/pythonlancer'

ROWS = [
    (238441, 'Снабжение Омеги-15', 'Omega-15 supply run'),
    (238442, 'Четыре секции, восемь контейнеров.\n\nЗаберите припасы на терминале Бисмарка. Билефельду: ширпотреб, вода и снаряды — по одному контейнеру. Лейпцигу: три контейнера ширпотреба, один с водой и один с оружием.\n\nЗатем заберите восемь контейнеров ниобия у Матильды и доставьте на Мангейм. По 1000 единиц в контейнере.\n\nДля грузовых операций пришвартуйте состав и запросите разрешение через связь.',
     'Four wagon sections, eight containers.\n\nCollect supplies at Bismarck terminal. Bielefeld: one container each of consumer goods, water and ammunition. Leipzig: three consumer goods, one water and one weapons container.\n\nThen collect eight niobium containers from Matilda and deliver them to Mannheim. Each container carries 1,000 units.\n\nMoor the train and hail the terminal to authorize cargo operations.'),
    (238443, 'Запросить швартовку', 'Request mooring'),
    (238444, 'Отшвартоваться', 'Release moorings'),
    (238445, 'Грузовые контракты', 'Cargo contracts'),
    (238446, 'Получить груз', 'Collect cargo'),
    (238447, 'Сдать груз', 'Deliver cargo'),
    (238448, 'Подведите состав к швартовочной отметке. Скорость до 5 м/с; выровняйте корабль по направлению отметки.', 'Bring the train to the mooring marker. Slow below 5 m/s and match its heading.'),
    (238449, 'Швартовка и проверка состава...', 'Mooring and inspecting the train...'),
    (238450, 'Состав пришвартован. Можно вылететь для грузовых операций.', 'Train moored. You may launch to handle cargo.'),
    (238451, 'Грузовая операция разрешена', 'Cargo operation authorized'),
    (238452, 'Сначала пришвартуйте состав и примите контракт', 'Moor the train and accept a contract first'),
    (238453, 'Контейнеров осталось: %u', 'Containers remaining: %u'),
    (238454, 'Принять контракт', 'Accept contract'),
    (238455, 'Закрыть', 'Close'),
    (238456, 'Следуйте к грузовому терминалу маршрута', 'Proceed to the next cargo terminal'),
    (238457, 'Грузовой маршрут завершён. Оплата получена.', 'Cargo route complete. Payment received.'),
    (238458, 'Грузовой контракт провален', 'Cargo contract failed'),
    (238459, 'Не удалось восстановить грузовой контракт. Проверьте конфигурацию маршрута и загрузите исходное сохранение.', 'Unable to restore the cargo contract. Check the route configuration and reload the original save.'),
    (238460, 'Грузовой терминал', 'Cargo terminal'),
    (238461, 'Вылет для грузовых работ', 'Launch for cargo handling'),
    (238462, 'Грузовой терминал Бисмарка', 'Bismarck cargo terminal'),
    (238463, 'Грузовой терминал Билефельда', 'Bielefeld cargo terminal'),
    (238464, 'Грузовой терминал Лейпцига', 'Leipzig cargo terminal'),
    (238465, 'Рудокоп Матильда', 'Matilda miner'),
    (238466, 'Грузовой терминал Мангейма', 'Mannheim cargo terminal'),
    (238467, 'Оплата: %u кредитов', 'Payment: %u credits'),
    (238468, 'Точка швартовки', 'Mooring position'),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    files = {}

    def stage(relative, text):
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        ast.parse(text, filename=relative)
        target.write_text(text, encoding='utf-8', newline='')
        old = SOURCE / relative
        files[relative] = dict(before=digest(old) if old.exists() else None, after=digest(target))

    relative = 'universe/content/cargo_routes.py'
    stage(relative, (Path(__file__).parent / 'pythonlancer' / relative).read_text(encoding='utf-8'))
    for system, member, ports in (
        ('rh_biz', 'BizmarkMember', ('BISMARCK',)),
        ('om15', 'Omega15Member', ('BIELEFELD', 'LEIPZIG')),
        ('rh_stut', 'StutMember', ('MANNHEIM',)),
    ):
        relative = f'universe/systems/{system}.py'
        text = (SOURCE / relative).read_text(encoding='utf-8')
        assert 'from universe.content import cargo_routes' not in text
        text += '\n\nfrom universe.content import cargo_routes\n'
        for port in ports:
            text += f'\n\nclass {port.title()}CargoTerminal({member}, main_objects.RawText):\n'
            text += f'    SPACE_CONTENT = cargo_routes.{port}.get_terminal_content()\n'
        stage(relative, text)
    relative = 'managers/universe.py'
    text = (SOURCE / relative).read_text(encoding='utf-8')
    anchor = '        data_folder.sync_empathy(self.get_empathy_content())'
    assert text.count(anchor) == 1 and 'RheinlandSupplyRoute' not in text
    addition = '''

        from universe.content.cargo_routes import RheinlandSupplyRoute
        data_folder.sync_data_file('MISSIONS/CargoRoute/route.ini', RheinlandSupplyRoute().get_content())'''
    stage(relative, text.replace(anchor, anchor + addition))
    relative = 'text/static.py'
    text = (SOURCE / relative).read_text(encoding='utf-8')
    assert 'STATIC_NAMES = [' in text
    tree = ast.parse(text)
    existing = {n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and
                isinstance(n.func, ast.Name) and n.func.id == 'Static' and isinstance(n.args[0], ast.Constant)}
    assert not existing.intersection(row[0] for row in ROWS)
    rows = '\n    # Cargo route contracts\n' + '\n'.join(f'    Static({number}, MS({ru!r}, {en!r})),' for number, ru, en in ROWS)
    stage(relative, text.replace('STATIC_NAMES = [', 'STATIC_NAMES = [' + rows + '\n', 1))
    (OUT / 'changes.json').write_text(json.dumps(files, indent=2) + '\n')
    print(f'Prepared {len(files)} source files at {OUT}; DATA unchanged.')


if __name__ == '__main__':
    main()
