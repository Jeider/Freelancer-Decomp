"""Prepare/apply reviewed M07 Python sources only; no THN/DATA generation."""
import argparse
import difflib
import json
from pathlib import Path
import subprocess

from m06_timing_review import declarations, digest, read, check_protected


REPO = Path(__file__).resolve().parents[3]
ROOT = REPO / 'out/story_cutscenes/m03_m08'
OUT = ROOT / 'm07_timing_review'
PL = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
DESTINATION = PL / 'story/cutscenes/story_scenes'
SCENES = ('m07_battleship', 'm07_check_artifact', 'm07_gunners', 'm07_offer',
          'm07_reward', 'm07_omega13', 'm07_tau_arrival')
UNCHANGED = ('m07_offer_accept', 'm07_offer_decision')


def validate_report(name, installed=False):
    folder = ROOT / name
    report_path = folder / (('installed_' if installed else '') + 'source_ru_check.json')
    report = read(report_path)
    stage = (DESTINATION if installed else folder) / f'{name}.py'
    assert report['scene_sha256'] == digest(stage)
    assert report['spec_sha256'] == digest(folder / 'spec.json')
    assert report['working_ru'] and report['source_ru'] and report['language'] == 'RU'
    assert report['installed'] == installed and not report['final_thn_written']
    assert not report['events_past_scene_end'] and not report['inherited_unresolved_references']
    assert all(line['pause'] >= -1e-6 for line in report['timeline'])
    cameras = sorted((a for a in report['action_timeline'] if a['kind'] == 'SET_CAMERA'),
                     key=lambda a: (a['source_time'], a['source_index']))
    assert all(a['time'] <= b['time'] + 1e-6 for a, b in zip(cameras, cameras[1:]))
    return report


