"""Read the installed and original MAT/3DB assets. Render only in the study directory."""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / 'out/physics/retail_asteroid_fields/surfaces'
GAME = Path('D:/Games/FL_MOD')
RETAIL = Path('D:/Games/Freelancer_original')
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools/nebula_control'))
import generate_station_lods as utf
from build_asf_hq import compiler_env

# Each study uses the model's actual material and both sets of UVs where available.
CASES = [
    ('ice_block_60', 'ICE_BLOCK', 'Ледяный блок', (.5, -.43, -.15)),
    ('icecrystal_80', 'ICE_CRYSTAL', 'Кристалл', (.76, -.39, -.22)),
    ('ice_spike_125', 'ICE_CRYSTAL', 'Ледяные шипы', (1.35, -.60, .3)),
    ('ice_60', 'ICE', 'Обычный лёд', (.55, -.47, .24)),
    ('ice_carbon_60', 'ICE_CARBON', 'Углеродный лёд', (.6, -.48, .24)),
    ('lava01_60', 'LAVA', 'Лава 01', (.55, -.47, .24)),
    ('lava02_60', 'LAVA', 'Лава 02', (.55, -.47, .24)),
    ('lava_nrml_a', 'LAVA', 'Лава FL_MOD', (.63, -.32, -.18)),
    ('retail_block', 'ICE_BLOCK', 'Блок на исходной сетке', (.5, -.43, -.15)),
]


def nodes(path):
    def walk(items):
        for node in items:
            yield node
            yield from walk(node.children)
    return list(walk(utf.read_tree(path.read_bytes())[1]))


def materials(root):
    profiles, textures = {}, {}
    for library in ('ast_ice.mat', 'ast_lava.mat'):
        for node in nodes(root / 'DATA/SOLAR' / library):
            if node.name.lower().endswith('.tga') and node.children:
                textures[node.name.lower()] = node.children[0].blob
            props = {child.name: child.blob for child in node.children}
            if 'Type' in props and 'Dt_name' in props:
                profile = {k: v.rstrip(b'\0').decode('ascii') for k, v in props.items()
                           if k == 'Type' or k.endswith('_name')}
                profile['material'] = node.name
                profiles[utf.crc(node.name)] = profile
    return profiles, textures


def read_mesh(path):
    tree = nodes(path)
    ref = next(n.blob for n in tree if n.name == 'VMeshRef')
    data = next(n.blob for n in tree if n.name == 'VMeshData')
    groups, count, fvf, verts = struct.unpack_from('<4H', data, 8)
    assert groups == 1 and fvf in (0x112, 0x212)
    assert struct.unpack_from('<6H', ref, 8) == (0, verts, 0, count, 0, 1)
    material, start, end, size = struct.unpack_from('<I3H', data, 16)
    assert start == 0 and end == verts-1 and size == count
    indices = struct.unpack_from(f'<{count}H', data, 28)
    stride = 40 if fvf == 0x212 else 32
    points = []
    for i in indices:
        v = struct.unpack_from('<10f' if stride == 40 else '<8f', data, 28+count*2+i*stride)
        if stride == 32:
            v += v[6:8]
        points.append(v)
    # Centre and scale only the test camera's model coordinates.
    centre = [(min(a)+max(a))/2 for a in list(zip(*points))[:3]]
    radius = max(sum((v[i]-centre[i])**2 for i in range(3)) for v in points)**.5
    output = io.BytesIO()
    for v in points:
        pos = [(v[i]-centre[i])/radius for i in range(3)]
        output.write(struct.pack('<10f', *pos, *v[3:]))
    return material, output.getvalue()


