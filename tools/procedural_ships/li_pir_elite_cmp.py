"""Freelancer DX06 offline CMP, SUR and survivor-only damage files."""
from collections import defaultdict
from pathlib import Path
import math
import struct
import uuid
import numpy as np
from scipy.spatial import ConvexHull
import li_elite as mesh
import bh_freighter_collision as bc
from archive_authoring_controls import decode
from bw_freighter_bactrian_cmp_01 import joint, channel
from depot_terminal_dt16_cmp import folder, textnode, reference
from li_pir_elite_release import (
    NAME,SRC,WORK,ASSETS,SHIP,REVIEW,DONOR,MAT,ENV,TAIL,ENGINES,GLASS,DOORS,WINGS,
    FRONT,BACK,HINGE,DECK,ORIGINS,SLIDES,DAMAGE,SWITCH,physical,cap_path,sha,read,save,
    audit,crc,extract,intact,distance_model,contours,fracture)
from bh_freighter_release import write

ANGLE=math.radians(86)
SCENE=SRC/'li_pir_elite_06.blend'


def rig(animated):
    fixed=[]
    revolute=[]
    moving=[]
    scripts={name:[] for name in ('Sc_extend wing','Sc_launch extend','Sc_force extend',
                                  'Sc_open baydoor','Sc_end anim')}
    for name,origin in ORIGINS.items():
        if name=='Root':
            continue
        if animated and name in SLIDES:
            parent,vector=SLIDES[name]
            moving.append(joint(parent,name,'Pris',-np.array(vector),axis=vector))
            for key,frames in [('Sc_extend wing',[(0,1),(2,0)]),
                               ('Sc_launch extend',[(0,0),(5,0),(7,1)]),
                               ('Sc_force extend',[(0,1),(1.e15,1)])]:
                scripts[key].append(channel(name,parent,frames,len(scripts[key])))
        elif animated and name in DOORS:
            index=DOORS.index(name)
            revolute.append(joint('Root',name,'Rev',origin,axis=[0,0,1-2*index],limits=(0,ANGLE)))
            scripts['Sc_open baydoor'].append(channel(name,'Root',[(0,0),(.5,ANGLE)],index))
            scripts['Sc_end anim'].append(channel(name,'Root',[(0,0)],index))
        else:
            parent='Root'
            if name in SLIDES:
                parent=SLIDES[name][0]
            elif 'wing_poly' in name:
                parent=physical(name)
            elif 'wing1' in name:
                parent=name.replace('wing1','wing_poly')
            fixed.append(joint(parent,name,'Fix',origin-ORIGINS[parent]))
    cons=folder('Cons',mesh.Node('Fix',b''.join(fixed)))
    animation=None
    if animated:
        cons.children.extend([mesh.Node('Rev',b''.join(revolute)),mesh.Node('Pris',b''.join(moving))])
        animation=folder('Animation',folder('Script',*[folder(k,*v) for k,v in scripts.items()]))
    return cons,animation


def markers():
    # Keep the native control trees and numeric limits. Coordinates are
    # fitted in flight pose first, then expressed in their owning node.
    hp={h['name']:h for h in extract(DONOR)['hardpoints']}
    assert len(hp)==56
    pos={'HpPilot':[0,-.55,-5.545],'HpCockpit':[0,-.443,-6.11],
         'HpEngine01':[0,.124,10.02],'HpEngine02':[0,-1.372,8.69],
         'HpEngineGlow':[0,-.335,10.66],'HpBayDoor01':[0,DECK,.985],
         'HpBayDoor02':[0,3.21,.985],'HpRadar01':[0,1.278,-2.015],
         'HpHeadlight':[0,-.87,-7.68],'HpTractor_Source':[0,-.87,-7.68],
         'HpTop':[0,2.1,3.35],'HpShield01':[0,2.087,3.32],
         'HpCM01':[1.84,.9,4.57],'HpMine01':[-1.84,.9,4.57],
         'HpThruster01':[-.806,1.927,5.216],'HpThruster02':[.806,1.927,5.216],
         'HpTurret01':[0,2.094,9.139],'HpTurret02':[0,-1.943,5.942],
         'HpTorpedo01':[0,-1.601,-5.33],'HpTorpedo02':[1.232,.12,.48],
         'HpWeapon01':[.94,-.855,-4.561],'HpWeapon02':[-.94,-.855,-4.561],
         'HpWeapon05':[0,.996,-4.705]}
    for i,side in enumerate((1,-1)):
        pos['HpWeapon0'+str(i+3)]=[6.794*side,-2.622,4.404]
        pos['HpRunningLight0'+str(i+1)]=[.834*side,1.59,FRONT]
        pos['HpRunningLight0'+str(i+3)]=[-.082*side,4.536,7.672]
        pos['HpDocklight0'+str(i+1)]=[7.691*side,-2.911,4.91]
        pos['HpContrail0'+str(i+1)]=[4.9*side,-2.188,5.762]
        pos['HpContrail0'+str(i+3)]=[-.71*side,1.812,9.69]
    hp['HpCM01']['owner']=hp['HpMine01']['owner']='Root'
    hp['HpTurret02']['owner']='Root'
    for i,wing in enumerate(WINGS):
        hp['HpWeapon0'+str(4-i)]['owner']=wing.replace('wing','wing3')
    for part,name in DAMAGE.items():
        pos['Dp'+name]=ORIGINS[part]
    for key,h in hp.items():
        if key not in pos:
            continue
        updates={'Position':np.array(pos[key])-ORIGINS[h['owner']]}
        if key.startswith('Dp'):
            updates['Orientation']=np.eye(3).flatten()
        for leaf in h['tree']['children']:
            name=leaf['name']
            if name in updates:
                values=np.array(updates[name],'<f4')
                leaf['hex']=values.tobytes().hex()
                h['values'][name]=values.tolist()
    return list(hp.values())


