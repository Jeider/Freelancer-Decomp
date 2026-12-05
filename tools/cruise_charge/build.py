"""Make trimmed cruise-charge WAVs for timers 1..12, with a 0.7 second bonus."""
import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import warnings
import wave

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, stft


ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT / 'out/cruise_charge'
FFMPEG = Path('C:/ffmpeg/bin/ffmpeg.exe')
FFPROBE = FFMPEG.with_name('ffprobe.exe')
RUBBERBAND = OUT / 'tool_cache/rubberband-4.0.0-gpl-executable-windows/rubberband.exe'
DOWNLOAD_URL = 'https://breakfastquay.com/files/releases/rubberband-4.0.0-gpl-executable-windows.zip'
FAMILIES = ('br', 'bw', 'ci', 'ku', 'li', 'no', 'rh')
DURATION_BONUS = 0.7
LAST_TIMER = 12
SILENCE_THRESHOLD_DBFS = -55
INPUT_GAIN = 0.25
TRUE_PEAK_LIMIT_DB = -0.3
TRUE_PEAK_LIMIT = 10 ** (TRUE_PEAK_LIMIT_DB / 20)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, data=None):
    result = subprocess.run([str(x) for x in command], input=data, capture_output=True, check=True)
    return result.stdout, result.stderr.decode('utf-8', errors='replace')


def sections(path, wanted):
    result = []
    section = None
    for line in path.read_text(encoding='cp1252').splitlines():
        line = line.split(';', 1)[0].strip()
        if line.startswith('[') and line.endswith(']'):
            section = {} if line[1:-1].lower() == wanted.lower() else None
            if section is not None:
                result.append(section)
        elif section is not None and '=' in line:
            key, value = line.split('=', 1)
            section[key.strip().lower()] = value.strip()
    return result


def inventory():
    sounds_ini = GAME / 'DATA/AUDIO/engine_sounds.ini'
    sounds = {row['nickname']: row for row in sections(sounds_ini, 'Sound')}
    engine_paths = [GAME / 'DATA/EQUIPMENT/engine_equip.ini',
                    GAME / 'DATA/EQUIPMENT/GENERATED/engine_equip.ini']
    bindings = []
    for path in engine_paths:
        counts = Counter((row.get('cruise_start_sound'), row.get('cruise_charge_time', 'default'))
                         for row in sections(path, 'Engine'))
        for (nickname, seconds), count in counts.items():
            if nickname and '_cruise_start' in nickname:
                bindings.append(dict(file=str(path), sound=nickname, seconds=seconds, engines=count))
    sources = []
    for family in FAMILIES:
        nickname = f'engine_{family}_cruise_start'
        sound = sounds[nickname]
        path = GAME / 'DATA' / sound['file'].replace('\\', '/')
        loop_name = f'engine_{family}_cruise_loop'
        loop_sound = sounds[loop_name]
        loop_path = GAME / 'DATA' / loop_sound['file'].replace('\\', '/')
        sources.append(dict(family=family, nickname=nickname, path=str(path),
                            sha256=digest(path), sound_definition=sound,
                            loop_source=dict(nickname=loop_name, path=str(loop_path),
                                             sha256=digest(loop_path), sound_definition=loop_sound),
                            variant_attenuation={str(timer): sounds.get(f'{nickname}_{timer}s', sound)['attenuation']
                                                 for timer in range(1, LAST_TIMER + 1)},
                            bindings=[row for row in bindings if row['sound'] == nickname
                                      or row['sound'].startswith(nickname + '_')]))
    protected = [sounds_ini, *engine_paths, GAME / 'Assets/Pythonlancer/world/engine.py']
    return sources, {str(path): digest(path) for path in protected}


def decode(source):
    metadata, _ = run([FFPROBE, '-v', 'error', '-select_streams', 'a:0',
                       '-show_entries', 'stream=codec_name,sample_rate,channels,duration',
                       '-of', 'json', source])
    info = json.loads(metadata)['streams'][0]
    if info['channels'] != 1 or int(info['sample_rate']) != 22050:
        raise ValueError(f'Unexpected source format: {source}: {info}')
    raw, log = run([FFMPEG, '-v', 'error', '-nostdin', '-i', source,
                    '-map', '0:a:0', '-c:a', 'pcm_f32le', '-f', 'f32le', 'pipe:1'])
    if log or len(raw) % 4:
        raise ValueError(f'Decode failed: {source}: {log}')
    samples = np.frombuffer(raw, dtype='<f4').copy()
    if not len(samples) or not np.isfinite(samples).all():
        raise ValueError(f'Invalid source audio: {source}')
    return int(info['sample_rate']), samples, info


