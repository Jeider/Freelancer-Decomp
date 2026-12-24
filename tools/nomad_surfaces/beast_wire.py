"""Beast only. Author a light HUD shell in model space and put each blade on its own joint."""
from datetime import datetime
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import sphere_wire as wire
from sphere_sur import DATA, OUT, mesh, audit, folder, digest, sha
from sphere_power_install import GAME, safe, load_tool

WORK = OUT/'beast_wire'
MODEL = Path('SOLAR/MISC/BEAST/beast.cmp')
SOURCE = '38bc9c6071865f80d9d3760cbac2835b550873919fcdabf3dfc943c4494db8d7'
SUR = '1b78c56148bce2c7242365ef06149b1db805c50414ac41e3bd839a0838c68b8f'
TOOLS = Path(__file__).resolve().parents[1]


def contours():
    def point(r,z,angle):
        a = np.radians(angle)
        return (r*np.cos(a),r*np.sin(a),z)

    def edges(points):
        return np.stack((points[:-1],points[1:]),axis=1).round(5)

    def circle(r,z,count):
        return edges([point(r,z,a) for a in np.linspace(0,360,count+1)])

    # Align the front and back rims in axial projection. Leave the centre
    # completely clear through the open iris, including on the rear hemisphere.
    lines = {'Root':circle(1200,0,48)}
    front = [circle(756,-928,36)]
    back = [circle(756,962,36)]
    ring = []
    # Cardinal arcs carry the silhouette in both the front and top-down radar.
    for a in (0,90,180,270):
        front.append(edges([point(756,-928,a),point(909,-783,a),point(1039,-600,a)]))
        ring.append(edges([point(1039,-600,a),point(1128,-410,a),point(1182,-208,a),
                           point(1200,0,a),point(1182,208,a),point(1128,410,a),point(1039,600,a)]))
        back.append(edges([point(1039,600,a),point(914,799,a),point(756,962,a)]))
    lines['Front'] = np.vstack(front)
    lines['Back'] = np.vstack(back)
    lines['Ring'] = np.vstack(ring)

    # The six moving panels meet along the same curved seams at rest. Each
    # needs a complete perimeter once it separates from its two neighbours.
    profile = [(0,-1079),(230,-1055),(449,-982),(647,-865),(756,-764)]
    for i in range(6):
        start = 60-i*60
        blade = [point(r,z,start) for r,z in profile[:-1]]
        blade.extend(point(756,-764,a) for a in range(start,start+61,10))
        blade.extend(point(r,z,start+60) for r,z in reversed(profile[:-1]))
        lines['Door'+str(i+1)] = edges(blade)
    return lines


def objects(root):
    result = {}
    for entry in mesh.child(root,'Cmpnd').children:
        if entry.name.lower()=='cons':
            continue
        name = mesh.string(mesh.child(entry,'Object name').blob)
        file = mesh.string(mesh.child(entry,'File name').blob)
        result[name] = mesh.child(root,file)
    return result


def world_lines(root,pose=None):
    transforms,warnings = audit.transforms([root],pose)
    assert not warnings
    lib = wire.libraries(root)
    result = {}
    for name,obj in objects(root).items():
        r,t = transforms[obj.name.lower()]
        local = wire.wire_points(wire.wire_node(obj).blob,lib)
        result[name] = local@r.T+t
    return result