def wire():
    # Deliberately sparse HUD contours. All strokes are in flight space.
    lines=defaultdict(list)
    def path(part,*points):
        for a,b in zip(points,points[1:]):
            lines[part].append([a,b])
    for s,wing,door in zip((-1,1),WINGS,DOORS):
        path('Root',(0,-.46,-7.68),(.84*s,.04,-6.64),(1.02*s,.17,-4.8),
             (1.06*s,-.193,-3.33),(1.44*s,-.422,-1.178),(1.857*s,-.601,2.5),(2.382*s,-.827,6.265))
        path('Root',(0,-1.17,-7.54),(.84*s,-1.272,-6.25),(.74*s,-1.34,-3.665),
             (1.31*s,-.98,-1.154),(2.254*s,-1.388,6.289),(.782*s,-1.323,6.604))
        path('Root',(0,-.46,-7.68),(.42*s,.438,-5.85),(.36*s,.952,-4.75),(.64*s,.904,-3.56),
             (.83*s,1.585,FRONT),(.948*s,1.435,BACK),(1.331*s,1.59,5.325),(1.49*s,-.156,5.325))
        path('Root',(.64*s,.904,-3.56),(1.06*s,-.193,-3.33),(.74*s,-1.34,-3.665))
        path('Root',(0,2.081,2.738),(.582*s,2.081,2.738),(.582*s,2.081,3.902),(0,2.167,4.161))
        path('Root',(1.44*s,-.422,-1.178),(1.49*s,-.156,5.325),(2.382*s,-.827,6.265))
        path(door,(0,DECK,FRONT),(.74*s,DECK,FRONT),(.74*s,DECK,BACK),(0,DECK,BACK))
        # As in or_elite, the detachable wing base owns the whole flight
        # contour. Telescoping panels must not shorten the HUD at rest.
        top=[(1.44*s,-.422,-1.178),(3.247*s,-1.23801,.245),(4.928*s,-2.05984,1.902),
             (7.237*s,-3.10871,4.158),(7.695*s,-2.87707,4.496),(7.695*s,-2.87707,5.547),
             (7.237*s,-3.10871,5.316),(4.928*s,-2.05984,5.769),(3.455*s,-1.32745,6.001),
             (2.382*s,-.827,6.265)]
        bottom=[(1.312*s,-.983,-1.154),(3.165*s,-1.78101,.284),(4.873*s,-2.42784,1.919),
                (7.182*s,-3.33071,4.175),(7.64*s,-3.06507,4.513),(7.64*s,-3.06507,5.508),
                (7.182*s,-3.33071,5.277),(4.873*s,-2.42784,5.73),(3.373*s,-1.87045,5.957),
                (2.254*s,-1.388,6.289)]
        path(wing,*top)
        path(wing,*bottom)
        for i in (1,3,4,5,6,8):
            path(wing,top[i],bottom[i])
        path(TAIL,(0,2.167,4.161),(.695*s,1.654,3.989),(1.331*s,1.59,5.325),
             (.714*s,1.872,9.465),(0,1.852,10.758))
        path(TAIL,(1.331*s,1.59,5.325),(1.49*s,-.156,5.325),
             (1.054*s,.727,7.49),(.7*s,1.576,9.609),(0,1.852,10.758))
        path(TAIL,(.695*s,1.654,3.989),(.582*s,1.819,7.49),(0,1.852,10.758))
    path(TAIL,*[(0,y,z) for z,y in [(4.161,2.167),(4.946,2.513),(6.794,4.484),
        (7.808,4.572),(8.221,4.345),(8.031,3.796),(7.452,3.672),
        (7.228,3.224),(7.96,3.305),(7.862,2.972),(7.49,1.841)]])
    path(GLASS,(0,-.46,-7.68),(0,.514,-5.84),(0,.95,-4.75))
    for part,rim in [(ENGINES[0],[(.454,.922,10.116),(.932,.115,10.617),(.437,-.657,9.864)]),
                     (ENGINES[1],[(.307,-.841,8.723),(.663,-1.356,9.16),(.35,-1.928,8.556)])]:
        ring=rim+[(-x,y,z) for x,y,z in rim[::-1]]
        path(part,*ring,ring[0])
        for s in (-1,1):
            if part==ENGINES[0]:
                path(part,(1.203*s,.236,6.604),(1.107*s,.145,7.49),(.932*s,.115,10.617))
                path(part,(.436*s,-.727,6.604),(.437*s,-.657,9.864))
            else:
                path(part,(.782*s,-1.323,6.604),(.549*s,-1.341,7.533),(.663*s,-1.356,9.16))
                path(part,(.393*s,-2.047,6.604),(.35*s,-1.928,8.556))
    # Keep the hull outline closed even after either wing breaks away.
    path(GLASS,(0,-.46,-7.68),(0,-1.17,-7.54))
    path('Root',(-.782,-1.323,6.604),(-.393,-2.047,6.604),(.393,-2.047,6.604),(.782,-1.323,6.604))
    path('Root',(-.436,-.727,6.604),(.436,-.727,6.604))
    path('Root',(-1.203,.236,6.604),(1.203,.236,6.604))
    path(TAIL,(-.582,1.819,7.49),(0,1.841,7.49),(.582,1.819,7.49))
    for s,wing in zip((-1,1),WINGS):
        path(GLASS,(0,.95,-4.75),(.36*s,.952,-4.75),(1.02*s,.17,-4.8))
        path('Root',(.83*s,1.585,FRONT),(.74*s,DECK,FRONT))
        path('Root',(.74*s,DECK,BACK),(0,2.081,2.738))
        path('Root',(2.382*s,-.827,6.265),(2.254*s,-1.388,6.289))
        path('Root',(1.44*s,-.422,-1.178),(1.312*s,-.983,-1.154))
        path('Root',(1.49*s,-.156,5.325),(1.203*s,.236,6.604),
             (.436*s,-.727,6.604),(.782*s,-1.323,6.604))
        path(ENGINES[0],(1.203*s,.236,6.604),(.454*s,.922,10.116))
        path(ENGINES[1],(.436*s,-.727,6.604),(.307*s,-.841,8.723))
    assert set(lines)=={'Root',GLASS,TAIL,*ENGINES,*DOORS,*WINGS}
    return lines

