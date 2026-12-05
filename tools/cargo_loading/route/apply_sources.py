"""Apply reviewed Pythonlancer source files. No generation or DATA writes."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[3]
STAGED = ROOT / 'out/cargo_loading/route/pythonlancer'
DESTINATION = Path('D:/Games/FL_MOD/Assets/Pythonlancer').resolve()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trader', action='store_true')
    args = parser.parse_args()
    changes = json.loads((STAGED / ('trader_changes.json' if args.trader else 'changes.json')).read_text())
    allowed = {'universe/content/cargo_routes.py', 'universe/systems/rh_biz.py',
               'universe/systems/om15.py', 'universe/systems/rh_stut.py',
               'managers/universe.py', 'text/static.py'}
    if args.trader:
        allowed = {'universe/content/cargo_routes.py', 'story/rpg/cargo_route_trader.json', 'managers/courier_owners.py'}
    assert set(changes) == allowed
    for relative, hashes in changes.items():
        target = (DESTINATION / relative).resolve()
        assert target.is_relative_to(DESTINATION)
        assert (digest(target) if target.exists() else None) == hashes['before'], f'Source changed: {target}'
        assert digest(STAGED / relative) == hashes['after']
    for relative in changes:
        shutil.copyfile(STAGED / relative, DESTINATION / relative)
    assert all(digest(DESTINATION / relative) == hashes['after'] for relative, hashes in changes.items())
    receipt = STAGED / ('trader_applied.json' if args.trader else 'applied.json')
    receipt.write_text(json.dumps(dict(destination=str(DESTINATION), files=changes), indent=2) + '\n')
    print(f'Applied and verified {len(changes)} Pythonlancer source files. DATA generation was not run.')


if __name__ == '__main__':
    main()