def true_peak(samples):
    return float(np.max(np.abs(resample_poly(samples.astype(np.float64), 4, 1))))


def db(value):
    return float(20 * np.log10(max(float(value), 1e-12)))


def loudness(samples, rate):
    # EBU R128 momentary loudness follows audible energy over 400 ms.
    # Metadata describes 100 ms output frames; M includes the complete frame.
    output, log = run([FFMPEG, '-v', 'error', '-nostdin', '-f', 'f32le',
                       '-ar', rate, '-ac', 1, '-i', 'pipe:0', '-af',
                       'ebur128=metadata=1,ametadata=mode=print:file=-',
                       '-f', 'null', 'NUL'], samples.astype('<f4').tobytes())
    if log:
        raise ValueError(f'Loudness analysis failed: {log}')
    frames = []
    for block in output.decode().split('frame:')[1:]:
        time = float(re.search(r'pts_time:([^\s]+)', block)[1])
        momentary = float(re.search(r'lavfi.r128.M=([^\s]+)', block)[1])
        integrated = float(re.search(r'lavfi.r128.I=([^\s]+)', block)[1])
        if time >= 0.299:
            frames.append(dict(window_end_seconds=round(time + 0.1, 6), momentary_lufs=momentary))
    peak = max(frames, key=lambda row: row['momentary_lufs'])
    return dict(integrated_lufs=integrated, maximum_momentary_lufs=peak['momentary_lufs'],
                peak_center_seconds=peak['window_end_seconds'] - 0.2, frames=frames)


def limit_peaks(samples, rate):
    if true_peak(samples) <= TRUE_PEAK_LIMIT:
        return samples.copy(), False
    # Fourfold oversampling catches intersample peaks. The filter compensates
    # its 5 ms lookahead delay, preserving both the onset and exact duration.
    high_rate = resample_poly(samples.astype(np.float64), 4, 1)
    output, log = run([FFMPEG, '-v', 'error', '-nostdin', '-f', 'f32le',
                       '-ar', rate * 4, '-ac', 1, '-i', 'pipe:0', '-af',
                       f'alimiter=limit={TRUE_PEAK_LIMIT}:attack=5:release=50:level=false:latency=true',
                       '-f', 'f32le', 'pipe:1'], high_rate.astype('<f4').tobytes())
    if log:
        raise ValueError(f'Limiter failed: {log}')
    limited = np.frombuffer(output, dtype='<f4')
    if len(limited) != len(high_rate):
        raise ValueError('Limiter changed duration')
    result = resample_poly(limited.astype(np.float64), 1, 4)
    if len(result) != len(samples):
        raise ValueError('Oversampling changed duration')
    result *= min(1.0, TRUE_PEAK_LIMIT / true_peak(result))
    return result, True


def match_loop_loudness(samples, rate, target_lufs):
    before = loudness(samples, rate)
    gain_db = target_lufs - before['maximum_momentary_lufs']
    for attempt in range(8):
        result, limited = limit_peaks(samples * 10 ** (gain_db / 20), rate)
        after = loudness(result, rate)
        error = target_lufs - after['maximum_momentary_lufs']
        if abs(error) <= 0.05:
            return result, dict(gain_db=gain_db, limiter_used=limited,
                                target_momentary_lufs=target_lufs,
                                before=before, after=after, error_lu=-error)
        gain_db += error
    raise ValueError(f'Could not match loop loudness: remaining error {error:.3f} LU')


