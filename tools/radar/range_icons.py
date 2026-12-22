"""Build original radar buttons or package three hand-drawn TGA replacements offline."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
sys.path.insert(0, str(root / 'tools/cloak'))
from build_mission import GAME, compiler_env
from make_targeting_icons import generate

out = root / 'out/radar/sphere'
assets = out / 'DATA/INTERFACE/HUD'
textures = out / 'icons'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, default=Path(os.environ['LOCALAPPDATA']) / 'Microsoft/Windows/Fonts/VIBROCEN.TTF')
    parser.add_argument('--texture-dir', type=Path, help='Separate directory with HUD_radar_range1_icon.tga through 3')
    args = parser.parse_args()
    assets.mkdir(parents=True, exist_ok=True)
    textures.mkdir(parents=True, exist_ok=True)
    if not args.texture_dir:
        compiler, env = compiler_env()
        env['INCLUDE'] += ';' + str(root / 'src/freelancer/Client')
        subprocess.run([compiler / 'cl.exe', '/nologo', '/std:c++17', '/EHsc', '/O2', '/MT',
                        Path(__file__).with_suffix('.cpp').resolve(), '/link', 'gdiplus.lib'],
                       env=env, cwd=textures, check=True)
        subprocess.run([textures / 'range_icons.exe', args.font.resolve(strict=True)], cwd=textures, check=True)
    # Use the same quad, texture coordinates and button material as the weapon groups.
    # Each new 3DB has its own VMesh, material and texture identities.
    source = GAME.parent / 'DATA/INTERFACE/HUD/HUD_weaponsgroup1.3db'
    reports = []
    for number in range(1, 4):
        stem = f'HUD_radar_range{number}'
        texture = (args.texture_dir or textures) / (stem + '_icon.tga')
        data, _, report = generate(source, {}, stem, texture)
        (assets / (stem + '.3db')).write_bytes(data)
        reports.append(report)
    for key in ('mesh_crc', 'material_crc', 'texture_crc', 'texture_sha256'):
        assert len({icon[key] for icon in reports}) == 3
    (out / 'icons.json').write_text(json.dumps(reports, indent=2))
    print('PASS: three standalone radar icons, distinct textures/materials/meshes', assets)


if __name__ == '__main__':
    main()