def export(source):
    header,(root,) = mesh.read_tree(source)
    before = wire.source_content(root)
    original = world_lines(root)
    lines = contours()
    parts = objects(root)
    assert parts.keys()==lines.keys()
    transforms,warnings = audit.transforms([root])
    assert not warnings

    # Dedicated HUD vertex pool, in the same 0x112 layout as the depot terminal.
    # Seed with one real triangle. No VMeshRef uses this private library.
    ref = mesh.child(mesh.child(parts['Root'],'VMeshPart'),'VMeshRef').blob
    key = struct.unpack_from('<I',ref,4)[0]
    points,groups,indices = audit.decode(wire.libraries(root)[key])
    material,base,_,_,unused = groups[0]
    seed = points[indices[:3]+base].reshape(1,3,8)
    data,verts = mesh.pack([dict(corners=seed,material=material,unused=unused)])
    pool = bytearray(data)
    resource = 'beast_hud.vms'
    bias = len(verts)
    for name,obj in parts.items():
        rotation,offset = transforms[obj.name.lower()]
        local = (lines[name].reshape(-1,3)-offset)@rotation
        positions,ids = np.unique(local.astype('<f4'),axis=0,return_inverse=True)
        extra = np.zeros((len(positions),8),'<f4')
        extra[:,:3] = positions
        extra[:,4] = 1
        pool.extend(extra.tobytes())
        prefix = struct.pack('<II4H',16,mesh.crc(resource),bias,len(positions),ids.size,len(positions))
        wire.wire_node(obj).blob = prefix+ids.astype('<u2').tobytes()
        bias += len(positions)
    struct.pack_into('<H',pool,14,bias)
    library = mesh.child(root,'VMeshLibrary')
    library.children.append(folder(resource,mesh.Node('VMeshData',bytes(pool))))
    report = wire.rename(root)
    result = mesh.write_tree(header,[root])

    _,(check,) = mesh.read_tree(result)
    new_name = report['resources'][resource]
    hud_id = mesh.crc(new_name)
    assert len(wire.libraries(check))==4
    for path,node in mesh.walk([check]):
        if path.lower().endswith('/vmeshref'):
            assert struct.unpack_from('<I',node.blob,4)[0]!=hud_id
        if path.lower().endswith('/vwiredata'):
            assert struct.unpack_from('<I',node.blob,4)[0]==hud_id
    decoded = world_lines(check)
    for name,expected in lines.items():
        np.testing.assert_allclose(decoded[name],expected,atol=.00025,rtol=0)
        assert np.min(np.linalg.norm(decoded[name][:,1]-decoded[name][:,0],axis=1))>5
    scripts = mesh.child(mesh.child(check,'Animation'),'Script').children
    for script in scripts:
        assert len(script.children)==6
        for phase in (0,1):
            pose = world_lines(check,(script.name,phase))
            for name in ('Root','Front','Back','Ring'):
                assert np.array_equal(decoded[name],pose[name])
    opened = world_lines(check,('Sc_door open1',1))
    for name in parts:
        if not name.startswith('Door'):
            continue
        blade = opened[name]
        assert np.array_equal(blade[0,0],blade[-1,1])
        assert abs(np.linalg.norm(blade[0,0,:2])-539.5)<.001
        assert np.linalg.norm(blade[:,:,:2],axis=2).max()<1200
    # Compare every original non-wire leaf after removing only the additional
    # unreferenced HUD pool from the decoded check copy.
    extra = mesh.child(check,'VMeshLibrary').children.pop()
    assert extra.name==new_name and wire.source_content(check)==before
    hp = [k for k,_ in before if '/hardpoints/' in k and k.endswith('/position')]
    assert len(hp)==86
    report.update(before=digest(source),after=digest(result),sur=SUR,hardpoints=len(hp),
                  scripts=[s.name for s in scripts],original_edges=sum(map(len,original.values())),
                  edges={k:len(v) for k,v in decoded.items()},total=sum(map(len,decoded.values())))
    return result,report


