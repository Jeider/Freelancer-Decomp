"""B04 review: root closure, lower structure, dual sided blades and wing rig."""
import json,copy,shutil,struct,math
from collections import defaultdict
import numpy as np
import bw_elite_b04_uv_04 as prev
import bw_elite_b04_06 as lower
b=prev.b;f=b.f;old=prev.old;shape=old.shape
OUT=prev.OUT.parent/'b04_uv_05'
P=prev.P;W=prev.WALL;D=prev.FLOOR;K=old.prev.BLACK
NATIVE=lower.NATIVE

def map_piece(obj):
    prev.remap_new(obj)
    for g in obj['groups']:
        a=np.array(g['corners'])
        if g['material']==D:
            for ids in old.components(a,True):
                part=a[ids];size=old.fit(part,(0,0,1,1))[1]
                patch=(.45,.53,.98,.65) if max(size)>min(size)*3 else (.46,.17,.67,.49)
                a[ids,:,6:8]=old.fit(part,patch)[0]
        g['corners']=a

def stand():
    m=b.B()
    def ring(y,w,z0,z1,c):return np.array([[-w+c,y,z0],[w-c,y,z0],[w,y,z0+c],[w,y,z1-c],[w-c,y,z1],[-w+c,y,z1],[-w,y,z1-c],[-w,y,z0+c]])
    rings=[ring(-.49,.94,-2.263,2.521,.16),ring(-1.624,.65,-1.359,2.162,.12),ring(-3.72,.46,-1.34,.49,.10),ring(-4.287,.42,-1.337,.076,.10)]
    for level,(a,c) in enumerate(zip(rings,rings[1:])):
        for i in range(8):
            j=(i+1)%8;q=shape.orient([a[i],a[j],c[j],c[i]],(a[i]+a[j]+c[j]+c[i])/4-(a.mean(0)+c.mean(0))/2)
            if i in (0,2,4,6):
                hole=[[.18,.14],[.82,.14],[.89,.34],[.78,.85],[.22,.85],[.11,.34]]
                shape.face_with_pockets(m,q,[hole],.13 if level==1 else .08,P,D,W)
            else:m.face(q,W)
    m.face(rings[0],P,normal=[0,1,0]);m.face(rings[-1],W,normal=[0,-1,0])
    b.add('Detailed_native_profile_keel',m)

def lower_blades():
    front=np.array([[1.05,-1.14],[1.55,-1.55],[4.20,-.20],[4.67,.63]])
    back=front[-2::-1].copy();back[:,1]=1.26-back[:,1]
    outline=np.concatenate([front,back]);m=b.B()
    top=lambda q:np.c_[q[:,0],-4.897-.065*(q[:,0]-1.05),q[:,1]-1.1255]
    bottom=lambda q:top(q)-[0,.43,0]
    well=[[1.58,-.88],[2.23,-.65],[2.23,1.91],[1.58,2.14]]
    field=[[2.52,-.50],[3.97,-.02],[4.32,.63],[3.97,1.28],[2.52,1.76]]
    loops=b.panel(m,outline,top,[.065,1,0],[well,field],P)
    for h in loops[1:]:b.recess(m,h,top,[.065,1,0],.16,D,W)
    loops2=b.panel(m,outline,bottom,[-.065,-1,0],[well,field],P)
    for h in loops2[1:]:b.recess(m,h,bottom,[-.065,-1,0],.11,D,W)
    b.ribbon(m,top(loops[0]),bottom(loops[0]),W)
    for side,label in [(-1,'Port'),(1,'Starboard')]:
        gs=b.mirror(m.groups(),side)
        for g in gs:g['corners'][:,:,0]+=side*.50
        b.add(label+'_Lower_blade_dual_recess',gs,'bw_'+('port' if side<0 else 'star')+'_wingX02_lod1')

