"""Install reviewed LODs for all nine super-asteroid skins through DataFolder.

Prepare a narrow patch against current Solar data, retaining every gameplay
property. Original CMPs are authoring sources, not disposable build backups.
No executable replacement, world generation, shader edit or game launch.
"""
from pathlib import Path
import argparse
import difflib
import json
import re
import shutil
import struct

import native_asteroid_lods as a
from check_native_asteroid_lods import load_levels
from install_native_asteroid_om15 import folder, file_hash, safe, set_value, solar_blocks

OUT = a.OUT / 'super_install'
PLAN = OUT / 'installation.json'
SOLAR = 'solar/solararch.ini'
ORIGINALS = a.OUT / 'source_originals'
RANGES_PLAN = OUT / 'ranges.json'
SUPER_RANGES = '0, 1000, 2000, 4000, 6000, 8000, 10000, 15000'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def matches(items):
    for name, expected in items.items():
        assert file_hash(Path(name)) == expected, name


def validate_model(source, output, record):
    _, roots, parts = load_levels(output)
    assert all(len(p['levels']) == 7 for p in parts), output
    result = a.verify_export(source, output, parts)
    assert [sum(len(g['corners']) for p in parts for g in p['levels'][i]) for i in range(7)] == record['levels']
    vertices = [0] * 7
    for path, node in a.walk(roots):
        if path.lower().endswith('/vmeshref'):
            level = int(re.search(r'/Level(\d+)/', path, re.I)[1])
            vertices[level] += struct.unpack_from('<H', node.blob, 10)[0]
    assert vertices == record['vertices'] and all(x > y for x, y in zip(vertices, vertices[1:]))
    return dict(result, parts=len(parts), vertices=vertices, triangles=record['levels'])


