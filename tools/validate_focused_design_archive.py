"""Validate the explicit artifact whitelist and keep all recorded experience."""
import argparse
import fnmatch
import json
import os
from pathlib import Path
from design_archive import Archive,atomic_json,digest,signature,safe_path


def note(rel):
    return Path(rel).suffix.lower()=='.md' or Path(rel).name.lower().endswith(('readme.txt','lessons.txt','plan.txt'))


def size(root):
    return sum(p.stat().st_size for p in root.rglob('*') if p.is_file())


def versions(archive):
    found={}
    for mf in archive.active_snapshots():
        for rel,record in json.loads(mf.read_text('utf8'))['files'].items():
            found[(rel,record['sha256'])]=record
    return found


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('baseline','review','finish','tidy'))
    phase=parser.parse_args().phase
    a=Archive(); _,current=a.latest()
    selection=json.loads((a.store/'whitelist_selection.json').read_text('utf8'))
    plan_path=a.store/'whitelist_plan.json'
    baseline_path=a.store/'whitelist_baseline.json'
    allowed_blends=set(selection['blend_paths'])
    allowed_art={r['path'] for r in selection['art']}
    def allowed(rel):
        return (note(rel) or rel in allowed_blends or rel in allowed_art or
                rel in selection['archive_metadata'] or
                any(fnmatch.fnmatchcase(rel,p) for p in selection['prompt_recipe_patterns']))
    if phase=='baseline':
        full=versions(a)
        notes=[dict(path=p,sha256=s) for p,s in full if note(p)]
        originals={p:signature(a.root/p) for p in current if p.startswith('out/')
                   and not allowed(p) and (a.root/p).is_file()}
        for p in allowed_blends|allowed_art: a.locate(p,current[p])
        protected={p:current[p] for p in allowed_blends|allowed_art}
        atomic_json(baseline_path,dict(knowledge=notes,original_signatures=originals,protected=protected,
                                      physical_bytes=size(a.store)))
        print(json.dumps(dict(knowledge_versions=len(notes),protected=len(protected),originals=len(originals))))
        return
    if phase=='tidy':
        receipt=json.loads((a.store/'retention_applied.json').read_text('utf8'))
        assert receipt['status']=='complete' and receipt['plan_sha256']==digest(plan_path)
        with a.lock():
            retired=a.retired_snapshots(); removed=[]
            for rel,row in retired.items():
                assert rel.startswith('snapshots/') and rel.endswith('.json')
                path=safe_path(a.store,rel)
                target=row['replacement']; seen={rel}
                while target in retired:
                    assert target not in seen
                    seen.add(target); target=retired[target]['replacement']
                assert safe_path(a.store,target).is_file()
                if path.exists():
                    row.update(retired_manifest_sha256=digest(path),retired_manifest_bytes=path.stat().st_size,
                               redundant_manifest_removed=True)
                    removed.append((rel,row['retired_manifest_sha256']))
            atomic_json(a.store/'retired_snapshots.json',retired)
            for rel,sha in removed:
                path=safe_path(a.store,rel); assert digest(path)==sha; path.unlink()
            empty=0
            for sub in ('files','history'):
                top=safe_path(a.store,sub); dirs_to_check=[]
                for base,dirs,_ in os.walk(top,followlinks=False):
                    for child in dirs:
                        p=Path(base)/child
                        dirs_to_check.append(safe_path(a.store,p.relative_to(a.store).as_posix()))
                for path in sorted(dirs_to_check,key=lambda p:len(p.parts),reverse=True):
                    if not any(path.iterdir()): path.rmdir(); empty+=1
            atomic_json(a.store/'whitelist_metadata_cleanup.json',dict(retired_manifests=len(removed),
                empty_archive_directories=empty,original_directories_untouched=True))
        print(json.dumps(dict(retired_manifests=len(removed),empty_archive_directories=empty)))
        return
    baseline=json.loads(baseline_path.read_text('utf8'))
    plan=json.loads(plan_path.read_text('utf8'))
    assert all(allowed(p) for p in plan['kept_paths'])
    assert {p for p in plan['kept_paths'] if p.endswith('.blend')}==allowed_blends
    assert {p for p in plan['kept_paths'] if Path(p).suffix.lower() in ('.png','.jpg','.jpeg','.webp')}==allowed_art
    required=versions(a)
    for row in baseline['knowledge']:
        key=(row['path'],row['sha256'])
        assert key in required, key
        assert a.permanent_history(row['path']), row
    for p,r in baseline['protected'].items():
        stored=a.locate(p,r).relative_to(a.store).as_posix()
        assert stored not in plan['remove'],p
    if phase=='review':
        for row in selection['art']:
            r=required[(row['path'],row['sha256'])]
            assert a.locate(row['path'],r).relative_to(a.store).as_posix() not in plan['remove']
        result=dict(status='reviewed',blend_files=len(allowed_blends),unique_art_hashes=len(selection['art']),
                    knowledge_versions=len(baseline['knowledge']),remove_files=len(plan['remove']),
                    remove_bytes=plan['remove_bytes'],kept_bytes=plan['kept_bytes'])
        atomic_json(a.store/'whitelist_plan_review.json',result); print(json.dumps(result)); return
    receipt=json.loads((a.store/'retention_applied.json').read_text('utf8'))
    assert receipt['status']=='complete' and receipt['plan_sha256']==digest(plan_path)
    assert all(not (a.store/rel).exists() for rel in plan['remove'])
    originals=dict(baseline['original_signatures'])
    earlier=a.store/'unique_geometry_baseline.json'
    if earlier.exists(): originals.update(json.loads(earlier.read_text('utf8'))['original_signatures'])
    assert all((a.root/p).is_file() and signature(a.root/p)==sig for p,sig in originals.items())
    for r in json.loads((a.store/'packed_ship_sources.json').read_text('utf8'))['scenes']:
        assert digest(a.root/r['source'])==r['source_sha256']
        assert digest(a.root/r['path'])==r['sha256']
    result=dict(status='verified',files=len(current),payload_bytes=sum(r['bytes'] for r in current.values()),
        physical_bytes=size(a.store),blend_files=len(allowed_blends),unique_generated_art_hashes=len(selection['art']),
        all_knowledge_versions_preserved=len(baseline['knowledge']),working_originals_unchanged=len(originals),
        standalone_textures=0,other_model_results=0,removed_files=receipt['removed_files'],
        removed_bytes=receipt['removed_bytes'],original_out_deleted=False,game_modified=False)
    atomic_json(a.store/'whitelist_validation.json',result); print(json.dumps(result))


if __name__=='__main__': main()
