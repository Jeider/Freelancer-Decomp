"""Offline VoiceStudio takes for the Pythonlancer cargo registry. No install or DATA build."""
import argparse
import hashlib
import io
import json
import shutil
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
import wave

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route/trader/audio'
ASSETS = Path('D:/Games/FL_MOD/Assets')
SOURCE = ASSETS / 'Pythonlancer'
sys.path.insert(0, str(SOURCE))
settings = ModuleType('settings')
sys.modules['settings'] = settings
settings.VOICE_BACKEND = 'voicestudio'
settings.VOICESTUDIO_BASE_URL = 'http://127.0.0.1:3900'
settings.VOICESTUDIO_API_KEY = ''
settings.VOICESTUDIO_MODEL = 'omnivoice'
settings.VOICESTUDIO_STEPS = 32

import httpx
from pydub import AudioSegment
from managers.store import StoreManager
from managers.ids import INITIAL_COMMODITY_ID, INITIAL_SPACE_MISC_ID
from text.strings import IDsDatabase
from universe.audio import dispatcher, dispatcher_en
from story.rpg.script import RpgScript
from tools.voicestudio import VoiceStudioClone
from tools.wav_post import goldwave_wav


class Recorder(VoiceStudioClone):
    @classmethod
    def _client(cls):
        return httpx.Client(base_url=settings.VOICESTUDIO_BASE_URL, timeout=360, trust_env=False)

    @classmethod
    def _log(cls, message):
        pass

    @classmethod
    def _profile_id(cls, client, source_name, source_lang, source):
        # Only the existing actor bound to this exact reference. Never create profiles.
        key = source_name + '|' + source_lang + '|' + hashlib.sha1(source.read_bytes()).hexdigest()
        cache = json.loads((SOURCE / 'results/voicestudio/profiles.json').read_text(encoding='utf-8'))
        profile_id = cache[key]
        assert client.get('/profiles/' + profile_id).status_code == 200
        return profile_id


def plan():
    ids = SimpleNamespace(commodity=IDsDatabase('commodity', INITIAL_COMMODITY_ID),
                          space_misc=IDsDatabase('space_misc', INITIAL_SPACE_MISC_ID))
    core = SimpleNamespace(write=False, ids=ids)
    core.store = StoreManager(core)
    core.universe = SimpleNamespace(get_bases=lambda: [])
    core.population = SimpleNamespace(get_world_factions=lambda: [])
    goods = {item.get_msg_id_prefix() for item in core.store.get_commodities()}
    script = RpgScript.load(SOURCE / 'story/rpg/rm0216.json')
    group = script.recording_group(script.vendor_actor_name(None))
    jobs = []
    for voice in (dispatcher.MaleDispatcher, dispatcher_en.EngMaleDispatcher):
        pilot = voice(core)
        lang = pilot.SOURCE_LANG
        for line in pilot.get_dynamic_lines():
            code = line.get_code()
            if not (code.startswith('cr_') or code in goods):
                continue
            path = Path('PILOTS') / pilot.FOLDER / line.get_subfolder() / (code + '.wav')
            jobs.append(dict(lang=lang, code=code, actor=voice.__name__, text=line.get_temp_text(), path=str(path)))
        for sound in group.get_sounds():
            path = Path('AUDIO_CUTSCENE_' + lang.upper()) / script.name / (sound.name + '.wav')
            jobs.append(dict(lang=lang, code=sound.name, actor=sound.line.actor.__name__,
                             text=getattr(sound.line, lang), path=str(path)))

    for job in jobs:
        path = ASSETS / job['path']
        job['exists'] = path.exists() or path.with_suffix('.mp3').exists()
    assert len(set(j['path'] for j in jobs)) == len(jobs)
    return jobs


def speak(job, reference, seed):
    lang = job['lang']
    text = job['text'].replace('F3', 'эф три' if lang == 'ru' else 'F three')
    if text[-1] not in '?!.,':
        text += '.'
    if job['actor'] == 'MaleDispatcher':
        # The approved RU master has its own generation parameters and exact transcript.
        meta = json.loads(reference.with_suffix('.json').read_text(encoding='utf-8'))
        assert hashlib.sha256(reference.read_bytes()).hexdigest() == meta['sha256']
        form = dict(meta['approved_generation'], seed=str(seed), text=text, ref_text=meta['text'])
        with Recorder._client() as client, reference.open('rb') as stream:
            result = client.post('/generate', data=form, files={'ref_audio': (reference.name, stream, 'audio/wav')})
            result.raise_for_status()
            return result.content
    return Recorder.generate_voice_bytes(None, text, lang, lang, source_name=job['actor'], speed=1.0, denoise=False)


