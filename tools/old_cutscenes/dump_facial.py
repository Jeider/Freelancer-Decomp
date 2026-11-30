"""Dump original M01-M08 facial tracks; apply only audio_meta.json.

No scene code, auto_lip options, audio, THN files or DATA are ever written.
All original facial clips are archived, including silent reactions and retired
dialogue. Spoken tracks retain their original sound names; applying them to
rewritten dialogue is the user's decision. Existing metadata is never replaced.
"""
import argparse
import ast
from collections import Counter
from contextlib import contextmanager
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
PL = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
GAME = PL.parents[1]
OUT = REPO / 'out/story_cutscenes/facial_meta'
DATABASE = PL / 'story/cutscenes/db/audio_meta.json'
sys.path.insert(0, str(PL))
sys.path.insert(0, str(REPO / 'tools/berlin_cutscene'))
from story.cutscenes import meta
from story.cutscenes.content import FacialEvent
from story.cutscenes.thn_parser import MotionReader, parse_motion_tables
from audio.sound import CutsceneSound
from tools.data_folder import DataFolder
from jinja2 import Environment, FileSystemLoader, StrictUndefined
import read_source


EARLY_SOURCES = {
    ('m01', 'BarmanScene'): 'm01_intro_barman',
    ('m01_cityscape', 'CityscapeScene'): 'm01_intro_cityscape',
    ('m01_offer', 'OfferScene'): 'm01_s13_offer',
    ('m01_offer', 'OfferAcceptScene'): 'm01_s13_done',
    ('m01_berlin', 'BerlinScene'): 'm01_berlin_bar',
    ('m01_bizmark', 'BizmarkScene'): 'm01_bizmark_bar',
}
EARLY_AUDITS = {
    'm01_berlin_bar': 'tools/berlin_cutscene',
    'm01_bizmark_bar': 'tools/bizmark_cutscene',
    'm02_bship_bar_offer': 'out/story_cutscenes/m02_offer',
    'm02_bship_bar_accept': 'out/story_cutscenes/m02_accept',
    'm02_jacobo_offer': 'out/story_cutscenes/m02_jacobo',
    'm02_reichman': 'out/story_cutscenes/m02_done',
    'm02_bship_bar_decision': 'tools/m02_m08_cutscenes/bundle/m02_bship_bar_decision',
}
EXCLUDED = {
    (6, 'briefing'): 'Already imported and compiled by the user',
    (8, 'sprague'): 'Not parsed; excluded by the user',
    (8, 'prince_wales'): 'Not parsed; excluded by the user',
}
# Source event IDs, reviewed against the original sound/animation blocks.
# These are silent reactions, not continuations of the preceding dialogue.
SILENT = {
    'm02_jacobo_offer': {34},
    'm04_hatcher': {25},
    'm06_torpedo_alert': {16},
    'm07_gunners': {103, 107},
    'm07_reward': {38},
}
# An explicit one-second preparatory facial before Hatcher's line 220.
PRE_ROLL = {'m08_osiris': {169: 168}}
VOICE = re.compile(r'DX_(m\d+_.+)_(\d+)_([^_]+)', re.I)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')


def protected_files():
    paths = set((PL / 'story/cutscenes').rglob('*.py'))
    paths.update((PL / 'story/scripts').rglob('*.py'))
    paths.update((GAME / 'DATA/SCRIPTS/MOD').glob('m0*.thn'))
    return {str(p): sha(p.read_bytes()) for p in sorted(paths)}


def check_protected(expected):
    actual = protected_files()
    assert actual == expected, 'Scene/script/THN files changed; refusing to apply'


def console_props(raw):
    """Fold trivia only; a Lua line comment must not swallow later properties."""
    parts, cursor = [], 0
    for token in MotionReader(raw).tokens:
        gap = raw[cursor:token.start]
        parts.append(' ' if '--' in gap else ' '.join(gap.splitlines()))
        parts.append(raw[token.start:token.end])
        cursor = token.end
    result = ''.join(parts).strip()
    assert '\n' not in result and '\r' not in result
    return result


