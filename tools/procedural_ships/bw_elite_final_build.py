"""Three-LOD BW B04 CMP, private resource salts and survivor-only damage files."""
import copy,json,secrets,struct,sys
import numpy as np
from scipy.spatial import ConvexHull
import bw_elite_final as d
import rh_concept_b_final_damage as damage
from rh_pir_elite_build import salt_tree
f=d.f


def atlas_png():
    from PIL import Image
    from scipy.ndimage import distance_transform_edt
    raw=Image.new('RGB',(4096,4096),(100,95,85))
    for views in d.read('projectors.json').values():
        for v in views:
            a=np.array(Image.open(d.OUT/v['image']).convert('RGBA'));valid=a[:,:,3]>100;assert valid.any()
            nn=distance_transform_edt(~valid,return_distances=False,return_indices=True)
            raw.paste(Image.fromarray(a[nn[0],nn[1],:3]),tuple(k*512 for k in v['tile']))
    raw.resize((2048,2048),Image.Resampling.LANCZOS).save(d.OUT/(d.ATLAS+'.png'))

def verify_shared_atlas():
    path=d.OUT/(d.ATLAS+'.dds');png=path.with_suffix('.png');assert path.stat().st_mtime>=png.stat().st_mtime
    raw=path.read_bytes();assert raw[:4]==b'DDS ' and raw[84:88]==b'DXT1' and struct.unpack_from('<I',raw,28)[0]==12
    _,ns=d.tree(d.MAT)
    textures={p.lower():n.blob for p,n in f.mesh.walk(ns)}
    matches=[blob for p,blob in textures.items() if p.endswith('/texture library/'+d.ATLAS.lower()+'.tga/mips')]
    assert matches==[raw], 'The new atlas must first be merged by the user into the shared BW MAT'
    assert f.mesh.crc(d.ATLAS) in f.audit.material_table([d.MAT])
    d.dump(d.OUT/'atlas.json',dict(material=d.ATLAS,material_crc=f.mesh.crc(d.ATLAS),shared_material=str(d.MAT),shared_sha256=f.digest(d.MAT),size=2048,mips=12,format='DXT1',source_png_sha256=f.digest(png),projection_sources=d.read('projection_sources.json')))

def convex(gs,limit):
    p=np.unique(d.points(gs).round(5),axis=0);p=p[ConvexHull(p).vertices]
    chosen=list(dict.fromkeys([int(np.argmax(p[:,a]*s)) for a in range(3) for s in (-1,1)]))
    if len(chosen)<4:chosen=list(range(min(len(p),4)))
    while len(chosen)<min(len(p),limit):
        cv=ConvexHull(p[chosen]);distance=(p@cv.equations[:,:3].T+cv.equations[:,3]).max(1);distance[chosen]=-1
        if distance.max()<1e-5:break
        chosen.append(int(distance.argmax()))
    p=p[chosen];cv=ConvexHull(p);ts=[]
    for ids,eq in zip(cv.simplices,cv.equations):
        q=p[ids];normal=np.cross(q[1]-q[0],q[2]-q[0])
        if normal@eq[:3]<0:q=q[[0,2,1]]
        t=np.zeros((3,8));t[:,:3]=q;t[:,3:6]=eq[:3];ts.append(t)
    return [dict(material=0,corners=np.array(ts),unused=204)]

def project(gs,name):
    views=d.read('projectors.json')[name];ts=[]
    for g in gs:
        for t in np.array(g['corners'],float):
            n=np.cross(t[1,:3]-t[0,:3],t[2,:3]-t[0,:3]);n/=np.linalg.norm(n);p=max(views,key=lambda a:n@a['normal']);co=t[:,:3]-p['center'];x,y=p['tile']
            t[:,6]=(x+co@p['u']/p['scale']+.5)/8;t[:,7]=(y+.5-co@p['v']/p['scale'])/8;ts.append(t)
    return [dict(material=f.mesh.crc(d.ATLAS),corners=np.array(ts),unused=204)]

