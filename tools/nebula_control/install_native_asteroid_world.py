"""Install native asteroid LOD assets and proportional Solar ranges for Pythonlancer.

Only models and existing Solar LOD keys change. Fields, spawners, native physics,
draw code and Pythonlancer placement/generation remain untouched.
"""
from pathlib import Path
import argparse
import difflib
import json
import math
import os
import re
import shutil
import struct

import native_asteroid_lods as a
from check_native_asteroid_lods import load_levels
from install_native_asteroid_om15 import folder, file_hash, safe, set_value
from audit_native_asteroid_world import OUT
from build_native_asteroid_world import EXCLUDE

PLAN = OUT / 'installation.json'
ORIGINALS = a.OUT / 'source_originals'
BASE = [0, 1000, 2000, 4000, 6000, 8000, 10000, 15000]


def read(path): return json.loads(path.read_text(encoding='utf-8'))


def matches(records):
    for name, expected in records.items(): assert file_hash(Path(name)) == expected, name


def ranges_for(count, far):
    assert 1 <= count <= 7 and math.isfinite(far) and far > 0
    # Resample the accepted seven-level curve when a model has fewer real LODs.
    values = []
    for i in range(count):
        position = i * 7 / count
        index = int(position)
        weight = BASE[index] + (BASE[index+1]-BASE[index])*(position-index)
        values.append(round(weight * far / BASE[-1], 2))
    values.append(far)
    assert len(values) == count+1 and all(x < y for x, y in zip(values, values[1:]))
    return ', '.join(format(v, '.8g') for v in values)


def validate(original, output, expected):
    _, roots, parts = load_levels(output)
    count = len(expected['levels'])
    assert all(len(p['levels']) == count for p in parts)
    result = a.verify_export(original, output, parts)
    actual = [sum(len(g['corners']) for p in parts for g in p['levels'][i]) for i in range(count)]
    assert actual == expected['levels']
    vertices = [0] * count
    for name, node in a.walk(roots):
        if name.lower().endswith('/vmeshref'):
            level = int(name.split('/Level')[-1].split('/')[0])
            vertices[level] += struct.unpack_from('<H', node.blob, 10)[0]
    assert vertices == expected['vertices'] and all(x > y for x, y in zip(vertices, vertices[1:]))
    return dict(result, parts=len(parts), vertices=vertices)