def trim_leading_silence(samples, rate):
    # Four consecutive 5 ms RMS windows distinguish a sustained onset from
    # isolated MP3 noise. Retain 3 ms before it and leave the natural tail intact.
    window = round(rate * 0.005)
    windows = len(samples) // window
    blocks = samples[:windows * window].astype(np.float64).reshape(windows, window)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    active = rms >= 10 ** (SILENCE_THRESHOLD_DBFS / 20)
    for index in range(len(active) - 3):
        if active[index:index + 4].all():
            break
    else:
        raise ValueError('No sustained onset found in source')
    first_active = index * window
    removed = max(0, first_active - round(rate * 0.003))
    energy = samples.astype(np.float64) ** 2
    trimmed = samples[removed:].copy()
    return trimmed, dict(removed_frames=removed, removed_seconds=removed / rate,
                         threshold_dbfs=SILENCE_THRESHOLD_DBFS, window_frames=window,
                         sustained_windows=4, first_active_frame=first_active,
                         retained_preroll_frames=first_active - removed,
                         removed_energy_fraction=float(energy[:removed].sum() / energy.sum()),
                         remaining_frames=len(trimmed), remaining_seconds=len(trimmed) / rate,
                         trimmed_float_sha256=hashlib.sha256(trimmed.tobytes()).hexdigest())


def fade_edges(samples, rate):
    samples = samples.copy()
    # A few milliseconds prevent boundary clicks without altering the charge envelope.
    count = round(rate * 0.004)
    ramp = np.sin(np.linspace(0, np.pi / 2, count)) ** 2
    samples[:count] *= ramp
    samples[-count:] *= ramp[::-1]
    return samples


