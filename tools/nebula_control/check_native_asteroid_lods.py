"""Reopen staged UTFs; render native textures and 12 directions on a standalone GPU."""
import collections
import csv
import html
import io
import json
import math
from pathlib import Path
import struct as S
import subprocess
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
import native_asteroid_lods as a
from repair_panel_normals import leaves

OUT=a.OUT;REVIEW=OUT/'review';PROBE=OUT/'gpu'

def load_levels(path):
    header,roots,parts=a.model(path)
    libs={a.crc(p.split('/')[-2]):a.decode(n.blob) for p,n in a.walk(roots) if p.lower().endswith('/vmeshdata')}
    for part in parts:
        prefix=part['path'].split('/MultiLevel/')[0]+'/MultiLevel/'
        levels={}
        for p,n in a.walk(roots):
            if p.startswith(prefix) and p.lower().endswith('/vmeshref'):
                l=int(p.split('/Level')[-1].split('/')[0]);levels[l]=a.extract(n.blob,libs)[0]
        part['levels']=[levels[i] for i in range(len(levels))]
    return header,roots,parts

def material_data(record):
    props=collections.defaultdict(dict);textures={};hashes={}
    paths=[a.GAME/'DATA'/p.replace('\\','/') for p in record['materials']]+[Path(record['source'])]
    for path in paths:
        hashes[str(path)]=a.digest(path.read_bytes())
        for p,_,b in leaves(path.read_bytes())[1]:
            ns=p.split('/');lo=p.lower()
            if '/material library/' in lo and len(ns)>4:props[a.crc(ns[-2])][ns[-1].lower()]=b
            if '/texture library/' in lo and ns[-1].lower() in ('mips','mip0'):textures[ns[-2].lower()]=b
    return props,textures,hashes

def pack_string(s):
    b=str(s).encode('utf-8');return S.pack('<I',len(b))+b

def prepare(record,path,omit=()):
    _,roots,parts=load_levels(Path(record['path']))
    props,textures,hashes=material_data(record)
    w0=a.world_groups(parts,roots);ps=np.concatenate([g['corners'][...,:3].reshape(-1,3) for g in w0]);center=(ps.max(0)+ps.min(0))/2
    radius=float(np.linalg.norm(ps-center,axis=1).max())
    levels=len(record['levels']);benchmark=Path(record['source']).name in ('om15_ast_super.cmp','ku_tgk_ast_super.cmp','ast_o15_nrml_a.3db') and not omit
    data=bytearray(S.pack('<3I',levels,12,int(benchmark)));assets={}
    for level in range(levels):
        groups=[g for g in a.world_groups(parts,roots,level) if g['part'].lower() not in omit
                and a.string(props[g['material']].get('type',b'')).lower()!='none']
        data.extend(S.pack('<I',len(groups)))
        for g in groups:
            p=props[g['material']];texture=a.string(p.get('dt_name',b'')).lower()
            assert texture in textures, ('Texture not resolved',record['source'],g['material'],texture)
            blob=textures[texture];identity=a.digest(blob);tex=PROBE/'textures'/(identity+'.png')
            if not tex.exists():Image.open(io.BytesIO(blob)).save(tex)
            assets[texture]=identity
            dc=S.unpack('<3f',p['dc']) if 'dc' in p else (1,1,1)
            two='two' in a.string(p.get('type',b'')).lower()
            c=g['corners'].copy();c[...,:3]=(c[...,:3]-center)/radius
            data.extend(S.pack('<I',len(c)*3));data.extend(pack_string(tex));data.extend(S.pack('<I3f',two,*dc))
            data.extend(np.ascontiguousarray(c[...,:8],dtype='<f4').tobytes())
    path.write_bytes(data)
    return dict(material_hashes=hashes,textures=assets)

def topology(record):
    _,_,ps=load_levels(Path(record['path']));result=[]
    for p in ps:
        levels=[a.geometry_audit(gs) for gs in p['levels']];src=levels[0]
        for level,c in enumerate(levels):
            # Closed meshes may have coincident seam pairs; do not manufacture
            # open edges or lose a separate component merely to meet a target.
            assert c['unbalanced_edges']<=src['unbalanced_edges'],(record['path'],p['name'],level,'new open/wrong-wound edge',src['unbalanced_edges'],c['unbalanced_edges'])
            assert len(c['components'])==len(src['components']),(record['path'],p['name'],level,'lost component')
        result.append(dict(name=p['name'],levels=levels))
    return result

def analyse_images(record,raw,output):
    image=Image.open(raw).convert('RGB');tile=160;cols=len(record['levels']);bg=np.array([24,32,41]);errors=[]
    for level in range(cols):
        per_view=[]
        for view in range(12):
            original=np.array(image.crop((0,view*tile,tile,(view+1)*tile)))
            other=np.array(image.crop((level*tile,view*tile,(level+1)*tile,(view+1)*tile)))
            m0=np.any(original!=bg,axis=-1);m1=np.any(other!=bg,axis=-1)
            assert m0.any() and m1.any(),'Empty render'
            e=max(distance_transform_edt(~m0)[m1].max(),distance_transform_edt(~m1)[m0].max())
            per_view.append(float(e))
        errors.append(dict(level=level,worst_px_at_68px_radius=max(per_view),views=per_view))
    # Label the GPU pixels without altering the rendered model tiles.
    canvas=Image.new('RGB',(cols*tile,12*tile+60),'#182029');canvas.paste(image,(0,60));d=ImageDraw.Draw(canvas)
    d.text((8,5),Path(record['source']).name,fill='white')
    for l,tris in enumerate(record['levels']):d.text((l*tile+7,28),f'LOD{l}: {tris} triangles',fill='white')
    canvas.save(output)
    return errors

