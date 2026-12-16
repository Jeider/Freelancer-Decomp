"""Compare locally recorded takes with their source text via the same VoiceStudio's ASR."""
import argparse
import difflib
import io
import json
from pathlib import Path
import re
import sys
import time
import httpx
from pydub import AudioSegment

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route/trader/audio'


def normalize(text):
    text = text.lower().replace('ё', 'е')
    text = text.replace('500', 'пятьсот' if re.search('[а-я]', text) else 'five hundred')
    text = text.replace('f3', 'эф три' if re.search('[а-я]', text) else 'f three')
    text = text.replace('meters','metres')
    if 'контейнер' in text or 'container' in text:
        words = ('ноль один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать'
                 if 'контейнер' in text else
                 'zero one two three four five six seven eight nine ten eleven twelve')
        for number, name in enumerate(words.split()):
            text = re.sub(rf'\b{number}\b', name, text)
    return ''.join(char for char in text if char.isalnum())


def transcribe(client, path, lang):
    sound = AudioSegment.from_wav(path).set_sample_width(2).set_frame_rate(16000)
    silence = AudioSegment.silent(duration=500, frame_rate=16000)
    stream = io.BytesIO()
    (silence + sound + silence).export(stream, format='wav')
    stream.seek(0)
    response = client.post('/v1/audio/transcriptions',
                           data={'language': lang, 'model': 'whisper-1', 'response_format': 'verbose_json'},
                           files={'file': (path.name, stream, 'audio/wav')})
    response.raise_for_status()
    return response.json()['text'].strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    jobs = json.loads((OUT / 'plan.json').read_text(encoding='utf-8'))
    jobs = [job for job in jobs if not job['exists']]
    checked = OUT / 'recognition.json'
    result = json.loads(checked.read_text(encoding='utf-8')) if checked.exists() else {}
    deadline = time.monotonic() + 180
    with httpx.Client(base_url='http://127.0.0.1:3900', timeout=150, trust_env=False) as client:
        while not args.report:
            for job in jobs:
                path = OUT / job['path']
                receipt = path.with_suffix('.json')
                if not receipt.exists():
                    continue
                sha = json.loads(receipt.read_text(encoding='utf-8'))['sha256']
                if result.get(job['path'], {}).get('sha256') == sha:
                    continue
                text = transcribe(client, path, job['lang'])
                ratio = difflib.SequenceMatcher(None, normalize(job['text']), normalize(text)).ratio()
                result[job['path']] = dict(text=text, score=round(ratio, 3), sha256=sha)
                temporary = checked.with_suffix('.tmp')
                temporary.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
                temporary.replace(checked)
                deadline = time.monotonic() + 180
            if all(job['path'] in result for job in jobs) or not args.watch or time.monotonic() > deadline:
                break
            time.sleep(8)
    print('Checked:', sum(job['path'] in result for job in jobs), 'of', len(jobs))
    for job in jobs:
        match = result.get(job['path'])
        if not match:
            continue
        take = json.loads((OUT / job['path']).with_suffix('.json').read_text(encoding='utf-8'))
        if match['sha256'] != take['sha256'] and 'transcript' in take:
            match = {'text': take['transcript']}
        score = difflib.SequenceMatcher(None, normalize(job['text']), normalize(match['text'])).ratio()
        if score < 0.9:
            print(job['lang'], job['code'], round(score, 3), job['text'], '=>', match['text'][:160])


if __name__ == '__main__':
    main()