def write_pcm(path, samples, rate, seed):
    if true_peak(samples) > TRUE_PEAK_LIMIT + 1e-5:
        raise ValueError(f'Insufficient headroom: {path}')
    rng = np.random.default_rng(seed)
    dither = rng.random(len(samples)) - rng.random(len(samples))
    quantized = np.rint(samples.astype(np.float64) * 32768 + dither)
    quantized[0] = quantized[-1] = 0
    if quantized.min() <= -32768 or quantized.max() >= 32767:
        raise ValueError(f'PCM clipping: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = quantized.astype('<i2')
    with wave.open(str(path), 'wb') as audio:
        audio.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        audio.writeframes(pcm.tobytes())
    with wave.open(str(path), 'rb') as audio:
        if audio.getparams()[:4] != (1, 2, rate, len(samples)):
            raise ValueError(f'Wrong WAV format: {path}')
        if audio.readframes(len(samples)) != pcm.tobytes():
            raise ValueError(f'WAV write mismatch: {path}')
    decoded = pcm.astype(np.float64) / 32768
    peak = true_peak(decoded)
    if peak > 10 ** ((TRUE_PEAK_LIMIT_DB + 0.01) / 20):
        raise ValueError(f'PCM true peak exceeds limit: {path}')
    return dict(path=str(path), sha256=digest(path), frames=len(samples),
                seconds=len(samples) / rate, channels=1, sample_rate=rate,
                codec='pcm_s16le', sample_peak_dbfs=db(np.max(np.abs(decoded))),
                true_peak_dbtp_4x=db(peak), rms_dbfs=db(np.sqrt(np.mean(decoded ** 2))),
                clipped_samples=int(np.count_nonzero(np.abs(pcm.astype(np.int32)) >= 32767)),
                first_sample=int(pcm[0]), last_sample=int(pcm[-1]))


def compare_envelope(source, output, rate):
    # Broad spectral bands and 20 ms RMS bins, aligned by normalized time.
    # These are diagnostics, not a substitute for listening to extreme compression.
    positions = np.linspace(0, 1, 100)
    curves = []
    spectra = []
    for samples in (source, output):
        size = round(rate * 0.02)
        bins = [samples[start:start + size] for start in range(0, len(samples), size)]
        rms = np.array([np.sqrt(np.mean(part.astype(np.float64) ** 2)) for part in bins])
        curves.append(np.interp(positions, np.linspace(0, 1, len(rms)), rms))
        frequencies, times, spectrum = stft(samples, rate, nperseg=1024, noverlap=768)
        bands = []
        for low, high in zip((0, 125, 250, 500, 1000, 2000, 4000, 8000),
                             (125, 250, 500, 1000, 2000, 4000, 8000, 11026)):
            power = np.sum(np.abs(spectrum[(frequencies >= low) & (frequencies < high)]) ** 2, axis=0)
            bands.append(np.interp(positions, times / (len(samples) / rate), np.sqrt(power)))
        spectra.append(np.array(bands))
    envelope = float(np.corrcoef(curves)[0, 1])
    a, b = spectra
    cosine = np.sum(a * b, axis=0) / np.maximum(np.linalg.norm(a, axis=0) * np.linalg.norm(b, axis=0), 1e-20)
    active = (curves[0] > max(curves[0]) * 0.1) & (curves[1] > max(curves[1]) * 0.1)
    return dict(rms_envelope_correlation=envelope, mean_band_similarity=float(np.mean(cosine[active])))


def build_family(source):
    rate, original, info = decode(source['path'])
    trimmed, trim = trim_leading_silence(original, rate)
    source_loudness = loudness(trimmed, rate)
    crest_frame = round(source_loudness['peak_center_seconds'] * rate)
    if not 0 < crest_frame < len(trimmed):
        raise ValueError('Invalid source crescendo anchor')
    loop_rate, loop, loop_info = decode(source['loop_source']['path'])
    if loop_rate != rate:
        raise ValueError('Loop sample rate differs from charge')
    loop_loudness = loudness(loop, rate)
    loop_attenuation = float(source['loop_source']['sound_definition']['attenuation'])
    loop_level = loop_loudness['integrated_lufs'] + loop_attenuation
    name = source['nickname']
    work = OUT / 'work' / source['family']
    work.mkdir(parents=True, exist_ok=True)
    input_path = work / 'input_float.wav'
    # MP3 decoding can exceed full scale. The CLI also clips FLOAT output if it
    # exceeds 1.0, so leave headroom before stretching, not after encoding.
    wavfile.write(input_path, rate, trimmed * INPUT_GAIN)
    variants = []
    for nominal_seconds in range(1, LAST_TIMER + 1):
        # The bonus belongs to the actual WAV duration AFTER leading silence is
        # removed. Existing filenames keep their nominal engine timer suffix.
        seconds = nominal_seconds + DURATION_BONUS
        processed = work / f'{nominal_seconds}s_float.wav'
        # The charge reaches its crest just before the loop starts at N.
        # Uniform stretching used to move the decay ahead of the actual handoff.
        target_crest = nominal_seconds - 0.1
        time_map = work / f'{nominal_seconds}s_timemap.txt'
        # R3 4.0 already supplies (0, 0); repeating it produces a 0/0 ratio.
        time_map.write_text(f'{crest_frame} {round(target_crest * rate)}\n'
                            f'{len(trimmed)} {round(seconds * rate)}\n', encoding='ascii')
        command = [RUBBERBAND, '--fine', '--quiet', '--duration', seconds,
                   '--timemap', time_map, input_path, processed]
        _, log = run(command)
        (work / f'{nominal_seconds}s.log').write_text(log, encoding='utf-8')
        if 'clipping' in log.lower() or 'warning' in log.lower():
            raise ValueError(f'Rubber Band warning: {name}/{seconds}: {log}')
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', category=wavfile.WavFileWarning,
                                    message='Chunk .* not understood, skipping it.')
            output_rate, samples = wavfile.read(processed)
        if output_rate != rate or samples.dtype != np.float32 or samples.ndim != 1:
            raise ValueError(f'Unexpected intermediate format: {processed}')
        if len(samples) != round(seconds * rate) or not np.isfinite(samples).all():
            raise ValueError(f'Wrong processed duration or invalid samples: {processed}')
        if np.max(np.abs(samples)) >= 0.95:
            raise ValueError(f'Processing headroom exhausted: {processed}')
        samples = fade_edges(samples / INPUT_GAIN, rate)
        # Native case 3 starts the loop without stopping the charge. Let the
        # short natural tail recede as the MP3 loop enters, avoiding a +3 dB bump.
        elapsed = np.arange(len(samples)) / rate - nominal_seconds
        samples *= np.exp(-np.maximum(elapsed - 0.04, 0) / 0.12)
        variants.append((nominal_seconds, samples, command))
    reference = fade_edges(original, rate)
    original_attenuation = float(source['sound_definition']['attenuation'])
    reference, _ = limit_peaks(reference * 10 ** (original_attenuation / 20), rate)
    reference_row = write_pcm(OUT / 'reference' / f'{name}.wav', reference, rate, 0)
    loop_preview, _ = limit_peaks(fade_edges(loop, rate) * 10 ** (loop_attenuation / 20), rate)
    loop_row = write_pcm(OUT / 'reference' / f'{source["loop_source"]["nickname"]}.wav', loop_preview, rate, 0)
    rows = []
    for nominal_seconds, samples, command in variants:
        attenuation = float(source['variant_attenuation'][str(nominal_seconds)])
        target_lufs = loop_level - attenuation
        matched, match = match_loop_loudness(samples, rate, target_lufs)
        path = OUT / 'wav' / source['family'] / f'{name}_{nominal_seconds}s.wav'
        row = write_pcm(path, matched, rate, nominal_seconds)
        row['level_match'] = match
        row['attenuation_db'] = attenuation
        row['effective_maximum_momentary_lufs'] = match['after']['maximum_momentary_lufs'] + attenuation
        row['nominal_seconds'] = nominal_seconds
        row['requested_seconds'] = nominal_seconds + DURATION_BONUS
        row['command'] = [str(x) for x in command]
        row['time_map'] = str(work / f'{nominal_seconds}s_timemap.txt')
        row['target_crest_seconds'] = nominal_seconds - 0.1
        # Audition the actual overlapping handoff using the current INI levels.
        preview = np.zeros(round((nominal_seconds + 2.5) * rate))
        preview[:len(matched)] = matched * 10 ** (attenuation / 20)
        start = nominal_seconds * rate
        preview[start:] += loop[:len(preview) - start] * 10 ** (loop_attenuation / 20)
        preview = fade_edges(preview, rate)
        if true_peak(preview) > TRUE_PEAK_LIMIT:
            raise ValueError(f'Charge/loop overlap clips: {name}/{nominal_seconds}')
        row['transition_preview'] = write_pcm(
            OUT / 'preview' / source['family'] / f'{name}_{nominal_seconds}s_to_loop.wav',
            preview, rate, nominal_seconds)
        row['transition_loudness'] = loudness(preview, rate)
        rows.append(row)
    if digest(Path(source['path'])) != source['sha256']:
        raise ValueError(f'Source changed during processing: {source["path"]}')
    if digest(Path(source['loop_source']['path'])) != source['loop_source']['sha256']:
        raise ValueError('Loop source changed during processing')
    print(f'{source["family"].upper()}: {len(rows)} files; loop {loop_level:.2f} LUFS with INI; '
          f'maximum match error {max(abs(row["level_match"]["error_lu"]) for row in rows):.3f} LU', flush=True)
    return dict(**source, source_metadata=info, decoded_frames=len(original),
                decoded_seconds=len(original) / rate, source_decoded_peak=db(np.max(np.abs(original))),
                leading_trim=trim, source_crest_frame=crest_frame,
                loop_metadata=loop_info, loop_loudness=loop_loudness,
                loop_attenuation_db=loop_attenuation, loop_effective_lufs=loop_level,
                reference=reference_row, loop_reference=loop_row, variants=rows)