def socket(side,upper):
    # Closed channel surround; top and bottom lands leave the blade travel slot open.
    x0,x1=(2.02,2.95) if upper else (.43,1.58)
    z0,z1=(-3.25,4.50) if upper else (-2.48,1.48)
    y0,y1=(-.43,.48) if upper else (-5.40,-4.82)
    m=b.B()
    if not upper:
        contour=[[z0-.20,y1],[z0,y1],[z0,y0],[z1,y0],[z1,y1],[z1+.20,y1],[z1+.20,y0-.12],[z0-.20,y0-.12]]
        a=np.array([[x1,y,z] for z,y in contour]);c=a.copy();c[:,0]=x0
        m.face(a,W,normal=[1,0,0]);m.face(c,W,normal=[-1,0,0]);b.ribbon(m,a,c,P)
        b.add(('Port' if side<0 else 'Starboard')+'_Lower_pivot_cradle',b.mirror(m.groups(),side));return
    outline=[[z0-.2,y0-.12],[z1+.2,y0-.12],[z1+.2,y1+.10],[z0-.2,y1+.10]]
    hole=[[z0,y0],[z1,y0],[z1,y1],[z0,y1]]
    front=lambda q:np.c_[np.full(len(q),x1),q[:,1],q[:,0]]
    back=lambda q:np.c_[np.full(len(q),x0),q[:,1],q[:,0]]
    loops=b.panel(m,outline,front,[1,0,0],[hole],W)
    b.panel(m,outline,back,[-1,0,0],[hole],W)
    b.ribbon(m,front(loops[0]),back(loops[0]),P)
    b.ribbon(m,front(loops[1]),back(loops[1]),W,inward=True)
    b.add(('Port' if side<0 else 'Starboard')+('_Upper_slide_surround' if upper else '_Lower_pivot_cradle'),b.mirror(m.groups(),side))