def native_check(data,report):
    from sphere_sur_native import compiler_env
    compiler,env = compiler_env()
    bin_dir = GAME/'bin'
    env['PATH'] = str(bin_dir)+';'+env['PATH']
    env['LIB'] = str(TOOLS.parent/'bin')+';'+env['LIB']
    env['INCLUDE'] = str(TOOLS.parent/'src/include')+';'+env['INCLUDE']
    _,(root,) = mesh.read_tree(data)
    transforms,warnings = audit.transforms([root])
    parts = objects(root)
    expected = [str(len(parts))]
    for name,obj in parts.items():
        _,origin = transforms[obj.name.lower()]
        expected.append(name+' '+' '.join(map(str,origin.astype('<f4'))))
    hardpoints = []
    for group in mesh.child(parts['Root'],'Hardpoints').children:
        for hp in group.children:
            pos = mesh.child(hp,'Position').blob
            orientation = mesh.child(hp,'Orientation').blob
            hardpoints.append(hp.name+' '+' '.join(map(str,struct.unpack('<12f',pos+orientation))))
    expected.append(str(len(hardpoints)))
    expected.extend(hardpoints)
    expected.append(str(len(parts)))
    expected.extend(name+' '+str(n) for name,n in report['edges'].items())
    with tempfile.TemporaryDirectory(dir=safe(WORK),prefix='native_') as folder:
        temp = Path(folder)
        (temp/'beast.cmp').write_bytes(data)
        (temp/'expected.txt').write_text('\n'.join(expected)+'\n')
        (temp/'dacom.ini').write_text(
            '[DACOM]\nIgnoreDACOMEnv = true\nDllPath = '+str(bin_dir)+'\\\n'
            '[Libraries]\nReadFile.dll\nx86math.dll\n'+str(bin_dir/'EngBase.dll')+'\n'
            +str(bin_dir/'RendComp.dll')+'\n[Engine]\nAnimation\nHardpoint\nVMeshWire\n')
        test = TOOLS/'procedural_ships/check_depot_terminal_native.cpp'
        command = [str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
                   str(test),'/Fecheck.exe','/link','DALib.lib','dacom.lib']
        subprocess.run(command,cwd=temp,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        result = subprocess.run([str(temp/'check.exe'),str(temp/'dacom.ini'),str(temp/'beast.cmp'),
                                 str(temp/'expected.txt')],cwd=temp,env=env,capture_output=True,
                                timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
        log = result.stdout+result.stderr
        if result.returncode:
            print(log[-900:].decode(errors='replace'))
            result.check_returncode()
        assert log.count(b'PASS WIRE ')==10 and log.count(b'PASS PART ')==10
        assert log.count(b'PASS HP ')==len(hardpoints)
        # Feed the exact VWireData and backing mesh to the client's radar tests.
        fixtures = []
        lib = wire.libraries(root)
        for name,obj in parts.items():
            buf = wire.wire_node(obj).blob
            pool = lib[struct.unpack_from('<I',buf,4)[0]]
            fixture = temp/(name+'.bin')
            fixture.write_bytes(struct.pack('<II',len(pool),len(buf))+pool+buf)
            fixtures.append(fixture.name)
        (temp/'fixtures.txt').write_text('\n'.join(fixtures)+'\n')
        subprocess.run([str(compiler/'cl.exe'),'/nologo','/std:c++17','/O2','/MD','/EHsc',
                        str(TOOLS/'radar/test_wireframe.cpp'),'/Feradar.exe'],
                       cwd=temp,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        radar = subprocess.check_output([str(temp/'radar.exe')],cwd=temp,env=env,
                                        timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
        assert b'10 real Lair wire parts / 244 edges' in radar
        log += b'Radar test uses a fixed Lair label. All fixtures below are Beast.\r\n'+radar
        report['native'] = dict(edges=report['edges'],root_hp=len(hardpoints),log=digest(log))
        return log


def preview(source,result,path):
    from PIL import Image,ImageDraw,ImageFont
    from scipy.spatial.transform import Rotation
    _,(original,) = mesh.read_tree(source)
    _,(root,) = mesh.read_tree(result)
    rows = [('До',world_lines(original)),('Закрыто',world_lines(root)),
            ('Открыто',world_lines(root,('Sc_door open1',1)))]
    scale = 3
    width,height = 1312,1024
    image = Image.new('RGB',(width*scale,height*scale),'#081520')
    draw = ImageDraw.Draw(image)

    def label(x,y,text,size,colour,bold=False):
        font = 'segoeuib.ttf' if bold else 'segoeui.ttf'
        draw.text((x*scale,y*scale),text,font=ImageFont.truetype('C:/Windows/Fonts/'+font,size*scale),
                  fill=colour,anchor='lm')

    label(44,55,'BEAST',34,'#e1f3fc',True)
    label(180,56,'Каркас радара',23,'#8baabc')
    label(880,55,'6 295   →   244 линии',26,'#7fe6db',True)
    views = [('Спереди',0,0),('Три четверти',38,18),('Сверху',0,90),('Малый размер',20,7)]
    for j,(title,yaw,pitch) in enumerate(views):
        x = 340+270*j
        label(x-60,123,title,18,'#96b6c8')
        rotation = Rotation.from_euler('yx',[yaw,pitch],degrees=True)
        for i,(title,lines) in enumerate(rows):
            y = 282+i*274
            if j==0:
                label(44,y-12,title,22,'#d7e7ef',True)
                label(44,y+22,'244 линии' if i else '6 295 линий',17,'#90adbe')
            size = 40 if j==3 else 115
            for name,part in lines.items():
                colour = '#7094a9' if not i else '#83e4e6'
                points = rotation.apply(part.reshape(-1,3))[:,:2]
                xy = (points*[size/1200,-size/1200]+[x,y])*scale
                for a,b in xy.reshape(-1,2,2):
                    draw.line([tuple(a),tuple(b)],fill=colour,width=scale if not i or j==3 else 4)
    for y in (90,417,691,960):
        draw.line([(44*scale,y*scale),(1268*scale,y*scale)],fill='#213849',width=scale)
    label(44,990,'VMeshWire из CMP    /    Шесть створок    /    Крайние положения Sc_door open1',17,'#87a7ba')
    image.resize((width,height),Image.Resampling.LANCZOS).save(path)


def working_scene(result,report,publish):
    _,(root,) = mesh.read_tree(result)
    lib = wire.libraries(root)
    arrays = {}
    for name,obj in objects(root).items():
        ref = mesh.child(mesh.child(obj,'VMeshPart'),'VMeshRef').blob
        _,key,base,num,start,_,first,count = struct.unpack_from('<II6H',ref)
        verts,groups,indices = audit.decode(lib[key])
        faces = []
        for _,lo,_,n,_ in groups[first:first+count]:
            faces.append(indices[start:start+n].reshape(-1,3)+base+lo)
            start += n
        arrays[name+'_mesh'] = verts[np.vstack(faces),:3]
        arrays[name+'_wire'] = wire.wire_points(wire.wire_node(obj).blob,lib)
    for frame in (0,1):
        transforms,warnings = audit.transforms([root],('Sc_door open1',frame))
        assert not warnings
        for name,obj in objects(root).items():
            r,t = transforms[obj.name.lower()]
            arrays[name+'_'+str(frame)] = np.column_stack((r,t))
    with tempfile.TemporaryDirectory(dir=safe(WORK),prefix='author_') as folder:
        source = Path(folder)/'scene.npz'
        np.savez(source,**arrays)
        subprocess.run([sys.executable,str(TOOLS/'blender_workspace.py'),'--topic','stations',
                        '--script',str(Path(__file__).with_name('beast_wire_blender.py')),'--',
                        str(source),report['after']],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        report['scene'] = sha(source.parent/'beast_wire.blend')
        if publish:
            for name in ('beast_wire.blend','blender_check.json'):
                (source.parent/name).rename(safe(WORK/name))


def run(install):
    safe(WORK)
    target = safe(DATA/MODEL)
    surface = safe(target.with_suffix('.sur'))
    source = target.read_bytes()
    assert digest(source)==SOURCE and sha(surface)==SUR
    receipt = safe(WORK/'installation.json')
    assert not receipt.exists()
    if install:
        for name in ('beast_wire.blend','blender_check.json','preview.png','native.log'):
            assert not safe(WORK/name).exists()
    result,report = export(source)
    assert report['original_edges']==6295 and report['total']==244
    log = native_check(result,report)
    if not install:
        preview(source,result,WORK/'proof_final.png')
        working_scene(result,report,False)
        print('Checked offline',report['edges'])
        return

    folder = load_tool('data_folder',
        'eaacea77be9ef635ad7670b658d5cfcbb967678005d00bfead3b9772e0a02f7d').DataFolder(root=GAME)
    assert folder.data_path(MODEL)==target
    working_scene(result,report,True)
    assert target.read_bytes()==source and sha(surface)==SUR
    try:
        folder.sync_data_file(MODEL,result)
        readback = target.read_bytes()
        assert readback==result and sha(surface)==SUR
        _,(root,) = mesh.read_tree(readback)
        assert {k:len(v) for k,v in world_lines(root).items()}==report['edges']
        preview(source,readback,WORK/'preview.png')
        (WORK/'native.log').write_bytes(log)
        report.update(path=str(target),verified=sha(target),timestamp=datetime.now().astimezone().isoformat(),
                      preview=sha(WORK/'preview.png'),systems=['sphere','bh'])
        assert report['after']==report['verified']
        receipt.write_text(json.dumps(report,indent=2),encoding='utf8')
    except BaseException:
        if result.startswith(target.read_bytes()):
            folder.sync_data_file(MODEL,source)
            assert sha(target)==SOURCE
        raise
    print('Installed',target,report['after'],report['edges'])


if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
        raise SystemExit('Use python -I -B')
    if sys.argv[1:] not in (['check'],['install']):
        raise SystemExit('Expected check or install')
    run(sys.argv[1]=='install')
