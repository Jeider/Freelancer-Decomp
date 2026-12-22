"""Measure speech in 16-bit PCM after native Windows decoding, including fact and trim."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import statistics
import wave
import numpy as np
import acm_decode
import echo_en as project


def pcm_wave(samples, rate):
    # One complete 400 ms block for very short replies; analysis only.
    if len(samples) < rate * 0.4:
        samples = np.pad(samples, (0, round(rate * 0.4) - len(samples)))
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as sound:
        sound.setparams((1, 2, rate, len(samples), 'NONE', ''))
        sound.writeframes(samples.tobytes())
    return buf.getvalue()


def analyze(job):
    row, pcm, rate = job
    level, peak, spread = project.measure(pcm_wave(pcm, rate))
    row['decoded_lufs'] = level
    row['decoded_peak'] = peak
    row['level'] = round(level + row['attenuation'], 2)
    row['samples'] = len(pcm)
    row['rate'] = rate
    row['saturated'] = int(np.sum(np.abs(pcm.astype(float)) >= 32767))
    row['start_peak'] = int(np.max(np.abs(pcm[:1105].astype(float))))
    return row


def inputs(data):
    for row, (msg, attenuation, raw) in zip(data['king'], project.read_king(), strict=True):
        assert row['name'] == msg and row['sha256'] == project.digest(raw)
        rate, samples = acm_decode.decode(raw)
        yield row, samples, rate
    for row in data['echo']:
        if row['name'].endswith('_nn.wav'):
            continue
        raw = (project.ENGLISH / row['name']).read_bytes()
        assert row['sha256'] == project.digest(raw)
        rate, samples = acm_decode.decode(raw)
        yield row, samples, rate


if __name__ == '__main__':
    data = json.loads((project.OUT / 'before.json').read_text())
    acm_decode.open_driver()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, row in enumerate(pool.map(analyze, inputs(data), buffersize=24)):
            if (i + 1) % 300 == 0:
                print(i + 1, flush=True)
    for name in ('king', 'echo'):
        rows = [r for r in data[name] if 'level' in r]
        print(name, len(rows), 'median after attenuation', statistics.median(r['level'] for r in rows),
              'highest peak before sample 1105', max(r['start_peak'] for r in rows))
    (project.OUT / 'decoded.json').write_text(json.dumps(data, indent=2, allow_nan=False), encoding='utf-8')
