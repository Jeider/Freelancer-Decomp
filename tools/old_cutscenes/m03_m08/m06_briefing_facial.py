"""Import only the original M06 briefing lipsync through Pythonlancer's meta API.

Stage first, then --apply writes only audio_meta.json and the narrowly patched
current briefing source. No facial workspace, final THN, DATA or game launch.
"""
import argparse
import ast
from contextlib import contextmanager
from decimal import Decimal
import difflib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from inventory import PL, OUT as AUDIT, REPO, sha, read_source

sys.path.insert(0, str(PL))
from story.cutscenes import meta, content, scene
from story.cutscenes.thn_parser import parse_motion_tables
from tools.audio_watcher import AudioWatcher
from tools.data_folder import DataFolder
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydub import AudioSegment


NAME = 'm06_briefing'
ROOT = AUDIT / NAME
OUT = ROOT / 'facial_meta'
SOURCE = PL.parent.parent / f'DATA/SCRIPTS/MOD/{NAME}.thn'
SCENE = PL / f'story/cutscenes/story_scenes/{NAME}.py'
DATABASE = PL / 'story/cutscenes/db/audio_meta.json'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return sha(path.read_bytes())


def write_report(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


@contextmanager
def database_at(path):
    with patch.object(meta.MetaDatabase, 'get_database_file_location', staticmethod(lambda: path)):
        yield


def briefing_props():
    """Load only current script definitions; do not import/run mission generation."""
    path = PL / 'story/scripts/main/mission6.py'
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    tree.body = [n for n in tree.body if
                 isinstance(n, ast.ImportFrom) and n.module in ('audio', 'audio.delivery', 'story', 'audio.sound', 'story.actors') or
                 isinstance(n, ast.ClassDef) and n.name in ('Msn6', 'Msn6Briefieng')]
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            cls.body = [n for n in cls.body if not (isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id.startswith('THORN') for t in n.targets))]
    module = ModuleType('briefing_props_for_facial_import')
    exec(compile(tree, str(path), 'exec'), vars(module))
    return module.Msn6Briefieng(SimpleNamespace(MISSION_INDEX=6))


def parse_source():
    text = SOURCE.read_text(encoding='utf-8-sig')
    with patch.object(read_source, 'SOURCE', SimpleNamespace(read_text=lambda **kw: text)):
        source = read_source.read()
    assert source == read(ROOT / 'source.json'), 'Current THN differs from the audited source cues'
    spec = read(ROOT / 'spec.json')
    motions = parse_motion_tables(text)
    source_motions = [(i, e) for i, e in enumerate(source['events']) if e[1] == 'START_MOTION']
    assert len(motions) == len(source_motions)
    raw = {}
    for (i, event), motion in zip(source_motions, motions):
        assert motion['delay'] == event[0] and motion['targets'] == event[2]
        assert motion['animation'] == event[3]['animation']
        raw[i] = motion
    sounds = {s.line.index: s for s in briefing_props().get_sounds()}
    records, lines, indices = {}, [], set()
    for line in spec['dialogue']:
        if not line['lip_events']:
            continue
        sound = sounds[line['index']]
        assert sound.get_nickname() == line['sound'] and sound.line.actor.__name__ == line['actor']
        clips = []
        for i in line['lip_events']:
            motion = raw[i]
            assert motion['targets'] == [line['character']]
            assert motion['animation'].lower().startswith('sc_dx_')
            # The console editor's LipsParser reads props from one line.
            # Fold line breaks only; retain all Lua keys, values and spelling.
            props = ' '.join(part.strip() for part in motion['props'].splitlines())
            probe = parse_motion_tables(f'events={{{{0,START_MOTION,{{"Char_the"}},{props}}}}}')[0]
            assert probe['parameters'] == motion['parameters']
            delay = float(Decimal(str(motion['delay'])) - Decimal(str(line['start'])))
            clips.append(dict(source_event=i, delay=delay, props=props,
                              source_props=motion['props'], parameters=motion['parameters']))
            assert i not in indices
            indices.add(i)
        records[line['sound']] = [dict(delay=c['delay'], props=c['props']) for c in clips]
        lines.append(dict(index=line['index'], sound=line['sound'], character=line['character'],
                          source_start=line['start'], clips=clips))
    assert indices == set(spec['lip_events'])
    assert len(records) == 28 and len(indices) == 63
    return records, lines, sounds


