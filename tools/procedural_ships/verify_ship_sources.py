"""Read-only check of registered authoring anchors. Never restore or overwrite.

A changed digest may be the user's work: preserve it and inspect before export.
The registry is an integrity index, not a backup or full dependency closure.
"""
import argparse, hashlib, json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true',help='Verify registered source paths and SHA256')
    parser.add_argument('--registry',type=Path,default=ROOT/'docs/ru/ship_design/source_registry.json')
    args=parser.parse_args()
    registry=json.loads(args.registry.read_text(encoding='utf8'))
    missing=[];changed=[];checked=0
    for record in registry['files']:
        path=Path(record['path'])
        if not path.is_file():
            missing.append(str(path));continue
        with path.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=record['sha256']:changed.append(str(path))
        checked+=1
    for path in missing:print('MISSING:',path)
    for path in changed:print('CHANGED - preserve and review; do not overwrite:',path)
    print(f'{checked} files read; {len(missing)} missing; {len(changed)} changed. No files modified.')
    raise SystemExit(1 if missing else 2 if changed else 0)


if __name__=='__main__':main()