def wire_mesh(part,library,resource,lines,material):
    # Same private backing layout as the working BW HUD wire.
    pos,ids = np.unique(lines.reshape(-1,3).round(5),axis=0,return_inverse=True)
    seed = np.zeros((1,3,8))
    seed[0,1,0] = seed[0,2,1] = .001
    seed[:,:,5] = 1
    raw,verts = mesh.pack([dict(corners=seed,material=crc(material),unused=204)])
    extra = np.zeros((len(pos),8),'<f4')
    extra[:,:3] = pos
    extra[:,4] = 1
    blob = bytearray(raw)
    struct.pack_into('<H',blob,14,len(verts)+len(pos))
    library.children.append(folder(resource,mesh.Node('VMeshData',bytes(blob)+extra.tobytes())))
    payload = struct.pack('<II4H',16,mesh.crc(resource),len(verts),len(pos),ids.size,len(pos))
    part.children.append(folder('VMeshWire',mesh.Node('VWireData',payload+ids.astype('<u2').tobytes())))



def multilevel(library,stem,part,levels,resources):
    multi=folder('MultiLevel',mesh.Node('Switch2',np.array(SWITCH,'<f4').tobytes()))
    for i,groups in enumerate(levels):
        mats=defaultdict(list)
        for (owner,label),rows in groups.items():
            if owner==part:
                for m,t in rows:
                    local=t.copy()
                    local[:,:3]-=ORIGINS[part]
                    mats[m].append(local)
        meshes=[dict(material=crc(m),unused=204,corners=np.array(v)) for m,v in mats.items()]
        blob,vertices=mesh.pack(meshes)
        name=stem+'_'+str(i)+'.vms'
        library.children.append(folder(name,mesh.Node('VMeshData',blob)))
        ref=mesh.Node('VMeshRef',reference(name,blob,vertices))
        multi.children.append(folder('Level'+str(i),folder('VMeshPart',ref)))
        resources[name]=dict(crc=crc(name),triangles=sum(map(len,mats.values())),vertices=len(vertices))
    return multi