def prepare():
    baseline = read(OUT / 'before.json')
    assert set(baseline['scenes']) == set(SCENES + UNCHANGED)
    protected = dict(baseline['protected'])
    for name in UNCHANGED:
        item = baseline['scenes'][name]
        protected[item['source_path']] = item['sha256']
    check_protected(protected)
    # These are read-only inputs too. Binary hashes of authoring PCM and DATA
    # compressed WAVs normally differ; only absent destination names are known
    # missing audio, not every differently encoded file.
    dependencies = [PL / path for path in ('story/cutscenes/content.py', 'story/cutscenes/scene.py',
                    'story/actors.py', 'story/script.py', 'audio/sound.py')]
    dependencies += list((PL.parent.parent / 'DATA/SCRIPTS/MOD').glob('m07_*.thn'))
    for path in dependencies:
        protected[str(path)] = digest(path)
    files, summaries, checked_inputs, pending_audio, audio_comparison = [], {}, {}, {}, {}
    for name in SCENES:
        folder = ROOT / name
        stage, target = folder / f'{name}.py', DESTINATION / f'{name}.py'
        before = baseline['scenes'][name]
        old_spec = read(OUT / f'{name}.before.spec.json')
        spec = read(folder / 'spec.json')
        report = validate_report(name)
        review = spec['dialogue_review']
        assert digest(target) == before['sha256'], f'Current source changed: {target}'
        assert digest(stage) == spec['source_scene_sha256']
        assert spec['working_scripts'] and not spec['absolute']
        assert declarations(stage.read_text(encoding='utf-8')) == declarations(target.read_text(encoding='utf-8'))
        assert set(spec['actions']) == set(old_spec['actions']) - set(review['retired_actions'])
        assert set(line['event'] for line in spec['dialogue']) == (
            set(line['event'] for line in old_spec['dialogue']) - set(line['event'] for line in review['removed_lines']))
        for key in ('points', 'objects', 'characters', 'cameras', 'names', 'lip_events', 'voice_events', 'attachment_events'):
            assert spec[key] == old_spec[key], (name, key)
        dump = PL.parent / f'SCENES/DUMPS/{name}.json'
        assert digest(dump) == spec['original_dump_sha256'] == report['dump_sha256']
        if review['notes']:
            assert all('# ' + note in stage.read_text(encoding='utf-8') for note in review['notes'])
        for audio in report['ru_audio'].values():
            path = Path(audio['path'])
            assert path.is_relative_to(PL.parent / 'AUDIO_CUTSCENE_RU')
            assert digest(path) == audio['sha256']
            protected[str(path)] = audio['sha256']
            data = PL.parent.parent / 'DATA/AUDIO/MOD' / path.relative_to(PL.parent / 'AUDIO_CUTSCENE_RU')
            data_hash = digest(data) if data.exists() else None
            if data_hash:
                protected[str(data)] = data_hash
            audio_comparison[str(data)] = dict(source=str(path), source_sha256=audio['sha256'], data_sha256=data_hash)
            if data_hash is None:
                pending_audio[str(data)] = audio_comparison[str(data)]
        for filename in ('spec.json', 'source_ru_check.json', 'source.json'):
            checked_inputs[str(folder / filename)] = digest(folder / filename)
        diff = ''.join(difflib.unified_diff(target.read_text(encoding='utf-8').splitlines(True),
                                          stage.read_text(encoding='utf-8').splitlines(True),
                                          fromfile=str(target), tofile=str(stage)))
        assert diff
        (OUT / f'{name}.patch').write_text(diff, encoding='utf-8')
        files.append(dict(name=name, stage=str(stage), target=str(target), before=before['sha256'], after=digest(stage)))
        summaries[name] = dict(duration=report['duration'], lines=report['master_lines'],
                               actions=report['master_actions_checked'],
                               removed_lines=[(s['prefix'], s['index']) for s in review['removed_lines']],
                               retired_actions=review['retired_actions'],
                               changed_lines=[dict(before=(s['before']['prefix'], s['before']['index'], s['before']['actor']),
                                                   after=(s['after']['prefix'], s['after']['index'], s['after']['actor']))
                                              for s in review['changed_lines']],
                               negative_delays={str(a['source_index']): a['anchor']['delay'] for a in report['action_timeline']
                                                if a['anchor'] and a['anchor']['delay'] < 0},
                               physical_blocks=spec['relative_timing']['physical_blocks'])
    for name in UNCHANGED:
        validate_report(name, installed=True)
    for filename in ('check.py', 'read_source.py'):
        tool = Path(__file__).with_name(filename)
        if tool.exists():
            checked_inputs[str(tool)] = digest(tool)
    plan = dict(files=files, protected=protected, checked_inputs=checked_inputs, summaries=summaries,
                unchanged=list(UNCHANGED), pending_audio_sync=pending_audio,
                audio_comparison=audio_comparison,
                audio_source='Assets/AUDIO_CUTSCENE_RU', dialogue_scripts_edited=False,
                master_read=False, final_thn_written=False, data_writes=False, game_launched=False)
    (OUT / 'update_plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Prepared {len(files)} checked Python scenes; {len(protected)} protected files.')
    print(f'Current RU audio names missing from DATA: {len(pending_audio)}; source assets exist.')


def apply():
    plan = read(OUT / 'update_plan.json')
    assert [item['name'] for item in plan['files']] == list(SCENES)
    check_protected(plan['protected'])
    check_protected(plan['checked_inputs'])
    assert all(not Path(path).exists() for path in plan['pending_audio_sync'])
    backups, written = {}, []
    for item in plan['files']:
        target, stage = Path(item['target']), Path(item['stage'])
        assert target == DESTINATION / f"{item['name']}.py"
        assert stage == ROOT / item['name'] / f"{item['name']}.py"
        for path in (target, stage):
            assert not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)), path
        assert digest(target) == item['before'] and digest(stage) == item['after']
        validate_report(item['name'])
        backups[target] = target.read_bytes()
    try:
        for item in plan['files']:
            target = Path(item['target'])
            target.write_bytes(Path(item['stage']).read_bytes())
            written.append(target)
            assert digest(target) == item['after']
        for name in SCENES + UNCHANGED:
            subprocess.run([str(PL / '.venv/Scripts/python.exe'), '-B', str(Path(__file__).with_name('check.py')),
                            '--scene', name, '--working-ru', '--source-ru', '--installed'], cwd=REPO, check=True)
            validate_report(name, installed=True)
        check_protected(plan['protected'])
        assert all(not Path(path).exists() for path in plan['pending_audio_sync'])
    except BaseException:
        for target in written:
            target.write_bytes(backups[target])
        raise
    plan['installed'] = True
    (OUT / 'installed.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    print('Installed seven M07 Python sources. Nine scenes validated with current RU source audio.')
    print('M06 unchanged; no THN/DATA/audio synchronization or game launch.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    apply() if parser.parse_args().apply else prepare()