def prepare():
    if PLAN.exists(): assert not read(PLAN)['installed'], 'Already installed'
    assert shutil.disk_usage(a.ROOT).free > 256*1024**2
    inventory = read(OUT / 'inventory.json')
    old = read(a.OUT / 'manifest.json')['models']
    extra = read(OUT / 'additional/manifest.json')['models']
    reports = read(a.OUT / 'checks.json')['models'] | read(OUT / 'additional/checks.json')['models']
    package = read(a.OUT / 'package_check.json')
    assert package['passed'] and not inventory['missing']
    records = old | extra
    trial = read(a.OUT / 'om15_trial/installation.json')
    aliases = {target: r['source_model'] for target, r in trial['models'].items()}
    assert set(inventory['models']) <= set(records) | set(aliases) | set(EXCLUDE)
    matches(inventory['inputs']); matches(inventory['source_inputs'])
    live, stage, original = folder(a.GAME), folder(OUT / 'stage'), folder(ORIGINALS)
    sources, guards, models, files, unchanged, cleanup_packages = {}, {}, {}, {}, {}, []
    selected = {rel: r for rel, r in records.items() if len(r['levels']) > 1}
    for rel, r in records.items():
        current = safe(live.data_path(rel), a.GAME / 'DATA')
        if rel not in selected:
            unchanged[rel] = 'No safe reduction in reviewed package; single original level retained'
            guards[str(current)] = file_hash(current)
            continue
        source_hash = file_hash(current)
        assert source_hash in (r['sha256'], r['source_sha256']), 'Model changed: '+rel
        saved = safe(original.data_path(rel), ORIGINALS)
        if saved.exists(): assert file_hash(saved) == r['source_sha256'], saved
        else:
            assert source_hash == r['source_sha256']
            original.sync_data_file(rel, current.read_bytes())
        assert reports[rel]['sha256'] == r['sha256'], rel
        if rel in old:
            assert package['models'][rel]['sha256'] == r['sha256']
            assert package['models'][rel]['native_buffers_exact'] and package['models'][rel]['wire_geometry_exact']
        for name, expected in reports[rel]['material_hashes'].items():
            if Path(name).resolve() == current.resolve(): assert file_hash(saved) == expected
            else:
                assert file_hash(Path(name)) == expected, name
                guards[name] = expected
        source = current
        if source_hash != r['sha256']:
            source = Path(r['installed_trial_path']) if r.get('staged_copy_removed') else Path(r['path'])
            assert file_hash(source) == r['sha256'], source
            sources[str(source)] = r['sha256']
            target = safe(stage.data_path(rel), OUT)
            stage.sync_data_file(rel, source.read_bytes())
            files[rel] = dict(before=source_hash, after=r['sha256'], stage=str(target))
            result = validate(saved, target, r)
            if not r.get('staged_copy_removed'):
                root = OUT / 'additional/package' if rel in extra else a.OUT / 'package'
                assert safe(source, root) == folder(root).data_path(rel)
                cleanup_packages.append(dict(root=str(root), relative=rel, sha256=r['sha256']))
        else:
            result = validate(saved, current, r)
        sur = current.with_suffix('.sur')
        guards[str(sur)] = file_hash(sur)
        models[rel] = dict(sha256=r['sha256'], source_original=str(saved), source_sha256=r['source_sha256'],
            levels=r['levels'], salt=r['salt'], resource_mapping=r['resource_mapping'], **result)
    # Existing OM15 trial resources are still referenced by its system/field.
    # They receive the same range policy, without rewriting or duplicating them.
    for target, source in aliases.items():
        assert file_hash(live.data_path(target)) == models[source]['sha256']
        guards[str(live.data_path(target))] = file_hash(live.data_path(target))
        guards[str(live.data_path(target).with_suffix('.sur'))] = file_hash(live.data_path(target).with_suffix('.sur'))
    changes, coverage = [], []
    for config in sorted({e['file'] for e in inventory['registry']}):
        before = live.data_path(config).read_bytes()
        text = before.decode('cp1251'); edits = []
        for kind, values, match in a.sections(text):
            model = values.get('da_archetype', [''])[0].replace('\\', '/').lower()
            canonical = aliases.get(model, model)
            if canonical not in selected or kind != 'solar': continue
            name = values['nickname'][0]
            assert 'lodranges' in values and len(values['lodranges']) == 1, name
            far = float(values['lodranges'][0].split(',')[-1])
            new = ranges_for(len(selected[canonical]['levels']), far)
            row = dict(file=config, nickname=name, model=model, old=values['lodranges'][0], new=new, far=far,
                levels=len(selected[canonical]['levels']))
            coverage.append(row)
            block = set_value(match[0], 'LODranges', new)
            if 'minspeclod' not in values:
                block = re.sub(r'(?im)^(LODranges[^\r\n]*)(\r?\n)', lambda m:m[1]+m[2]+'MinSpecLOD = 0'+m[2], block, count=1)
            else: assert values['minspeclod'] == ['0'], name
            if block != match[0]: edits.append((match.start(), match.end(), block)); changes.append(row)
        if not edits: continue
        for lo, hi, block in reversed(edits): text = text[:lo]+block+text[hi:]
        after = text.encode('cp1251')
        strip = lambda b: re.sub(rb'(?im)^(?:LODranges|MinSpecLOD)\s*=.*\r?\n', b'', b)
        assert strip(before) == strip(after), 'Non-LOD configuration changed'
        stage.sync_data_file(config, after)
        files[config] = dict(before=a.digest(before), after=a.digest(after), stage=str(stage.data_path(config)))
        (OUT / (Path(config).name+'.patch')).write_text(''.join(difflib.unified_diff(
            before.decode('cp1251').replace('\r\n','\n').splitlines(True), text.replace('\r\n','\n').splitlines(True),
            fromfile=str(live.data_path(config)), tofile=str(stage.data_path(config)))), encoding='utf-8')
    # Includes unchanged fields, system placement, densities, exclusions and all
    # other live configuration. Model material and collision files are also pinned.
    targets = {live.data_path(rel).resolve() for rel in files}
    for path in (a.GAME / 'DATA').rglob('*.ini'):
        if path.resolve() not in targets: guards[str(path)] = file_hash(path)
    for rel in EXCLUDE:
        p = live.data_path(rel)
        if p.exists(): guards[str(p)] = file_hash(p)
    for name in ('freelancer.exe', 'RP9.dll', 'Common.dll', 'Server.dll', 'Shading.dll', 'nomad_legacy_engine.ini'):
        p = a.GAME / 'bin' / name; guards[str(p)] = file_hash(p)
    for p in (a.GAME / 'DATA_EXTRA/SHADERS').glob('*.hlsl'): guards[str(p)] = file_hash(p)
    guards.update(inventory['source_inputs'])
    helpers = [Path(__file__), Path(a.__file__), Path(__file__).with_name('check_native_asteroid_lods.py'),
        Path(__file__).with_name('install_native_asteroid_om15.py'), a.PL / 'tools/data_folder.py']
    sources.update({str(p):file_hash(p) for p in helpers})
    for p in (OUT/'inventory.json', a.OUT/'manifest.json', a.OUT/'checks.json', a.OUT/'package_check.json',
              OUT/'additional/manifest.json', OUT/'additional/checks.json'): sources[str(p)] = file_hash(p)
    plan = dict(installed=False, game_launched=False, models=models, aliases=aliases, files=files,
        changes=changes, coverage=coverage, original_far_cutoffs_preserved=True, sources=sources, guards=guards,
        unchanged_models=unchanged, excluded_non_rocks=EXCLUDE, cleanup_packages=cleanup_packages,
        legacy_fixed_lod_fields=[p for p,r in inventory['fields'].items() if any(d['count'] not in ([],['0']) for d in r['dynamic'])],
        systems=len(inventory['systems']), fields=len(inventory['fields']))
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'READY: {len(models)} LOD model families, {len(coverage)} Solar definitions, {len(changes)} range edits, {len(files)} changed files')
    print('Preserved far limits:', sorted({r['far'] for r in coverage}))