def export(header,path,levels,points,lines,animated,wire_material='elite_256LB'):
    salt=uuid.uuid4().hex[:12]
    library=folder('VMeshLibrary')
    cmpnd=folder('Cmpnd')
    root=folder('\\',library,cmpnd)
    resources={}
    for idx,part in enumerate(ORIGINS):
        stem='dx06_'+part+'_'+salt
        file=stem+'.3db'
        info=resources[part]=dict(file=file,file_crc=crc(file),meshes={})
        node=folder(file,multilevel(library,stem,part,levels,info['meshes']))
        cmpnd.children.append(folder('Root' if idx==0 else f'Part{idx:04d}',
            textnode('File name',file),textnode('Object name',part),mesh.Node('Index',struct.pack('<I',idx))))
        mounts=folder('Hardpoints')
        for kind in ('Fixed','Revolute'):
            nodes=[decode(h['tree']) for h in points if h['owner']==part and h['kind']==kind]
            if nodes:
                mounts.children.append(folder(kind,*nodes))
        if mounts.children:
            node.children.append(mounts)
        if part in lines:
            wire_name=stem+'_wire.vms'
            wire_mesh(node,library,wire_name,np.array(lines[part])-ORIGINS[part],wire_material)
            info.update(wire=wire_name,wire_crc=crc(wire_name),edges=len(lines[part]))
        else:
            assert physical(part) in WINGS and part not in WINGS
            info['edges']=0
        root.children.append(node)
    cons,animation=rig(animated)
    cmpnd.children.append(cons)
    if animated:
        root.children.append(animation)
    return write(path,header,root,salt,resources)


def damage_model(header,part,levels,path=None):
    if path is None:
        path=cap_path(part)
    salt=uuid.uuid4().hex[:12]
    library=folder('VMeshLibrary')
    resources={}
    multi=multilevel(library,path.stem+'_'+salt,part,levels,resources)
    connect=folder('DpConnect',mesh.Node('Position',bytes(12)),
                   mesh.Node('Orientation',np.eye(3,dtype='<f4').tobytes()))
    root=folder('\\',library,multi,folder('Hardpoints',folder('Fixed',connect)))
    return write(path,header,root,salt,resources)


def serialise(levels):
    return [[dict(part=part,label=label,faces=[[m,t.tolist()] for m,t in rows])
             for (part,label),rows in groups.items()] for groups in levels]


def build():
    assert sha(SCENE)=='55341bb09f858d37780a415a8d2dccab01a1a0505e83df6ed95337e4d7cfd313'
    assert sha(SRC/'geometry.json')=='ca3a9cbe7236f17188dcc6bd0e22995ca16ffa589688cbb12144cd537df01864'
    data=read(SRC/'geometry.json')
    for path,digest in data['source'].items():
        assert sha(Path(path))==digest,path
    assert not SHIP.exists() and not REVIEW.exists() and not any(cap_path(p).exists() for p in DAMAGE)
    ASSETS.mkdir(exist_ok=True,parents=True)
    table=audit.material_table([MAT,ENV])
    m=table[crc('Li_dmg')]
    m['image'].save(WORK/'li_dmg.png')
    materials=data['materials']
    materials['Li_dmg']=dict(image='li_dmg.png',colour=m['colour'].tolist(),texture=m['texture'])
    for k,info in materials.items():
        assert table[crc(k)]['name']==k
        if k!='Li_dmg' and info['image']:
            info['image']=str(SRC/info['image'])
    g=intact(data)
    levels=[g,distance_model(g,1),distance_model(g,2)]
    rings=contours(g)
    caps={part:[fracture(part,rim,i) for i in range(3)] for part,rim in rings.items()}
    for level in levels[1:]:
        for part,rim in contours(level).items():
            assert set(map(tuple,rim))==set(map(tuple,rings[part]))
    hp=markers()
    lines=wire()
    assets=dict(ship=serialise(levels),caps={k:serialise(v) for k,v in caps.items()},materials=materials,
                origins={p:v.tolist() for p,v in ORIGINS.items()},lines=lines)
    save('levels.json',assets)
    header,_=mesh.read_tree(DONOR.read_bytes())
    report=dict(name=NAME,source=data['source'],scene=sha(SCENE),geometry=sha(SRC/'geometry.json'),
        levels=sha(WORK/'levels.json'),ranges=SWITCH,triangles=[sum(map(len,g.values())) for g in levels],
        wire=sum(map(len,lines.values())),animated=export(header,SHIP,levels,hp,lines,True),
        review=export(header,REVIEW,levels,hp,lines,False),
        caps={part:damage_model(header,part,v) for part,v in caps.items()})
    save('manifest.json',report,2)
    controls=extract(SHIP)
    assert len(controls['hardpoints'])==56
    save('controls.json',controls,2)
    print(report['triangles'],report['wire'],len(controls['components']),len(controls['hardpoints']))


if __name__=='__main__':
    build()