def write_page(report):
    template = (Path(__file__).with_name('listen.html')).read_text(encoding='utf-8')
    rows = []
    for source in report['sources']:
        cells = []
        for variant in [source['reference'], source['loop_reference'], *source['variants']]:
            relative = Path(variant['path']).relative_to(OUT).as_posix()
            if 'transition_preview' in variant:
                playback = Path(variant['transition_preview']['path']).relative_to(OUT).as_posix()
                label = f'{variant["nominal_seconds"]} с → loop'
            else:
                playback = relative
                label = f'{variant["seconds"]:.2f} с'
            label = label.replace('.', ',')
            cells.append(f'<td><button data-audio="{html.escape(playback)}" '
                         f'data-label="{source["family"].upper()} · {label}">▶ {label}</button>'
                         f'<a href="{html.escape(relative)}" download title="{html.escape(variant["path"])}">WAV ↓</a></td>')
        rows.append(f'<tr><th scope="row">{source["family"].upper()}</th>{"".join(cells)}</tr>')
    template = template.replace('<!-- AUDIO_ROWS -->', '\n'.join(rows))
    template = template.replace('OUTPUT_PATH', html.escape(str(OUT / 'wav')))
    (OUT / 'listen.html').write_text(template, encoding='utf-8')


def write_ini_examples(report):
    # These are reviewable snippets only; DATA INIs are never written here.
    header = [
        '; Cruise charge: nominal engine timers 1..12 seconds.',
        '; Actual WAV duration = nominal timer + 0.7 seconds AFTER leading silence removal.',
        '; Example: engine_br_cruise_start_7s.wav lasts exactly 7.7 seconds.',
        '; File paths are relative to DATA. Existing attenuation/range are preserved.',
        '; In an existing [Engine] section:',
        '; cruise_charge_time = 7',
        '; cruise_start_sound = engine_br_cruise_start_7s',
        '',
    ]
    complete = ['; Full reference: 84 [Sound] sections. Do not duplicate existing nicknames.', *header]
    additions = ['; Add only these 21 definitions if timers 1..9 are already registered.', *header]
    for source in report['sources']:
        settings = source['sound_definition']
        for variant in source['variants']:
            name = Path(variant['path']).stem
            relative = f'audio\\sounds\\cruise_charge\\{source["family"]}\\{name}.wav'
            lines = [
                f'; Timer {variant["nominal_seconds"]} s; WAV {variant["seconds"]:.1f} s.',
                '[Sound]',
                f'nickname = {name}',
                f'file = {relative}',
                f'attenuation = {settings["attenuation"]}',
                f'range = {settings["range"]}',
                '',
            ]
            complete.extend(lines)
            if variant['nominal_seconds'] >= 10:
                additions.extend(lines)
    for filename, lines in [('engine_sounds.example.ini', complete),
                            ('engine_sounds.additions_10_12.ini', additions)]:
        (OUT / filename).write_text('\n'.join(lines) + '\n', encoding='ascii', newline='\r\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild', action='store_true', help='Recreate this tool\'s existing outputs')
    args = parser.parse_args()
    if (OUT / 'manifest.json').exists() and not args.rebuild:
        raise SystemExit('Output already exists. Use --rebuild only to regenerate this collection.')
    if shutil.disk_usage(ROOT).free < 256 * 1024 ** 2:
        raise SystemExit('Need at least 256 MiB free for audio processing.')
    if not RUBBERBAND.is_file():
        raise SystemExit(f'Extract {DOWNLOAD_URL} to {OUT / "tool_cache"}')
    version_out, version_err = run([RUBBERBAND, '--version'])
    version = (version_out.decode() + version_err).strip()
    if version != '4.0.0':
        raise SystemExit(f'Expected the verified Rubber Band 4.0.0 utility, got {version!r}')
    source_rows, protected = inventory()
    sources = [build_family(source) for source in source_rows]
    for path, before in protected.items():
        if digest(Path(path)) != before:
            raise ValueError(f'Engine source/binding changed while processing: {path}')
    variants = [row for source in sources for row in source['variants']]
    report = dict(format_version=3, processor='Rubber Band R3 offline',
                  rubberband_version=version, tool_url=DOWNLOAD_URL,
                  rubberband_sha256=digest(RUBBERBAND), generator_sha256=digest(Path(__file__)),
                  pitch_ratio=1.0, input_gain=INPUT_GAIN, boundary_fade_ms=4,
                  loudness='per-file maximum 400ms EBU R128 loudness matches loop integrated loudness with INI attenuation',
                  limiter='4x oversampling; 5ms lookahead; 50ms release; latency compensated; -0.3 dBTP ceiling',
                  duration_policy='trim first; align crescendo to nominal - 0.1 s; total duration nominal + 0.7 s',
                  overlap_tail='natural tail with exp(-max(t - nominal - 0.04, 0) / 0.12) release',
                  nominal_seconds=list(range(1, LAST_TIMER + 1)), duration_bonus_seconds=DURATION_BONUS,
                  filename_policy='suffix is nominal engine timer; actual duration includes bonus',
                  original_mp3_padding='leading silence removed by sustained RMS onset; natural tail retained',
                  output_files=len(variants), output_frames=sum(row['frames'] for row in variants),
                  exact_durations=all(row['seconds'] == row['requested_seconds'] for row in variants),
                  maximum_true_peak_dbtp_4x=max(row['true_peak_dbtp_4x'] for row in variants),
                  clipped_samples=sum(row['clipped_samples'] for row in variants),
                  protected_files=protected, sources_unchanged=True, sources=sources,
                  listening_review='Pending user listening; metrics do not establish perceptual transparency',
                  installed=False)
    (OUT / 'manifest.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    write_page(report)
    write_ini_examples(report)
    print(f'PASS: {len(variants)} PCM WAVs, exact timer + {DURATION_BONUS} s; max true peak '
          f'{report["maximum_true_peak_dbtp_4x"]:.3f} dBTP; sources unchanged.')


if __name__ == '__main__':
    main()
