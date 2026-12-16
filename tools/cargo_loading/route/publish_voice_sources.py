"""Publish the newly recorded source WAVs only. The game and INI build are separate."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).parent))
from check_voice_sources import ASSETS, OUT, source_bytes
from tools.dispatcher_files import duration


def sources(bank):
    plan = json.loads((OUT / 'audio/plan.json').read_text(encoding='utf-8'))
    result = {}
    for job in plan:
        if job['exists']:
            continue
        actor, code, lang = job['actor'], job['code'], job['lang']
        assert lang in ('ru', 'en')
        if actor in ('RpgTradeDirector', 'Trent'):
            if bank != 'bar':
                continue
            assert re.fullmatch('rm0216_frag[0-9]{4}_l001_(vendor|player)', code)
            folder = ASSETS / ('AUDIO_CUTSCENE_' + lang.upper()) / 'rm0216'
        else:
            if bank != 'radio':
                continue
            assert actor == ('MaleDispatcher' if lang == 'ru' else 'EngMaleDispatcher')
            assert re.fullmatch(r'cr_[a-z0-9_+\-]+|gcs_gen_commodity_comm_[a-z0-9_]+', code)
            voice = 'dispatcher01' if lang == 'ru' else 'dispatcher_en01'
            section = 'commodity' if lang == 'en' and code.startswith('gcs_') else 'default'
            folder = ASSETS / 'PILOTS' / voice / section
        target = folder / (code + '.wav')
        assert target == ASSETS / job['path'] and target.resolve() == target
        assert target not in result and not target.with_suffix('.mp3').exists()
        content = source_bytes(job)
        assert 0.2 < duration(content) < 30
        if target.exists() and target.read_bytes() != content:
            raise ValueError(f'Another recording already exists at {target}')
        result[target] = content
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bank', choices=('bar', 'radio'))
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    files = sources(args.bank)
    print(args.bank, len(files), 'verified takes', round(sum(duration(x) for x in files.values()), 1), 'seconds')
    if not args.publish:
        return
    report = {}
    for target, content in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open('xb') as stream:
                stream.write(content)
        assert target.read_bytes() == content
        report[str(target)] = hashlib.sha256(content).hexdigest()
    (OUT / f'{args.bank}_sources.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Verified source WAVs. No DATA changes.')


if __name__ == '__main__':
    main()
