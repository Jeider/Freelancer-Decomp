"""Offline test. Run with python -I -B -S. No Pythonlancer startup or DATA writes."""
import argparse
import ast
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
PL = GAME / 'Assets/Pythonlancer'
WORK = ROOT / 'out/asteroid_debris'
MAT = 'a4f96b311445efebeb9349e751ee2a5eb205c086765c0c63ca23ded1a74aec5b'


def module(name, file=None):
    mod = ModuleType(name)
    sys.modules[name] = mod
    if file:
        mod.__file__ = str(file)
        exec(compile(file.read_bytes(), str(file), 'exec'), vars(mod))
    return mod


def sections(content, header):
    result = []
    for block in content.split('[' + header + ']')[1:]:
        data = {}
        for line in block.split('[', 1)[0].splitlines():
            if '=' in line:
                key, value = line.split('=', 1)
                data[key.strip()] = value.strip()
        result.append(data)
    return result


def indices(system):
    path = PL / 'universe/systems' / (system + '.py')
    classes = ast.parse(path.read_bytes()).body
    for cls in classes:
        if isinstance(cls, ast.ClassDef) and any(isinstance(base, ast.Attribute) and
                                                base.attr == 'DebrisZone' for base in cls.bases):
            for item in cls.body:
                if isinstance(item, ast.Assign) and item.targets[0].id == 'INDEX':
                    yield ast.literal_eval(item.value)
                    break
            else:
                raise ValueError(cls.name)