def current_dialogue():
    """Instantiate only dialogue definitions, never mission/scene generators."""
    bindings, sounds, exclusions = [], {}, []
    for mission in range(1, 9):
        path = PL / f'story/scripts/main/mission{mission}.py'
        tree = ast.parse(path.read_text(encoding='utf-8-sig'))
        body = []
        props_classes = []
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module in (
                    'audio', 'audio.delivery', 'story', 'audio.sound', 'story.actors'):
                body.append(node)
            if not isinstance(node, ast.ClassDef):
                continue
            if node.name == f'Msn{mission}':
                body.append(node)
                continue
            if not any(isinstance(b, ast.Attribute) and b.attr == 'CutsceneProps' for b in node.bases):
                continue
            values = {n.targets[0].id: n.value for n in node.body
                      if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
            alias = ast.literal_eval(values['ALIAS'])
            props_classes.append(node.name)
            for key, value in values.items():
                if not (key.startswith('THORN') and isinstance(value, ast.Attribute)):
                    continue
                item = dict(mission=mission, alias=alias, props_class=node.name,
                            binding=key, module=value.value.id, scene_class=value.attr)
                item['scene_file'] = str(PL / f'story/cutscenes/story_scenes/{item["module"]}.py')
                if (mission, alias) in EXCLUDED:
                    exclusions.append(dict(item, reason=EXCLUDED[(mission, alias)]))
                else:
                    item['source_name'] = EARLY_SOURCES.get((item['module'], item['scene_class']), item['module'])
                    bindings.append(item)
            node.body = [n for n in node.body if not (
                isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and
                t.id.startswith('THORN') for t in n.targets))]
            body.append(node)
        tree.body = body
        module = ModuleType(f'facial_dump_mission_{mission}')
        exec(compile(tree, str(path), 'exec'), vars(module))
        for name in props_classes:
            instance = getattr(module, name)(SimpleNamespace(MISSION_INDEX=mission))
            for sound in instance.get_sounds():
                nickname = sound.get_nickname()
                assert nickname not in sounds, nickname
                sounds[nickname] = sound
    assert len(exclusions) == 3
    return bindings, sounds, exclusions


