"""Audition new takes offline. Keep the original and the candidate under retakes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).parent))
from record_dispatch import OUT, Recorder, goldwave_wav, AudioSegment
from check_recordings import transcribe, normalize
from difflib import SequenceMatcher


def check(client, path, job):
    lang = job['lang']
    actual = transcribe(client, path, lang)
    ratio = SequenceMatcher(None, normalize(job['text']), normalize(actual)).ratio()
    return actual, round(ratio, 3)


def retake(client, job, seed, prompt, select):
    path = OUT / job['path']
    old = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    assert old['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    takes = OUT / 'retakes' / job['lang'] / job['code']
    takes.mkdir(parents=True, exist_ok=True)
    ref = Recorder.source_file(job['actor'], job['lang'])
    assert hashlib.sha256(ref.read_bytes()).hexdigest() == old['source']['source_sha256']
    body = dict(engine='omnivoice', language=job['lang'], speed='1.0', denoise='false',
                postprocess_output='false', pronounce='false', num_step='32')
    if job['actor'] == 'MaleDispatcher':
        meta = json.loads(ref.with_suffix('.json').read_text(encoding='utf-8'))
        body.update(meta['approved_generation'])
        body['ref_text'] = meta['text']
    else:
        body['profile_id'] = Recorder._profile_id(client, job['actor'], job['lang'], ref)
    body['seed'] = str(seed)
    body['text'] = prompt or job['text'].rstrip('.!?') + '.'
    trial = takes / f'{seed}.wav'
    if not trial.exists():
        start = time.monotonic()
        if job['actor'] == 'MaleDispatcher':
            with ref.open('rb') as stream:
                result = client.post('/generate', data=body, files={'ref_audio': (ref.name, stream, 'audio/wav')})
        else:
            result = client.post('/generate', data=body)
        result.raise_for_status()
        sound = AudioSegment.from_file(io.BytesIO(result.content), format='wav').set_channels(1).set_sample_width(2)
        if sound.max_dBFS > -0.5:
            sound = sound.apply_gain(-0.5 - sound.max_dBFS)
        sound.export(trial, format='wav').close()
        goldwave_wav(trial)
        info = dict(source=old['source'], sha256=hashlib.sha256(trial.read_bytes()).hexdigest(),
                    duration=len(sound)/1000, db=sound.dBFS, seed=seed, prompt=body['text'],
                    generation=time.monotonic()-start)
        trial.with_suffix('.json').write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding='utf-8')
    data = json.loads(trial.with_suffix('.json').read_text(encoding='utf-8'))
    if 'transcript' not in data:
        data['transcript'], data['score'] = check(client, trial, job)
        trial.with_suffix('.json').write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    print(job['lang'], job['code'], seed, data['duration'], data['score'], data['transcript'][:120], flush=True)
    if select and data['score'] >= 0.9 and data['db'] > -43 and data['duration'] > 0.25:
        assert data['sha256'] == hashlib.sha256(trial.read_bytes()).hexdigest()
        for source in (path, path.with_suffix('.json')):
            keep = takes / (old['sha256'][:12] + source.suffix)
            if not keep.exists():
                keep.write_bytes(source.read_bytes())
            assert keep.read_bytes() == source.read_bytes()
        for ext in ('.wav', '.json'):
            temp = path.with_suffix(ext + '.part')
            temp.write_bytes(trial.with_suffix(ext).read_bytes())
            temp.replace(path.with_suffix(ext))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('lang', choices=['ru','en'])
    parser.add_argument('codes', nargs='+')
    parser.add_argument('--seed', type=int, default=71)
    parser.add_argument('--prompt')
    parser.add_argument('--select', action='store_true')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    jobs = json.loads((OUT / 'plan.json').read_text(encoding='utf-8'))
    with Recorder._client() as client:
        for code in args.codes:
            job = next(item for item in jobs if item['lang']==args.lang and item['code']==code and not item['exists'])
            retake(client, job, args.seed, args.prompt, args.select)


if __name__ == '__main__':
    main()