def prepare():
    if PLAN.exists():
        assert not read(PLAN)['installed'], 'Already installed; use --verify'
    assert shutil.disk_usage(a.ROOT).free > 128 * 1024**2, 'Insufficient staging space'
    manifest = read(a.OUT / 'manifest.json')
    checks = read(a.OUT / 'checks.json')
    package = read(a.OUT / 'package_check.json')
    assert package['passed'] and not checks['game_launched']
    records = {p: r for p, r in manifest['models'].items() if r['kind'] == 'super'}
    assert len(records) == 9
    live, stage, originals = folder(a.GAME), folder(OUT / 'stage'), folder(ORIGINALS)
    OUT.mkdir(parents=True, exist_ok=True)
    sources = {str(a.OUT / n): file_hash(a.OUT / n) for n in ('manifest.json', 'checks.json', 'package_check.json')}
    guards, models, files = {}, {}, {}
    for rel, r in records.items():
        current = live.data_path(rel)
        assert file_hash(current) == r['source_sha256'], 'Original changed: ' + rel
        source = Path(r['installed_trial_path']) if r.get('staged_copy_removed') else Path(r['path'])
        assert file_hash(source) == r['sha256'] == checks['models'][rel]['sha256'] == package['models'][rel]['sha256'], rel
        assert package['models'][rel]['native_buffers_exact'] and package['models'][rel]['wire_geometry_exact']
        assert checks['models'][rel]['only_switch2_changed_after_render']
        sources[str(source)] = r['sha256']
        for name, expected in checks['models'][rel]['material_hashes'].items():
            assert file_hash(Path(name)) == expected, name
            if Path(name).resolve() != current.resolve(): guards[name] = expected
        sur = current.with_suffix('.sur')
        assert sur.is_file()
        guards[str(sur)] = file_hash(sur)
        saved = safe(originals.data_path(rel), ORIGINALS)
        if saved.exists():
            assert file_hash(saved) == r['source_sha256']
        else:
            originals.sync_data_file(rel, current.read_bytes())
        assert file_hash(saved) == r['source_sha256']
        target = safe(stage.data_path(rel), OUT)
        stage.sync_data_file(rel, source.read_bytes())
        result = validate_model(saved, target, r)
        models[rel] = dict(source_original=str(saved), source_sha256=r['source_sha256'],
            sha256=r['sha256'], salt=r['salt'], resource_mapping=r['resource_mapping'],
            package_source=str(source), remove_package=not r.get('staged_copy_removed', False), **result)
        files[rel] = dict(before=r['source_sha256'], after=r['sha256'], stage=str(target))
    changes = {c['nickname']: c for c in manifest['configuration_changes'] if c['model'] in records}
    assert len(changes) == 20
    before = live.data_path(SOLAR).read_bytes()
    text = before.decode('cp1251')
    edits, intervals = [], {}
    for kind, values, match in a.sections(text):
        rel = values.get('da_archetype', [''])[0].replace('\\', '/').lower()
        if kind != 'solar' or rel not in records: continue
        name = values['nickname'][0]
        assert name not in intervals and name in changes, name
        change = changes[name]
        assert change['model'] == rel and values['lodranges'] == [change['old']], name
        block = set_value(match[0], 'LODranges', change['new'])
        if 'minspeclod' not in values:
            block = re.sub(r'(?im)^(LODranges[^\r\n]*)(\r?\n)', lambda m: m[1]+m[2]+'MinSpecLOD = 0'+m[2], block, count=1)
        else:
            assert values['minspeclod'] == ['0'], name
        ranges = [float(v) for v in change['new'].split(',')]
        assert len(ranges) == 8 and ranges == sorted(ranges)
        assert ranges[-1] == float(change['old'].split(',')[-1])
        intervals[name] = [dict(level=i, from_m=round(lo*.700208, 2), to_m=round(hi*.700208, 2),
            vertices=records[rel]['vertices'][i]) for i, (lo, hi) in enumerate(zip(ranges, ranges[1:])) if hi > lo]
        edits.append((match.start(), match.end(), block))
    assert set(intervals) == set(changes)
    for lo, hi, block in reversed(edits): text = text[:lo]+block+text[hi:]
    after = text.encode('cp1251')
    strip = lambda b: re.sub(rb'(?im)^(?:LODranges|MinSpecLOD)\s*=.*\r?\n', b'', b)
    assert strip(before) == strip(after), 'Non-LOD Solar data changed'
    old_blocks, new_blocks = solar_blocks(before.decode('cp1251')), solar_blocks(text)
    for name, (_, block) in old_blocks.items():
        new = new_blocks[name][1]
        if name not in changes: assert block == new, name
        else:
            assert [v for k, v, _ in a.sections(block) if k == 'collisiongroup'] == [v for k, v, _ in a.sections(new) if k == 'collisiongroup']
    stage.sync_data_file(SOLAR, after)
    files[SOLAR] = dict(before=a.digest(before), after=a.digest(after), stage=str(stage.data_path(SOLAR)))
    # Confirm all registered uses of these shared CMPs are covered, across every
    # active Solar config; existing OM15 trial archetypes already have seven LODs.
    for _, values, _ in a.sections((a.GAME / 'bin/freelancer.ini').read_text(encoding='cp1251')):
        for path in values.get('solar', []):
            rel = path.replace('\\', '/').lower()
            if rel == SOLAR: continue
            config = live.data_path(rel)
            for kind, values, _ in a.sections(config.read_text(encoding='cp1251')):
                assert kind != 'solar' or values.get('da_archetype', [''])[0].replace('\\', '/').lower() not in records, config
            guards[str(config)] = file_hash(config)
    # Guard all ordinary asteroid assets, existing OM15 trial, live system and
    # field INIs, plus the current renderer. None are part of this installation.
    for rel, r in manifest['models'].items():
        if rel not in records: guards[str(live.data_path(rel))] = file_hash(live.data_path(rel))
    trial = read(a.OUT / 'om15_trial/installation.json')
    for rel in trial['files']:
        if rel != SOLAR: guards[str(live.data_path(rel))] = file_hash(live.data_path(rel))
    for path in (a.GAME / 'DATA').rglob('*.ini'):
        if path.resolve() != live.data_path(SOLAR).resolve(): guards[str(path)] = file_hash(path)
    for name in ('freelancer.exe', 'RP9.dll', 'Common.dll', 'Server.dll', 'Shading.dll', 'nomad_legacy_engine.ini'):
        guards[str(a.GAME / 'bin' / name)] = file_hash(a.GAME / 'bin' / name)
    for path in (a.GAME / 'DATA_EXTRA/SHADERS').glob('*.hlsl'): guards[str(path)] = file_hash(path)
    guards[str(a.PL / 'templates/solar/asteroid.py')] = file_hash(a.PL / 'templates/solar/asteroid.py')
    guards[str(a.PL / 'templates/solar/gas_crystal.py')] = file_hash(a.PL / 'templates/solar/gas_crystal.py')
    (OUT / 'solararch.patch').write_text(''.join(difflib.unified_diff(
        before.decode('cp1251').replace('\r\n', '\n').splitlines(True), text.replace('\r\n', '\n').splitlines(True),
        fromfile=str(live.data_path(SOLAR)), tofile=str(stage.data_path(SOLAR)))), encoding='utf-8')
    helpers = [Path(__file__), Path(a.__file__), Path(__file__).with_name('check_native_asteroid_lods.py'),
        Path(__file__).with_name('install_native_asteroid_om15.py'), a.PL / 'tools/data_folder.py']
    plan = dict(installed=False, game_launched=False, models=models, changes=list(changes.values()),
        lod_intervals=intervals, sources=sources, guards=guards, files=files,
        helpers={str(p): file_hash(p) for p in helpers})
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('READY: 9 super CMPs, 20 primary Solar definitions; originals archived; LOD0/parts/materials/SUR verified')


