"""Prepare/apply the checked M06 timing fixes; torpedo_alert is always excluded."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path
import subprocess


REPO = Path(__file__).resolve().parents[3]
ROOT = REPO / 'out/story_cutscenes/m03_m08'
OUT = ROOT / 'm06_timing_review'
PL = Path('D:/Games/FL_MOD/Assets/Pythonlancer')
SCENES = ('m06_briefing', 'm06_lab_land', 'm06_order_deck', 'm06_prison_new', 'm06_offer_accept')
DESTINATION = PL / 'story/cutscenes/story_scenes'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check_protected(protected):
    for name, expected in protected.items():
        assert digest(Path(name)) == expected, f'Protected file changed: {name}'


def declarations(text):
    """Compare the existing entity definitions and custom classes, ignoring timing."""
    tree = ast.parse(text)
    constructors = [ast.dump(n) for n in ast.walk(tree) if isinstance(n, ast.Assign)
                    and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)
                    and n.value.func.id[0].isupper()]
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            cls.body = [n for n in cls.body if not isinstance(n, ast.FunctionDef) or n.name != 'action']
    classes = [ast.dump(n) for n in tree.body if isinstance(n, ast.ClassDef)]
    return constructors, classes


def prepare():
    baseline = read(OUT / 'before.json')
    protected = dict(baseline['protected'])
    for name, item in baseline['scenes'].items():
        if name not in SCENES:
            protected[item['source_path']] = item['sha256']
    assert str(DESTINATION / 'm06_torpedo_alert.py') in protected
    check_protected(protected)
    files, summaries = [], {}
    for name in SCENES:
        stage = ROOT / name / f'{name}.py'
        target = DESTINATION / f'{name}.py'
        before = baseline['scenes'][name]
        report = read(ROOT / name / 'working_ru_check.json')
        spec = read(ROOT / name / 'spec.json')
        assert digest(target) == before['sha256'], f'Current source changed: {target}'
        assert digest(stage) == report['scene_sha256'] == spec['source_scene_sha256']
        assert spec['working_scripts'] and not spec['absolute']
        assert report['working_ru'] and not report['final_thn_written']
        assert not report['events_past_scene_end'] and not report['inherited_unresolved_references']
        assert all(line['pause'] >= -.000001 for line in report['timeline'])
        assert declarations(stage.read_text(encoding='utf-8')) == declarations(target.read_text(encoding='utf-8'))
        for key in ('master_lines', 'master_actions_checked', 'ru_audio', 'dump_sha256'):
            assert report[key] == before['validation'][key], (name, key)
        diff = ''.join(difflib.unified_diff(target.read_text(encoding='utf-8').splitlines(True),
                                          stage.read_text(encoding='utf-8').splitlines(True),
                                          fromfile=str(target), tofile=str(stage)))
        assert diff, name
        (OUT / f'{name}.patch').write_text(diff, encoding='utf-8')
        files.append(dict(name=name, stage=str(stage), target=str(target), before=before['sha256'], after=digest(stage)))
        summaries[name] = dict(before_duration=before['validation']['duration'], after_duration=report['duration'],
                               lines=report['master_lines'], actions=report['master_actions_checked'],
                               negative_delays={str(a['source_index']): a['anchor']['delay'] for a in report['action_timeline']
                                                if a['anchor'] and a['anchor']['delay'] < 0},
                               physical_lines=spec['relative_timing']['timed_lines'],
                               before_late_events=before['validation']['events_past_scene_end'], after_late_events=[])
    plan = dict(files=files, protected=protected, summaries=summaries, excluded=['m06_torpedo_alert'],
                audited_scenes=list(baseline['scenes']), master_read=False, data_writes=False, game_launched=False)
    (OUT / 'update_plan.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print(f'Prepared {len(files)} checked Python sources; torpedo_alert and {len(protected)} files protected.')
    print(json.dumps(summaries, indent=2))


def apply():
    plan = read(OUT / 'update_plan.json')
    assert [item['name'] for item in plan['files']] == list(SCENES)
    check_protected(plan['protected'])
    backups = {}
    for item in plan['files']:
        target, stage = Path(item['target']), Path(item['stage'])
        assert target == DESTINATION / f"{item['name']}.py"
        assert stage == ROOT / item['name'] / f"{item['name']}.py"
        for path in (target, stage):
            assert not any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)), path
        assert digest(target) == item['before'] and digest(stage) == item['after']
        assert read(ROOT / item['name'] / 'working_ru_check.json')['scene_sha256'] == item['after']
        backups[target] = target.read_bytes()
    written = []
    try:
        for item in plan['files']:
            target = Path(item['target'])
            target.write_bytes(Path(item['stage']).read_bytes())
            written.append(target)
            assert digest(target) == item['after']
        for name in SCENES:
            subprocess.run([str(PL / '.venv/Scripts/python.exe'), '-B', str(Path(__file__).with_name('check.py')),
                            '--scene', name, '--working-ru', '--installed'], cwd=REPO, check=True)
        check_protected(plan['protected'])
    except BaseException:
        for target in written:
            target.write_bytes(backups[target])
        raise
    plan['installed'] = True
    (OUT / 'installed.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
    print('Installed and checked five M06 Python scenes. torpedo_alert unchanged; no THN or DATA writes.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    apply() if parser.parse_args().apply else prepare()
