"""Level mission radio to King, keeping the MP3-in-WAV game format and timing."""
import sys
import statistics
import secrets
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import math
import struct
import subprocess
import numpy as np
from scipy import ndimage, signal
import echo_en as project
import acm_decode
import echo_pcm

FF = [project.FFMPEG, '-nostdin', '-v', 'error', '-threads', '1']
# BS.1770 K weighting at 48 kHz. The final measurements are independent FFmpeg runs.
WEIGHTING = [
    [1.53512485958697, -2.69169618940638, 1.19839281085285, 1., -1.69065929318241, .73248077421585],
    [1., -2., 1., 1., -1.99004745483398, .99007225036621],
]


def integrated(pcm):
    if len(pcm) < 19200:
        pcm = np.pad(pcm, (0, 19200 - len(pcm)))
    weighted = signal.sosfilt(WEIGHTING, pcm)
    blocks = len(weighted) // 4800
    energy = np.mean(weighted[:blocks * 4800].reshape(-1, 4800) ** 2, axis=1)
    windows = np.convolve(energy, np.full(4, .25), mode='valid')
    audible = windows[windows > 10 ** ((-70 + .691) / 10)]
    gated = audible[audible > .1 * audible.mean()]
    return -.691 + 10 * math.log10(gated.mean())


def decode(raw):
    result = subprocess.run(FF + ['-i', 'pipe:0', '-f', 'f32le', 'pipe:1'],
                            input=raw, capture_output=True, check=True)
    return np.frombuffer(result.stdout, '<f4').astype(np.float64)


def encode(original, pcm, trim):
    # LAME's 576 + 529 sample delay. Keep early sound with a native trim chunk.
    delay = 1105
    start = 0 if trim else delay
    samples = pcm[start:-576].astype('<f4')
    cmd = FF + ['-f', 'f32le', '-ar', '48000', '-ac', '1', '-i', 'pipe:0',
                '-c:a', 'libmp3lame', '-b:a', '192k', '-compression_level', '2', '-write_xing', '0',
                '-id3v2_version', '0', '-f', 'mp3', 'pipe:1']
    mp3 = subprocess.run(cmd, input=samples.tobytes(), capture_output=True, check=True).stdout
    assert len(mp3) == (len(original) - 70)*3//2 + (576 if trim else 0)
    header = bytearray(original[8:50])
    struct.pack_into('<I', header, 20, 24000)
    struct.pack_into('<H', header, 36, 576)
    body = (header + (struct.pack('<4sII', b'trim', 4, delay) if trim else b'')
            + struct.pack('<4sI', b'data', len(mp3)) + mp3 + original[-12:])
    return b'RIFF' + struct.pack('<I', len(body)) + body


def smooth_peak(x, radius):
    peak = ndimage.maximum_filter1d(np.abs(x), 2 * radius + 1)
    for _ in range(2):
        peak = ndimage.uniform_filter1d(peak, radius + 1)
    return np.maximum(peak, 1e-8)


def level(x, count, target, ceiling, peak_radius=72, knee=1.36):
    # Use centered gain envelopes, so no time shift is introduced.
    medium = smooth_peak(x, 960)
    source = x / np.maximum(medium, .5) ** .42
    peaks = smooth_peak(source, peak_radius)
    cap = 10 ** (ceiling / 20)
    gain = target - integrated(source[:count]) + 1
    maxgain = gain + 3.8
    for _ in range(8):
        scale = 10 ** (gain / 20)
        limited = source * scale / np.maximum(1., peaks * scale / cap / knee) ** .85
        power = np.square(np.square(np.square(limited / cap)))
        result = limited / np.sqrt(np.sqrt(np.sqrt(1 + power)))
        error = target - integrated(result[:count])
        if abs(error) < .05 or gain >= maxgain:
            break
        gain = min(gain + 1.55 * error, maxgain)
    return result, gain, error


def adjust_peaks(y, encoded, margin):
    # Find overshoots in decoded floating-point audio including inter-sample peaks.
    # Only reduce gain in the affected intervals before encoding again.
    samples = signal.resample_poly(encoded, 4, 1, window=('kaiser', 8.0))
    peaks = np.max(np.abs(samples).reshape(-1, 4), axis=1)
    window = ndimage.maximum_filter1d(peaks, 385)
    gain = np.where(window > .925, 10 ** (margin / 20) / np.maximum(window, .001), 1.)
    gain = ndimage.uniform_filter1d(ndimage.uniform_filter1d(gain, 193), 193)
    return y * gain


