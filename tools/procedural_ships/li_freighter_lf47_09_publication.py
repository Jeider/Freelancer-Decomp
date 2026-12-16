"""LF47/09. Read the actual LOD and HUD data and test ShiparchManagerV2 without DATA output."""
import difflib
import os
from pathlib import Path
import struct
import subprocess
import sys
import types

sys.path.insert(0, str(Path(__file__).resolve().parent))
import li_freighter_lf47_09_install as pub
from li_freighter_lf47_09_install import NAME, RELEASE, OUT, digest, read, save


def render(mode):
    def read_only(event, args):
        if event == 'open':
            if 'settings' in str(args[0]).lower() or args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
                raise PermissionError('Shiparch test is read only')
    sys.addaudithook(read_only)
    sys.modules['settings'] = types.ModuleType('settings')
    sys.path.insert(0, str(pub.PY))
    from jinja2 import ChoiceLoader, DictLoader, FileSystemLoader
    from managers.ids import IDsManager
    from managers.jinja_manager import JinjaTemplateManager
    from managers.shiparch import ShiparchManagerV2
    from world.ship import PirateRhino

    core = types.SimpleNamespace(write=False, build_folder=None, misc_equip=None)
    core.ids = IDsManager(core)
    core.tpl_manager = JinjaTemplateManager()
    sources = [FileSystemLoader(str(pub.PY / 'templates'))]
    if mode == 'proposed':
        assert PirateRhino.SHIPARCH_TEMPLATE is None
        PirateRhino.SHIPARCH_TEMPLATE = NAME
        name = pub.TEMPLATE.relative_to(pub.PY / 'templates').as_posix()
        sources.insert(0, DictLoader({name: pub.source_changes()[pub.TEMPLATE].decode('utf-8')}))
    core.tpl_manager.environment.loader = ChoiceLoader(sources)
    manager = ShiparchManagerV2(core)
    for ship in manager.ships:
        ship.used = True
    assert PirateRhino.get_archetype() == 'li_freighter_pir'
    assert PirateRhino.SHIPARCH_TEMPLATE == (None if mode == 'baseline' else NAME)
    sys.stdout.buffer.write(manager.get_shiparch_content().encode('utf-8'))


def generate(mode):
    result = subprocess.check_output([sys.executable, '-I', '-B', __file__, '--render', mode])
    return result.decode('utf-8').splitlines()


def find_section(lines, key, stops):
    match = [i for i, line in enumerate(lines) if line.strip().lower() == 'nickname = ' + key.lower()]
    assert len(match) == 1, key
    start = match[0]
    end = next((i for i in range(start, len(lines)) if lines[i].strip() in stops), len(lines))
    return lines[start:end]


def values(lines, key):
    return [s.partition('=')[2].strip() for s in lines if s.partition('=')[0].strip().lower() == key]


def config(lines, manifest):
    block = find_section(lines, 'li_freighter_pir', ['[Ship]', '[Simple]'])
    assert values(block, 'da_archetype') == [str(pub.FOLDER / (NAME + '.cmp'))]
    assert values(block, 'lodranges') == ['0, 1000, 5000, 10000']
    assert values(block, 'bay_door_anim') == ['Sc_open baydoor']
    assert values(block, 'material_library') == [
        str(p.relative_to(pub.DATA)) for p in (pub.PLAYERS, pub.CAPS, pub.DATA / 'fx/envmapbasic.mat')]
    groups = values(block, 'obj')
    links = values(block, 'dmg_obj')
    receivers = values(block, 'dmg_hp')
    assert len(groups) == len(set(groups)) == len(links) == len(receivers) == 4
    caps = {k.lower(): v for k, v in manifest['caps'].items()}
    for owner, link, receiver in zip(groups, links, receivers):
        cap = caps[owner.lower()]
        assert receiver == cap['receiver']
        simple = find_section(lines, link, ['[Simple]', '[Ship]'])
        assert values(simple, 'da_archetype') == [str(pub.FOLDER / Path(cap['path']).name)]
        assert values(simple, 'material_library') == [str(pub.PLAYERS.relative_to(pub.DATA))]
        assert values(simple, 'lodranges') == ['0, 500, 2300' if 'engine' in owner.lower() else '0, 500, 2200']
    return dict(nickname='li_freighter_pir', damage=dict(zip(groups, links)),
                libraries=values(block, 'material_library'), rendered=digest('\n'.join(lines).encode()))


