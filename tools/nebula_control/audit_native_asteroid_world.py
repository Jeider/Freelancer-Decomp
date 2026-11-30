"""Read-only inventory of asteroid use in Pythonlancer's registered systems."""
import ast
import collections
import json
from pathlib import Path
import native_asteroid_lods as a

OUT = a.OUT / 'pythonlancer'


def relpath(value):
    return value.replace('\\', '/').lower()


def registered_systems():
    # Read declarations, never instantiate UniverseManager (it synchronizes DATA).
    classes = {}
    source_names = []
    for file in ('universe/system.py', 'universe/sirius.py'):
        tree = ast.parse((a.PL / file).read_text(encoding='utf-8-sig'))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef): continue
            values = {}
            for item in node.body:
                if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
                    try: values[item.targets[0].id] = ast.literal_eval(item.value)
                    except (ValueError, TypeError): pass
            bases = [b.attr if isinstance(b, ast.Attribute) else b.id for b in node.bases if isinstance(b, (ast.Attribute, ast.Name))]
            classes[node.name] = (values, bases)
            if file.endswith('sirius.py'): source_names.append(node.name)
    def inherited(name, key):
        if name not in classes: return None
        values, bases = classes[name]
        if key in values: return values[key]
        for base in bases:
            value = inherited(base, key)
            if value is not None: return value
        return None
    return {inherited(n, 'NAME'): dict(root=inherited(n, 'SYSTEMS_ROOT'), folder=inherited(n, 'SYSTEM_FOLDER'),
        allow_sync=inherited(n, 'ALLOW_SYNC')) for n in source_names if inherited(n, 'NAME')}


def audit():
    assets = {}
    def parse(path):
        assets[str(path)] = a.digest(path.read_bytes())
        return list(a.sections(path.read_text(encoding='cp1251')))
    launch = parse(a.GAME / 'bin/freelancer.ini')
    configs = list(dict.fromkeys(relpath(p) for _, v, _ in launch for k in ('solar', 'asteroids') for p in v.get(k, [])))
    registry = {}; entries = []
    for rel in configs:
        for kind, v, _ in parse(a.GAME / 'DATA' / rel):
            if 'nickname' not in v or 'da_archetype' not in v: continue
            entry = dict(file=rel, kind=kind, nickname=v['nickname'][0].lower(),
                model=relpath(v['da_archetype'][0]), values=v)
            entries.append(entry); registry[entry['nickname']] = entry
    declared = registered_systems()
    universe_paths = [relpath(p) for _, v, _ in launch for p in v.get('universe', [])]
    assert universe_paths
    active = {}
    for rel in universe_paths:
        for kind, v, _ in parse(a.GAME / 'DATA' / rel):
            if kind == 'system': active[v['nickname'][0].lower()] = relpath(v['file'][0])
    systems, models, missing, fields = {}, {}, [], {}
    def use(name, system, via):
        entry = registry.get(name.lower())
        if entry is None:
            if via != 'object': missing.append(dict(name=name, system=system, via=via))
            return
        model = entry['model']
        if via == 'object' and not model.startswith(('solar/asteroids/', 'solar/asteroids_mod/')): return
        row = models.setdefault(model, dict(archetypes=set(), systems=set(), uses=set(), materials=set()))
        row['archetypes'].add(entry['nickname']); row['systems'].add(system); row['uses'].add(via)
        row['materials'].update(entry['values'].get('material_library', []))
    for name, declaration in declared.items():
        if name not in active: continue
        path = a.GAME / 'DATA/UNIVERSE' / active[name]
        assert path.is_file(), path
        systems[name] = dict(declaration, file=str(path))
        for kind, v, _ in parse(path):
            if kind == 'object' and 'archetype' in v: use(v['archetype'][0], name, 'object')
            if kind != 'asteroids': continue
            field = relpath(v['file'][0])
            raw = parse(a.GAME / 'DATA' / field)
            for section, values, _ in raw:
                if section in ('dynamicasteroids', 'serverdynamicasteroids', 'cube'):
                    for value in values.get('asteroid', []): use(value.split(',')[0].strip(), name, section)
            fields.setdefault(field, dict(systems=[], dynamic=[], server=[]))['systems'].append(name)
            for section, values, _ in raw:
                key = 'dynamic' if section == 'dynamicasteroids' else 'server' if section == 'serverdynamicasteroids' else None
                if key: fields[field][key].append(dict(asteroid=values.get('asteroid', []), count=values.get('count', [])))
    manifest = json.loads((a.OUT / 'manifest.json').read_text())
    for model, row in models.items():
        for key in row: row[key] = sorted(row[key])
        row['path'] = str(a.GAME / 'DATA' / model)
        row['sha256'] = a.digest(Path(row['path']).read_bytes())
        row['packaged'] = model in manifest['models']
    report = dict(systems=systems, fields=fields, models=models, missing=missing,
        registry=entries, inputs=assets,
        unregistered_declared=sorted(set(declared)-set(active)),
        source_inputs={str(a.PL / p): a.digest((a.PL / p).read_bytes()) for p in ('universe/system.py', 'universe/sirius.py')})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'inventory.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('SYSTEMS', len(systems), 'FIELDS', len(fields), 'MODELS', len(models), 'MISSING', missing)
    for model, row in models.items():
        if not row['packaged']: print('NOT IN PACKAGE:', model, row['uses'], row['archetypes'])
    print('NONZERO LEGACY:', [(p, v['dynamic']) for p, v in fields.items() if any(x['count'] not in ([], ['0']) for x in v['dynamic'])])
    print('ASTEROID SOLAR TYPES:', sorted({e['values'].get('type', [''])[0] for e in entries if e['model'] in models}))
    return report


if __name__ == '__main__': audit()
