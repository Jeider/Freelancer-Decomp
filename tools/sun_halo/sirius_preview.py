"""Build a standalone WebGL preview of the Sirius A pixel shader. Read-only game inputs."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import generate_station_lods as utf

OUT = ROOT/'out/graphics_settings/sun_halo/sirius_a'
SKY = Path('D:/Games/FL_MOD/DATA/SOLAR/STARS_MOD/sirius_nebula.cmp')


def encode(blob):
    return base64.b64encode(blob).decode('ascii')


def cells():
    # Periodic 3D noise has no longitude seam. Match the single RP9 volume level.
    rng = np.random.default_rng(42)
    size = 64
    points = np.indices((size,size,size)).reshape(3,-1).T
    centres = rng.uniform(0,size,(8**3,3))
    distances,_ = cKDTree(centres,boxsize=size).query(points,k=2)
    inside = 1-np.exp(-(distances[:,1]-distances[:,0])*0.69)
    data = np.empty((size,size,size,4),dtype=np.uint8)
    data[:,:,:,3] = (inside*255).reshape((size,size,size))
    for channel in range(3):
        x = gaussian_filter(rng.normal(size=(size,size,size)),2.0,mode='wrap')
        data[:,:,:,channel] = np.clip(128+x*(47/x.std()),0,255)
    return encode(data.tobytes())


def plasma():
    # Four independent periodic fields for advection, temperature and filaments.
    rng = np.random.default_rng(42)
    data = np.empty((64,64,64,4),dtype=np.uint8)
    for channel in range(4):
        x = np.zeros(data.shape[:3])
        for scale,gain in ((4.7,1.0),(2.0,0.44),(0.85,0.19)):
            layer = gaussian_filter(rng.normal(size=x.shape),scale,mode='wrap')
            x += gain*(layer-layer.mean())/layer.std()
        data[:,:,:,channel] = np.clip(128+x*44,0,255)
    return encode(data.tobytes())


def background(blob):
    # The two VMeshRefs of sirius_nebula.cmp address groups 0 and 1 of the 0x142 stream.
    def walk(nodes):
        for node in nodes:
            yield node
            yield from walk(node.children)
    nodes = list(walk(utf.read_tree(blob)[1]))
    mesh = next(n.blob for n in nodes if n.name=='VMeshData' and n.blob[12:14]==b'\x42\x01')
    _,_,groups,count,fvf,vertices = struct.unpack_from('<IIHHHH',mesh)
    assert fvf==0x142 and groups==4
    start = 16+groups*12
    indices = np.frombuffer(mesh,dtype='<u2',offset=start,count=count)
    stream = np.frombuffer(mesh,dtype='<f4',offset=start+count*2).reshape(vertices,6)
    refs = [struct.unpack_from('<II6H',n.blob) for n in nodes if n.name=='VMeshRef']
    assert sorted(r[6] for r in refs)==[0,1]
    batches = []
    for _,_,first,nv,offset,ni,group,number in refs:
        crc,_,_,size,_ = struct.unpack_from('<IHHHH',mesh,16+12*group)
        assert size==ni and number==1
        image = next(n for n in nodes if n.name.endswith('.tga') and utf.crc(n.name)==crc
                     and any(x.name=='MIP1' for x in n.children))
        tga = next(c.blob for c in image.children if c.name=='MIP1')
        assert tga[:3]==bytes([0,0,2]) and struct.unpack_from('<HHBB',tga,12)==(1024,1024,24,0)
        ix = indices[offset:offset+ni]
        assert ix.max()<nv
        v = stream[first+ix]
        rgb = v[:,3].copy().view(np.uint8).reshape(-1,4)[:,[2,1,0]]/255.
        data = np.c_[v[:,:3],v[:,4:6],rgb].astype('<f4')
        batches.append(dict(name=image.name,stream=encode(data.tobytes()),tga=encode(tga[18:18+1024*1024*3])))
    return batches


def halo_profiles(glow='glow2'):
    """Radial light curves of the Sigma-42 sprites. No angular streaks in this study."""
    import io
    from PIL import Image

    fx = SKY.parents[2]/'FX'
    profiles = []
    for name,shape in [('sun','LensGlowSpike'),('sun',glow),
                       ('kioncannon','kioncanring'),('sarma','small-flare')]:
        tree = utf.read_tree((fx/(name+'.txm')).read_bytes())[1]
        library = next(n for n in tree[0].children if n.name.lower()=='texture library')
        sprite = next(n for n in library.children if n.name==shape)
        level = next(n for n in sprite.children if n.name in ('MIP0','MIPS'))
        with Image.open(io.BytesIO(level.blob)) as image:
            data = np.asarray(image.convert('RGBA'),dtype=np.float32)
        side = len(data)
        axis = (np.arange(side)+0.5)*2/side-1
        bins = (np.hypot(axis,axis[:,None])*(side//2)).astype(int).ravel()
        light = data[:,:,3] if name=='sun' else data[:,:,0]*data[:,:,3]/255
        curve = np.bincount(bins,weights=light.ravel())/np.bincount(bins)
        if name=='kioncannon':
            # Broaden the bright lip so the two Alchemy layers overlap softly.
            curve = gaussian_filter(curve,0.055*side/2)
        x = (np.arange(512)+0.5)*side/1024-0.5
        profiles.append(np.interp(x,np.arange(len(curve)),curve))
    return encode(np.rint(np.stack(profiles,axis=1)).astype('uint8').tobytes())


def main(art,halo):
    OUT.mkdir(parents=True,exist_ok=True)
    blob = SKY.read_bytes()
    shader = HERE/('sirius_art.hlsl' if art else 'sirius_a.hlsl')
    template = HERE/('sirius_art.html' if art else 'sirius_preview.html')
    if halo:
        shader = HERE/'sirius_halo.hlsl'
        template = HERE/'sirius_halo.html'
    page = template.read_text(encoding='utf-8')
    page = page.replace('/*SIRIUS_SKY*/',(HERE/'sirius_sky.js').read_text(encoding='utf-8'))
    page = page.replace('/*SIRIUS_SHADER*/',shader.read_text(encoding='utf-8'))
    if art:
        page = page.replace('/*SIRIUS_GLOW*/',(HERE/'sirius_glow.hlsl').read_text(encoding='utf-8'))
    volume = plasma() if art or halo else cells()
    assets = dict(cells=volume,sky=background(blob))
    if halo:
        light = ROOT/'DATA_EXTRA/SHADERS/sirius_light.hlsli'
        page = page.replace('#include "../../DATA_EXTRA/SHADERS/sirius_light.hlsli"',
                            light.read_text(encoding='utf-8'))
        assets['profiles'] = halo_profiles()
    page = page.replace('/*SIRIUS_ASSETS*/',json.dumps(assets))
    (OUT/'index.html').write_text(page,encoding='utf-8')
    print('Sky',hashlib.sha256(blob).hexdigest())
    print('Shader',hashlib.sha256(shader.read_bytes()).hexdigest())


def preview(art,halo):
    from PIL import Image

    chrome = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
    cache = ROOT/'out/graphics_settings/tool_cache/sirius_preview'
    cache.mkdir(exist_ok=True,parents=True)
    frames = {}
    if halo:
        cases = [('halo',''),('base','base'),('motion','time=15'),('near','km=50'),
                 ('gate','km=159.8'),('zero','gain=0')]
        size = (1280,800)
    elif art:
        cases = [('compare',''),('cobalt','style=1'),('veil','style=2'),('storm','style=3'),
                 ('gate','km=159.8'),('motion','time=11'),('near','km=40')]
        size = (1680,860)
    else:
        cases = [('flight',''),('filter','filter&km=40'),('gate','km=159.8'),
                 ('transit','cover=84'),('eclipse','cover=100'),('small','radius=4&km=150'),
                 ('motion','filter&km=40&time=18'),('procyon','km=105.1')]
        size = (1320,800)
    for name,query in cases:
        cmd = [str(chrome),'--headless=new','--no-default-browser-check','--no-first-run',
               '--disable-extensions','--user-data-dir='+str(cache),'--disable-background-networking',
               '--window-size=%d,%d'%size,'--force-device-scale-factor=1','--hide-scrollbars',
               '--screenshot='+str(OUT/(name+'.png')),(OUT/'index.html').as_uri()+'?still&'+query]
        path = OUT/(name+'.png')
        previous = path.stat().st_mtime_ns if path.exists() else None
        result = subprocess.run(cmd,cwd=cache,creationflags=subprocess.CREATE_NO_WINDOW,
                                capture_output=True,timeout=40)
        if result.returncode:
            print(result.stderr.decode('utf-8','replace')[:1000])
            result.check_returncode()
        assert path.stat().st_mtime_ns!=previous
        with Image.open(path) as image:
            assert image.size==size
            frames[name] = np.asarray(image.convert('RGB')).astype('int16')
    if halo:
        y,x = np.indices((800,1280))
        radius = np.hypot(y+0.5-400,x+0.5-640)
        middle = radius<62
        assert frames['base'][middle].mean()>180
        assert np.array_equal(frames['halo'][middle],frames['base'][middle])
        assert np.array_equal(frames['zero'][90:710],frames['base'][90:710])
        band = (radius>94)&(radius<270)
        gain = np.abs(frames['halo']-frames['base'])
        motion = np.abs(frames['halo']-frames['motion'])
        widths = [(frames[key][400,:,0]>165).sum() for key in ('gate','halo','near')]
        print('Widths',widths,'halo',round(gain[band].mean(),2),'motion',round(motion[band].mean(),2))
        assert 0<widths[0]<widths[1]<widths[2]
        assert 0.1<motion[band].mean()<gain[band].mean()
        assert not gain[90:710,:150].any()
        return
    if art:
        for i,name in enumerate(('cobalt','veil','storm')):
            middle = (2*i+1)*280
            area = np.s_[303:559,middle-128:middle+128]
            close = frames['compare'][area]
            assert close.mean()>55 and frames[name][300:480,750:930].mean()>55
            # A bright filament can move outside the centre crop as the star grows.
            # Measure apparent area across the panel, excluding its text and borders.
            panel = np.s_[94:714,middle-275:middle+275]
            sizes = [np.count_nonzero(frames[k][panel].mean(2)>154)
                     for k in ('gate','compare','near')]
            assert 0<sizes[0]*4<sizes[1] and sizes[1]*1.6<sizes[2],sizes
            delta = np.abs(close-frames['motion'][area]).mean()
            print(name,'pixels',sizes,'motion',round(delta,1))
            assert delta>1
        return
    y,x = np.indices((800,1320))
    radius = np.hypot(y-338,x-660)
    width = {k:int((v[338,:,0]>165).sum()) for k,v in frames.items()}
    assert 20<width['small']<width['gate']<width['procyon']<width['flight']<width['filter']
    assert width['eclipse']==0<width['transit']<width['flight']
    assert frames['eclipse'][(radius>165)&(radius<169)].max()<90
    change = np.abs(frames['filter']-frames['motion'])
    assert change[radius<152].mean()>0.5 and not change[radius>230].any()
    print('Bright pixels on centre row',width)
    print('Mean surface change at 18 s',round(change[radius<152].mean(),2))


if __name__=='__main__':
    art = '--art' in sys.argv
    halo = '--halo' in sys.argv
    if art and halo:
        sys.exit('Choose one of --art and --halo.')
    if halo:
        OUT = OUT/'halo/ring'
    elif art:
        OUT = OUT/'art'
    main(art,halo)
    if '--check' in sys.argv:
        preview(art,halo)
