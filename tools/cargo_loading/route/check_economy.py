"""Check the cargo export and list direct terminal deliveries. No Pythonlancer imports."""
import argparse
import csv
import json
from pathlib import Path


OUTPUT = Path(__file__).resolve().parents[3] / 'out/cargo_loading/economy'
DATA = Path('D:/Games/FL_MOD/DATA/MISSIONS/CargoRoute')


def check_export(catalog, terminals):
    assert catalog['version'] == terminals['version'] == 1
    goods = catalog['goods']
    markets = catalog['markets']
    ids = set()
    for nickname, item in goods.items():
        for key in ('ids_name', 'ids_info'):
            assert item[key] > 0 and item[key] not in ids, (nickname, key)
            ids.add(item[key])
        assert item['pod_appearance'].startswith('cargopod_'), nickname
        assert item['units_per_container'] > 0 and item['base_price'] > 0, nickname
        assert set(item['inputs']) <= goods.keys(), nickname

    for base, market in markets.items():
        root = terminals['bases'][base]
        assert market['system'] == root['system'] and market['object'] == root['object'], base
        assert market['terminals'] == [point['nickname'] for point in root['terminals']], base
        assert not market['supply'].keys() & market['resale'].keys(), base
        for role in ('supply', 'demand', 'resale'):
            for nickname, price in market[role].items():
                assert nickname in goods and price > 0, (base, role, nickname)
        for product in market['supply']:
            for component in goods[product]['inputs']:
                assert component in market['demand'] or component in market['supply'], (base, product, component)

    for name, site in catalog['sites'].items():
        assert markets[site['market']]['system'] == site['system'], name
        assert set(site['imports'] + site['exports']) <= goods.keys(), name
        assert len(site['position']) == 3 and site['archetype'], name
    for name, field in catalog['fields'].items():
        assert field['commodity'] in goods and len(field['position']) == 3, name


def check_plan(catalog):
    plan = OUTPUT / 'prices_32'
    with (plan / 'goods.csv').open(encoding='utf-8-sig') as source:
        rows = list(csv.DictReader(source, delimiter=';'))
    new = {row['Предложенный код'] for row in rows}
    assert len(new) == 32
    for row in rows:
        nickname = row['Предложенный код']
        item = catalog['goods'][nickname]
        assert item['name_ru'] == row['Товар'] and item['name_en'] == row['English'], nickname
        assert item['base_price'] == int(row['База цены']), nickname
        assert item['variance_percent'] == int(row['Разброс в %']), nickname
        inputs = [catalog['goods'][key]['name_ru'] for key in item['inputs']]
        assert ' | '.join(inputs) == row['Входы по проекту'], nickname
        for language in ('ru', 'en'):
            assert item['name_' + language] and item['description_' + language], nickname

    expected = {}
    with (plan / 'markets.csv').open(encoding='utf-8-sig') as source:
        for row in csv.DictReader(source, delimiter=';'):
            base = row['Код базы']
            nickname = row['Код товара']
            price = int(row['С учётом первого шага'])
            if row['Выпуск']:
                expected[base, 'supply', nickname] = price
            if 'Спрос' in row['Роль']:
                expected[base, 'demand', nickname] = price
            if 'перепродажа' in row['Роль'].lower():
                expected[base, 'resale', nickname] = price
    actual = {}
    for base, market in catalog['markets'].items():
        for role in ('supply', 'demand', 'resale'):
            for nickname, price in market[role].items():
                if nickname in new:
                    actual[base, role, nickname] = price
    assert actual == expected, sorted(actual.items() ^ expected.items())[:10]
    print(f'Checked {len(expected)} assignments and prices for {len(new)} new goods.')
    return new


def write_routes(catalog, filename, selected_goods=None):
    markets = catalog['markets']
    with (OUTPUT / filename).open('w', encoding='utf-8-sig', newline='') as target:
        writer = csv.writer(target, delimiter=';')
        writer.writerow(['Товар', 'Код товара', 'Откуда', 'Первый терминал выдачи', 'Куда',
                         'Первый терминал приёма', 'Покупка', 'Сдача', 'Разница', 'Худшая разница'])
        count = 0
        for source, seller in markets.items():
            if not seller['terminals']:
                continue
            for nickname, buy in seller['supply'].items():
                if selected_goods is not None and nickname not in selected_goods:
                    continue
                item = catalog['goods'][nickname]
                for destination, buyer in markets.items():
                    if not buyer['terminals'] or source == destination or nickname in buyer['supply']:
                        continue
                    sell = buyer['demand'].get(nickname)
                    if not sell or sell <= buy:
                        continue
                    spread = item['variance_percent'] / 100
                    worst = sell * (1 - spread) - buy * (1 + spread)
                    writer.writerow([item['name_ru'], nickname, source, seller['terminals'][0], destination,
                                     buyer['terminals'][0], buy, sell, sell - buy, f'{worst:.2f}'.replace('.', ',')])
                    count += 1
    print(f'{count} potential deliveries in {OUTPUT / filename}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--generated', action='store_true', help='Read both JSON files from DATA.')
    parser.add_argument('--check-plan', action='store_true', help='Compare against the 32-commodity proposal.')
    args = parser.parse_args()
    folder = DATA if args.generated else OUTPUT
    catalog = json.loads((folder / 'commodities.json').read_text(encoding='utf-8-sig'))
    terminals = json.loads((DATA / 'terminals.json').read_text(encoding='utf-8-sig'))
    check_export(catalog, terminals)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    if args.check_plan:
        new = check_plan(catalog)
        write_routes(catalog, 'terminal_routes_32.csv', new)
    write_routes(catalog, 'terminal_routes.csv')


if __name__ == '__main__':
    main()
