"""Export the missing Root/Fixed module mounts from the player ship audit, offline."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import secrets
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from generate_station_lods import child, crc, read_tree, write_tree

GAME = Path('D:/Games/FL_MOD')
AUDIT = ROOT / 'out/cloak/ship_modules.csv'
OUT = ROOT / 'out/ship_design/hp_modules/v01'
MODULES = ('HpModule01', 'HpModule02', 'HpModule03')


def walk(node):
    yield node
    for sub in node.children:
        yield from walk(sub)


def filename(entry):
    return child(entry, 'File name').blob.split(b'\0', 1)[0].decode('ascii')


def root_fixed(root):
    entry = child(child(root, 'Cmpnd'), 'Root')
    part = child(root, filename(entry))
    return child(child(part, 'Hardpoints'), 'Fixed')


def module_names(root):
    return sorted(hp.name.lower() for group in walk(root)
                  if group.name.lower() in ('fixed', 'revolute')
                  for hp in group.children if hp.name.lower().startswith('hpmodule'))


def salt_resources(root, salt):
    mapping = {}
    for i, node in enumerate(child(root, 'VMeshLibrary').children):
        new = f'mod_{i:02}_{salt}.vms'
        mapping[node.name] = new
        node.name = new
    crcs = {crc(old): crc(new) for old, new in mapping.items()}
    for node in walk(root):
        if node.name.lower() in ('vmeshref', 'vwiredata'):
            old = struct.unpack_from('<I', node.blob, 4)[0]
            node.blob = node.blob[:4] + struct.pack('<I', crcs[old]) + node.blob[8:]

    # Multiple Startracker / Starblazer wings share the same cv_nothing resource.
    for i, entry in enumerate(child(root, 'Cmpnd').children):
        if entry.name.lower() == 'cons':
            continue
        old = filename(entry)
        if old not in mapping:
            mapping[old] = f'mod_{i:02}_{salt}.3db'
            child(root, old).name = mapping[old]
        child(entry, 'File name').blob = mapping[old].encode('ascii') + b'\0'
    return mapping, crcs


def verify(original, result, modules, mapping, crcs):
    assert module_names(result) == [name.lower() for name in MODULES]
    fixed = root_fixed(result)
    for expected in reversed(modules):
        hp = fixed.children.pop()
        assert hp.name == expected.name
        assert [(n.name, n.blob) for n in hp.children] == [(n.name, n.blob) for n in expected.children]

    # Compare every original branch and leaf in order, allowing only private ID changes.
    for a, b in zip(walk(original), walk(result), strict=True):
        assert b.name == mapping.get(a.name, a.name) and len(a.children) == len(b.children), a.name
        if a.name.lower() == 'file name':
            old = a.blob.split(b'\0', 1)[0].decode('ascii')
            assert b.blob == mapping[old].encode('ascii') + b'\0'
            child(result, mapping[old])
        elif a.name.lower() in ('vmeshref', 'vwiredata'):
            old = struct.unpack_from('<I', a.blob, 4)[0]
            assert struct.unpack_from('<I', b.blob, 4)[0] == crcs[old]
            assert a.blob[:4] == b.blob[:4] and a.blob[8:] == b.blob[8:]
        else:
            assert a.blob == b.blob, a.name


def main():
    with AUDIT.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f, delimiter=';'))
    donor = next(Path(r['DA_archetype']) for r in rows if r['Nickname'] == 'li_elite')
    reference = donor.read_bytes()
    fixed = root_fixed(read_tree(reference)[1][0])
    modules = [child(fixed, name) for name in MODULES]
    for hp in modules:
        assert child(hp, 'Position').blob == bytes(12)
        assert child(hp, 'Orientation').blob == struct.pack('<9f', 1,0,0, 0,1,0, 0,0,1)

    models = {}
    files = {}
    hashes = {}
    for row in rows:
        source = Path(row['DA_archetype']).resolve()
        if source in models:
            continue
        if not source.is_file():
            assert row['CMP status'] == 'missing CMP', source
            continue
        raw = source.read_bytes()
        hashes[source] = hashlib.sha256(raw).hexdigest()
        header, (root,) = read_tree(raw)
        present = module_names(root)
        if present == [name.lower() for name in MODULES]:
            models[source] = source
            continue
        assert not present and row['CMP status'] == 'no HpModule', source
        assert source.is_relative_to(GAME / 'DATA/SHIPS') and source.suffix.lower() == '.cmp'
        relative = source.relative_to(GAME)
        target = OUT / relative
        original = copy.deepcopy(root)
        root_fixed(root).children.extend(copy.deepcopy(modules))
        salt = secrets.token_hex(6)
        mapping, crcs = salt_resources(root, salt)
        output = write_tree(header, [root])
        verify(original, read_tree(output)[1][0], modules, mapping, crcs)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as f:
            f.write(output)
        assert target.read_bytes() == output
        models[source] = target
        files[relative.as_posix()] = dict(
            nicknames=[r['Nickname'] for r in rows if Path(r['DA_archetype']) == source],
            source=str(source), source_sha256=hashes[source], sha256=hashlib.sha256(output).hexdigest(),
            salt=salt, resource_mapping=mapping, mesh_crc=crcs)

    for path, digest in hashes.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path
    package = OUT / 'hp_modules.zip'
    with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED) as z:
        for name in files:
            z.write(OUT / name, name)
    with zipfile.ZipFile(package) as z:
        assert z.namelist() == list(files) and z.testzip() is None
        for name, item in files.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == item['sha256']
    manifest = dict(reference=str(donor), reference_sha256=hashlib.sha256(reference).hexdigest(),
                    added=MODULES, owner='Root', kind='Fixed', files=files,
                    zip_sha256=hashlib.sha256(package.read_bytes()).hexdigest())
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    with (OUT / 'coverage.csv').open('x', encoding='utf-8-sig', newline='') as f:
        report = csv.writer(f, delimiter=';')
        report.writerow(['Set', 'Nickname', 'Before', 'After', 'Original CMP', 'Checked CMP'])
        for row in rows:
            source = Path(row['DA_archetype']).resolve()
            after = 'complete' if source in models else 'missing CMP'
            report.writerow([row['Set'], row['Nickname'], row['CMP status'], after, source, models.get(source)])
    print(len(files), 'models exported to', package)


if __name__ == '__main__':
    main()