def patch_scene(data, indices):
    """Remove auto_lip=True from existing calls without rewriting user code."""
    text = data.decode('utf-8')
    rows = text.splitlines(keepends=True)
    starts, total = [], 0
    for row in rows:
        starts.append(total)
        total += len(row)

    def offset(row, column):
        # AST columns are UTF-8 byte offsets; preserve original CRLF and text.
        return starts[row - 1] + len(rows[row - 1].encode('utf-8')[:column].decode('utf-8'))

    tree = ast.parse(text)
    edits, found = [], set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'facial'):
            continue
        index = next(ast.literal_eval(k.value) for k in node.keywords if k.arg == 'index')
        assert index in indices and index not in found
        found.add(index)
        for keyword in node.keywords:
            if keyword.arg != 'auto_lip':
                continue
            assert isinstance(keyword.value, ast.Constant) and keyword.value.value is True
            begin = offset(keyword.lineno, keyword.col_offset)
            end = offset(keyword.end_lineno, keyword.end_col_offset)
            comma = text.rfind(',', offset(node.lineno, node.col_offset), begin)
            assert comma >= 0 and not text[comma + 1:begin].strip()
            edits.append((comma, end))
    assert found == indices and len(edits) == 27  # 100 already uses manual facial.
    for begin, end in sorted(edits, reverse=True):
        text = text[:begin] + text[end:]
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'facial':
            node.keywords = [k for k in node.keywords if k.arg != 'auto_lip']
    assert ast.dump(tree) == ast.dump(ast.parse(text))
    return text.encode('utf-8')


def save_records(path, records, sounds):
    """The exact save method called by single.py meta after editor acceptance."""
    by_name = {s.get_nickname(): s for s in sounds.values()}
    with database_at(path):
        manager = meta.LipSyncManager(tpl_manager=None)
        for nickname, record in records.items():
            manager.save_line_meta(by_name[nickname], [meta.Lip(**item) for item in record])
        for nickname, record in records.items():
            assert [lip.get_meta() for lip in manager.get_line_meta(by_name[nickname])] == record
            # Prove these stored records can be reopened and saved by the
            # existing console editor, including multiple clips per line.
            workspace = '\n'.join('{\n-- LIP\n' + str(item['delay']) + ',\nSTART_MOTION,\n'
                                  '{"Char_the"},\n' + item['props'] + '\n},' for item in record)
            with patch.object(DataFolder, 'get_facial', return_value=workspace.splitlines()):
                assert [lip.get_meta() for lip in meta.LipsParser().get_lips()] == record


