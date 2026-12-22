"""Prepare and measure the deck doors. Never writes to the installation."""
import json
import hashlib
import numpy as np
from assets import digest, read_tree, rooms
from capture import sampler, scene, OUT, DATA, BIN
from clips import prepare
from distance import engine
from measure import fleet, evaluate, sample_gate, motions, STEP, MARGIN
from stations import prototype, reference_exit


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf8')


def build():
    decks = list(rooms())
    assert len({p for p, _ in decks}) == len(decks)
    work = OUT / 'measurements'
    work.mkdir(parents=True, exist_ok=True)
    with sampler() as run, engine() as minimum:
        hulls = fleet(run)
        save(work / 'ships.json', [dict(ship=k[0], state=k[1], **v[2]) for k, v in hulls.items()])
        rh, = [p for p, _ in decks if p.stem == 'rh_starke_station_deck']
        reference = reference_exit(run, rh)
        records = []
        cache = {}
        for source, binding in decks:
            header, (root,) = read_tree(source.read_bytes())
            library, clips = prepare(source, header, root)
            path = source
            entry = dict(deck=source.stem, source=str(source), sha256=digest(source),
                         library=str(library), library_sha256=digest(library), binding=binding,
                         scripts={key:digest(DATA / binding[key]) for key in ('land', 'launch', 'set_script')},
                         gates={}, scenes={})
            if 'station' in path.stem:
                path, changes = prototype(run, path, header, root, clips, reference)
                entry['prototype'] = dict(path=str(path), **changes)
                root = read_tree(path.read_bytes())[1][0]
            for opening, closing in zip(clips[::2], clips[1::2]):
                gate = sample_gate(run, path, library, opening, closing, binding['offset'], root)
                name = opening.name.split('_')[1]
                entry['gates'][name] = gate['info']
                for mode in ('launch', 'land'):
                    if (mode == 'launch' and name == 'entry') or (mode == 'land' and name == 'exit'):
                        continue
                    rows = scene(run, DATA / binding[mode], round(STEP * 1000))
                    signature = hashlib.sha256()
                    signature.update(repr((mode, gate['names'], gate['info'])).encode())
                    for array in [rows, gate['a'], gate['b'], *gate['panels']]:
                        signature.update(array.tobytes())
                    key = signature.hexdigest()
                    if key in cache:
                        plan, results = cache[key]
                        times, _, _, positions, poses = motions(gate, rows, mode, plan)
                    else:
                        plan, results, (times, positions, poses) = evaluate(minimum, gate, rows, mode, hulls)
                        cache[key] = (plan, results)
                    normal = [r for r in results if r['state'] == 'dock']
                    contacts = [r['ship'] for r in normal if r['gap_m'] < .0001]
                    print(mode, plan['start_s'], plan['first_s'], plan['last_s'], contacts, flush=True)
                    entry['scenes'][mode] = dict(gate=name, schedule=plan, results=results)
                    # Reference motion for the editable offline study. Include
                    # the tightest hull in its actual deck pose.
                    tight = min(normal, key=lambda x:x['gap_m'])
                    ship = tight['ship']
                    np.savez_compressed(work / (source.stem + '_' + mode + '.npz'),
                                        times=times, poses=poses, positions=positions[:, 1:],
                                        names=gate['names'], body=hulls[ship, 'dock'][0], ship=ship,
                                        **{f'part{i}':p for i,p in enumerate(gate['panels'])})
            assert set(entry['scenes']) == {'land', 'launch'}
            assert digest(source) == entry['sha256']
            save(work / (source.stem + '.json'), entry)
            records.append(entry)
        assert all(digest(path) == record['sha256'] for (path, _), record in zip(decks, records))
        save(OUT / 'manifest.json', dict(step_s=STEP, margin_s=MARGIN, decks=records,
             engine={file:digest(BIN / file) for file in ('EngBase.dll', 'Common.dll', 'Thorn.dll')}))


if __name__ == '__main__':
    build()
