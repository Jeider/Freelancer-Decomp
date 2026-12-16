"""Read the new WAV masters and verify the group's native RPG plans entirely in memory."""
import hashlib
import io
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import wave

sys.modules['settings'] = ModuleType('settings')
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'out/cargo_loading/route/trader'
ASSETS = Path('D:/Games/FL_MOD/Assets')
SOURCE = ASSETS / 'Pythonlancer'
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(Path(__file__).parent))
from managers.rpg_audio import RpgAudioManager
from managers.rpg_scene import RpgSceneManager
from managers.courier_owners import build_dialogues, plan
from story.rpg.script import RpgScript
from tools.data_folder import DataFolder
from check_trader import check_dialogue


def source_bytes(job, folder=OUT / 'audio'):
    path = folder / job['path']
    receipt = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == receipt['sha256']
    for key in ('lang', 'code', 'actor', 'text', 'path'):
        assert receipt['source'][key] == job[key]
    # The VoiceStudio post-process doubles the rate and packs 16-bit samples as
    # 24-bit. Keep the original frames for the project's mono 24 kHz PCM16 banks.
    with wave.open(io.BytesIO(data), 'rb') as master:
        assert master.getparams()[:3] == (1, 3, 48000)
        raw = master.readframes(master.getnframes())
        assert len(raw) == master.getnframes() * 3 and not any(raw[::3])
    samples = bytearray(len(raw[::6]) * 2)
    samples[::2] = raw[1::6]
    samples[1::2] = raw[2::6]
    result = io.BytesIO()
    with wave.open(result, 'wb') as sound:
        sound.setparams((1, 2, 24000, 0, 'NONE', ''))
        sound.writeframes(samples)
    return result.getvalue()


def memory_file(content, name=None):
    return SimpleNamespace(name=name, read_bytes=lambda: content, read_text=lambda encoding: content.decode(encoding),
                           is_file=lambda: True, exists=lambda: True)


def check_bar_audio(installed_sources=False):
    script = RpgScript.load(SOURCE / 'story/rpg/rm0216.json')
    languages = ('ru', 'en')
    audio = RpgAudioManager(SOURCE, script)
    if not installed_sources:
        jobs = json.loads((OUT / 'audio/plan.json').read_text(encoding='utf-8'))
        masters = {(j['lang'], j['code']): memory_file(source_bytes(j), j['code'] + '.wav') for j in jobs
                   if j['code'].startswith(script.name) and not j['exists']}
        source = audio.source
        audio.source = lambda lang, row: masters.get((lang, script.line_name(row)), source(lang, row))
    files, configs, records = audio.plan(languages)
    scene = RpgSceneManager(SOURCE, script)
    live = DataFolder(root=SOURCE.parent.parent)
    folder = SimpleNamespace(get_root=live.get_root,
                             data_path=lambda key: memory_file(files[key]) if key in files else live.data_path(key))
    scene.folder = folder
    scenes, catalogs = scene.plan(languages)
    files.update(scenes)
    registry = json.loads((SOURCE / 'story/rpg/courier_owners.json').read_text(encoding='utf-8'))
    catalog = live.data_path('MISSIONS/TrainCourier/catalog.ini').read_bytes()
    dialogs, owners = plan(SOURCE, folder, registry, catalog)
    owner = next(row for row in owners if row['voice_group'] == script.name)
    assert owner['voiced'] == len(script.fragments) and not owner['pending']
    if installed_sources:
        # A first build without installed scenes must bind the same dialogue as a rebuild.
        generated, report = build_dialogues(SOURCE, live, registry, catalog, OUT, dry_run=True)
        assert generated == dialogs and report == owners
    session = dialogs[f'SCRIPTS/RPG/{script.name}/conversation.thn'].decode('utf-8')
    assert set(configs) == {'freelancer.ini', 'freelan_en.ini'}
    for config in configs.values():
        assert config.lower().count(rb'audio\rpg\rm0216_sounds.ini') == 1
    for lang in languages:
        assert len(records[lang]) == len(catalogs[lang]['fragments']) == len(script.fragments)
        for item in script.fragments:
            path = f'SCRIPTS/RPG/{script.name}/{lang}/{item["id"]}.thn'
            scene_text = scenes[path].decode('utf-8')
            actor = script.data['binding'][item['role']]
            camera = 'RpgCamera_' + item['role']
            sound = f'DX_{script.line_name(item)}_{lang}'
            assert f'Actor="{actor}"' in scene_text and f'Actor="{actor}"' in session, path
            assert f'entity_name="{camera}"' in session, path
            assert f'"{camera}"' in scene_text.split('SET_CAMERA,')[1].split('}')[0], path
            assert f'"{sound}"' in scene_text.split('START_SOUND,')[1].split('}')[0], path
            assert files[f'AUDIO/RPG/{script.name}_sounds.ini'].count(sound.encode()) == 1, path
    content = dialogs['RPG/courier/rh_biz_01_base_dialog.ini']
    check_dialogue(content, script)
    print(f'PASS: Pythonlancer plans {len(script.fragments)*2} WAVs and localized scenes, '
          f'{len(script.fragments)} voiced fragments, speaker cameras, sound banks and Bismarck binding.')
    if '--native' in sys.argv:
        sys.path.insert(0, str(ROOT / 'tools/train_courier'))
        import check_bar
        check_bar.main(report=OUT / 'native_voiced.json', bismarck_dialog=content)


if __name__ == '__main__':
    check_bar_audio('--sources' in sys.argv)
