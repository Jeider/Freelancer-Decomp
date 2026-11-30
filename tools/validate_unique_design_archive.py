"""Read-only validation of unique-source archive curation; writes audit JSON only."""
import argparse
import json
from pathlib import Path

from design_archive import Archive, atomic_json, digest, signature


def physical_bytes(root):
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('baseline', 'review', 'finish'))
    args = parser.parse_args()
    a = Archive()
    baseline_path = a.store/'unique_geometry_baseline.json'
    plan_path = a.store/'unique_geometry_plan.json'
    selection = json.loads((a.store/'unique_content_selection.json').read_text('utf8'))
    _, records = a.latest()
    if args.phase == 'baseline':
        protected = selection['blend_paths'] + [selection['hassler']] + selection['texture_paths']
        protected += selection.get('other_blend_paths',[]) + selection.get('other_texture_paths',[])
        protected += [p for p in records if p.startswith('out/ship_design/source_preservation/authoring_controls/')]
        protected += ['docs/ru/character_rounding_experience.md', 'docs/ru/character_rounding_history.md',
                      'docs/ru/hassler_character_workflow.md', 'docs/ru/ship_design/art_archive_index.json']
        keep = {}
        for rel in protected:
            assert a.selected(rel), rel
            record = records[rel]
            assert digest(a.root/rel) == record['sha256'], rel
            a.locate(rel, record)
            keep[rel] = record
        originals = {}
        for rel in records:
            if not rel.startswith('out/') or a.selected(rel) or a.permanent_history(rel):
                continue
            path = a.root/rel
            if path.is_file(): originals[rel] = signature(path)
        art = json.loads((a.root/'docs/ru/ship_design/art_archive_index.json').read_text('utf8'))['art']
        # Every historical character note was transferred before archive deletion.
        notes = json.loads((a.store/'character_notes_preserved.json').read_text('utf8'))
        baseline = dict(protected=keep, original_signatures=originals,
                        art=[dict(path=r['path'], sha256=r['sha256']) for r in art],
                        character_notes=notes, physical_bytes=physical_bytes(a.store))
        atomic_json(baseline_path, baseline)
        print(json.dumps(dict(protected=len(keep), working_originals=len(originals),
                              art_hashes=len(art), physical_bytes=baseline['physical_bytes'])))
        return
    baseline = json.loads(baseline_path.read_text('utf8'))
    plan = json.loads(plan_path.read_text('utf8'))
    protected = baseline['protected']
    assert set(protected).issubset(plan['kept_paths'])
    assert all(rel.startswith(('files/', 'history/')) for rel in plan['remove'])
    for rel in plan['kept_paths']:
        if rel.startswith('out/character_rounding/'):
            assert rel == selection['hassler'], rel
        assert not rel.startswith('tools/character_rounding/'), rel
        assert Path(rel).suffix.lower() not in ('.cmp', '.dfm', '.sur', '.3db', '.blend1', '.blend2'), rel
    if args.phase == 'review':
        hashes = {}
        for rel, record in protected.items():
            stored = a.locate(rel, record, hashes).relative_to(a.store).as_posix()
            assert stored not in plan['remove'], rel
        versions = {}
        for mf in a.active_snapshots():
            for rel, record in json.loads(mf.read_text('utf8'))['files'].items():
                if a.permanent_history(rel): versions[(rel, record['sha256'])] = record
        for row in baseline['art']:
            record = versions[(row['path'], row['sha256'])]
            stored = a.locate(row['path'], record, hashes).relative_to(a.store).as_posix()
            assert stored not in plan['remove'], row
        result = dict(status='reviewed', kept_files=plan['kept_files'], kept_bytes=plan['kept_bytes'],
                      remove_files=len(plan['remove']), remove_bytes=plan['remove_bytes'],
                      protected=len(protected), unique_art_hashes=len(baseline['art']),
                      archive_only=True)
        atomic_json(a.store/'unique_geometry_plan_review.json', result)
        print(json.dumps(result))
        return
    receipt = json.loads((a.store/'retention_applied.json').read_text('utf8'))
    assert receipt['status'] == 'complete'
    assert receipt['plan_sha256'] == digest(plan_path)
    for rel, record in protected.items():
        assert records[rel]['sha256'] == record['sha256'], rel
        assert digest(a.locate(rel, record)) == record['sha256'], rel
        assert digest(a.root/rel) == record['sha256'], rel
    changed = [rel for rel, sig in baseline['original_signatures'].items()
               if not (a.root/rel).is_file() or signature(a.root/rel) != sig]
    assert not changed, changed
    remaining = [rel for rel in plan['remove'] if (a.store/rel).exists()]
    assert not remaining, remaining
    versions = set()
    for mf in a.active_snapshots():
        for rel, record in json.loads(mf.read_text('utf8'))['files'].items():
            versions.add((rel, record['sha256']))
    assert all((r['path'], r['sha256']) in versions for r in baseline['art'])
    result = dict(status='verified', files=len(records), bytes=sum(r['bytes'] for r in records.values()),
                  physical_bytes=physical_bytes(a.store), physical_before_bytes=baseline['physical_bytes'],
                  removed_files=receipt['removed_files'], removed_bytes=receipt['removed_bytes'],
                  protected_sources_unchanged=len(protected),
                  working_originals_unchanged=len(baseline['original_signatures']),
                  original_concept_art_hashes=len(baseline['art']),
                  hassler_bytes=records[selection['hassler']]['bytes'],
                  ship_blend_files=len(selection['blend_paths']),
                  total_blend_files=sum(p.endswith('.blend') for p in records),
                  external_ship_textures=len(selection['texture_paths']),
                  game_writes=False, original_out_deletions=False)
    atomic_json(a.store/'unique_geometry_validation.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