def verify(plan):
    live = folder(a.GAME)
    for rel, r in plan['files'].items(): assert file_hash(live.data_path(rel)) == r['after'], rel
    matches(plan['guards'])
    for rel, r in plan['models'].items():
        original = Path(r['source_original'])
        assert file_hash(original) == r['source_sha256']
        assert file_hash(live.data_path(rel)) == r['sha256']
        validate(original, live.data_path(rel), r)
    for config in {r['file'] for r in plan['coverage']}:
        entries = {v['nickname'][0]:v for kind,v,_ in a.sections(live.data_path(config).read_text(encoding='cp1251')) if kind=='solar'}
        for row in plan['coverage']:
            if row['file'] != config: continue
            values = entries[row['nickname']]['lodranges'][0]
            assert values == row['new'] and float(values.split(',')[-1]) == row['far']
            assert len(values.split(',')) == row['levels']+1
    print('PASS installed model hashes, LOD0/UV/ownership, per-part LODs, all range counts and original far limits; guarded files unchanged')


def cleanup(plan):
    removed = []
    stage = folder(OUT/'stage')
    for rel, r in plan['files'].items():
        p = safe(stage.data_path(rel), OUT/'stage'); assert file_hash(p) == r['after']
        removed.append(dict(path=str(p), bytes=p.stat().st_size)); stage.remove_data_file(rel)
    for r in plan['cleanup_packages']:
        package = folder(Path(r['root'])); p = safe(package.data_path(r['relative']), Path(r['root']))
        assert file_hash(p) == r['sha256']
        removed.append(dict(path=str(p), bytes=p.stat().st_size)); package.remove_data_file(r['relative'])
    # Probe binaries and expanded geometry only; retain the inspected renders.
    probe = OUT/'additional/gpu'
    for root, dirs, names in os.walk(safe(probe, OUT), followlinks=False):
        for name in dirs: safe(Path(root)/name, probe)
        for name in names:
            p = safe(Path(root)/name, probe)
            if p.suffix.lower() not in ('.exe','.obj','.lib','.exp','.pdb','.mesh'): continue
            old = p.stat(); assert p.stat().st_mtime_ns == old.st_mtime_ns
            removed.append(dict(path=str(p), bytes=old.st_size)); p.unlink()
    return removed


def apply():
    plan = read(PLAN); assert not plan['installed']
    matches(plan['sources']); matches(plan['guards'])
    live = folder(a.GAME); before, after, touched = {}, {}, []
    for rel, r in plan['files'].items():
        target = safe(live.data_path(rel), a.GAME/'DATA'); source = safe(Path(r['stage']), OUT/'stage')
        assert file_hash(target) == r['before'] and file_hash(source) == r['after'], rel
        before[rel], after[rel] = target.read_bytes(), source.read_bytes()
    try:
        for rel, content in after.items(): touched.append(rel); live.sync_data_file(rel, content)
        verify(plan)
    except BaseException:
        for rel in reversed(touched): live.sync_data_file(rel, before[rel])
        raise
    before.clear(); after.clear(); plan['installed'] = True
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    plan['cleanup'] = cleanup(plan)
    PLAN.write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('INSTALLED; removed', round(sum(r['bytes'] for r in plan['cleanup'])/1024**2, 2), 'MiB of staging/probe copies; no game launch')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--apply', action='store_true'); mode.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify: verify(read(PLAN))
    elif args.apply: apply()
    else: prepare()
