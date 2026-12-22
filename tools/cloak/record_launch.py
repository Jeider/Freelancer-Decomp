"""Record the two launch warnings with VoiceStudio's local OmniVoice runtime, offline."""
import ast
import os
from pathlib import Path
import sys

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'

import numpy as np
import soundfile as sf
import torch
from omnivoice import OmniVoice

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/cloak/mission/nnvoice'
ASSETS = Path('D:/Games/FL_MOD/Assets')
CACHE = Path(os.environ['LOCALAPPDATA']) / 'OmniVoice/hf_cache'
MSG = 'must_have_mounted_cloak_to_launch'
sys.path.insert(0, str(ASSETS / 'Pythonlancer/tools'))
from wav_post import goldwave_wav


def reference(folder, names):
    source = ASSETS / 'Pythonlancer/universe/audio' / (folder + '.py')
    lines = {}
    for node in ast.walk(ast.parse(source.read_bytes())):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'L':
            if isinstance(node.args[0], ast.Constant) and node.args[0].value in [MSG, *names]:
                lines[node.args[0].value] = node.args[1].value
    parts = []
    for name in names:
        audio, rate = sf.read(ASSETS / 'PILOTS' / folder / 'default' / (name + '.wav'), dtype='float32')
        assert rate == 48000 and audio.ndim == 1
        parts.extend([audio, np.zeros(4800, dtype='float32')])
    return (torch.from_numpy(np.concatenate(parts)), rate), ' '.join(lines[n] for n in names), lines[MSG]


def main():
    assert torch.cuda.is_available()
    snapshot = next(p for p in (CACHE / 'models--k2-fsa--OmniVoice/snapshots').iterdir()
                    if (p / 'audio_tokenizer/model.safetensors').exists())
    model = OmniVoice.from_pretrained(str(snapshot), device_map='cuda:0', dtype=torch.float16)
    tasks = [
        ('ru', 'nnvoice',
         ['must_have_mounted_engine_to_launch', 'must_have_mounted_scanner_to_launch',
          'must_have_mounted_power_plant_to_launch']),
        ('en', 'nnvoice_eng',
         ['mod_got_key_station', 'mod_got_key_factory', 'mod_cloak_patrol', 'mod_door_hacked']),
    ]
    for language, folder, names in tasks:
        audio, transcript, text = reference(folder, names)
        path = OUT / 'PILOTS' / folder / 'default' / (MSG + '.wav')
        path.parent.mkdir(parents=True, exist_ok=True)
        torch.manual_seed(1729)
        sample = model.generate(text=text, language=language, ref_audio=audio,
                                ref_text=transcript, num_step=32)[0]
        if isinstance(sample, torch.Tensor):
            sample = sample.detach().cpu().float().numpy()
        sample = np.asarray(sample).reshape(-1)
        assert np.isfinite(sample).all() and np.abs(sample).max() > 0.01
        sample *= 0.88 / np.abs(sample).max()
        sf.write(path, sample, model.sampling_rate, subtype='PCM_16')
        goldwave_wav(path)
        print(language, sf.info(path).duration, path, flush=True)


if __name__ == '__main__':
    main()
