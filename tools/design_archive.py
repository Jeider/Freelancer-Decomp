"""Project-owned design snapshots. No working-source deletion or game writes.

Readable copies live in assets/design/files/<project-relative path>. Changed
copies move into content-addressed history before replacement; older snapshots
remain restorable until an explicit retention plan retires obsolete model copies.
Concept/Markdown history is retained. Reparse points are never traversed.
Git/LFS upload is separate.
"""
import argparse
import contextlib
import datetime as dt
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
CHUNK = 4 * 1024**2
GIT_CONTROL_FILES = {'.gitignore', '.gitattributes', '.lfsconfig'}


def linked(path):
    return path.is_symlink() or getattr(path, 'is_junction', lambda: False)()


def safe_path(root, relative):
    part = PurePosixPath(relative)
    if part.is_absolute() or not part.parts or any(p in ('..', '.') or ':' in p or '\\' in p for p in part.parts):
        raise ValueError('Unsafe relative path: ' + str(relative))
    path = root.joinpath(*part.parts)
    for parent in [path, *path.parents]:
        if parent == root.parent:
            break
        if linked(parent):
            raise ValueError('Refusing linked path: ' + str(parent))
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Path escapes root: ' + str(path))
    return path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def signature(path):
    st = path.stat()
    return [st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.partial')
    try:
        with temp.open('w', encoding='utf8', newline='\n') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def verified_copy(source, target, expected):
    """Publish only a stable, hash-verified complete copy, keeping old data on failure."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + '.' + uuid.uuid4().hex + '.partial')
    before = signature(source)
    sha = hashlib.sha256()
    try:
        with source.open('rb') as src, temp.open('xb') as dst:
            while block := src.read(CHUNK):
                sha.update(block); dst.write(block)
            dst.flush(); os.fsync(dst.fileno())
        if signature(source) != before or sha.hexdigest() != expected:
            raise RuntimeError('Source changed while copying; retry after saving: ' + str(source))
        if digest(temp) != expected:
            raise RuntimeError('Backup readback failed: ' + str(target))
        shutil.copystat(source, temp)
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()


class Archive:
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()
        self.store = safe_path(self.root, 'assets/design')
        self.config = json.loads((self.store/'archive_config.json').read_text(encoding='utf8'))
        self.exclude_dirs = {s.casefold() for s in self.config['excluded_directory_names']}
        self.exclude_names = {s.casefold() for s in self.config['excluded_file_names']}
        self.exclude_exts = set(self.config['excluded_extensions'])
        whitelist = self.config.get('source_whitelist')
        self.source_whitelist = None if whitelist is None else (
            {p.casefold() for p in whitelist if not any(c in p for c in '*?[')},
            [p.casefold() for p in whitelist if any(c in p for c in '*?[')])
        self.retention_scopes = []
        for scope in self.config.get('retention_scopes', []):
            exact = {p.casefold() for p in scope['include'] if not any(c in p for c in '*?[')}
            patterns = [p.casefold() for p in scope['include'] if any(c in p for c in '*?[')]
            self.retention_scopes.append((scope['path'].casefold().rstrip('/'), exact, patterns,
                                          scope.get('keep_notes', True)))

    @contextlib.contextmanager
    def lock(self):
        self.store.mkdir(parents=True, exist_ok=True)
        path = safe_path(self.store, '.archive.lock')
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RuntimeError('Archive is in use; retry later. Do not remove an active lock: ' + str(path))
        try:
            with os.fdopen(fd, 'w', encoding='utf8') as stream:
                json.dump(dict(pid=os.getpid(), started=dt.datetime.now(dt.timezone.utc).isoformat()), stream)
            yield
        finally:
            path.unlink()

    def walk(self, start):
        """Yield regular source files; omit runtime caches and this archive itself."""
        if linked(start):
            raise ValueError('Linked source root: ' + str(start))
        if start.is_file():
            candidates = [start]
            for p in candidates:
                if p.name.casefold() not in self.exclude_names and p.suffix.lower() not in self.exclude_exts:
                    yield p
            return
        if not start.exists():
            return
        for base, dirs, names in os.walk(start, followlinks=False):
            parent = Path(base)
            dirs[:] = [name for name in sorted(dirs) if name.casefold() not in self.exclude_dirs
                       and not linked(parent/name) and (parent/name).resolve() != self.store]
            for name in sorted(names):
                p = parent/name
                if linked(p):
                    continue
                if name.casefold() not in self.exclude_names and p.suffix.lower() not in self.exclude_exts:
                    yield p

    def sources(self, topic=None):
        entries = list(self.config['sources'])
        known = {e['path'] for e in entries}
        if self.config.get('discover_editable_out_topics') and (self.root/'out').is_dir():
            editable = set(self.config['editable_extensions'])
            for p in sorted((self.root/'out').iterdir()):
                rel = p.relative_to(self.root).as_posix()
                if (not p.is_dir() or linked(p) or rel in known or p.name.casefold() in self.exclude_dirs
                        or (topic and p.name != topic)):
                    continue
                if any(f.suffix.lower() in editable for f in self.walk(p)):
                    entries.append(dict(path=rel, topic=p.name)); known.add(rel)
        if topic:
            if not any(e['topic'] == topic for e in entries):
                return []
            entries = [e for e in entries if e['topic'] in (topic, 'shared')]
        return entries

    def inventory(self, topic=None):
        entries = self.sources(topic)
        files = {}
        for entry in entries:
            root = safe_path(self.root, entry['path'])
            for path in self.walk(root):
                if 'extensions' in entry and path.suffix.lower() not in entry['extensions']:
                    continue
                rel = path.relative_to(self.root).as_posix()
                if self.excluded_source(rel) or not self.matches(entry, rel):
                    continue
                files[rel] = dict(topic=entry['topic'], source_signature=signature(path))
        return entries, dict(sorted(files.items()))

    @staticmethod
    def matches(entry, rel):
        """Patterns are project-relative; '*' may cross directory boundaries."""
        base = entry['path'].rstrip('/')
        if rel != base and not rel.startswith(base+'/'):
            return False
        if entry.get('recursive') is False and '/' in rel[len(base)+1:]:
            return False
        if 'extensions' in entry and PurePosixPath(rel).suffix.lower() not in entry['extensions']:
            return False
        match = lambda patterns: any(fnmatch.fnmatchcase(rel.casefold(), p.casefold()) for p in patterns)
        return match(entry.get('include', ['*'])) and not match(entry.get('exclude', []))

    def selected(self, rel):
        return not self.excluded_source(rel) and any(self.matches(entry, rel) for entry in self.sources())

    def excluded_source(self, rel):
        """Explicit source-only policy also applies to older permanent snapshots.

        Notes remain historical evidence even inside an excluded backup folder.
        These patterns never delete working files; compaction affects copies only.
        """
        p = PurePosixPath(rel.casefold())
        if self.source_whitelist is not None:
            exact, patterns = self.source_whitelist
            if rel.casefold() not in exact and not any(fnmatch.fnmatchcase(rel.casefold(), pat) for pat in patterns):
                return True
        for prefix, exact, patterns, keep_notes in self.retention_scopes:
            if rel.casefold() != prefix and not rel.casefold().startswith(prefix+'/'):
                continue
            if keep_notes and (p.suffix == '.md' or p.name in ('readme.txt', 'lessons.txt')):
                break
            if rel.casefold() not in exact and not any(fnmatch.fnmatchcase(rel.casefold(), pat) for pat in patterns):
                return True
        if p.suffix == '.md' or p.name in ('readme.txt', 'lessons.txt'):
            return False
        return any(fnmatch.fnmatchcase(rel.casefold(), pattern.casefold())
                   for pattern in self.config.get('source_only_excluded_patterns', []))

    def permanent_history(self, rel):
        if self.excluded_source(rel):
            return False
        # Notes and all concepts/references survive even a mistaken narrowing of
        # the current model selection. These are not disposable model versions.
        p = PurePosixPath(rel.lower())
        return (p.suffix == '.md' or p.name.endswith(('readme.txt', 'lessons.txt'))
                or any(part in ('concepts', 'prompt_archive', 'references', 'reference', 'user_review') for part in p.parts)
                or any(e.get('permanent') and self.matches(e, rel) for e in self.config['sources'])
                or any(fnmatch.fnmatchcase(rel.casefold(), pat.casefold())
                       for pat in self.config.get('permanent_history_patterns', [])))

    def retired_snapshots(self):
        p = safe_path(self.store, 'retired_snapshots.json')
        return json.loads(p.read_text(encoding='utf8')) if p.exists() else {}

    def active_snapshots(self):
        retired = self.retired_snapshots()
        return [safe_path(self.store, p.relative_to(self.store).as_posix())
                for p in sorted(safe_path(self.store, 'snapshots').glob('*.json'))
                if p.relative_to(self.store).as_posix() not in retired]

    def latest(self):
        path = self.store/'LATEST.json'
        if not path.exists():
            return None, {}
        latest = json.loads(path.read_text(encoding='utf8'))
        manifest = safe_path(self.store, latest['manifest'])
        if digest(manifest) != latest['sha256']:
            raise RuntimeError('Latest snapshot manifest is damaged; do not overwrite it')
        data = json.loads(manifest.read_text(encoding='utf8'))
        return latest, data['files']

    def cached_state(self, latest, entries):
        state = self.store/'state.json'
        if state.exists():
            data = json.loads(state.read_text(encoding='utf8'))
            if latest and data.get('snapshot') == latest['manifest']:
                return data['files']
        return entries

    def history_path(self, sha):
        if len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('Invalid SHA256')
        return safe_path(self.store, 'history/'+sha[:2]+'/'+sha+'.bin')

    def current_path(self, rel):
        # An archived .gitignore must not hide the adjacent archived sources.
        # Preserve its bytes, but do not let Git interpret it inside the archive.
        suffix = '.source' if PurePosixPath(rel).name in GIT_CONTROL_FILES else ''
        return safe_path(self.store, 'files/'+rel+suffix)

    def locate(self, rel, record, hashes=None):
        hashes = {} if hashes is None else hashes
        for p in (self.current_path(rel), self.history_path(record['sha256'])):
            if not p.is_file():
                continue
            key = str(p)
            if key not in hashes:
                hashes[key] = digest(p)
            if hashes[key] == record['sha256']:
                return p
        raise RuntimeError('Missing or corrupt archived version: '+rel+' @ '+record['sha256'])

    def snapshot(self, topic=None, fast=False, label='checkpoint'):
        with self.lock():
            roots, inventory = self.inventory(topic)
            if topic and not roots:
                raise ValueError('Register the design topic in assets/design/archive_config.json first: '+topic)
            latest, old = self.latest()
            cache = self.cached_state(latest, old)
            records = dict(old)
            potential = sum(v['source_signature'][0] + old.get(rel, {}).get('bytes', 0) for rel,v in inventory.items()
                            if rel not in cache or cache[rel].get('source_signature') != v['source_signature'])
            reserve = self.config.get('minimum_free_gib', 8)*1024**3
            if shutil.disk_usage(self.root).free < potential*2 + reserve:
                raise RuntimeError('Insufficient free space for a safe archive checkpoint')
            changed = []
            start = time.monotonic()
            for i,(rel,entry) in enumerate(inventory.items(), 1):
                src = safe_path(self.root, rel)
                dst = self.current_path(rel)
                prior = cache.get(rel)
                if (fast and prior and prior.get('source_signature') == entry['source_signature']
                        and dst.is_file() and prior.get('archive_signature') == signature(dst)):
                    records[rel] = dict(prior, workspace_present=True)
                    if not old.get(rel, {}).get('workspace_present', True): changed.append(rel)
                    continue
                sha = digest(src)
                if signature(src) != entry['source_signature']:
                    raise RuntimeError('File is being edited; retry after saving: '+str(src))
                current_sha = digest(dst) if dst.exists() else None
                if rel in old:
                    self.locate(rel, old[rel], {str(dst): current_sha} if current_sha else {})
                if current_sha != sha:
                    if current_sha:
                        historical = self.history_path(current_sha)
                        if historical.exists():
                            if digest(historical) != current_sha: raise RuntimeError('Damaged history: '+str(historical))
                        else:
                            verified_copy(dst, historical, current_sha)
                    verified_copy(src, dst, sha)
                records[rel] = dict(entry, sha256=sha, bytes=entry['source_signature'][0],
                                    archive_signature=signature(dst), workspace_present=True)
                if rel not in old or old[rel]['sha256'] != sha or not old[rel].get('workspace_present', True):
                    changed.append(rel)
                if i % 500 == 0:
                    print(f'Archived/checked {i}/{len(inventory)} files ({time.monotonic()-start:.0f}s)', flush=True)
            for rel,record in old.items():
                if (rel not in inventory and any(self.matches(e, rel) for e in roots)
                        and not safe_path(self.root, rel).exists()):
                    # A deletion from the workspace never deletes archived content.
                    records[rel] = dict(record, workspace_present=False)
                    if record.get('workspace_present', True): changed.append(rel)
            if not latest or changed:
                stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
                name = 'snapshots/'+stamp+'.json'
                manifest = dict(schema=1, created_utc=stamp, label=label, topic=topic, archive_config=self.config,
                    source_project=str(self.root), source_roots=roots, files=records,
                    changed_paths=changed, retained_deleted_sources=True)
                atomic_json(safe_path(self.store, name), manifest)
                latest = dict(manifest=name, sha256=digest(self.store/name))
                atomic_json(self.store/'LATEST.json', latest)
            atomic_json(self.store/'state.json', dict(snapshot=latest['manifest'], files=records))
            result = dict(status='saved' if changed else 'unchanged', manifest=latest['manifest'],
                          files=len(records), changed=len(changed), bytes=sum(v['bytes'] for v in records.values()))
            print(json.dumps(result), flush=True)
            return result

    def verify(self, all_snapshots=False):
        with self.lock():
            return self._verify(all_snapshots)

    def _verify(self, all_snapshots=False):
        latest, _ = self.latest()
        if not latest: raise RuntimeError('No snapshot exists')
        manifests = self.active_snapshots() if all_snapshots else [self.store/latest['manifest']]
        hashes = {}; versions = set()
        for path in manifests:
            data = json.loads(path.read_text(encoding='utf8'))
            for rel,record in data['files'].items():
                key = (rel,record['sha256'])
                if key in versions: continue
                self.locate(rel,record,hashes); versions.add(key)
                if len(versions) % 1000 == 0:
                    print(f'Verified {len(versions)} file versions', flush=True)
        result = dict(snapshots=len(manifests), file_versions=len(versions), blobs_read=len(hashes), status='verified')
        print(json.dumps(result),flush=True)
        return result

    def compact_plan(self, destination):
        """Explicit retention change, never part of an ordinary snapshot."""
        with self.lock():
            latest, records = self.latest()
            if not latest: raise RuntimeError('No snapshot exists')
            _, inventory = self.inventory()
            for rel, entry in inventory.items():
                if rel not in records or digest(safe_path(self.root, rel)) != records[rel]['sha256']:
                    raise RuntimeError('Checkpoint selected sources before compacting: '+rel)
            keep = {r: v for r,v in records.items() if self.selected(r) or self.permanent_history(r)}
            hashes = {}; required = set(); manifests = {}
            for rel, record in keep.items():
                required.add(self.locate(rel, record, hashes).relative_to(self.store).as_posix())
            for p in self.active_snapshots():
                name = p.relative_to(self.store).as_posix()
                manifests[name] = digest(p)
                for rel, record in json.loads(p.read_text(encoding='utf8'))['files'].items():
                    if self.permanent_history(rel):
                        required.add(self.locate(rel, record, hashes).relative_to(self.store).as_posix())
            remove = {}
            for sub in ('files', 'history'):
                start = safe_path(self.store, sub)
                if not start.exists(): continue
                for base, dirs, names in os.walk(start, followlinks=False):
                    for name in dirs + names:
                        safe_path(self.store, (Path(base)/name).relative_to(self.store).as_posix())
                    for name in names:
                        p = Path(base)/name; rel = p.relative_to(self.store).as_posix()
                        if rel not in required:
                            remove[rel] = dict(sha256=digest(p), bytes=p.stat().st_size)
            plan = dict(schema=1, latest=latest, config_sha256=digest(self.store/'archive_config.json'),
                        manifests=manifests, kept_paths=sorted(keep), remove=remove,
                        kept_files=len(keep), kept_bytes=sum(v['bytes'] for v in keep.values()),
                        remove_bytes=sum(v['bytes'] for v in remove.values()),
                        workspace_and_game_untouched=True)
            destination = safe_path(self.root, Path(destination).resolve().relative_to(self.root).as_posix())
            atomic_json(destination, plan)
            print(json.dumps({k:plan[k] for k in ('kept_files','kept_bytes','remove_bytes')}), flush=True)
            return plan

    def compact_apply(self, plan_path):
        """Retire old binary versions only after verifying all retained versions.

        Retired manifests remain as an audit trail. Their replacement manifests
        retain complete concept and Markdown history. No working source is removed.
        A crash after publishing retention can leave extra bytes, never missing
        retained content; an unfinished deletion plan can be resumed.
        """
        with self.lock():
            plan = json.loads(Path(plan_path).read_text(encoding='utf8'))
            if digest(self.store/'archive_config.json') != plan['config_sha256']:
                raise RuntimeError('Retention configuration changed; create a new plan')
            plan_sha = digest(Path(plan_path))
            receipt_path = self.store/'retention_applied.json'
            prior = json.loads(receipt_path.read_text(encoding='utf8')) if receipt_path.exists() else {}
            resuming = prior.get('plan_sha256') == plan_sha and prior.get('status') == 'deleting'
            latest, records = self.latest()
            if not resuming:
                if latest != plan['latest']: raise RuntimeError('Archive changed after retention plan')
                for rel in self.inventory()[1]:
                    if rel not in records or digest(safe_path(self.root, rel)) != records[rel]['sha256']:
                        raise RuntimeError('Working source changed after plan; checkpoint it first: '+rel)
                actual = {p.relative_to(self.store).as_posix():digest(p) for p in self.active_snapshots()}
                if actual != plan['manifests']: raise RuntimeError('Snapshot history changed after plan')
                # Check everything to be removed BEFORE publishing the new view.
                for rel, record in plan['remove'].items():
                    if not rel.startswith(('files/', 'history/')): raise ValueError('Invalid deletion target')
                    p = safe_path(self.store, rel)
                    if digest(p) != record['sha256']: raise RuntimeError('Archive payload changed: '+rel)
                keep = {r: records[r] for r in plan['kept_paths']}
                if set(keep) != {r for r in records if self.selected(r) or self.permanent_history(r)}:
                    raise RuntimeError('Retention selection does not match plan')
                hashes = {}; required = set()
                for rel, record in keep.items():
                    required.add(self.locate(rel, record, hashes).relative_to(self.store).as_posix())
                for old_name in plan['manifests']:
                    old = json.loads(safe_path(self.store, old_name).read_text(encoding='utf8'))
                    for rel, record in old['files'].items():
                        if self.permanent_history(rel):
                            required.add(self.locate(rel, record, hashes).relative_to(self.store).as_posix())
                if required.intersection(plan['remove']):
                    raise RuntimeError('Deletion plan includes retained source/history')
                stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
                retired = self.retired_snapshots()
                for n, old_name in enumerate(plan['manifests']):
                    old = json.loads(safe_path(self.store, old_name).read_text(encoding='utf8'))
                    history = {r:v for r,v in old['files'].items() if self.permanent_history(r)}
                    for rel, record in history.items(): self.locate(rel, record, hashes)
                    replacement = f'snapshots/{stamp}_history_{n:04}.json'
                    atomic_json(safe_path(self.store, replacement), dict(schema=1, label='Permanent concept/MD history',
                                original_manifest=old_name, files=history))
                    retired[old_name] = dict(replacement=replacement, reason='User retention: last released model only')
                name = f'snapshots/{stamp}_retained.json'
                atomic_json(safe_path(self.store, name), dict(schema=1, created_utc=stamp,
                            label='All concepts and MD; selected released and active sources', files=keep,
                            archive_config=self.config, source_project=str(self.root), retention_plan_sha256=plan_sha))
                atomic_json(self.store/'LATEST.json', dict(manifest=name, sha256=digest(self.store/name)))
                atomic_json(self.store/'retired_snapshots.json', retired)
                atomic_json(self.store/'state.json', dict(snapshot=name, files=keep))
                prior = dict(status='deleting', plan_sha256=plan_sha, manifest=name,
                             kept_files=len(keep), removed_files=len(plan['remove']),
                             removed_bytes=plan['remove_bytes'], workspace_and_game_untouched=True)
                atomic_json(receipt_path, prior)
            self._verify(True)
            for rel, record in plan['remove'].items():
                if not rel.startswith(('files/', 'history/')): raise ValueError('Invalid deletion target')
                p = safe_path(self.store, rel)
                if not p.exists() and resuming: continue
                if digest(p) != record['sha256']: raise RuntimeError('Archive payload changed: '+rel)
                p.unlink()  # Exact validated regular file; never recurse through a directory.
            prior['status'] = 'complete'
            atomic_json(receipt_path, prior)
            print(json.dumps(prior), flush=True)
            return prior

    def restore(self, destination, snapshot=None, prefix=None):
        with self.lock():
            return self._restore(destination, snapshot, prefix)

    def _restore(self, destination, snapshot=None, prefix=None):
        destination = Path(os.path.abspath(destination))
        if destination == self.root or not destination.is_relative_to(self.root) or destination.is_relative_to(self.store):
            raise ValueError('Restore into a separate directory inside the project, outside the archive')
        destination = safe_path(self.root, destination.relative_to(self.root).as_posix())
        latest, _ = self.latest()
        if not latest: raise RuntimeError('No snapshot exists')
        selected_name = snapshot or latest['manifest']
        retired = self.retired_snapshots()
        while selected_name in retired:
            selected_name = retired[selected_name]['replacement']
        path = safe_path(self.store, selected_name)
        data = json.loads(path.read_text(encoding='utf8')); count=0; hashes={}
        selected = {rel: record for rel,record in data['files'].items()
                    if not prefix or rel == prefix or rel.startswith(prefix.rstrip('/')+'/')}
        # Fail before writing anything if a destination file already exists.
        for rel in selected:
            dst = safe_path(destination,rel)
            if dst.exists(): raise FileExistsError('Restore never overwrites files: '+str(dst))
        for rel,record in selected.items():
            dst = safe_path(destination,rel)
            source = self.locate(rel,record,hashes)
            verified_copy(source,dst,record['sha256']); count+=1
        if not count: raise ValueError('No files matched restore selection')
        print(f'Restored and hash-verified {count} files into {destination}',flush=True)
        return count


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    scan=commands.add_parser('inventory');scan.add_argument('--topic')
    save=commands.add_parser('snapshot');save.add_argument('--topic');save.add_argument('--fast',action='store_true');save.add_argument('--label',default='checkpoint')
    check=commands.add_parser('verify');check.add_argument('--all',action='store_true')
    restore=commands.add_parser('restore');restore.add_argument('--destination',required=True,type=Path);restore.add_argument('--snapshot');restore.add_argument('--prefix')
    compact=commands.add_parser('compact'); choice=compact.add_mutually_exclusive_group(required=True)
    choice.add_argument('--plan',type=Path);choice.add_argument('--apply',type=Path)
    args=parser.parse_args();archive=Archive()
    if args.command=='snapshot':archive.snapshot(args.topic,args.fast,args.label)
    elif args.command=='verify':archive.verify(args.all)
    elif args.command=='restore':archive.restore(args.destination,args.snapshot,args.prefix)
    elif args.command=='compact':
        if args.plan: archive.compact_plan(args.plan)
        else: archive.compact_apply(args.apply)
    else:
        roots,files=archive.inventory(args.topic)
        print(json.dumps(dict(roots=roots,files=len(files),gib=sum(x['source_signature'][0] for x in files.values())/1024**3,free_gib=shutil.disk_usage(ROOT).free/1024**3),indent=2))


if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError) as error:
        print('DESIGN ARCHIVE ERROR:',error,file=sys.stderr);raise SystemExit(1)
