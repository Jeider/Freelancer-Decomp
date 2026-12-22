"""Check an alternative peak envelope on quiet Russian lines, starting from the original."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import statistics
import threading

import acm_decode
import echo_en as project
import echo_level
from echo_ru import OUT


def refine():
    data = json.loads((OUT / 'decoded.json').read_text())
    rows = {r['name']: r for r in data['echo'] if 'level' in r}
    first = json.loads((OUT / 'processed.json').read_text())
    stage = Path(json.loads((OUT / 'stage.json').read_text()))
    if stage.parent != OUT or not stage.name.startswith('echo_ru_') or stage.resolve() != stage:
        raise ValueError(stage)
    median = statistics.median(r['level'] for r in rows.values())
    king = statistics.median(r['level'] for r in data['king'])
    acm_decode.open_driver()
    lock = threading.Lock()

    def compare(record):
        name = record['name']
        row = rows[name]
        path = stage / name
        if path.resolve() != path or path.parent.parent != stage:
            raise ValueError(name)
        if record['level'] >= -15.70 or record.get('refined'):
            return record

        # Use a shorter envelope on high-crest-factor takes instead of increasing all gains.
        if record['level'] < -16.65:
            radius, knee, boost = 44, 1.62, .95
        elif record['level'] < -16.15:
            radius, knee, boost = 52, 1.54, .75
        else:
            radius, knee, boost = 60, 1.48, .55
        result, candidate = echo_level.render(row, king + boost, median, project.RUSSIAN, radius, knee)
        candidate['name'] = name
        old = (project.RUSSIAN / name).read_bytes()
        if project.digest(old) != row['sha256'] or result[-12:] != old[-12:] or result[20:28] != old[20:28]:
            raise ValueError(name)
        with lock:
            rate, x = acm_decode.decode(old)
            result_rate, y = acm_decode.decode(result)
        if rate != result_rate or len(x) != len(y) or len(y) != row['samples']:
            raise ValueError('Timing mismatch: ' + name)
        try:
            checked = echo_level.check_one((row, candidate, x, y))
        except ValueError as error:
            print('Keep original pass:', name, error, flush=True)
            return record
        desired = king - .25 + max(-.45, min(.45, (row['level'] - median) * .10))
        if (checked['correlation'] < max(.76, record['correlation'] - .035)
                or abs(checked['level'] - desired) >= abs(record['level'] - desired)
                or checked['level'] <= record['level']):
            return record
        checked.update(refined=True, first_level=record['level'], peak_radius=radius, knee=knee)
        if project.digest(path.read_bytes()) != record['sha256']:
            raise ValueError('Staged recording changed: ' + name)
        path.write_bytes(result)
        path.with_suffix('.json').write_text(json.dumps(checked))
        return checked

    checked = []
    print('Comparing', sum(r['level'] < -15.70 for r in first), 'quieter lines', flush=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for record in pool.map(compare, first, buffersize=20):
            checked.append(record)
            if len(checked) % 200 == 0:
                print(len(checked), 'checked', sum(r.get('refined', False) for r in checked), 'refined', flush=True)
    for record in checked:
        if project.digest((stage / record['name']).read_bytes()) != record['sha256']:
            raise ValueError(record['name'])
    (OUT / 'processed.json').write_text(json.dumps(checked, indent=2, allow_nan=False))
    print('Refined', sum(r.get('refined', False) for r in checked))
    print('Final median', statistics.median(r['level'] for r in checked), 'dBTP', max(r['peak'] for r in checked))


if __name__ == '__main__':
    refine()
