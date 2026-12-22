"""Apply the English echo leveling method to the registered Russian lines only."""
import json
from pathlib import Path
import secrets

import echo_en as project
import echo_level

OUT = project.TOPIC / 'echo_ru'


def russian_inputs():
    king = json.loads((project.OUT / 'decoded.json').read_text())['king']
    for row, (name, db, raw) in zip(king, project.read_king(), strict=True):
        if row['name'] != name or row['attenuation'] != db or row['sha256'] != project.digest(raw):
            raise ValueError('King reference changed: ' + name)

    measured = {r['name']: r for r in json.loads((OUT / 'measured.json').read_text())}
    rows = []
    for name, db in project.list_echo(russian=True).items():
        raw = (project.RUSSIAN / name).read_bytes()
        sha = project.digest(raw)
        row = dict(name=name, attenuation=db, sha256=sha)
        if name.lower().endswith('_nn.wav'):
            if db != 0:
                raise ValueError(name)
        else:
            previous = measured.pop(name.lower())
            if previous['sha256'] != sha or previous['registered'] != (db is not None):
                raise ValueError('Recording or registration changed: ' + name)
            if db is not None:
                if db != previous['attenuation'] or previous['level'] is None:
                    raise ValueError('Check the level of ' + name)
                row.update(previous, name=name)
        rows.append(row)
    if measured or len([r for r in rows if 'level' in r]) != 1077:
        raise ValueError('Russian voice set changed since measurement')
    return dict(king=king, echo=rows)


if __name__ == '__main__':
    data = russian_inputs()
    pointer = OUT / 'stage.json'
    if pointer.exists():
        stage = Path(json.loads(pointer.read_text()))
        if stage.parent != OUT or not stage.name.startswith('echo_ru_') or stage.resolve() != stage:
            raise ValueError(stage)
        if data != json.loads((OUT / 'decoded.json').read_text()):
            raise ValueError('Inputs changed since staging')
    else:
        (OUT / 'decoded.json').write_text(json.dumps(data, indent=2, allow_nan=False))
        stage = OUT / ('echo_ru_' + secrets.token_hex(6))
        stage.mkdir()
        pointer.write_text(json.dumps(str(stage)))
    print('Staging in', stage, flush=True)
    echo_level.prepare(data, stage, project.RUSSIAN)
    echo_level.verify(data, stage, project.RUSSIAN)