def wireframe(nodes, manifest):
    import numpy as np
    from PIL import Image, ImageDraw
    from li_freighter_lf47_07_verify import audit, mesh, pose
    transforms = pose(nodes, True, False)
    library = mesh.child(nodes[0], 'VMeshLibrary')
    table = {mesh.crc(n.name): n for n in library.children}
    segments = {}
    for path, node in mesh.walk(nodes):
        if not path.lower().endswith('/vwiredata'):
            continue
        owner = manifest['animated']['resources'][path.split('/')[2]]['owner']
        header, crc, start, count, size, last = struct.unpack_from('<II4H', node.blob)
        assert header == 16 and size % 2 == 0 and last == count
        vertices, _, _ = audit.decode(mesh.child(table[crc], 'VMeshData').blob)
        indices = np.frombuffer(node.blob, '<u2', offset=header).reshape(-1, 2)
        assert indices.size == size and indices.max() < count and start + count == len(vertices)
        rot, pos = transforms[owner.lower()]
        points = vertices[start:, :3] @ rot.T + pos
        lines = points[indices]
        assert np.isfinite(lines).all() and np.linalg.norm(lines[:, 0] - lines[:, 1], axis=1).min() > 0
        assert owner not in segments
        segments[owner] = lines
    assert len(segments) == 10 and sum(map(len, segments.values())) == 216
    image = Image.new('RGB', (3600, 2100), '#0a1622')
    draw = ImageDraw.Draw(image)
    wires = np.concatenate(list(segments.values()))
    for center, direction in [(552, [1., .48, -.64]), (1590, [1., 0., 0.])]:
        front = direction / np.linalg.norm(direction)
        right = np.cross(front, [0, 1, 0])
        right /= np.linalg.norm(right)
        screen = wires @ np.array([right, np.cross(front, right)]).T
        extent = np.ptp(screen, axis=(0, 1))
        scale = min(3240 / extent[0], 900 / extent[1])
        midpoint = screen.min(axis=(0, 1)) + extent / 2
        for line in (screen - midpoint) * scale + [1800, center]:
            draw.line(line.flatten().tolist(), fill='#83e5fa', width=4)
    image.resize((1200, 700), Image.Resampling.LANCZOS).save(OUT / 'wire.png')
    return {owner: len(lines) for owner, lines in segments.items()}


def native(folder, manifest):
    from li_freighter_lf47_09_export import mesh, extract, test
    from li_freighter_lf47_07_verify import audit, verify_hulls
    levels = read(RELEASE / 'levels.json')
    working = read(RELEASE / 'working.json')
    checks = read(RELEASE / 'checks.json')
    assert digest(Path(working['path']).read_bytes()) == working['sha256']
    assert digest((RELEASE / 'levels.json').read_bytes()) == manifest['levels']
    points = read(RELEASE / 'controls.json')['hardpoints']
    model = folder / (NAME + '.cmp')
    cmp_hash = digest(model.read_bytes())
    assert cmp_hash == checks['cmp'] == working['cmp'] == pub.CMP_HASH
    assert extract(model)['hardpoints'] == points and len(points) == 63
    nodes = mesh.read_tree(model.read_bytes())[1]
    result = test(nodes, manifest['animated']['resources'], levels['ship'], points, animated=True)
    verify_hulls(model.with_suffix('.sur').read_bytes())
    players = audit.material_table([pub.PLAYERS])
    caps = audit.material_table([pub.CAPS])
    missing = sorted(m for m in result['materials'] if mesh.crc(m) not in players)
    assert missing == checks['missing'] and all(mesh.crc(m) in caps for m in missing)
    damages = {}
    for owner, entry in manifest['caps'].items():
        path = folder / Path(entry['path']).name
        verify_hulls(path.with_suffix('.sur').read_bytes())
        sub = mesh.read_tree(path.read_bytes())[1]
        cap = test(sub, entry['resources'], levels['caps'][owner], points, owner)
        assert all(mesh.crc(m) in players for m in cap['materials'])
        damages[owner] = cap['counts']
    return dict(cmp=cmp_hash, lod=result['counts'], wire=result['edges'], hardpoints=len(points),
                wire_parts=wireframe(nodes, manifest), channels=result['channels'], damage_lods=damages,
                shared_caps=missing, working_blend=working['sha256'])


def review(installed):
    manifest = read(RELEASE / 'manifest.json')
    if installed:
        plan = read(OUT / 'installation.json')
        for name, row in plan['files'].items():
            for folder in (plan['assets'], plan['data']):
                assert digest((Path(folder) / name).read_bytes()) == row['sha256']
        for filename, fingerprint in {**plan['sources'], **plan['protected']}.items():
            assert digest(Path(filename).read_bytes()) == fingerprint
        report = native(pub.DATA / pub.FOLDER, manifest)
        report.update(config(generate('installed'), manifest))
        report['template'] = digest(pub.TEMPLATE.read_bytes())
        before = read(OUT / 'review.json')
        assert all(before[k] == v for k, v in report.items())
        save(OUT / 'verified.json', report)
    else:
        plan, changes, _ = pub.prepare()
        OUT.mkdir(exist_ok=True)
        report = native(RELEASE / 'assets', manifest)
        baseline = generate('baseline')
        lines = generate('proposed')
        report.update(config(lines, manifest))
        report['template'] = digest(changes[pub.TEMPLATE])
        diff = list(difflib.unified_diff(baseline, lines, n=0, lineterm=''))
        removed = [s[1:] for s in diff if s.startswith('-') and not s.startswith('---')]
        added = [s[1:] for s in diff if s.startswith('+') and not s.startswith('+++')]
        assert len(removed) == 4 and all(s.startswith('dmg_obj = li_') for s in removed), diff[:16]
        assert added == ['material_library = ships\\liberty\\li_pir_capships.mat'] + [
            s.replace('li_', 'li_pir_', 1) for s in removed], added
        report['pythonlancer_delta'] = diff
        save(OUT / 'installation_plan.json', plan)
        report['plan'] = digest((OUT / 'installation_plan.json').read_bytes())
        save(OUT / 'review.json', report)
    print(report)


if __name__ == '__main__':
    assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode
    if sys.argv[1] == '--render':
        render(sys.argv[2])
    elif sys.argv[1:] in (['--before'], ['--after']):
        review(sys.argv[1] == '--after')