def verify(plan):
    live = folder(a.GAME)
    ranges = read(RANGES_PLAN) if RANGES_PLAN.exists() else {}
    if not ranges.get('installed'):
        ranges = ranges.get('history', [{}])[-1]
    for rel, record in plan['files'].items():
        expected = record['after']
        if rel == SOLAR and ranges.get('installed'):
            assert ranges.get('baseline', ranges['before']) == expected
            expected = ranges['after']
        assert file_hash(live.data_path(rel)) == expected, rel
    matches(plan['guards'])
    for rel, record in plan['models'].items():
        original = Path(record['source_original'])
        assert file_hash(original) == record['source_sha256']
        validate_model(original, live.data_path(rel), dict(levels=record['triangles'], vertices=record['vertices']))
    print('PASS installed hashes, all super LOD structures, exact LOD0/gameplay leaves, preserved SUR/materials/other content')


def configure_ranges(apply=False):
    """Explicit user-requested config-only distances, including the OM15 trial."""
    live, stage = folder(a.GAME), folder(OUT / 'stage')
    target = safe(live.data_path(SOLAR), a.GAME / 'DATA')
    staged = safe(stage.data_path(SOLAR), OUT / 'stage')
    if apply:
        change = read(RANGES_PLAN)
        assert not change['installed'] and file_hash(Path(__file__)) == change['tool']
        assert file_hash(target) == change['before'] and file_hash(staged) == change['after']
        before, after = target.read_bytes(), staged.read_bytes()
        try:
            live.sync_data_file(SOLAR, after)
            assert target.read_bytes() == after
        except BaseException:
            live.sync_data_file(SOLAR, before)
            raise
        change['installed'] = True
        RANGES_PLAN.write_text(json.dumps(change, indent=2), encoding='utf-8')
        stage.remove_data_file(SOLAR)
        print('INSTALLED config-only LODranges for', len(change['archetypes']), 'super archetypes:', SUPER_RANGES)
        return
    plan = read(PLAN)
    previous = read(RANGES_PLAN) if RANGES_PLAN.exists() else {}
    if not previous.get('installed'):
        previous = previous.get('history', [{}])[-1]
    baseline = plan['files'][SOLAR]['after']
    assert not previous or previous.get('baseline', previous['before']) == baseline
    assert plan['installed'] and file_hash(target) == previous.get('after', baseline)
    # The user's correction retains the original far cutoff, including the
    # existing OM15 trial. Never derive it from the mistyped 150000 revision.
    original = {c['nickname']: c['old'] for c in plan['changes']}
    before = target.read_bytes()
    text = before.decode('cp1251')
    changes, edits = [], []
    for kind, values, match in a.sections(text):
        name = values.get('nickname', [''])[0]
        if kind != 'solar' or '_mineast_super' not in name: continue
        model = values['da_archetype'][0].replace('\\', '/').lower()
        assert model in plan['models'] or model == 'solar/asteroids_mod/om15/lod_trial/om15_ast_super.cmp', model
        source_name = name.removesuffix('_lod_om15')
        assert float(original[source_name].split(',')[-1]) == float(SUPER_RANGES.split(',')[-1]) == 15000
        block = set_value(match[0], 'LODranges', SUPER_RANGES)
        assert set_value(block, 'LODranges', values['lodranges'][0]) == match[0]
        edits.append((match.start(), match.end(), block))
        changes.append(dict(nickname=name, previous=values['lodranges'][0], current=SUPER_RANGES))
    assert len(changes) == len({c['nickname'] for c in changes}) == 22
    for lo, hi, block in reversed(edits): text = text[:lo]+block+text[hi:]
    after = text.encode('cp1251')
    assert re.sub(rb'(?im)^LODranges\s*=.*', b'', before) == re.sub(rb'(?im)^LODranges\s*=.*', b'', after)
    stage.sync_data_file(SOLAR, after)
    (OUT / 'ranges.patch').write_text(''.join(difflib.unified_diff(
        before.decode('cp1251').replace('\r\n', '\n').splitlines(True), text.replace('\r\n', '\n').splitlines(True),
        fromfile=str(target), tofile=str(staged))), encoding='utf-8')
    RANGES_PLAN.write_text(json.dumps(dict(installed=False, game_launched=False,
        before=a.digest(before), after=a.digest(after), tool=file_hash(Path(__file__)),
        baseline=baseline, original_far_cutoff_preserved=True,
        history=previous.get('history', [])+[{k:v for k,v in previous.items() if k != 'history'}] if previous else [],
        archetypes=changes), indent=2), encoding='utf-8')
    print('READY: only 22 LODranges values; all seven intervals are non-empty:', SUPER_RANGES)