def parse_scene(binding):
    name = binding['source_name']
    path = GAME / f'DATA/SCRIPTS/MOD/{name}.thn'
    raw = path.read_bytes()
    text = raw.decode('utf-8-sig')
    with patch.object(read_source, 'SOURCE', SimpleNamespace(read_text=lambda **kw: text)):
        source = read_source.read()
    audit = REPO / EARLY_AUDITS.get(name, f'out/story_cutscenes/m03_m08/{name}')
    audited = audit / 'source.json'
    if audited.exists():
        # The equip source has harmless entity differences. Its events are
        # exactly the audited events, which is the evidence needed here.
        assert source['events'] == read(audited)['events'], (name, 'Source events differ from saved audit')
    spec = read(audit / 'spec.json') if (audit / 'spec.json').exists() else None
    motions = parse_motion_tables(text)
    events = source['events']
    motion_events = [(i, e) for i, e in enumerate(events) if e[1] == 'START_MOTION']
    assert len(motions) == len(motion_events), name
    clips = {}
    for (i, event), motion in zip(motion_events, motions):
        assert (motion['delay'], motion['targets'], motion['animation']) == (
            event[0], event[2], event[3]['animation']), (name, i)
        if not motion['animation'].lower().startswith('sc_dx_'):
            continue
        props = console_props(motion['props'])
        probe = parse_motion_tables(f'events={{{{0,START_MOTION,{{"Char_the"}},{props}}}}}')[0]
        assert probe['parameters'] == motion['parameters'], (name, i, 'Folding changed properties')
        clips[i] = dict(source_event=i, source_time=motion['delay'], targets=motion['targets'],
                        source_props=motion['props'], props=props, parameters=motion['parameters'])
    voices, duplicates = [], []
    seen = {}
    for i, event in enumerate(events):
        match = VOICE.fullmatch(event[2][0]) if event[1] == 'START_SOUND' else None
        if not match:
            continue
        key = (event[0], event[2][0])
        if key in seen:
            assert event == events[seen[key]]
            duplicates.append(dict(event=i, same_as=seen[key]))
            continue
        seen[key] = i
        voices.append(dict(event=i, start=event[0], source_sound=event[2][0],
                           prefix=match[1], index=int(match[2]), speaker=match[3],
                           character=None, lip_events=[]))
    voices.sort(key=lambda v: (v['start'], v['event']))
    reviewed = {line['event']: line for line in spec['dialogue']} if spec and (
        not spec['dialogue'] or 'event' in spec['dialogue'][0]) else None
    for voice in voices:
        exact = [c for c in clips.values() if abs(c['source_time'] - voice['start']) < 0.0001]
        near = exact or [c for c in clips.values() if abs(c['source_time'] - voice['start']) <= 0.5]
        targets = {c['targets'][0] for c in near}
        if reviewed is not None and voice['event'] in reviewed:
            voice['character'] = reviewed[voice['event']]['character']
        elif len(targets) == 1:
            voice['character'] = next(iter(targets))
    # Delayed/continuing lips can start well after a sound. Infer only from
    # the same speaker's proven target elsewhere in this very source scene.
    for voice in voices:
        if voice['character'] is None:
            candidates = {v['character'] for v in voices if v['speaker'] == voice['speaker'] and v['character']}
            if len(candidates) == 1:
                voice['character'] = next(iter(candidates))
    used = set()
    for j, voice in enumerate(voices):
        next_start = voices[j + 1]['start'] if j + 1 < len(voices) else float('inf')
        ids = [i for i, c in clips.items() if c['targets'] == [voice['character']] and
               voice['start'] - 0.5 <= c['source_time'] < next_start - 0.5]
        if reviewed is not None and voice['event'] in reviewed:
            # Keep audited clip grouping, plus any delayed cue which was
            # omitted only because the old converter required a cue at onset.
            ids = sorted(set(ids) | set(reviewed[voice['event']]['lip_events']))
        ids = [i for i in ids if i not in SILENT.get(name, set())]
        ids.extend(i for i, owner in PRE_ROLL.get(name, {}).items() if owner == voice['event'])
        ids = sorted(set(ids))
        assert not used.intersection(ids), (name, voice['event'], 'Double-assigned clips')
        used.update(ids)
        voice['lip_events'] = ids
        voice['current_sound'] = reviewed[voice['event']]['sound'] if reviewed is not None and voice['event'] in reviewed else voice['source_sound']
        voice['retired_by_review'] = reviewed is not None and voice['event'] not in reviewed
        voice['record'] = [dict(delay=float(Decimal(str(clips[i]['source_time'])) - Decimal(str(voice['start']))),
                                props=clips[i]['props']) for i in ids]
    return dict(**binding, source=str(path), source_sha256=sha(raw),
                audited_events=str(audited) if audited.exists() else None,
                voices=voices, clips=list(clips.values()), duplicate_sounds=duplicates,
                unpaired_clips=[dict(c, reason='Silent reaction without a dialogue sound' if i in SILENT.get(name, set())
                                      else 'REVIEW: no unambiguous dialogue allocation')
                                for i, c in clips.items() if i not in used])


@contextmanager
def database_at(path):
    with patch.object(meta.MetaDatabase, 'get_database_file_location', staticmethod(lambda: path)):
        yield


def save_records(path, records, sounds):
    """Use the same metadata save method as single.py's console editor."""
    with database_at(path):
        manager = meta.LipSyncManager(None)
        for nickname, record in records.items():
            assert not manager.meta_db.record_exist(nickname), ('Existing entry must not be overwritten', nickname)
            # The console save API needs only the sound nickname. A retired
            # source sound remains valid metadata even without a VOICE_LINES
            # definition; do not fabricate dialogue or alter its nickname.
            sound = sounds.get(nickname) or CutsceneSound(line=None, name=nickname[3:], mission_segment=None)
            manager.save_line_meta(sound, [meta.Lip(**item) for item in record])
        for nickname, record in records.items():
            sound = sounds.get(nickname) or CutsceneSound(line=None, name=nickname[3:], mission_segment=None)
            assert [lip.get_meta() for lip in manager.get_line_meta(sound)] == record