def inputs():
    mod, textures = materials(GAME)
    original, old_textures = materials(RETAIL)
    print('Block matches retail:', textures['ice_block.tga'] == old_textures['ice_block.tga'])
    stream = io.BytesIO()
    def send(data):
        stream.write(struct.pack('<I', len(data)))
        stream.write(data)
    send((GAME / 'DATA_EXTRA/TEXTURES/ice_layers.dds').read_bytes())
    summary = []
    for key, style, title, angles in CASES:
        root = RETAIL if key == 'retail_block' else GAME
        folder = 'ASTEROIDS_MOD/LAVA' if key == 'lava_nrml_a' else 'ASTEROIDS/MODELS'
        name = 'ice_block_60' if key == 'retail_block' else key
        path = root / 'DATA/SOLAR' / folder / f'ast_{name}.3db'
        crc, mesh = read_mesh(path)
        mat = (original if root == RETAIL else mod)[crc]
        maps = old_textures if root == RETAIL else textures
        control = {'DcDt': 0, 'DcDtBt': 1, 'DcDtEt': 2}[mat['Type']]
        diffuse = maps[mat['Dt_name'].lower()]
        second = mat['Et_name'] if style == 'LAVA' else mat['Bt_name']
        replacement = maps['ice_block.tga'] if style == 'ICE_BLOCK' else b''
        send((' '.join(map(str, (key, style, control, *angles))) + '\0').encode())
        send(mesh)
        send(diffuse)
        send(maps[second.lower()])
        send(replacement)
        summary.append(dict(id=key, title=title, style=style, model=str(path), mat=mat,
                            triangles=len(mesh)//120, map=second, rotation=angles,
                            diffuse='ice_block.tga' if replacement else mat['Dt_name'],
                            diffuse_sha256=hashlib.sha256(replacement or diffuse).hexdigest(),
                            secondary_sha256=hashlib.sha256(maps[second.lower()]).hexdigest()))
    send(b'')
    return stream.getvalue(), summary


def build():
    compiler, env = compiler_env()
    sdk = Path('C:/DXSDK_Jun10')
    env['INCLUDE'] = str(sdk / 'Include') + ';' + env['INCLUDE']
    cmd = [str(compiler / 'cl.exe'), '/nologo', '/EHsc', '/O2', '/std:c++17', '/utf-8',
           '/D_CRT_SECURE_NO_WARNINGS', '/DNOMINMAX', str(HERE / 'preview.cpp'),
           '/Fepreview.exe', '/link', 'user32.lib', 'd3d9.lib', str(sdk / 'Lib/x86/d3dx9.lib')]
    subprocess.run(cmd, env=env, cwd=OUT, check=True)


def gallery(summary):
    import numpy as np
    from PIL import Image

    checks = {}
    for row in summary:
        key = row['id']
        frames = ['base', 'day', 'rim', 'night']
        if row['style'] == 'LAVA':
            frames += ['time1', 'time2', 'time3']
            frames += ['projected_' + name for name in frames[1:]]
        pixels = {}
        for frame in frames:
            path = OUT / f'{key}_{frame}.png'
            with Image.open(path) as image:
                data = np.asarray(image)
            assert data.shape == (576, 576, 4) and (data[:, :, 3] == 255).all(), path
            visible = (data != data[0, 0]).any(axis=2)
            assert visible.sum() > 5000 and not visible[[0,-1]].any() and not visible[:,[0,-1]].any(), path
            pixels[frame] = data[:, :, :3]
        assert not np.array_equal(pixels['base'], pixels['day']), key
        assert not np.array_equal(pixels['day'], pixels['rim']), key
        checks[key] = dict(frames=len(frames))
        if row['style'] == 'LAVA':
            for mode in ['', 'projected_']:
                night = pixels[mode + 'night']
                hot = np.count_nonzero(night[:, :, 0] > 110)
                assert hot > 500, key
                changes = []
                for step in ('time1', 'time2', 'time3'):
                    changed = (night != pixels[mode + step]).any(axis=2)
                    assert 500 < changed.sum() < 0.18 * changed.size, key
                    changes.append(int(changed.sum()))
                checks[key][mode + 'night'] = dict(hot_pixels=int(hot), changed_pixels=changes)
    sample_data = json.dumps(summary, ensure_ascii=False)
    template = (HERE / 'gallery.html').read_text(encoding='utf-8')
    (OUT / 'index.html').write_text(template.replace('__SAMPLES__', sample_data), encoding='utf-8')
    (OUT / 'checks.json').write_text(json.dumps(checks, indent=2))
    print('PASS', sum(c['frames'] for c in checks.values()), 'GPU frames, opaque, in frame, light and lava changes')


def main():
    os.chdir(ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    data, summary = inputs()
    if '--build' in sys.argv:
        build()
    if '--render' in sys.argv:
        env = dict(os.environ)
        env['PATH'] = str(ROOT / 'bin') + ';' + env['PATH']
        result = subprocess.run([str(OUT / 'preview.exe'), str(HERE / 'field_surface.hlsl')],
                                input=data, cwd=OUT, env=env, stdout=subprocess.PIPE, timeout=100)
        print(result.stdout.decode(errors='replace'), flush=True)
        result.check_returncode()
        (OUT / 'models.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
        gallery(summary)
    elif '--gallery' in sys.argv:
        gallery(json.loads((OUT / 'models.json').read_text(encoding='utf-8')))
    else:
        print('Validated', len(summary), 'materials and meshes')


if __name__ == '__main__':
    main()