def build_probe():
    compiler,env=a.compiler_env();env['INCLUDE']+=';C:/DXSDK_Jun10/Include';env['PATH']=str(a.GAME/'bin')+';'+env['PATH']
    exe=PROBE/'native_asteroid_gpu.exe'
    cmd=[str(compiler/'cl.exe'),'/nologo','/O2','/EHsc','/MD','/std:c++17',str(Path(__file__).with_suffix('.cpp')).replace('check_native_asteroid_lods.cpp','native_asteroid_gpu.cpp'),
         '/Fo'+str(PROBE/'probe.obj'),'/Fe'+str(exe),'/link','d3d9.lib','user32.lib','C:/DXSDK_Jun10/Lib/x86/d3dx9.lib']
    with (PROBE/'build.log').open('wb') as log:r=subprocess.run(cmd,cwd=a.ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
    if r.returncode:print((PROBE/'build.log').read_text(errors='replace'))
    r.check_returncode();return exe,env

def main():
    REVIEW.mkdir(exist_ok=True);(PROBE/'textures').mkdir(parents=True,exist_ok=True)
    manifest=json.loads((OUT/'manifest.json').read_text());records=manifest['models'];jobs=[];checks={}
    for rel,r in records.items():
        assert a.digest(Path(r['path']).read_bytes())==r['sha256']
        slug=Path(rel).stem+'_'+a.digest(rel.encode())[:8];pack=PROBE/(slug+'.mesh')
        check=dict(sha256=r['sha256'],topology=topology(r),**prepare(r,pack));jobs.append(str(pack));checks[rel]=check
        check['render']=str(REVIEW/(slug+'.png'));check['gpu_input']=str(pack)
        if Path(rel).name in ('om15_ast_super.cmp','ice_ast_super.cmp'):
            names=[p['name'].lower() for p in r['parts'] if p['name'].lower()!='root']
            for omitted in [(n,) for n in names]+[tuple(names[:2]),tuple(names)]:
                damaged=PROBE/(slug+'_without_'+'_'.join(omitted)+'.mesh');prepare(r,damaged,omitted);jobs.append(str(damaged))
                check.setdefault('fracture_views',[]).append(dict(omitted=omitted,path=str(damaged)+'.png'))
    (PROBE/'jobs.txt').write_text('\n'.join(jobs),encoding='utf-8')
    exe,env=build_probe()
    with (PROBE/'run.log').open('wb') as log:r=subprocess.run([str(exe),str(PROBE/'jobs.txt')],cwd=PROBE,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:print((PROBE/'run.log').read_text(errors='replace')[-5000:])
    r.check_returncode()
    cards=[]
    for rel,r in records.items():
        c=checks[rel];pack=Path(c['gpu_input']);c['contours']=analyse_images(r,Path(str(pack)+'.png'),Path(c['render']))
        if Path(str(pack)+'.csv').exists():
            rows=list(csv.DictReader(Path(str(pack)+'.csv').open()));c['gpu_ms']={}
            for l in range(len(r['levels'])):
                times=[float(row['gpu_ms']) for row in rows if int(row['level'])==l and int(row['repeat'])>0]
                c['gpu_ms'][str(l)]=dict(median=float(np.median(times)),min=min(times),max=max(times),draws=int(next(row['draws'] for row in rows if int(row['level'])==l)))
        im=Image.open(c['render']);thumb=im.crop((0,0,im.width,220));thumb.save(REVIEW/(pack.stem+'_strip.png'))
        cards.append(f'<section><h2>{html.escape(rel)}</h2><p>{" → ".join(map(str,r["levels"]))} triangles</p><a href="{Path(c["render"]).name}"><img loading="lazy" src="{pack.stem}_strip.png"></a></section>')
    (REVIEW/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Asteroid LOD review</title><style>body{background:#111a23;color:#dce7ef;font:16px sans-serif;margin:24px}section{padding:12px;border-bottom:1px solid #456}h2{font-size:16px}img{max-width:100%}a{color:#9cf}</style><h1>Native asteroid LODs — offline GPU review</h1><p>Same scale for comparison. Click for 12 views. Diffuse/material colour and original normals; no game fog, bump or environment effects. Last LODs are intended for small distant objects.</p>'+''.join(cards),encoding='utf-8')
    (OUT/'checks.json').write_text(json.dumps(dict(game_launched=False,gpu=(PROBE/'run.log').read_text().splitlines()[0],models=checks),indent=2),encoding='utf-8')
    print('PASS',len(records),'models; gallery',REVIEW/'index.html')

if __name__=='__main__':main()