def validate_records(records):
    count = 0
    for nickname, record in records.items():
        workspace = '\n'.join('{\n-- LIP\n' + str(item['delay']) + ',\nSTART_MOTION,\n'
                              '{"Char_the"},\n' + item['props'] + '\n},' for item in record)
        # No facial workspace file is created. Prove console re-editability.
        with patch.object(DataFolder, 'get_facial', return_value=workspace.splitlines()):
            assert [lip.get_meta() for lip in meta.LipsParser().get_lips()] == record, nickname
        motions = parse_motion_tables('events={' + workspace + '}')
        assert len(motions) == len(record), nickname
        for item, motion in zip(record, motions):
            assert item['delay'] == motion['delay'] and item['props'] == motion['props'], nickname
            assert motion['animation'].lower().startswith('sc_dx_'), nickname
            count += 1
    return count


def validate_source_clips(scenes):
    """Exercise native FacialEvent formatting in memory for every source clip."""
    env = Environment(loader=FileSystemLoader(str(PL / 'templates')), undefined=StrictUndefined)
    templates = SimpleNamespace(get_result=lambda name, params: env.get_template(name).render(**params))
    group = SimpleNamespace(add_event=lambda *args: None)
    root = SimpleNamespace(tpl_manager=templates, get_group=lambda name: group)
    count = 0
    for scene in scenes:
        clips = {c['source_event']: c for c in scene['clips']}
        allocated = [i for v in scene['voices'] for i in v['lip_events']]
        unpaired = [c['source_event'] for c in scene['unpaired_clips']]
        assert len(allocated + unpaired) == len(set(allocated + unpaired)) == len(clips)
        assert set(allocated + unpaired) == clips.keys(), scene['source_name']
        assert set(unpaired) == SILENT.get(scene['source_name'], set()), (
            scene['source_name'], 'Unreviewed orphan facial clips', unpaired)
        for voice in scene['voices']:
            for i, record in zip(voice['lip_events'], voice['record']):
                expected_delay = Decimal(str(clips[i]['source_time'])) - Decimal(str(voice['start']))
                assert Decimal(str(record['delay'])) == expected_delay
                assert record['props'] == clips[i]['props']
        for clip in clips.values():
            assert len(clip['targets']) == 1
            event = FacialEvent(root=root, object_name=clip['targets'][0], motion=clip['props'])
            rendered = event.get_thorn(clip['source_time'])
            parsed = parse_motion_tables('events={' + rendered + '}')[0]
            assert parsed['delay'] == clip['source_time']
            assert parsed['targets'] == clip['targets']
            assert parsed['parameters'] == clip['parameters']
            count += 1
    return count


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    protected = protected_files()
    before_bytes = DATABASE.read_bytes()
    before = json.loads(before_bytes)
    bindings, sounds, exclusions = current_dialogue()
    scenes = [parse_scene(binding) for binding in bindings]
    checked_clips = validate_source_clips(scenes)
    additions, existing, retired, audio_only, renames = {}, [], [], [], []
    for scene in scenes:
        for voice in scene['voices']:
            nickname = voice['source_sound']
            detail = dict(scene=scene['source_name'], source_event=voice['event'],
                          source_sound=nickname, current_sound=voice['current_sound'])
            if voice['retired_by_review'] or nickname not in sounds:
                # These are review hints, never automatic remapping rules.
                prefix_and_index = nickname.rsplit('_', 1)[0] + '_'
                retired.append(dict(detail, explicitly_retired=voice['retired_by_review'],
                                    source_name_exists=nickname in sounds,
                                    current_same_index_candidates=[k for k in sounds if k.startswith(prefix_and_index)]))
            if not voice['record']:
                voice['status'] = 'no_separate_source_clip'
                audio_only.append(detail)
            elif nickname in before:
                voice['status'] = 'existing_metadata_preserved'
                existing.append(dict(detail, same_as_source=before[nickname] == voice['record']))
            else:
                voice['status'] = 'add_metadata'
                if nickname in additions:
                    assert additions[nickname] == voice['record'], ('Conflicting source tracks', nickname)
                additions[nickname] = voice['record']
            if voice['source_sound'] != voice['current_sound']:
                renames.append(detail)
    assert all(1 <= int(VOICE.fullmatch(k)[1][1:3]) < 9 for k in additions)
    assert not any(k.startswith(('DX_m06_briefing_', 'DX_m08_sprague_', 'DX_m08_prince_wales_')) for k in additions)
    count = validate_records(additions)
    stage = OUT / 'audio_meta.json'
    stage.write_bytes(before_bytes)
    save_records(stage, additions, sounds)
    after = read(stage)
    assert after == dict(before, **additions)
    assert DATABASE.read_bytes() == before_bytes
    check_protected(protected)
    (OUT / 'audio_meta.before.json').write_bytes(before_bytes)
    write('records.json', additions)
    write('source_lips.json', dict(scenes=scenes, excluded=exclusions))
    unpaired = {s['source_name']: [dict(delay=c['source_time'], props=c['props']) for c in s['unpaired_clips']]
                for s in scenes if s['unpaired_clips']}
    validate_records(unpaired)
    write('unpaired_lips.json', unpaired)
    summary = dict(scenes=len(scenes), scenes_with_lips=sum(bool(s['clips']) for s in scenes),
                   original_clips=checked_clips, added_records=len(additions),
                   added_clips=count, existing_records_preserved=len(before),
                   total_records=len(after), source_names_missing_or_retired=len(retired), audio_only_lines=len(audio_only),
                   unpaired_clips=sum(len(s['unpaired_clips']) for s in scenes),
                   per_mission=dict(Counter(k[3:6] for k in additions)))
    write('validation.json', dict(summary=summary, existing=existing, retired=retired,
                                 no_separate_clip=audio_only, renamed=renames,
                                 console_roundtrip=True, source_parameter_roundtrip=True,
                                 native_facial_event_roundtrip=True, all_source_clips_accounted_for=True,
                                 protected_files=protected))
    write('update_plan.json', dict(target=str(DATABASE), before_sha256=sha(before_bytes),
                                  after_sha256=sha(stage.read_bytes()), records_sha256=sha((OUT / 'records.json').read_bytes()),
                                  protected_files=protected, summary=summary))
    print(json.dumps(summary, indent=2))
    for scene in scenes:
        unmapped = [c['source_event'] for c in scene['unpaired_clips']]
        print(scene['source_name'], len(scene['clips']), 'clips;', len(scene['voices']), 'lines; unpaired:', unmapped)


