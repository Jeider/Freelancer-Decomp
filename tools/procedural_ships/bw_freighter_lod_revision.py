"""Offline silhouette LOD and atlas export, with native Part* correction."""
import copy,json,secrets,struct,sys
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt
import bw_freighter_final as d
import bw_freighter_final_build as build
from bw_freighter_min_lod import OUT,ATLAS
from rh_pir_elite_build import salt_tree
from rh_freighter_final_preview import view

f=d.f


def read(name):return json.loads((OUT/name).read_text('utf8'))
def save(name,data):d.prototype.native.dump(OUT/name,data)


def atlas():
    raw=Image.new('RGB',(4096,4096),(100,95,85))
    for views in read('projectors.json').values():
        for v in views:
            a=np.array(Image.open(OUT/v['image']).convert('RGBA'));valid=a[:,:,3]>100
            assert valid.any(),v['image']
            nn=distance_transform_edt(~valid,return_distances=False,return_indices=True)
            raw.paste(Image.fromarray(a[nn[0],nn[1],:3]),tuple(k*512 for k in v['tile']))
    raw.resize((2048,2048),Image.Resampling.LANCZOS).save(OUT/(ATLAS+'.png'))
    proxy=read('proxy_world.json');projectors=read('projectors.json')
    for owner,gs in proxy.items():
        for g in gs:
            if g['material']!=0:continue
            g['material']=f.mesh.crc(ATLAS);ts=np.array(g['corners'])
            for t in ts:
                n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n)
                p=max(projectors[owner],key=lambda p:n@p['normal']);co=t[:,:3]-p['center'];tx,ty=p['tile']
                t[:,6]=(tx+co@p['u']/p['scale']+.5)/8
                t[:,7]=(ty+.5-co@p['v']/p['scale'])/8
            g['corners']=ts
    save('minimum_world.json',proxy)


def export():
    source=OUT/'bw_pir_freighter_native_fixed.cmp';header,ns=d.tree(source);before=copy.deepcopy(ns)
    names=f.component_map(ns);tr=d.runtime(ns);lib=f.mesh.child(ns[0],'VMeshLibrary')
    for file,owner in names.items():
        if owner.endswith('_lift'):continue
        r,t=tr[owner.lower()];gs=f.base.world(d.packed(read('minimum_world.json')[owner]),np.linalg.inv(r),-np.linalg.inv(r)@t)
        node=f.mesh.child(f.mesh.child(f.mesh.child(f.mesh.child(ns[0],file),'MultiLevel'),'Level2'),'VMeshPart')
        blob,v=f.mesh.pack(f.merge(gs));name='bf28_minimum_'+owner+'.vms'
        lib.children.append(f.folder(name,f.mesh.Node('VMeshData',blob)))
        f.mesh.child(node,'VMeshRef').blob=f.fresh_ref(name,blob,v)
    used={struct.unpack_from('<I',n.blob,4)[0] for p,n in f.mesh.walk(ns) if p.lower().endswith(('/vmeshref','/vwiredata'))}
    lib.children=[n for n in lib.children if f.mesh.crc(n.name) in used]
    salt=secrets.token_hex(6);mapping=salt_tree(ns,salt)
    path=OUT/'bw_pir_freighter.cmp';path.write_bytes(f.mesh.write_tree(header,ns));_,ns=d.tree(path)
    for level in (0,1):
        a,b=build.world(before,level),build.world(ns,level)
        for owner in a:assert [(g['material'],g['corners'].tobytes()) for g in a[owner]]==[(g['material'],g['corners'].tobytes()) for g in b[owner]]
    controls=lambda nodes:{p:n.blob for p,n in f.mesh.walk(nodes) if '/Cmpnd/Cons/' in p or '/Animation/' in p}
    assert controls(before)==controls(ns)
    hp0,hp1=d.hardpoints(before),d.hardpoints(ns)
    for key in hp0:
        assert hp0[key]['leaves']==hp1[key]['leaves'] and hp0[key]['owner']==hp1[key]['owner']
        assert np.array_equal(hp0[key]['position'],hp1[key]['position'])
    counts=[sum(len(g['corners']) for gs in build.world(ns,i).values() for g in gs) for i in range(3)]
    assert counts==[42585,14629,read('proxy_geometry.json')['total']]
    for p,n in f.mesh.walk(ns):assert n.name.lower() not in ('material library','texture library')
    save('validation.json',dict(source=str(source),source_sha256=f.digest(source),sha256=f.digest(path),
        salt=salt,resources=mapping,lod_triangles=counts,lod0_lod1_exact=True,hardpoints=len(hp1),
        native_controls_exact=True,part_prefix_fixed=True,damage_sur_unchanged=True,installed=False,
        requires_shared_material=ATLAS,new_mat_created=False))
    print('EXPORTED',counts,flush=True)


def preview():
    _,ns=d.tree(OUT/'bw_pir_freighter.cmp')
    mats=f.audit.material_table([d.MAT,d.ENV]);mats[f.mesh.crc(ATLAS)]=dict(image=Image.open(OUT/(ATLAS+'.png')).convert('RGB'),colour=np.ones(3),name=ATLAS)
    sheet=Image.new('RGB',(1800,1200),'#181d25');draw=ImageDraw.Draw(sheet)
    angles=[(1,.65,-1),(-1,.55,1),(1,0,0)]
    for col,direction in enumerate(angles):
        for row,lv in enumerate((0,2)):
            gs=sum(build.world(ns,lv).values(),[])
            im=view(gs,mats,direction,600);sheet.paste(im,(col*600,row*600))
            draw.text((col*600+16,row*600+16),'LOD '+str(lv)+' / '+str([42585,0,read('proxy_geometry.json')['total']][lv]),fill='white')
    sheet.save(OUT/'comparison.png')
    small=Image.new('RGB',(768,450),'#181d25');draw=ImageDraw.Draw(small)
    for col,direction in enumerate(angles):
        for row,lv in enumerate((0,2)):
            small.paste(view(sum(build.world(ns,lv).values(),[]),mats,direction,220),(col*256,row*225))
            draw.text((col*256+8,row*225+8),'LOD '+str(lv),fill='white')
    small.save(OUT/'distance_comparison.png')


if __name__=='__main__':{'atlas':atlas,'export':export,'preview':preview}[sys.argv[1]]()
