"""Build the standalone CreateID utility without installing anything."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/createid'


def build():
    vswhere = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    install = subprocess.check_output([
        vswhere, '-latest', '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
        '-property', 'installationPath', '-utf8',
    ], encoding='utf-8').strip()
    if not install:
        raise RuntimeError('Install the Visual Studio C++ x86 build tools.')

    vcvars = Path(install) / 'VC/Auxiliary/Build/vcvars32.bat'
    source = ROOT / 'tools/createid/main.cpp'
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as work:
        command = (
            f'call "{vcvars}" >nul && '
            'cl /nologo /std:c++17 /EHsc /utf-8 /O2 /MT /Gy /W4 /WX /D_CRT_SECURE_NO_WARNINGS '
            f'/I"{ROOT / "src/include"}" "{source}" /Fecreateid.exe /link /OPT:REF /INCREMENTAL:NO'
        )
        subprocess.run(command, cwd=work, shell=True, check=True)
        exe = Path(work) / 'createid.exe'
        result = subprocess.check_output([exe, '-h', '-oc', 'rh_mnh_61'], cwd=work)
        if result != b'2474272070,0x937a6546,"rh_mnh_61"\r\n':
            raise RuntimeError(f'Unexpected CreateID output {result!r}')
        exe.replace(OUT / 'createid.exe')
    print(OUT / 'createid.exe')


if __name__ == '__main__':
    build()