def apply():
    plan = read(OUT / 'update_plan.json')
    assert plan['target'] == str(DATABASE)
    assert not DATABASE.is_symlink() and not DATABASE.is_junction()
    assert DATABASE.resolve() == DATABASE
    before_bytes = DATABASE.read_bytes()
    assert sha(before_bytes) == plan['before_sha256'], 'Metadata changed since preparation'
    assert sha((OUT / 'records.json').read_bytes()) == plan['records_sha256']
    assert sha((OUT / 'audio_meta.json').read_bytes()) == plan['after_sha256']
    check_protected(plan['protected_files'])
    records = read(OUT / 'records.json')
    before = json.loads(before_bytes)
    assert not before.keys() & records.keys()
    _, sounds, _ = current_dialogue()
    validate_records(records)
    expected = dict(before, **records)
    assert read(OUT / 'audio_meta.json') == expected
    try:
        save_records(DATABASE, records, sounds)
        assert read(DATABASE) == expected
        assert sha(DATABASE.read_bytes()) == plan['after_sha256']
    except BaseException:
        DATABASE.write_bytes(before_bytes)
        raise
    check_protected(plan['protected_files'])
    write('installed.json', dict(target=str(DATABASE), sha256=sha(DATABASE.read_bytes()),
                                 summary=plan['summary'], protected_files_unchanged=True,
                                 existing_entries_unchanged=True, only_external_write=str(DATABASE)))
    print(json.dumps(plan['summary'], indent=2))
    print('Verified: only audio_meta.json updated; scene sources and THN files unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    apply() if args.apply else prepare()