def simple(zone,levels,prefix='bw_pir_elite'):
    header,_=d.tree(d.SOURCE/'original.cmp');salt=secrets.token_hex(6)
    library=f.folder('VMeshLibrary');multilevel=f.folder('MultiLevel',f.mesh.Node('Switch2',np.array([0,180,550,10000],'<f4').tobytes()))
    resources={};counts=[]
    for i,gs in enumerate(levels):
        name=prefix+'_damage_'+zone+'_lod'+str(i)+'_'+salt+'.vms'
        blob,v=f.mesh.pack(f.merge(gs));resources[name]=f.mesh.crc(name)
        library.children.append(f.folder(name,f.mesh.Node('VMeshData',blob)))
        multilevel.children.append(f.folder('Level'+str(i),f.folder('VMeshPart',f.mesh.Node('VMeshRef',f.fresh_ref(name,blob,v)))))
        counts.append(sum(len(g['corners']) for g in gs))
    assert len(levels)==3
    root=f.folder('\\',library,multilevel,
        f.folder('Hardpoints',f.folder('Fixed',f.folder('DpConnect',f.mesh.Node('Position',np.zeros(3,'<f4').tobytes()),f.mesh.Node('Orientation',np.eye(3,dtype='<f4').tobytes())))))
    path=d.ASSETS/(prefix+'_dmg_'+zone+'.3db');path.write_bytes(f.mesh.write_tree(header,[root]))
    tris=np.concatenate([g['corners'][...,:3] for g in levels[0]]);lo=tris.min((0,1));hi=tris.max((0,1));cuts=np.linspace(lo[2]-.001,hi[2]+.001,5)
    hs=damage.hull_regions(tris,0,[[(2,a,b)] for a,b in zip(cuts,cuts[1:])]);surf,lo,hi=damage.sur.encode_surface(hs)
    path.with_suffix('.sur').write_bytes(b'vers'+struct.pack('<fII',2,0,3)+b'!fxd'+b'exts'+struct.pack('<6f',*lo,*hi)+b'surf'+struct.pack('<I',len(surf))+surf)
    return dict(file=path.name,sha256=f.digest(path),triangles=counts[0],lod_triangles=counts,switches=[0,180,550,10000],salt=salt,resources=resources)


def far():
    data=d.read('input.json');obs={o['name']:o['groups'] for o in data['objects']};out={};root=[]
    for name,limit in [('Native_cockpit_shell_and_frame',12),('Canopy_seat_and_forward_belly',10),('Spear_nose_paired_intakes',12),('Octagonal_upper_fuselage_oblique_cheek_grilles',18),('Detailed_native_profile_keel',9),('Compact_lower_gondola_without_oversized_base',14)]:
        key={'Spear_nose_paired_intakes':'Nose','Detailed_native_profile_keel':'Keel','Compact_lower_gondola_without_oversized_base':'LowerBlock'}.get(name,'Root')
        root+=project(convex(obs[name],limit),key)
    for label in ('Port','Starboard'):
        for suffix,limit in [('_Short_B04_arch',9),('_Wing_receiver_local_land',8),('_Lower_local_wing_land',8)]:root+=project(convex(obs[label+suffix],limit),'LowerBlock' if 'Lower' in suffix else 'Root')
    out['Root']=root
    for name,gs in data['parts'].items():
        if name=='Root':continue
        if '_wingX' in name:out[name]=project(convex(gs,12),name)
        elif name.startswith('bw_eng'):out[name]=project(convex(gs,12),name)
        elif name.startswith('baydoor'):
            out[name]=convex(gs,8)
            for g in out[name]:g['material']=f.mesh.crc('pir_bw_panel_128');g['corners'][...,6:]=g['corners'][...,[0,2]]*.47+[.4,.3]
        else:out[name]=d.packed(gs)
    n=sum(len(g['corners']) for gs in out.values() for g in gs);assert n<=500,n
    d.dump(d.OUT/'minimum_world.json',out);return out


