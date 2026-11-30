"""Build Common and the client, preserving the installed ABI; never install or launch."""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'out/tractor_magnet'
BUILD = OUT/'build'
GAME = Path('D:/Games/FL_MOD/bin')
FILES = ('Common.dll', 'Common.pdb', 'freelancer.exe', 'freelancer.pdb')
sys.path.insert(0, str(ROOT/'tools/shader_startup'))
import install_animation as base
base.OUT, base.BUILD = OUT, BUILD


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pin_exports(name, project, compiler, env):
    def exports(path):
        listing = subprocess.check_output([str(compiler/'dumpbin.exe'), '/exports', str(path)], env=env, text=True)
        return {n: (int(ordinal), int(rva, 16)) for ordinal, rva, n in re.findall(
            r'^\s+(\d+)\s+[0-9A-F]+\s+([0-9A-F]+)\s+(\S+)', listing, re.M)}
    target = BUILD/'bin'/name
    old, new = exports(GAME/name), exports(target)
    assert old.keys() <= new.keys(), ('Lost exports', name, old.keys()-new.keys())
    pinned = {n: ordinal for n, (ordinal, _) in old.items()}
    for n in sorted(new.keys()-old.keys()):
        pinned[n] = max(pinned.values())+1
    data = target.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    is_dll = bool(struct.unpack_from('<H', data, pe+22)[0] & 0x2000)
    count, optional = struct.unpack_from('<H', data, pe+6)[0], struct.unpack_from('<H', data, pe+20)[0]
    sections = []
    for i in range(count):
        off = pe+24+optional+40*i
        size, rva, raw = struct.unpack_from('<III', data, off+8)
        sections.append((rva, rva+max(size, raw), bool(struct.unpack_from('<I', data, off+36)[0]&0x20000000)))
    definition = BUILD/(project+'_exports.def')
    definition.write_text('EXPORTS\n'+'\n'.join('    '+n+' @'+str(o)+
        ('' if next(code for lo, hi, code in sections if lo <= new[n][1] < hi) else ' DATA') for n, o in pinned.items())+'\n')
    # Content already pins its public ordinals. Recreate the import library as
    # well: an incremental build must never keep an older copied Common.lib.
    if is_dll == name.lower().endswith('.dll') and all(new[n][0] == ordinal for n, (ordinal, _) in old.items()):
        with (OUT/(project+'_exports.log')).open('wb') as log:
            subprocess.run([str(compiler/'lib.exe'),'/nologo','/machine:x86','/def:'+str(definition),'/name:'+name,
                            '/out:'+str(target.with_suffix('.lib'))],env=env,stdout=log,
                           stderr=subprocess.STDOUT,check=True)
        return len(old)
    logs = list((BUILD/'obj'/project).rglob('link.command.1.tlog'))
    assert len(logs)==1, logs
    commands = logs[0].read_text(encoding='utf-16').splitlines()
    assert sum(line.startswith('^') for line in commands)==1
    command = '\n'.join(commands[1:])
    assert '/DEF:' not in command.upper()
    response = BUILD/(project+'_exports.rsp')
    response.write_text(command+'\n/DEF:"'+str(definition)+'"\n')
    with (OUT/(project+'_exports.log')).open('wb') as log:
        subprocess.run([str(compiler/'link.exe'), '@'+str(response)], cwd=ROOT/'src'/project,
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    assert {n: o for n, (o, _) in exports(target).items()} == pinned
    image = target.read_bytes()
    header = struct.unpack_from('<I', image, 0x3c)[0]
    assert bool(struct.unpack_from('<H', image, header+22)[0] & 0x2000) == name.lower().endswith('.dll'), name
    return len(old)


def verify_imports(compiler, env):
    cache, dependencies, count = {}, {}, 0
    def exports(path):
        if path not in cache:
            listing = subprocess.check_output([str(compiler/'dumpbin.exe'), '/exports', str(path)], env=env, text=True)
            cache[path] = {n for n in re.findall(r'^\s+\d+\s+[0-9A-F]+\s+(?:[0-9A-F]+\s+)?(\S+)', listing, re.M)}
        return cache[path]
    # Check the new files and the installed modules that consume Common.
    for name in ('Common.dll', 'freelancer.exe', 'Server.dll', 'Content.dll'):
        binary = BUILD/'bin'/name if name in FILES else GAME/name
        if name not in FILES: dependencies[name] = digest(binary)
        listing = subprocess.check_output([str(compiler/'dumpbin.exe'), '/imports', str(binary)], env=env, text=True)
        dependency = None
        for line in listing.splitlines():
            match = re.match(r'^    (\S+\.dll)\s*$', line, re.I)
            if match: dependency = match[1]; continue
            match = re.match(r'^\s+[0-9A-F]+\s+(\?\S+|[A-Za-z_]\S*)\s*$', line)
            if not match or not dependency: continue
            staged = BUILD/'bin'/dependency
            path = staged if dependency.lower() in {n.lower() for n in FILES} else GAME/dependency
            if path.exists():
                assert match[1] in exports(path), (name, dependency, match[1])
                count += 1
                if path.parent==GAME: dependencies[path.name] = digest(path)
    return dependencies, count


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    before = {name: digest(GAME/name) for name in FILES}
    projects = ('src/Common/Common.vcxproj', 'src/freelancer/freelancer.vcxproj')
    project_hashes = {p: digest(ROOT/p) for p in projects}
    subprocess.run([sys.executable, '-B', 'tools/check_features.py', '--report', str(OUT/'prebuild.json')], cwd=ROOT, check=True)
    checks = json.loads((OUT/'checks.json').read_text())
    subprocess.run([sys.executable, '-B', 'tools/shader_startup/build.py', '--common', '--client-only',
                    '--build-dir', str(BUILD)], cwd=ROOT, check=True)
    compiler, env = base.compiler_env()
    preserved = {name: pin_exports(name, project, compiler, env) for name, project in
                 [('Common.dll', 'Common'), ('freelancer.exe', 'freelancer')]}
    dependencies, count = verify_imports(compiler, env)
    size = base.verify_resource(BUILD/'bin/freelancer.exe')
    assert before == {name: digest(GAME/name) for name in FILES}, 'Installed binaries changed'
    sources = checks['inputs'] | {str(ROOT/p): h for p, h in project_hashes.items()}
    assert all(digest(p)==h for p, h in sources.items()), 'Sources changed during compilation'
    manifest = dict(files={name: dict(before=before[name], after=digest(BUILD/'bin'/name)) for name in FILES},
                    sources=sources, dependencies=dependencies, preserved_exports=preserved,
                    verified_imports=count, embedded_bytes=size, checks=digest(OUT/'checks.json'),
                    prebuild=digest(OUT/'prebuild.json'), content=digest(OUT/'content_prepared.json'))
    (OUT/'prepared.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Prepared Common/client:', preserved, 'preserved exports;', count, 'imports checked', flush=True)


if __name__=='__main__':
    main()