def native_audit():
    _,nodes=f.mesh.read_tree(NATIVE.read_bytes());records=[];channels=[]
    for path,n in f.mesh.walk(nodes):
        if '/Cons/' in path and n.name in ('Pris','Rev','Fix'):
            size=176 if n.name=='Fix' else 208
            for at in range(0,len(n.blob),size):
                name=f.mesh.string(n.blob[at+64:at+128])
                if 'wing' in name:records.append(dict(kind=n.name,parent=f.mesh.string(n.blob[at:at+64]),child=name,values=np.frombuffer(n.blob,'<f4',(size-128)//4,at+128)))
        if '/Animation/' in path and path.endswith('/Frames'):channels.append(dict(path=path,values=np.frombuffer(n.blob,'<f4')))
    b.dump(OUT/'native_motion_reference.json',dict(path=str(NATIVE),sha256=f.digest(NATIVE),constructs=records,channels=channels,
        interpretation='Upper wings use parented Pris: retract inward, up 0.2 and aft 0.5. Flight is value 1, zero pose is retracted. Lower prototype changes to Rev upwards.'))

def rig(header,nodes,world):
    nodes=b.normalized_tree(nodes);tr,_=f.audit.transforms(nodes,('Sc_extend wing',0));names=f.component_map(nodes)
    fix=[];pris=[];rev=[]
    for file,name in names.items():
        if name=='Root':continue
        side=-1 if 'port' in name else 1
        def record(parent,values):return parent.encode().ljust(64,b'\0')+name.encode().ljust(64,b'\0')+np.array(values,'<f4').tobytes()
        if 'wingX01' in name:
            offset=np.array([-side*.45,.20,.50]);axis=-offset
            pris.append(record('Root',np.r_[offset,[0,0,0],np.eye(3).ravel(),axis,0,1]))
        elif 'wingX02' in name:
            pivot=np.array([side*1.58,-5.05,-.4955])
            angle=math.radians(68)*side;c,s=math.cos(angle),math.sin(angle)
            rotation=np.array([[c,-s,0],[s,c,0],[0,0,1]])
            rev.append(record('Root',np.r_[pivot,pivot,rotation.ravel(),[0,0,side],-math.radians(68),0]))
        else:
            r,t=tr[file.lower()];fix.append(record('Root',np.r_[t,r.ravel()]))
    cons=f.mesh.child(f.mesh.child(nodes[0],'Cmpnd'),'Cons')
    cons.children=[f.mesh.Node('Fix',b''.join(fix)),f.mesh.Node('Pris',b''.join(pris)),f.mesh.Node('Rev',b''.join(rev))]
    scripts=[]
    for script,reverse in [('Sc_extend wing',False),('Sc_launch extend',True)]:
        maps=[]
        for name in names.values():
            if 'wingX' not in name:continue
            upper='X01' in name;flight=1 if upper else -math.radians(68);folded=0
            values=[[0,flight],[1.5,folded]] if not reverse else [[0,folded],[5,folded],[6.5,flight]]
            channel=f.folder('Channel',f.mesh.Node('Header',struct.pack('<IfI',len(values),-1,1)),f.mesh.Node('Frames',np.array(values,'<f4').tobytes()))
            maps.append(f.folder('Joint map '+str(len(maps)),f.mesh.Node('Parent name',b'Root\0'),f.mesh.Node('Child name',name.encode()+b'\0'),channel))
        scripts.append(f.folder(script,*maps))
    nodes[0].children=[n for n in nodes[0].children if n.name.lower()!='animation']+[f.folder('Animation',f.folder('Script',*scripts))]
    return b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_animated.cmp',animated=True)

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);native_audit()
    data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'));manifest=json.loads((prev.OUT/'manifest.json').read_text(encoding='utf8'))
    data['objects']=[o for o in data['objects'] if 'pyramidal_keel' not in o['name'] and 'symmetric_B01' not in o['name']]
    for obj in data['objects']:
        if 'Angular_integrated' in obj['name']:
            for g in obj['groups']:
                a=np.array(g['corners']);x=abs(a[:,:,0]);a[:,:,0]=np.where(np.isclose(x,1.55),np.sign(a[:,:,0])*.96,a[:,:,0]);a[:,:,0]=np.where(np.isclose(x,1.35),np.sign(a[:,:,0])*1.12,a[:,:,0]);g['corners']=a
            for g in obj['groups']:
                a=g['corners'];n=np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3]);n/=np.linalg.norm(n,axis=1)[:,None];a[:,:,3:6]=n[:,None,:]
            map_piece(obj)
        elif 'Octagonal' in obj['name'] or 'Compact_lower' in obj['name']:
            groups=defaultdict(list)
            for g in obj['groups']:
                a=np.array(g['corners'])
                for ids in old.components(a,True):
                    ts=a[ids];normal=np.cross(ts[0,1,:3]-ts[0,0,:3],ts[0,2,:3]-ts[0,0,:3]);normal/=np.linalg.norm(normal)
                    size=old.fit(ts,(0,0,1,1))[1];target=g['material']
                    if target==P and normal[1]<-.7 and ts[:,:,1].mean()<-.4 and len(ts)<24 and min(size)>.10 and max(size)<2.6:
                        target=D;ts[:,:,6:8]=old.fit(ts,(.46,.17,.67,.49))[0]
                    groups[target].extend(ts)
            obj['groups']=[dict(material=k,corners=np.array(v)) for k,v in groups.items()]
    b.OBJECTS.clear();stand();lower_blades()
    for s in [-1,1]:socket(s,True);socket(s,False)
    for obj in b.OBJECTS:map_piece(obj)
    data['objects']+=b.OBJECTS
    # Static review and separate animated CMP/Blender share the exact flight mesh.
    data['sources'][(prev.OUT/'geometry.json').as_posix()]=f.digest(prev.OUT/'geometry.json');data['sources'][NATIVE.as_posix()]=f.digest(NATIVE)
    world={}
    for o in data['objects']:
        for g in o['groups']:world.setdefault(o['owner'],[]).append(dict(g,corners=np.array(g['corners'])))
    world={k:f.merge(v) for k,v in world.items()};header,nodes=f.mesh.read_tree(old.shape.PINNED.read_bytes())
    manifest.update(revision='B04 UV/05',sources=data['sources'],total_triangles=sum(len(g['corners']) for gs in world.values() for g in gs),
        export=b.export(header,nodes,world,('Sc_extend wing',0),OUT/'bw_pir_elite_b04_review_open.cmp'),animated_export=rig(header,nodes,world),
        authored_changes=['Inner arch skins reach core, closing cockpit-side gaps','Long side recess uses long atlas strip instead of stretched square','Faceted keel service wells and blade entry frames','Lower blades have real upper and lower wells, not overlapping skins','Upper native-principle inward translation; lower upward 68 degree rotation'])
    shutil.copyfile(prev.OUT/'b04_review_palette.mat',OUT/'b04_review_palette.mat')
    manifest['external_prototype_palette'].update(path=str(OUT/'b04_review_palette.mat'))
    b.dump(OUT/'geometry.json',data);b.dump(OUT/'manifest.json',manifest)
    print(json.dumps({'triangles':manifest['total_triangles'],'out':str(OUT)}))
if __name__=='__main__':main()
