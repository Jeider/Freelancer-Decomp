"""Exercise the staged or installed TC03 pair with the native model loader and physics."""
import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = Path('D:/Games/FL_MOD')
OUT = ROOT/'out/ship_design/tradelane/tc03_02'
sys.path.insert(0,str(ROOT/'tools/nebula_control'))
from build_asf_hq import compiler_env


def review(log,out,vertical):
    """Project native lamp positions into the same orthographic views as the CMP."""
    sys.path.insert(0,str(ROOT/'tools/procedural_ships'))
    import tradelane_tc03 as model
    import numpy as np
    model.tl.audit.DATA=out/'DATA'
    path=out/'DATA'/model.VERTICAL_FILE if vertical else model.MODEL
    mats=model.tl.src.material_table([GAME/'DATA/SOLAR'/f'solar_mat_{n}.mat' for n in ('tlr','misc01','tink')])
    defs={k:[dict(name=v['name'],texture=v['texture'])] for k,v in mats.items()}
    row,scene=model.tl.audit.read_model(path,{'aliases':{}},defs)
    assert row['sha256']==model.digest(path)
    image=model.render(scene,mats,np.zeros(3),545,(0,0,-1),3720,'texture')
    width,height=(1010,1860) if vertical else (1860,1010)
    crop=image.crop((1860-width,1860-height,1860+width,1860+height))
    crop.resize((width,height),model.tl.Image.Resampling.LANCZOS).save(out/'opposite.png')
    ini=(GAME/'DATA/SOLAR/loadouts.ini').read_text(encoding='latin1')
    block=next(b for b in re.split(r'(?m)^\[',ini) if re.search(r'(?mi)^nickname\s*=\s*trade_lane_ring_main\s*$',b))
    lights={hp:color for color,hp in re.findall(r'(?mi)^equip\s*=\s*TLRLarge(Red|Green),\s*(Hp\w+Light\d+)',block)}
    assert len(lights)==16
    views=[]
    for sign,picture in [(1,'pair.png'),(-1,'opposite.png')]:
        frame=[f'<svg viewBox="0 0 {width} {height}"><image href="{picture}" width="{width}" height="{height}"/>']
        for line in log.decode(errors='replace').splitlines():
            fields=line.split()
            if not fields or fields[0] not in (*lights,'gf_TLR_powerout'):
                continue
            name=fields[0]
            x,y,z=map(float,fields[1:])
            u=width/2+sign*x*1860*.46/545
            v=height/2-y*1860*.46/545
            if name in lights and sign*z>0:
                color='#ff5353' if lights[name]=='Red' else '#52ffb2'
                frame.append(f'<g class="lamp" transform="translate({u:.2f} {v:.2f})" fill="{color}">'
                    f'<title>{name} · TLRLarge{lights[name]}</title><circle r="19" opacity=".23"/>'
                    '<circle r="8"/><circle r="3" fill="white"/></g>')
            elif name=='gf_TLR_powerout':
                frame.append(f'<g class="fx" transform="translate({u:.2f} {v:.2f})" stroke="#99cff5" fill="none" stroke-width="2">'
                    '<title>gf_TLR_powerout</title><circle r="32"/><path d="M-46 0H46M0-46V46"/></g>')
        assert len(frame)==11
        views.append(''.join(frame)+'</svg>')
    template=Path(__file__).with_name('tc03_review.html').read_text(encoding='utf8')
    if vertical:
        template=template.replace('Трейдлейн','Вертикальный трейдлейн')
    (out/'index.html').write_text(template.replace('<!-- VIEWS -->',''.join(views)),encoding='utf8')


def prepare_native_check(directory):
    compiler,env = compiler_env()
    engine = GAME/'bin'
    env['PATH'] = str(engine)+';'+env['PATH']
    env['INCLUDE'] = str(ROOT/'src/include')+';'+str(ROOT/'src/Common')+';'+env['INCLUDE']
    env['LIB'] = str(directory)+';'+str(ROOT/'bin')+';'+env['LIB']
    spec = importlib.util.spec_from_file_location('route',ROOT/'tools/cargo_loading/route/build.py')
    route = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(route)
    route.BUILD = directory
    route.common_import_library(compiler,env,directory)
    (directory/'check_dacom.ini').write_text(
        '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(engine)+'\\\n'
        '[Libraries]\nReadFile.dll\nx86math.dll\nEngBase.dll\nsystem.dll\n'
        '[System]\n[Engine]\nHardpoint\nAnimation\nVMeshWire\n')
    return compiler, env


def check(directory, out, installed=False, vertical=False):
    compiler, env = prepare_native_check(directory)
    engine = GAME/'bin'
    root = GAME/'DATA' if installed else directory/'data'
    folder = Path('SOLAR/DOCKABLE')
    target = root/folder
    if not installed:
        target.mkdir(parents=True)
    base = 'tlr_legal_lod5_vertical' if vertical else 'tlr_legal_lod5'
    manifest = json.loads((out/'manifest.json').read_text())
    inputs = [engine/'Common.dll']
    for name in [base+'.cmp',base+'.sur','tlr_shield_bubble.3db','tlr_shield_bubble.sur']:
        source = out if not installed and name.startswith('tlr_legal') else GAME
        path = source/'DATA'/folder/name
        if name.startswith('tlr_legal'):
            assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest[path.suffix[1:]],path
        if not installed:
            shutil.copyfile(path,target/name)
        inputs.append(path)
    ale = GAME/'DATA/FX/MISC/gf_TLR_powerout.ale'
    inputs.append(ale)
    data = ale.read_bytes()
    for sign in (-1,1):
        start = data.index(struct.pack('<f',225*sign))
        assert struct.unpack_from('<f',data,start+30)[0] == 125*sign
    log = ''.join(f'{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()}\n' for p in inputs).encode()
    for name,source,arg in [('sur','train_sur/check.cpp',target/(base+'.sur')),
                            ('ring','tradelane/check_tc03.cpp',root)]:
        args = [compiler/'cl.exe','/nologo','/std:c++17','/O2','/MD','/EHsc','/Gy',
                '/D_ITERATOR_DEBUG_LEVEL=1','/D_CRT_SECURE_NO_WARNINGS',ROOT/'tools'/source,
                '/Fe'+name+'.exe','/link','/OPT:REF','Common.lib','DALib.lib','dacom.lib']
        subprocess.run(args,cwd=directory,env=env,check=True)
        command = [directory/(name+'.exe'),arg]
        if vertical and name=='ring':
            command.append('--vertical')
        result = subprocess.run(command,cwd=directory,env=env,
                                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
        print(result.stdout.decode(errors='replace'))
        result.check_returncode()
        log += result.stdout
    if installed:
        (out/'installed_native.log').write_bytes(log)
    else:
        (out/'native.log').write_bytes(log)
        review(log,out,vertical)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vertical',action='store_true',help='Test the vertical variant')
    parser.add_argument('--installed',action='store_true',help='Read the verified model directly from game DATA')
    args = parser.parse_args()
    out = OUT.parent/'tc03_vertical_01' if args.vertical else OUT
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        check(Path(tmp),out,args.installed,args.vertical)