def check_fields(fields, debris, large):
    counts = Counter()
    groups = {}
    for name in debris.SYSTEMS:
        system = SimpleNamespace(SYSTEMS_ROOT='SYSTEMS_MOD', NAME=name, IS_STORY=False)
        for index in indices(name):
            field = fields.DebrisDefinition(system, SimpleNamespace(INDEX=index))
            field.add_exclusion('test_clearance')
            data = field.get_file_content()
            assert 'test_clearance' in data and 'comm_scrap_metal' in data
            assert 'shape = debris_tri' in data and fields.ORDINARY_WORLD_DEBRIS_FIELD_DUST in data
            far, = sections(data, 'FarRocks')
            assert far['type'] == 'debris' and far['procedural_debris'] == '1'
            assert far['far_dist'] == '55000' and far['start_dist'] == '4500'
            near = sections(data, 'DynamicAsteroids')
            live = sections(data, 'ServerDynamicAsteroids')
            assert len(near) == len(live) == 4
            block = []
            for slot, (visual, solar) in enumerate(zip(near, live)):
                assert visual['count'] == '0' and visual['decoration_lod'] == '1'
                assert solar['asteroid'] == 'srv_' + visual['asteroid']
                assert int(solar['seed']) == 801 + slot
                assert int(solar['count']) == (20, 20, 20, 8)[slot]
                number = int(visual['asteroid'].removeprefix('din_debris_d'))
                if large:
                    assert 145 <= number <= 204
                    assert (number - 145) // 6 % 2 == slot % 2
                else:
                    assert (number - 97) % 24 // 6 == slot
                block.append(visual['asteroid'])
            if large:
                sheets = {(int(name.split('_d')[-1]) - 145) // 6 for name in block}
                assert len(sheets) == 4
            counts.update(block)
            groups[f'zone_{name}_deb{index}_debris'] = tuple(block)
    assert len(groups) == len(set(groups.values())) == 52
    assert set(counts) == set(debris.MODELS)
    assert set(counts.values()) == ({3, 4} if large else {4, 5})
    if large:
        # A given pair should only appear together in one field.
        pairs = Counter(pair for group in groups.values() for pair in combinations(sorted(group), 2))
        assert len(pairs) == 312 and max(pairs.values()) == 1
    for name, story in [('rh_biz', True), ('omicron2', False)]:
        system = SimpleNamespace(SYSTEMS_ROOT='SYSTEMS_MOD', NAME=name, IS_STORY=story)
        text = fields.DebrisDefinition(system, None).get_file_content()
        assert 'din_debris_xlarge_A' in text and 'procedural_debris' not in text
    system = SimpleNamespace(SYSTEMS_ROOT='SYSTEMS_MOD', NAME='om15', IS_STORY=False)
    field = fields.Omega15AsteroidDefinition(system, None)
    field.DYNAST = field.BELT = True
    content = field.get_file_content()
    assert 'procedural_debris' not in content and 'decoration_lod' not in content
    assert 'srv_ast_om15_normal_a' in content
    return groups


def check_sync(debris, folder):
    class MemoryFolder(folder.DataFolder):
        def __init__(self):
            super().__init__(root=GAME)
            self.files = {}

        def sync_data_file(self, relative, content):
            self.files[relative.lower()] = content

    data = MemoryFolder()
    # The static launch configurations register the two generated catalogs.
    for name in ('freelancer.ini', 'freelan_en.ini'):
        cfg = (GAME / 'bin' / name).read_bytes()
        for kind, file in [(b'solar', b'debris_solars'), (b'asteroids', b'debris_dynamics')]:
            assert cfg.lower().count(kind + b' = solar\\' + file + b'.ini') == 1
    data.build_to_folder = 'no_output'
    data.files.clear()
    debris.sync(data)
    assert not data.files
    data.build_to_folder = None
    debris.sync(data)
    return data.files


def check_models(files, large):
    numbers = range(145, 205) if large else range(97, 145)
    assert len(files) == 2 * len(numbers) + 2
    near = sections(files['solar/debris_dynamics.ini'], 'DynamicAsteroid')
    live = sections(files['solar/debris_solars.ini'], 'Solar')
    assert len(near) == len(live) == len(numbers)
    mat = GAME / 'DATA/SOLAR/ASTEROIDS_MOD/DEBRIS/dyn_debris.mat'
    assert hashlib.sha256(mat.read_bytes()).hexdigest() == MAT
    folder = WORK / ('release_02' if large else 'release_01')
    release = json.loads((folder / 'release.json').read_text(encoding='utf-8'))
    # The original release_02 stays intact. A LOD-only re-export has its own salt.
    if large and release['switch'][1] == 180:
        manifest = WORK / 'integration/surface/release.json'
        release = json.loads(manifest.read_text(encoding='utf-8'))
    boundary = 800 if large else 180
    assert release['switch'] == [0, boundary, 1000000]
    models = {m['name'].lower(): m for m in release['models']}
    totals = [0, 0]
    for number, (a, b) in enumerate(zip(near, live), numbers.start):
        assert a['nickname'] == f'din_debris_d{number}' and b['nickname'] == 'srv_' + a['nickname']
        assert b['type'] == 'SERVER_ASTEROID' and b['LODranges'] == f'0, {boundary}, 6000'
        assert b['destructible'] == 'true' and b['distance_render'] == '6000'
        for key in ('DA_archetype', 'material_library', 'mass', 'hit_pts', 'explosion_arch'):
            assert a[key] == b[key]
        assert a['material_library'].replace('\\', '/') == 'solar/asteroids_mod/debris/dyn_debris.mat'
        path = a['DA_archetype'].replace('\\', '/')
        assert path.endswith(f'/dyn_debris_d{number}.3db')
        m = models[f'd{number}']
        assert hashlib.sha256(files[path]).hexdigest() == m['sha256']
        assert hashlib.sha256(files[path[:-3] + 'sur']).hexdigest() == m['sur_sha256']
        assert len(m['resources']) == 2
        for lod, resource in enumerate(m['resources']):
            totals[lod] += resource['triangles']
        if large:
            assert m['length'] == (200 if (number - 145) // 6 % 2 == 0 else 100)
            assert 0 < m['resources'][1]['triangles'] < m['resources'][0]['triangles']
        else:
            assert 48 <= m['resources'][1]['triangles'] <= 128
    return totals


def check_installed(groups, files, report):
    """Read back the models independently of the user's INI generation."""
    data = GAME / 'DATA'
    matched = 0
    for path, content in files.items():
        if path.endswith(('.sur', '.3db')):
            assert (data / path).read_bytes() == content, path
            matched += 1
    print('PASS', matched, 'installed model files match Pythonlancer and the release')

    catalogs = {}
    for name, section in [('debris_dynamics', 'DynamicAsteroid'), ('debris_solars', 'Solar')]:
        path = 'solar/' + name + '.ini'
        actual = sections((data / path).read_text('utf-8-sig'), section)
        expected = sections(files[path], section)
        catalogs[name] = dict(entries=len(actual), matches=actual == expected)
        if actual != expected and len(actual) == len(expected):
            changes = Counter()
            for old, new in zip(actual, expected):
                for key in old.keys() | new.keys():
                    if old.get(key) != new.get(key):
                        changes[f'{key} {old.get(key)} -> {new.get(key)}'] += 1
            catalogs[name]['changes'] = dict(changes)

    active = {}
    pending = []
    for zone, expected in groups.items():
        path = data / 'SOLAR/ASTEROIDS_MOD/GENERATED' / (zone.removeprefix('zone_') + '.ini')
        field = path.read_text('utf-8-sig')
        near = sections(field, 'DynamicAsteroids')
        live = sections(field, 'ServerDynamicAsteroids')
        local = tuple(item['asteroid'] for item in near)
        server = tuple(item['asteroid'] for item in live)
        active[zone] = dict(local=local, server=server)
        if local != expected or server != tuple('srv_' + model for model in expected):
            pending.append(zone)
            continue
        assert all(item['decoration_lod'] == '1' and item['count'] == '0' for item in near)
        assert [int(item['seed']) for item in live] == [801, 802, 803, 804]
        assert [int(item['count']) for item in live] == [20, 20, 20, 8]
        far, = sections(field, 'FarRocks')
        assert far['type'] == 'debris' and far['procedural_debris'] == '1'

    ready = not pending and all(row['matches'] for row in catalogs.values())
    state = dict(ready=ready, models=matched // 2, catalogs=catalogs, pending=pending, fields=active)
    report.write_text(json.dumps(state, indent=2), encoding='utf-8')
    print('Current DATA', catalogs, 'fields matching', len(groups) - len(pending), '/', len(groups))
    if not ready:
        raise SystemExit('Model files installed. Waiting for Pythonlancer generation by the user.')


def main():
    if not sys.flags.isolated or not sys.flags.no_site or not __debug__:
        raise SystemExit('Run python -I -B -S without -O')
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=PL)
    parser.add_argument('--large', action='store_true')
    parser.add_argument('--installed', action='store_true')
    args = parser.parse_args()
    source = args.source.resolve()
    module('settings')
    module('world')
    names = module('world.names')
    names.roid = lambda item: 'test_' + item
    for item in ('NIOBIUM', 'DIAMONDS', 'BERILIUM', 'PLUMBUM', 'URANIUM', 'SILVER', 'GOLD'):
        setattr(names, item, item.lower())
    module('text')
    module('text.dividers').SINGLE_DIVIDER = '\n'
    module('universe')
    package = module('universe.content')
    debris = module('universe.content.debris', source / 'universe/content/debris.py')
    package.debris = debris
    fields = module('asteroid_definition', source / 'universe/content/asteroid_definition.py')
    folder = module('data_folder', source / 'tools/data_folder.py')
    large = args.large or 'din_debris_d145' in debris.MODELS
    groups = check_fields(fields, debris, large)
    files = check_sync(debris, folder)
    totals = check_models(files, large)
    print('PASS 52 fields,', len(debris.MODELS), 'matching server and local meshes, four models per field')
    print('PASS two static launch configs,', 2 * len(debris.MODELS), 'matching assets, LOD0/1 triangles', totals)
    report = WORK / 'integration' / 'fields.json'
    if large:
        report = WORK / 'integration/surface/fields.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(dict(source=str(source), triangles=totals, groups=groups), indent=2))
    if args.installed:
        check_installed(groups, files, report.with_name('active_fields.json'))


if __name__ == '__main__':
    main()