def wire_lines():
    """Deliberate HUD contours: plan, side and transverse hull sections."""
    lines={'Root':[]}
    def poly(owner,pts,closed=False):
        pts=np.array(pts,float)
        if closed:pts=np.r_[pts,pts[:1]]
        lines.setdefault(owner,[]).extend([[a,b] for a,b in zip(pts,pts[1:])])
    # Nose, cockpit, main body and central support remain readable from above.
    plan=[(-.13,-.18,-11.8),(-1.7,-.18,-5.46),(-1.91,-.18,-3.2),(-2.08,-.18,-1.45),(-2.08,-.18,4.1),(-1.74,-.18,5.15)]
    poly('Root',plan+[[ -x,y,z] for x,y,z in reversed(plan)],True)
    poly('Root',[(0,-.4,-11.8),(0,.3,-5.46),(0,1.65,-2.2),(0,1.93,.6),(0,1.55,5.15),(0,-.7,5.15),(0,-.9,-1.45),(0,-.82,-5.46)],True)
    for z,w,y0,y1 in [(-5.46,1.7,-.74,.4),(-1.45,1.9,-.9,1.5),(3.8,2.0,-.8,1.8)]:
        poly('Root',[(-w,y0,z),(-w,y1-.3,z),(-w*.65,y1,z),(w*.65,y1,z),(w,y1-.3,z),(w,y0,z)])
    poly('Root',[(0,-.8,-2.2),(0,-4.28,-1.5),(0,-4.28,1.0),(0,-.8,2.5)],True)
    poly('Root',[(0,-5.25,-4.14),(0,-4.1,-1.3),(0,-4.1,.32),(0,-5.67,.32),(0,-5.67,-3.7)],True)
    for side in (-1,1):
        poly('Root',[(side*.15,-5.4,-4.14),(side*1.4,-5.1,-1.45),(side*1.4,-5.1,.32),(side*.8,-5.6,.32)])
        poly('Root',[(side*1.85,.3,-2.94),(side*2.65,1.2,-1.0),(side*2.65,1.3,.5),(side*2.8,.3,1.3)])
    data=d.read('input.json')
    for zone,parent in d.PARTS.items():
        gs=data['parts'][d.visual(zone)];p=d.points(gs)
        if 'wing' in zone:
            outline=ConvexHull(p[:,[0,2]]);y=float(np.median(p[:,1]));q=p[outline.vertices]
            poly(parent,[(x,y,z) for x,_,z in q],True)
            # One spanwise rib, not all recess triangulation.
            lo,hi=p.min(0),p.max(0);poly(parent,[(lo[0],y,(lo[2]+hi[2])*.5),(hi[0],y,(lo[2]+hi[2])*.5)])
        else:
            lo,hi=p.min(0),p.max(0);z=hi[2];cv=ConvexHull(p[:,[0,1]]);q=p[cv.vertices]
            poly(parent,[(x,y,z) for x,y,_ in q],True)
            for x,y,_ in q[::2]:poly(parent,[(x,y,lo[2]),(x,y,z)])
    return lines


def wire(nodes):
    names=f.component_map(nodes);library=f.mesh.child(nodes[0],'VMeshLibrary');tr=d.runtime(nodes);lines=wire_lines();report={}
    for file,name in names.items():
        world=np.array(lines.get(name,[]),float).reshape(-1,2,3);r,t=tr.get(name.lower(),(np.eye(3),np.zeros(3)))
        local=(world-t)@np.linalg.inv(r).T;verts={}
        for p in local.reshape(-1,3):verts.setdefault(tuple(p.round(5)),len(verts))
        tri=np.zeros((1,3,8));tri[0,:,:3]=[[0,0,0],[.001,0,0],[0,.001,0]];tri[:,:,5]=1
        vb,v=f.mesh.pack([dict(material=f.mesh.crc('pir_bw_panel_128'),corners=tri,unused=204)])
        base=len(v);extra=np.zeros((len(verts),8),'<f4');extra[:,:3]=list(verts) if verts else np.empty((0,3));extra[:,4]=1
        raw=bytearray(vb);struct.pack_into('<H',raw,14,base+len(extra));raw+=extra.tobytes();vname='bwpe_wire_'+name+'.vms'
        library.children.append(f.folder(vname,f.mesh.Node('VMeshData',bytes(raw))))
        ii=[verts[tuple(p.round(5))] for p in local.reshape(-1,3)]
        payload=struct.pack('<II4H',16,f.mesh.crc(vname),base,len(verts),len(ii),len(verts))+np.array(ii,'<u2').tobytes()
        part=f.mesh.child(nodes[0],file);part.children=[n for n in part.children if n.name!='VMeshWire'];part.children.append(f.folder('VMeshWire',f.mesh.Node('VWireData',payload)))
        report[name]=dict(edges=len(world),world=world)
    d.dump(d.OUT/'wire.json',dict(parts=report,pose='static extended flight',authored_contours=True,moving_children_empty=True))