def record(job, retry=0):
    path = OUT / job['path']
    receipt = path.with_suffix('.json')
    ref = Recorder.source_file(job['actor'], job['lang'])
    signature = dict(job, source_sha256=hashlib.sha256(ref.read_bytes()).hexdigest())
    if receipt.exists():
        record = json.loads(receipt.read_text(encoding='utf-8'))
        assert record['source'] == signature and record['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
        return
    if path.exists():
        raise ValueError(f'Untracked take {path}')
    start = time.monotonic()
    raw = speak(job, ref, 42 + retry)
    sound = AudioSegment.from_file(io.BytesIO(raw), format='wav').set_channels(1).set_sample_width(2)
    if sound.max_dBFS > -0.5:
        sound = sound.apply_gain(-0.5 - sound.max_dBFS)
    seconds = len(sound) / 1000
    words = len(job['text'].split())
    if not (max(0.22, words * 0.1) <= seconds <= max(5, words * 1.2) and sound.dBFS > -43):
        raise ValueError(f'Bad duration or level {seconds:.2f} {sound.dBFS:.1f}')
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.part.wav')
    sound.export(temp, format='wav').close()
    goldwave_wav(temp)
    with wave.open(str(temp), 'rb') as wav:
        assert wav.getframerate() == 48000 and wav.getsampwidth() == 3 and wav.getnchannels() == 1
        assert abs(wav.getnframes()/48000 - seconds) < 0.005
    temp.rename(path)
    record = dict(source=signature, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  duration=seconds, db=sound.dBFS, seed=42+retry, generation=time.monotonic()-start)
    receipt.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding='utf-8')
    print(job['lang'], job['code'], round(seconds, 2), round(record['generation'], 2), flush=True)


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--sample', action='store_true')
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--guidance', action='store_true', help='Refresh changed dispatcher lines only')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = plan()
    if args.guidance:
        previous = json.loads((OUT / 'plan.json').read_text(encoding='utf-8'))
        old = {row['path']: row['text'] for row in previous}
        jobs = [row for row in jobs if row['code'].startswith('cr_')
                and (not row['exists'] or old.get(row['path']) != row['text'])]
        OUT = OUT / 'guidance'
        OUT.mkdir(exist_ok=True)
        for job in jobs:
            job['exists'] = False
        # Keep the first takes intact if the join between a line and a site
        # name changes. Only the revised lines need another recording.
        if (OUT / 'plan.json').is_file():
            first = json.loads((OUT / 'plan.json').read_text(encoding='utf-8'))
            previous = {row['path']: row for row in first}
            revised = [row for row in jobs if previous.get(row['path']) != row]
            if revised:
                jobs = revised
                OUT = OUT / 'retakes'
                OUT.mkdir(exist_ok=True)
    # A group can already be in PILOTS or AUDIO_CUTSCENE while another is recording.
    # Keep the original batch and its checksums available for a resume or a recheck.
    manifest = OUT / 'plan.json'
    if manifest.exists():
        previous = json.loads(manifest.read_text(encoding='utf-8'))
        by_path = {row['path']: row for row in previous}
        for job in jobs:
            original = by_path.get(job['path'])
            if original is None:
                continue
            job['exists'] = original['exists']
            if job != original:
                raise ValueError(f"Use a new fragment ID for changed dialogue: {job['path']}")
        if jobs != previous:
            digest = hashlib.sha256(manifest.read_bytes()).hexdigest()[:12]
            shutil.copyfile(manifest, OUT / f'plan_{digest}.json')
    manifest.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding='utf-8')
    jobs = [job for job in jobs if not job['exists']]
    remaining = sum(not (OUT / job['path']).with_suffix('.json').is_file() for job in jobs)
    print('Batch:', len(jobs), 'remaining:', remaining, flush=True)
    if args.plan:
        return
    assert shutil.disk_usage(OUT).free > 2 * 1024**3
    if args.sample:
        jobs = [j for j in jobs if j['code']=='cr_request_pickup_01-']
    failures = []
    # Record the bar and a complete set of radio instructions before alternate takes.
    def priority(job):
        code = job['code']
        if code.startswith('rm0216'):
            return 0
        if code.startswith('gcs_') or code.startswith(('cr_count_', 'cr_intake_', 'cr_site_')):
            return 1
        if '_01' in code:
            return 2
        return 3

    for job in sorted(jobs, key=lambda x: (priority(x), x['lang'] != 'ru')):
        try:
            record(job)
        except ValueError as exc:
            print('Review:', job['code'], str(exc), flush=True)
            try:
                record(job, retry=1)
            except ValueError:
                failures.append(job['path'])
    if failures:
        raise RuntimeError(f'Check these recordings: {failures}')


if __name__ == '__main__':
    main()