def validate(scene_path, db_path, records, lines):
    """Compare all non-facial behavior with the user's snapshot, in memory."""
    env = Environment(loader=FileSystemLoader(str(PL / 'templates')), undefined=StrictUndefined)
    templates = SimpleNamespace(get_result=lambda path, params: env.get_template(path).render(**params))
    audio = {}

    def measure(watcher, subfolder, filename, russian=True):
        assert russian
        key = f'{subfolder}/{filename}'
        if key not in audio:
            path = PL.parent.parent / 'DATA/AUDIO/MOD' / key
            data = path.read_bytes()
            previous = Path.cwd()
            os.chdir(OUT)
            try:
                duration = AudioSegment.from_file(io.BytesIO(data), format='wav').duration_seconds
            finally:
                os.chdir(previous)
            audio[key] = dict(path=str(path), sha256=sha(data), duration=duration)
        return audio[key]['duration']

    def render(path, sound_only):
        definition = importlib.util.spec_from_file_location('briefing_facial_check_' + str(sound_only), path)
        module = importlib.util.module_from_spec(definition)
        definition.loader.exec_module(module)
        calls = {}
        original_facial = content.Character.facial

        def facial(character, group, index, **kwargs):
            assert index not in calls
            calls[index] = dict(start=character.root.get_group(group).get_time(), character=character.name)
            if sound_only:
                # The current source already requests manual 100, whose
                # record does not yet exist. Keep native sound/clock behavior
                # while omitting only face animation for the comparison.
                kwargs.update(auto_lip=False, no_anim=True)
            original_facial(character, group, index, **kwargs)
            calls[index]['end'] = character.root.get_group(group).get_time()

        with database_at(db_path), patch.object(scene, 'DUMPS_PATH', PL.parent / 'SCENES/DUMPS'), \
                patch.object(AudioWatcher, 'watch_cutscene_audio_duration', measure), \
                patch.object(content.Character, 'facial', facial):
            instance = module.M06BriefingScene(templates, briefing_props(), russian=True)
            rendered = instance.get_content()
        with patch.object(read_source, 'SOURCE', SimpleNamespace(read_text=lambda **kw: rendered)):
            parsed = read_source.read()
        nonfacial = [(time, type(event).__name__, event.get_thorn(time)) for time, event in instance.events
                     if not isinstance(event, content.FacialEvent)]
        faces = [(time, event.get_params()) for time, event in instance.events if isinstance(event, content.FacialEvent)]
        return instance, parsed, calls, nonfacial, faces

    baseline = render(OUT / 'm06_briefing.before.py', sound_only=True)
    candidate = render(scene_path, sound_only=False)
    assert baseline[2] == candidate[2], 'A facial call changed the current user clock'
    differences = [(i, a, b) for i, (a, b) in enumerate(zip(baseline[3], candidate[3])) if a != b]
    assert len(baseline[3]) == len(candidate[3]) and not differences, ('Non-facial events changed', differences[:3])
    assert baseline[0].get_duration() == candidate[0].get_duration()
    assert baseline[1]['entities'] == candidate[1]['entities']
    expected = []
    source = read(ROOT / 'source.json')
    for line in lines:
        call = candidate[2][line['index']]
        assert call['character'] == line['character']
        for clip in line['clips']:
            expected.append((call['start'] + clip['delay'], dict(object_name=line['character'], motion=clip['props'])))
    assert candidate[4] == expected and len(expected) == 63
    faces = [e for e in candidate[1]['events'] if e[1] == 'START_MOTION'
             and e[3]['animation'].lower().startswith('sc_dx_')]
    assert len(faces) == len(expected)
    for event, (time, params), clip in zip(faces, expected, [c for line in lines for c in line['clips']]):
        assert abs(event[0] - time) < 1e-8
        assert event[2] == [params['object_name']]
        assert event[3] == source['events'][clip['source_event']][3], clip
    return dict(scene_sha256=digest(scene_path), database_sha256=digest(db_path),
                facial_lines=len(records), facial_clips=len(expected),
                nonfacial_events_unchanged=len(candidate[3]), duration=candidate[0].get_duration(),
                facial_calls=candidate[2], ru_audio=audio, console_roundtrip=True,
                user_source_preserved_except_auto_lip=True, parameters_retimed=False,
                final_thn_written=False, data_writes=False)


