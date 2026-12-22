"""Audit original [Cube] entries against the actual materials in both sets of models."""
from collections import Counter
import csv
import os
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from study import GAME, RETAIL, OUT, ROOT, nodes, utf


def sections(path):
    data = path.read_bytes()
    assert data[:4] == b'BINI', path
    table = struct.unpack_from('<I', data, 8)[0]

    def text(index):
        first = table + index
        return data[first:data.index(b'\0', first)].decode('cp1252', errors='replace').lower()

    pos = 12
    while pos < table:
        header, count = struct.unpack_from('<HH', data, pos)
        pos += 4
        pairs = []
        for _ in range(count):
            key, size = struct.unpack_from('<HB', data, pos)
            pos += 3
            if size and data[pos] == 3:
                value = struct.unpack_from('<I', data, pos + 1)[0]
                pairs.append((text(key), text(value)))
            pos += size*5
        yield text(header), pairs
    assert pos == table


def values(path, section, key):
    for header, pairs in sections(path):
        if header == section:
            for name, value in pairs:
                if name == key:
                    yield value


def main():
    os.chdir(ROOT)
    data = RETAIL / 'DATA'
    systems = list(values(data / 'UNIVERSE/universe.ini', 'system', 'file'))
    fields = Counter()
    for system in systems:
        fields.update(values(data / 'UNIVERSE' / system, 'asteroids', 'file'))

    catalog = {}
    for header, pairs in sections(data / 'SOLAR/asteroidarch.ini'):
        if header in ('asteroid', 'asteroidmine'):
            arch = dict(pairs)
            catalog[arch['nickname']] = arch
    shaders = {}
    for mat in ('ast_ice.mat', 'ast_lava.mat', 'ast_minedout.mat'):
        for node in nodes(data / 'SOLAR' / mat):
            if any(child.name == 'Type' for child in node.children):
                shaders[utf.crc(node.name)] = node.name
    rows = []
    for field in sorted(fields):
        names = list(values(data / field, 'cube', 'asteroid'))
        if not any(n.startswith(('ice_', 'lava')) for n in names):
            continue
        profiles = []
        for name in names:
            model = catalog[name]['da_archetype']
            ids = []
            for root in (RETAIL, GAME):
                mesh = next(n.blob for n in nodes(root / 'DATA' / model) if n.name == 'VMeshData')
                groups = struct.unpack_from('<H', mesh, 8)[0]
                ids.append([struct.unpack_from('<I', mesh, 16+12*i)[0] for i in range(groups)])
            assert ids[0] == ids[1], (field, model, ids)
            for crc in ids[0]:
                material = shaders.get(crc, hex(crc))
                if material not in profiles:
                    profiles.append(material)
        rows.append((field, fields[field], len(names), ', '.join(profiles), ', '.join(names)))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'fields.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['file', 'zones', 'entries', 'materials', 'asteroids'])
        writer.writerows(rows)
    print(len(systems), 'systems,', len(fields), 'files,', sum(fields.values()), 'bindings')
    print(Counter(r[3] for r in rows))


if __name__ == '__main__':
    main()
