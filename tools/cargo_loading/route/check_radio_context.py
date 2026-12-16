"""Read short radio clips in context to avoid Whisper hallucinations on isolated nouns."""
import argparse
import io
import json
import sys
import httpx
from pydub import AudioSegment
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check_recordings import OUT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('lang', choices=['ru', 'en'])
    parser.add_argument('codes', nargs='+')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    jobs = json.loads((OUT / 'plan.json').read_text(encoding='utf-8'))
    jobs = {j['code']: j for j in jobs if j['lang'] == args.lang}

    def clip(code):
        path = OUT / jobs[code]['path']
        return AudioSegment.from_wav(path).set_sample_width(2).set_frame_rate(16000)

    silence = AudioSegment.silent(duration=350,frame_rate=16000)
    sound = silence + clip('cr_request_pickup_01-') + silence
    for code in args.codes:
        sound += clip(code) + silence
    sound += clip('cr_count_2-') + silence
    stream = io.BytesIO()
    sound.export(stream, format='wav')
    stream.seek(0)
    with httpx.Client(base_url='http://127.0.0.1:3900', timeout=150, trust_env=False) as client:
        response = client.post('/v1/audio/transcriptions',
                               data={'language': args.lang, 'model': 'whisper-1', 'response_format': 'verbose_json'},
                               files={'file': ('dispatch.wav', stream, 'audio/wav')})
    response.raise_for_status()
    print(' / '.join(jobs[code]['text'] for code in args.codes))
    print(response.json()['text'].strip())


if __name__ == '__main__':
    main()
