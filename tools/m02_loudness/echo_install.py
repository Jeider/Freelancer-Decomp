"""Install measured mission dialogue only. Leave the original APPLY files in place."""
import argparse
import csv
import json
from pathlib import Path
import runpy
import statistics

import echo_en as project


def install(russian=False, write=False):
    language = 'ru' if russian else 'en'
    folder = project.RUSSIAN if russian else project.ENGLISH
    out = project.TOPIC / f'echo_{language}'
    apply = project.GAME / f'Assets/AUDIO_XML_{language.upper()}_APPLY'
    data = json.loads((out / 'decoded.json').read_text())
    rows = json.loads((out / 'processed.json').read_text())
    before = {row['name']: row for row in data['echo']}
    checked = {row['name']: row for row in rows}
    current = project.list_echo(russian)
    if current != {n: row['attenuation'] for n, row in before.items()}:
        raise ValueError('The set of voice lines or the attenuation changed')
    expected_names = {n for n, db in current.items() if db == -8 and not n.lower().endswith('_nn.wav')}
    if set(checked) != expected_names or len(rows) != len(checked):
        raise ValueError('The set of processed dialogue files is incomplete')
    nn = sum(n.lower().endswith('_nn.wav') for n in current)
    unlisted = sum(db is None for db in current.values())
    target = statistics.median(r['level'] for r in data['king'])
    median = statistics.median(r['level'] for r in rows)
    if abs(median - target) > .65:
        raise ValueError(f'Check the mix before installing: {median} vs {target}')

    pointer = out / 'stage.json'
    stage = Path(json.loads(pointer.read_text()))
    if (stage.resolve() != stage or stage.parent != out
            or not stage.name.startswith(f'echo_{language}_') or stage.is_symlink() or stage.is_junction()):
        raise ValueError(stage)
    for parent in (project.GAME, project.GAME / 'DATA', project.AUDIO, folder):
        if parent.is_symlink() or parent.is_junction() or parent.resolve() != parent:
            raise ValueError(parent)

    module = project.GAME / 'Assets/Pythonlancer/tools/data_folder.py'
    DataFolder = runpy.run_path(str(module))['DataFolder']
    game = DataFolder(root=project.GAME)
    original = {}
    ready = {}
    expected = {}
    staged_files = []
    relative = {}
    for name in current:
        relative[name] = f'AUDIO/{folder.name}/' + name
        path = folder / name
        if game.data_path(relative[name]) != path:
            raise ValueError(path)
        existing = path.read_bytes()
        if project.digest(existing) != before[name]['sha256']:
            raise ValueError('Live source changed: ' + name)
        expected[name] = before[name]['sha256']
        if name not in checked:
            continue
        row = checked[name]
        if (row['lag'] or row['samples'] != before[name]['samples'] or row['peak'] > -.05
                or row['decoded_float_peak'] > -.10 or row['correlation'] < .75):
            raise ValueError('Review the audio check: ' + name)
        wav = stage / name
        meta = wav.with_suffix('.json')
        for entry in (wav.parent, wav, meta):
            if entry.resolve() != entry or entry.is_junction() or entry.is_symlink():
                raise ValueError(entry)
        prepared = wav.read_bytes()
        if (project.digest(prepared) != row['sha256']
                or json.loads(meta.read_text())['sha256'] != row['sha256']):
            raise ValueError('Staged recording changed: ' + name)
        source = apply / name
        if source.read_bytes() != existing:
            raise ValueError('Original APPLY copy differs: ' + name)
        original[name] = existing
        ready[name] = prepared
        expected[name] = row['sha256']
        staged_files.extend([wav, meta])

    print('Checks passed for', len(ready), 'dialogue files;', nn, 'NN and', unlisted, 'unlisted excluded.', flush=True)
    if not write:
        return
    touched = []
    try:
        for name, wav in ready.items():
            dest = folder / name
            if (dest.read_bytes() != original[name] or dest.resolve() != dest
                    or dest.is_symlink() or dest.parent.is_junction() or dest.stat().st_nlink != 1):
                raise ValueError('Live file changed: ' + name)
            touched.append(name)
            game.sync_data_file(relative[name], wav)
        if project.list_echo(russian) != current:
            raise ValueError('Changed voice list')
        for name, sha in expected.items():
            if project.digest((folder / name).read_bytes()) != sha:
                raise ValueError('Installed hash mismatch: ' + name)
    except BaseException:
        for name in reversed(touched):
            game.sync_data_file(relative[name], original[name])
            if (folder / name).read_bytes() != original[name]:
                raise RuntimeError('Rollback failed: ' + name)
        raise

    receipt = dict(destination=str(folder), reference=str(project.RETAIL / 'king.utf'),
                   king_lines=len(data['king']), king_lufs=target,
                   before_lufs=statistics.median(before[n]['level'] for n in ready),
                   after_lufs=median, peak_dbtp=max(r['peak'] for r in rows),
                   before_bytes=sum(map(len, original.values())), after_bytes=sum(map(len, ready.values())),
                   installed=len(touched), nn_excluded=nn, unlisted_excluded=unlisted,
                   same_sample_count_and_zero_lag=True, verified_sha256=len(expected))
    (out / 'installed.json').write_text(json.dumps(receipt, indent=2))
    print(json.dumps(receipt, indent=2), flush=True)
    report = out / ('levels_after.csv' if russian else 'levels.csv')
    with report.open('w', newline='', encoding='utf-8-sig') as file:
        table = csv.writer(file, delimiter=';')
        table.writerow(['file', 'before_LUFS_attenuated', 'after_LUFS_attenuated',
                        'difference_LU', 'after_dBTP', 'samples', 'offset', 'before_SHA256', 'after_SHA256'])
        for row in rows:
            name = row['name']
            table.writerow([name, before[name]['level'], row['level'], row['change'], row['peak'],
                            row['samples'], row['lag'], before[name]['sha256'], row['sha256']])

    # Remove only this transaction's individually checked files, never a directory tree.
    for path in staged_files:
        if path.resolve() != path or path.parent.parent != stage or path.parent.is_junction():
            raise ValueError(path)
        if path.suffix == '.wav' and project.digest(path.read_bytes()) != checked[path.relative_to(stage).as_posix()]['sha256']:
            raise ValueError('Staged file changed during install: ' + str(path))
        path.unlink()
    for parent in {p.parent for p in staged_files}:
        if parent.resolve() == parent and not parent.is_junction() and not parent.is_symlink():
            parent.rmdir()
    stage.rmdir()
    if json.loads(pointer.read_text()) == str(stage):
        pointer.unlink()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ru', action='store_true')
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.ru, args.install)