def cleanup(plan):
    stage, package = folder(OUT / 'stage'), folder(a.OUT / 'package')
    removed = []
    for rel, record in plan['files'].items():
        path = safe(stage.data_path(rel), OUT / 'stage')
        assert file_hash(path) == record['after']
        size = path.stat().st_size
        stage.remove_data_file(rel)
        removed.append(dict(path=str(path), bytes=size))
    for rel, record in plan['models'].items():
        if not record['remove_package']: continue
        path = safe(Path(record['package_source']), a.OUT / 'package')
        assert path == package.data_path(rel) and file_hash(path) == record['sha256']
        size = path.stat().st_size
        package.remove_data_file(rel)
        removed.append(dict(path=str(path), bytes=size))
    return removed


def apply():
    plan = read(PLAN)
    assert not plan['installed']
    matches(plan['helpers']); matches(plan['sources']); matches(plan['guards'])
    live = folder(a.GAME)
    before, after, touched = {}, {}, []
    for rel, record in plan['files'].items():
        target = safe(live.data_path(rel), a.GAME / 'DATA')
        source = safe(Path(record['stage']), OUT / 'stage')
        assert file_hash(target) == record['before'] and file_hash(source) == record['after'], rel
        before[rel], after[rel] = target.read_bytes(), source.read_bytes()
    try:
        for rel, content in after.items():
            touched.append(rel)
            live.sync_data_file(rel, content)
        verify(plan)
    except BaseException:
        for rel in reversed(touched): live.sync_data_file(rel, before[rel])
        raise
    before.clear(); after.clear()
    plan['installed'] = True
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    plan['cleanup'] = cleanup(plan)
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('INSTALLED all 9 super models / 20 archetypes; cleaned', sum(r['bytes'] for r in plan['cleanup']), 'staged bytes; no game launch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true')
    mode.add_argument('--verify', action='store_true')
    mode.add_argument('--ranges', action='store_true')
    mode.add_argument('--apply-ranges', action='store_true')
    args = parser.parse_args()
    if args.ranges: configure_ranges()
    elif args.apply_ranges: configure_ranges(apply=True)
    elif args.verify: verify(read(PLAN))
    elif args.apply: apply()
    else: prepare()
