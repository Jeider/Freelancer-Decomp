"""Dry run only. Decode engine WAVs with the client ACM code and compare PCM in memory."""
import json
import subprocess
import tempfile
from pathlib import Path
from check_light_grid import ROOT, OUT, compiler_env, section
from engine_sounds import data_path

source = (ROOT / 'src/SoundManager/SoundManager.cpp').read_text(encoding='utf8')
code = section(source, '    HACMDRIVER G_WavLibDriver =', '    // Stack object of FUN_06ee1240')
code = code.replace('#include "wav_decode.inl"', (ROOT/'src/SoundManager/wav_decode.inl').read_text(encoding='utf8'))
# Each offline decoder opens and closes its own driver.
code = code.replace('HACMDRIVER G_WavLibDriver =', 'thread_local HACMDRIVER G_WavLibDriver =')
files = json.loads((OUT/'engine_sounds.json').read_text())['all']['paths']
compiler, env = compiler_env()
with tempfile.TemporaryDirectory(prefix='wav_', dir=OUT) as directory:
    work = Path(directory)
    env['TEMP'] = env['TMP'] = directory
    (work / 'decoder.inl').write_text(code, encoding='utf8')
    paths = [str(data_path(f,'.wav')) for f in files]
    (work / 'paths.txt').write_text('\n'.join(paths)+'\n', encoding='mbcs')
    subprocess.run([compiler / 'cl.exe', '/nologo', '/EHsc', '/MD', '/O2', '/std:c++17', '/utf-8',
                    '/DNOMINMAX', '/I' + directory, Path(__file__).with_suffix('.cpp'),
                    '/Fecheck.exe', '/link', 'msacm32.lib', 'winmm.lib'], cwd=work, env=env, check=True)
    result = subprocess.run([work / 'check.exe'], cwd=work, env=env, check=True,
                            stdout=subprocess.PIPE, text=True, timeout=60)
    print(result.stdout)
    (OUT / 'audio_decode.txt').write_text(result.stdout, encoding='utf8')
