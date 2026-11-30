"""Build the tooltip fix, preserving installed client export ordinals on relink."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/shader_startup'))
import install_animation as base

OUT = ROOT / 'out/graphics_settings/nebula_asteroid_mesh/handoff/tooltip'
BUILD = OUT / 'build'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--relink-only', action='store_true')
    args = parser.parse_args()
    if not args.relink_only:
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/shader_startup/build.py'),
                        '--client-only', '--build-dir', str(BUILD)], check=True)
    compiler, env = base.compiler_env()

    def exports(path):
        text = subprocess.check_output([str(compiler / 'dumpbin.exe'), '/exports', str(path)], env=env, text=True)
        return {name: int(ordinal) for ordinal, name in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)', text, re.M)}

    installed = base.GAME / 'freelancer.exe'
    target = BUILD / 'bin/freelancer.exe'
    before, after = exports(installed), exports(target)
    assert before and before.keys() <= after.keys(), 'Missing client exports'
    pinned = dict(before)
    for name in sorted(after.keys() - before.keys()):
        pinned[name] = max(pinned.values()) + 1
    definition = BUILD / 'client_exports.def'
    definition.write_text('EXPORTS\n' + ''.join(f'    {name} @{ordinal}\n' for name, ordinal in pinned.items()))
    lines = (BUILD / 'obj/freelancer/freelancer.tlog/link.command.1.tlog').read_text(encoding='utf-16').splitlines()
    assert sum(line.startswith('^') for line in lines) == 1
    command = '\n'.join(lines[1:])
    assert '/DEF:' not in command.upper(), 'Do not override an existing export definition'
    response = BUILD / 'client_exports.rsp'
    response.write_text(command + f'\n/DEF:"{definition}"\n', encoding='utf-8')
    source_hash = base.digest(installed)
    with (BUILD / 'client_exports.log').open('wb') as log:
        result = subprocess.run([str(compiler / 'link.exe'), '@' + str(response)],
                                cwd=ROOT / 'src/freelancer', env=env, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        print((BUILD / 'client_exports.log').read_text(errors='replace')[-8000:])
    result.check_returncode()
    assert base.digest(installed) == source_hash, 'Installed client changed during relink'
    assert exports(target) == pinned, 'Client exports differ from pinned definition'
    (BUILD / 'client_exports.json').write_text(json.dumps({
        'installed_client_sha256': source_hash, 'preserved_exports': len(before),
        'added_exports': {name: pinned[name] for name in after.keys() - before.keys()},
        'exports': pinned}, indent=2))
    print(f'PASS: {len(before)} installed export ordinals preserved; {len(pinned)-len(before)} new exports appended')


if __name__ == '__main__':
    main()