def check_hashes(mapping):
    for path, expected in mapping.items():
        assert digest(Path(path)) == expected, f'Input changed: {path}'


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    assert not (OUT / 'installed.json').exists(), 'Already installed; do not overwrite later manual work'
    before_scene, before_db = SCENE.read_bytes(), DATABASE.read_bytes()
    for filename, data in (('m06_briefing.before.py', before_scene), ('audio_meta.before.json', before_db)):
        path = OUT / filename
        if path.exists():
            assert path.read_bytes() == data, f'Current file changed since preparation: {filename}'
        else:
            path.write_bytes(data)
    records, lines, sounds = parse_source()
    old_db = json.loads(before_db)
    assert not set(records).intersection(old_db), 'Existing briefing metadata requires explicit reconciliation'
    (OUT / 'parsed_facial.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
    stage_db = OUT / 'audio_meta.json'
    stage_db.write_bytes(before_db)
    save_records(stage_db, records, sounds)
    assert read(stage_db) == {**old_db, **records}
    staged_scene = OUT / f'{NAME}.py'
    staged_scene.write_bytes(patch_scene(before_scene, {line['index'] for line in lines}))
    difference = '\n'.join(difflib.unified_diff(before_scene.decode('utf-8').splitlines(),
                                               staged_scene.read_text(encoding='utf-8').splitlines(),
                                               fromfile=str(SCENE), tofile=str(staged_scene), lineterm='')) + '\n'
    (OUT / 'scene.patch').write_text(difference, encoding='utf-8')
    report = validate(staged_scene, stage_db, records, lines)
    write_report('validation.json', report)
    protected_paths = [SOURCE, ROOT / 'source.json', ROOT / 'spec.json',
                       PL.parent / f'SCENES/{NAME}.blend', PL.parent / f'SCENES/DUMPS/{NAME}.json',
                       PL / 'story/scripts/main/mission6.py', PL / 'story/cutscenes/content.py',
                       PL / 'story/cutscenes/meta.py', PL / 'story/cutscenes/thn_parser.py',
                       PL / 'single.py']
    protected_paths += [p for p in (PL / 'story/cutscenes/story_scenes').glob('*.py') if p != SCENE]
    protected = {str(p): digest(p) for p in protected_paths}
    protected.update({a['path']: a['sha256'] for a in report['ru_audio'].values()})
    check_hashes(protected)
    assert SCENE.read_bytes() == before_scene and DATABASE.read_bytes() == before_db
    plan = dict(scene=dict(target=str(SCENE), stage=str(staged_scene), before=sha(before_scene), after=digest(staged_scene)),
                database=dict(target=str(DATABASE), stage=str(stage_db), before=sha(before_db), after=digest(stage_db)),
                records=records, lines=lines, protected=protected,
                untouched_database_records=len(old_db), audio_only_line=150,
                source=str(SOURCE), source_sha256=digest(SOURCE),
                console_save_method='LipSyncManager.save_line_meta -> MetaDatabase.set_meta -> save_db',
                final_thn_written=False, data_writes=False)
    write_report('update_plan.json', plan)
    print(f'Prepared 28 records / 63 exact source clips; {len(old_db)} existing records preserved.')
    print(f'Console roundtrip and native scene check passed; {report["nonfacial_events_unchanged"]} non-facial events unchanged.')


def apply():
    plan = read(OUT / 'update_plan.json')
    assert plan['scene']['target'] == str(SCENE) and plan['database']['target'] == str(DATABASE)
    assert plan['scene']['stage'] == str(OUT / f'{NAME}.py')
    assert plan['database']['stage'] == str(OUT / 'audio_meta.json')
    check_hashes(plan['protected'])
    for key in ('scene', 'database'):
        item = plan[key]
        for path in (Path(item['target']), Path(item['stage'])):
            assert not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)), path
        assert digest(Path(item['target'])) == item['before']
        assert digest(Path(item['stage'])) == item['after']
    records, lines, sounds = parse_source()
    assert records == plan['records'] and lines == plan['lines']
    assert patch_scene(SCENE.read_bytes(), {line['index'] for line in lines}) == Path(plan['scene']['stage']).read_bytes()
    validate(Path(plan['scene']['stage']), Path(plan['database']['stage']), records, lines)
    backup_db, backup_scene = DATABASE.read_bytes(), SCENE.read_bytes()
    try:
        save_records(DATABASE, records, sounds)
        assert digest(DATABASE) == plan['database']['after']
        SCENE.write_bytes(Path(plan['scene']['stage']).read_bytes())
        assert digest(SCENE) == plan['scene']['after']
        report = validate(SCENE, DATABASE, records, lines)
        assert read(DATABASE) == {**json.loads(backup_db), **records}
        check_hashes(plan['protected'])
    except BaseException:
        DATABASE.write_bytes(backup_db)
        SCENE.write_bytes(backup_scene)
        raise
    write_report('installed_validation.json', report)
    plan['installed'] = True
    write_report('installed.json', plan)
    print('Saved 28 briefing records / 63 clips through the native console save API.')
    print('Briefing now reads saved facial tracks; user timing/body edits and other metadata unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    apply() if parser.parse_args().apply else prepare()
