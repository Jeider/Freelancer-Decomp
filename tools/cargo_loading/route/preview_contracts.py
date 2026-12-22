"""Build a standalone review of the tested contracts, without a DATA build."""
from pathlib import Path
import json
import re
import runpy

checks = runpy.run_path(str(Path(__file__).with_name('check_contracts.py')))
out = checks['OUT']
data = json.loads((out / 'offers.json').read_text(encoding='utf-8'))
ini = checks['module']('preview_ini', checks['SOURCE'] / 'managers/parking_commandants.py', ['parse', 'one'])
shipyard = ini.parse((checks['ROOT'] / 'DATA_EXTRA/TRADE/shipyard.ini').read_bytes())
fleet = next(row for section, row in shipyard if section == 'fleet')
sizes = {int(train.split(',')[-1]) for train in fleet['train']}
hulls = {transport.split(',')[0].strip() for transport in fleet['transport']}
for section, row in ini.parse((checks['DATA'] / 'SHIPS/shiparch.ini').read_bytes()):
    if section == 'ship' and ini.one(row, 'nickname') in hulls:
        sizes.add(len(row['cargo_mount']))
        hulls.remove(ini.one(row, 'nickname'))
assert not hulls, hulls
rows = data['offers']
bases = sorted({row['base'] for row in rows})
names = {}
for system in sorted({base.rsplit('_', 2)[0] for base in bases}):
    names.update(checks['names'](system))

strings = {}
for lang in ['ru', 'en']:
    raw = (out / (lang + '.txt')).read_text(encoding='utf-8')
    parts = re.split(r'(?m)^(\d+)\nNAME\n', raw)
    strings[lang] = {key: value.strip() for key, value in zip(parts[1::2], parts[2::2])}
    for row in rows:
        assert all(str(row[key]) in strings[lang] for key in ['title', 'description'])

preview = {
    'sizes': sorted(sizes),
    'strings': strings,
    'boards': {base: names[base.removesuffix('_base')] for base in bases},
    'themes': data['themes'],
    'work': data['work'],
    'offers': [{key: row[key] for key in ('nickname', 'base', 'terminal', 'theme', 'peak', 'boxes',
                                           'work', 'stops', 'returns',
                                           'jumps', 'reward', 'title', 'description')} for row in rows],
}
template = Path(__file__).with_name('contract_report.html').read_text(encoding='utf-8')
payload = json.dumps(preview, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
page = out / 'index.html'
page.write_text(template.replace('/*DATA*/', payload), encoding='utf-8')
print(page, len(rows), 'offers')