def build():
    review=d.OUT/'bw_pir_elite_review_open.cmp'
    if review.exists() and (d.OUT/'build.json').exists():
        assert f.digest(review)==d.read('build.json')['review_sha256'],'User review CMP changed; import its latest HP edits before rebuilding'
    header,ns=d.tree(d.OUT/'authoring_animated.cmp');names=f.component_map(ns);tr=d.runtime(ns)
    levels=[f.local_geometry(ns)];minimum=far();medium=d.read('medium_world.json')
    for level in (medium,minimum):
        local={}
        for file,name in names.items():
            r,t=tr.get(name.lower(),(np.eye(3),np.zeros(3)));inv=np.linalg.inv(r)
            gs=[dict(g,material=g['material'] or f.mesh.crc(d.ATLAS),corners=np.array(g['corners'],float)) for g in level[name]]
            local[file]=f.base.world(gs,inv,-inv@t)
        levels.append(local)
    f.write_geometry(ns,levels)
    for file in names:f.mesh.child(f.mesh.child(f.mesh.child(ns[0],file),'MultiLevel'),'Switch2').blob=np.array(d.SWITCHES,'<f4').tobytes()
    hp=d.hardpoints(ns,('Sc_extend wing',0));caps=[];lods=d.read('damage_lods_world.json')
    for zone,gs in d.read('damage_world.json').items():
        h=hp[d.ANCHORS[zone].lower()];r=np.array(h['orientation']);t=np.array(h['position']);inv=np.linalg.inv(r)
        local=[f.base.world(d.packed(g),inv,-inv@t) for g in (gs,*lods[zone])]
        caps.append(dict(zone=zone,part=d.PARTS[zone],hardpoint=h['name'],position=t,archetype='bw_pir_elite_b04_dmg_'+zone+'_cap',**simple(zone,local)))
    wire(ns);salt=secrets.token_hex(6);mapping=salt_tree(ns,salt);path=d.ASSETS/'bw_pir_elite.cmp';path.write_bytes(f.mesh.write_tree(header,ns))
    op=copy.deepcopy(ns);fix=[]
    for file,name in f.component_map(op).items():
        if name=='Root':continue
        r,t=tr[name.lower()];fix.append(d.s64('Root')+d.s64(name)+np.r_[t,r.ravel()].astype('<f4').tobytes())
    f.mesh.child(f.mesh.child(op[0],'Cmpnd'),'Cons').children=[f.mesh.Node('Fix',b''.join(fix))];op[0].children=[n for n in op[0].children if n.name!='Animation']
    rsalt=secrets.token_hex(6);rmap=salt_tree(op,rsalt);review=d.OUT/'bw_pir_elite_review_open.cmp';review.write_bytes(f.mesh.write_tree(header,op))
    d.dump(d.OUT/'build.json',dict(cmp_sha256=f.digest(path),review_sha256=f.digest(review),salt=salt,resources=mapping,review_salt=rsalt,review_resources=rmap,damage=caps,hardpoints=len(hp),lod_triangles=[sum(len(g['corners']) for gs in lv.values() for g in gs) for lv in levels],switches=d.SWITCHES,external_materials=True,installed=False))
    print('ASSEMBLED',d.read('build.json')['lod_triangles'],flush=True)


if __name__=='__main__':
    if '--atlas-png' in sys.argv:atlas_png()
    elif '--verify-shared-atlas' in sys.argv:verify_shared_atlas()
    elif '--atlas-mat' in sys.argv:raise SystemExit('Per-ship MAT creation is prohibited; use --verify-shared-atlas')
    else:build()