def render(row, target, original_median, folder=project.ENGLISH, peak_radius=72, knee=1.36):
    raw = (folder / row['name']).read_bytes()
    assert project.digest(raw) == row['sha256']
    count = row['samples']
    trim = row['start_peak'] > 10
    x = decode(raw)
    assert len(x) == (len(raw) - 70) * 3 and len(x) - count >= 1681
    # Preserve some emphasis while bringing the voices to a common range.
    focus = target - row['attenuation'] + np.clip((row['level'] - original_median) * .12, -.50, .50)
    y, gain, error = level(x, count, focus + .57, -.76, peak_radius, knee)
    for attempt in range(1, 6):
        result = encode(raw, y, trim)
        z = decode(result)[1105 if trim else 0:][:len(x)]
        assert len(z) == len(x)
        pk = 20 * math.log10(np.max(np.abs(signal.resample_poly(z, 4, 1, window=('kaiser', 8.0)))))
        if pk <= -.15:
            break
        if attempt <= 2:
            y = adjust_peaks(y, z, -1.3 - attempt * .5)
        else:
            y *= 10 ** ((-.7 - pk) / 20)
    if pk > -.10 or not np.isfinite(z).all():
        raise ValueError(f"Unsafe peak {pk} in {row['name']}")
    return result, dict(attempts=attempt, trim=trim, decoded_float_peak=round(pk, 3),
                        gain_db=round(float(gain), 2), sha256=project.digest(result))


def prepare(data, stage, folder=project.ENGLISH):
    rows = [r for r in data['echo'] if 'level' in r]
    original_median = statistics.median(r['level'] for r in rows)
    target = statistics.median(r['level'] for r in data['king'])

    def process(row):
        file = stage / row['name']
        if file.exists():
            return
        result, record = render(row, target, original_median, folder)
        file.parent.mkdir(parents=True, exist_ok=True)
        record['name'] = row['name']
        file.with_suffix('.json').write_text(json.dumps(record))
        file.write_bytes(result)

    with ThreadPoolExecutor(max_workers=5) as pool:
        for index, _ in enumerate(pool.map(process, rows, buffersize=20), 1):
            if index % 100 == 0 or index == len(rows):
                print('Prepared', index, '/', len(rows), flush=True)


def check_one(item):
    row, record, x, y = item
    pcm = echo_pcm.pcm_wave(y, row['rate'])
    level, peak, spread = project.measure(pcm)
    # Alignment is tested across the entire audible signal at the native rate.
    before, after = x.astype(float), y.astype(float)
    cross = signal.correlate(after, before, method='fft')
    lag = int(np.argmax(cross)) - len(x) + 1
    similarity = cross[len(x) - 1] / math.sqrt(np.sum(before ** 2) * np.sum(after ** 2))
    if not math.isfinite(level) or not math.isfinite(peak) or peak > -.05 or lag != 0:
        raise ValueError(f"Alignment or peak {row['name']} {lag} samples {peak} dBTP {level} LUFS")
    if np.max(np.abs(after)) >= 32767:
        raise ValueError('Saturation in ' + row['name'])
    record.update(lufs=level, peak=peak, level=round(level + row['attenuation'], 2),
                  change=round(level - row['decoded_lufs'], 2), lag=lag,
                  correlation=round(float(similarity), 5), samples=len(x))
    return record


def check_data(rows, stage, folder):
    acm_decode.open_driver()
    for row in rows:
        path = stage / row['name']
        record = json.loads(path.with_suffix('.json').read_text())
        old = (folder / row['name']).read_bytes()
        new = path.read_bytes()
        if (row['name'] != record['name'] or project.digest(old) != row['sha256']
                or project.digest(new) != record['sha256']):
            raise ValueError('File changed ' + row['name'])
        assert old[-12:] == new[-12:] and new[20:28] == old[20:28]
        rate, before = acm_decode.decode(old)
        new_rate, after = acm_decode.decode(new)
        if not (rate == new_rate == 48000 and len(before) == row['samples'] == len(after)):
            raise ValueError('Duration or sample rate changed ' + row['name'])
        yield row, record, before, after


def verify(data, stage, folder=project.ENGLISH):
    rows = [r for r in data['echo'] if 'level' in r]
    checked = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        for record in pool.map(check_one, check_data(rows, stage, folder), buffersize=16):
            checked.append(record)
            if len(checked) % 200 == 0:
                print('Verified', len(checked), flush=True)
    (stage.parent / 'processed.json').write_text(json.dumps(checked, indent=2, allow_nan=False))
    for label, group in [('king', data['king']), ('before', rows), ('after', checked)]:
        print(label, len(group), 'LUFS with attenuation',
              np.round(np.percentile([r['level'] for r in group], [0, 5, 25, 50, 75, 95, 100]), 2))
    print('Maximum dBTP', max(r['peak'] for r in checked))
    print('Waveform correlations', np.round(np.percentile([r['correlation'] for r in checked], [0, 5, 50, 95, 100]), 3))


if __name__ == '__main__':
    data = json.loads((project.OUT / 'decoded.json').read_text())
    pointer = project.OUT / 'stage.json'
    if pointer.exists():
        stage = Path(json.loads(pointer.read_text()))
        assert stage.is_dir() and stage.resolve() == stage
        assert stage.parent == project.OUT and stage.name.startswith('echo_en_')
    else:
        # Inherit project access so the separate game installer can read the WAVs.
        stage = project.OUT / ('echo_en_' + secrets.token_hex(6))
        stage.mkdir()
        pointer.write_text(json.dumps(str(stage)))
    print('Staging in', stage, flush=True)
    prepare(data, stage)
    verify(data, stage)
