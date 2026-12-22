"""Exercise the actual queue and compare bytes against the previous x86 SoundManager."""
import json
import subprocess
import tempfile
from pathlib import Path
from check_light_grid import CLIENT, ROOT, REFERENCE, OUT, compiler_env, section
from engine_sounds import DATA, sections, val, data_path

before = subprocess.check_output(['git', 'show', REFERENCE + ':src/SoundManager/SoundManager.cpp'],
                                 cwd=ROOT, encoding='utf8')
code = section(before, '    HACMDRIVER G_WavLibDriver =', '    // Stack object of FUN_06ee1240')
groups = {'engines':json.loads((OUT/'engine_sounds.json').read_text())['all']['paths']}
for lang in ('ru','en'):
    messages = {val(s,'msg').lower():val(s,'file') for s in sections(DATA/f'AUDIO/voices_echo_{lang}.ini')
                if val(s,'file')}
    for number in ('12','13'):
        script = sections(DATA/f'MISSIONS/M{number}/m{number}.ini')
        groups[number + lang] = sorted({messages[row.split(',')[3].strip().lower()]
                                        for s in script for row in s['values'].get('act_ethercomm',[])})
groups['combat'] = sorted({val(s,'file').lower() for name in ['male','female']
                           for s in sections(DATA/f'AUDIO/voices_space_{name}.ini')
                           if val(s,'msg').lower().startswith('gcs_combat_') and val(s,'file') and
                           data_path(val(s,'file'),'.wav').is_file()})

compiler, env = compiler_env()
with tempfile.TemporaryDirectory(prefix='pcm_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    (work / 'reference.inl').write_text(code, encoding='utf8')
    (work / 'short.wav').write_bytes(b'RIFF\x12\0\0\0WAVEdata\xff\xff\xff\xff')
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/D_CRT_SECURE_NO_WARNINGS', '/I' + directory,
                    '/I' + str(CLIENT), '/I' + str(ROOT/'src/include'), Path(__file__).with_suffix('.cpp'),
                    '/Fecheck.exe', '/link', 'msacm32.lib', 'winmm.lib'], cwd=work, env=env, check=True)
    with (OUT / 'sound_cache.txt').open('w', encoding='utf8') as log:
        for name, group in groups.items():
            paths = [str(data_path(f,'.wav')) for f in group]
            (work / 'paths.txt').write_text('\n'.join(paths)+'\n', encoding='mbcs')
            result = subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True,
                                    stdout=subprocess.PIPE, text=True, timeout=60)
            print(name, result.stdout, flush=True)
            print(name, result.stdout, file=log)
