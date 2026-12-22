"""Prepare offline room CMPs for the client's landing and launch events."""
import copy
import json
from pathlib import Path
import struct
import numpy as np
from assets import child, crc, digest, geometry, optional, read_tree, salt_resources, text, walk, write_tree
from capture import DATA, OUT
from clips import scripts, split, target

FOLDER = OUT / 'runtime'
IRIS = '1edeb6d9dd15b4e2f4ef24091f27ab7fe30d6844d6b06877ae13fa416a38a73c'


def door_scripts(path, motions):
    original = child(motions, 'Sc_no loop')
    if 'battleship' in path.stem:
        closing = optional(motions, 'Sc_close doors')
        return 'shared', split(original, 'gate', original.children, closing)

    # Keep the authored hold and closing time for a normal arrival.
    landing = copy.deepcopy(original)
    landing.name = 'Sc_entry_land'
    if 'station' in path.stem:
        assert [target(t) for t in original.children] == ['Door01', 'Door02', 'Door03']
        return 'entry', [landing] + split(original, 'entry', original.children)

    assert 'outpost' in path.stem
    incoming, outgoing = original.children
    assert target(incoming) == 'door01' and target(outgoing) == 'door02'
    landing.children = landing.children[:1]
    entry = split(original, 'entry', [incoming])
    exit_door = split(original, 'exit', [outgoing])
    return 'separate', [landing] + entry + exit_door


def verify(source, saved, mapping, added):
    # Compare every original payload, including other scripts, joints and materials.
    motions = scripts(saved)
    assert [s.name for s in motions.children[-len(added):]] == [s.name for s in added]
    for clip in added:
        actual = child(motions, clip.name)
        assert [(n.name, n.blob) for n in walk(actual)] == [(n.name, n.blob) for n in walk(clip)]
    del motions.children[-len(added):]
    crcs = {crc(a): crc(b) for a, b in mapping.items()}
    for a, b in zip(walk(source), walk(saved), strict=True):
        assert mapping.get(a.name, a.name) == b.name and len(a.children) == len(b.children)
        if a.name == 'File name':
            assert mapping.get(text(a), text(a)) == text(b)
        elif a.name in ('VMeshRef', 'VWireData'):
            key = struct.unpack_from('<I', a.blob, 4)[0]
            assert b.blob == a.blob[:4] + struct.pack('<I', crcs[key]) + a.blob[8:]
        else:
            assert a.blob == b.blob, a.name
    before, after = geometry(source), geometry(saved)
    assert before.keys() == after.keys()
    for name in before:
        assert np.array_equal(before[name], after[name]), name


def prepare(item):
    path = Path(item['model'])
    assert digest(path) == item['sha256'], path
    if path.name == 'br_battleship_deck.cmp':
        # Reuse the exact accepted assembly. Its joint set differs from retail.
        iris = json.loads((OUT / 'bretonia_iris/manifest.json').read_text('utf8'))
        model = OUT / 'bretonia_iris' / path.name
        assert digest(model) == iris['sha256'] == IRIS
        assert item['sha256'] == iris['source_sha256']
        kind = 'shared'
        salt, mapping = iris['salt'], iris['mapping']
    else:
        header, (root,) = read_tree(path.read_bytes())
        motions = scripts(root)
        kind, added = door_scripts(path, motions)
        assert all(not optional(motions, clip.name) for clip in added)
        motions.children.extend(added)
        salt, mapping = salt_resources(root, 'deck')
        model = FOLDER / path.relative_to(DATA)
        model.parent.mkdir(exist_ok=True, parents=True)
        assert not model.exists(), f'Preserve previous export: {model}'
        data = write_tree(header, [root])
        _, (source,) = read_tree(path.read_bytes())
        _, (saved,) = read_tree(data)
        verify(source, saved, mapping, added)
        model.write_bytes(data)
        assert model.read_bytes() == data
    print(kind, path.name, flush=True)
    return dict(source=str(path), sha256=item['sha256'], model=str(model),
                model_sha256=digest(model), kind=kind, salt=salt, mapping=mapping)


def main():
    items = json.loads((OUT / 'by_door/sources.json').read_text('utf8'))
    assert len(items) == 13
    decks = [prepare(item) for item in items]
    assert len(set(deck['salt'] for deck in decks)) == len(decks)
    (FOLDER / 'manifest.json').write_text(json.dumps(dict(decks=decks), indent=2), 'utf8')


if __name__ == '__main__':
    main()
