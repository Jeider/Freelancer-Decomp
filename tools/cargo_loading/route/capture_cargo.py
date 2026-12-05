"""Bounded read-only snapshot of held cargo and mounting zone geometry."""
import datetime
import json
import math
import struct
from pathlib import Path


def capture(a, modules):
    read, u32, info, member = (a[k] for k in ('read', 'u32', 'info', 'member'))
    def size(t): return info(t, 2, a['C'].c_ulonglong)
    def scalar(t, p):
        raw = read(p, size(t))
        if info(t, 5) == 8: return struct.unpack('<f' if len(raw) == 4 else '<d', raw)[0]
        return int.from_bytes(raw, 'little')
    def selected(t, p, keys):
        return {key: scalar(*member(t, p, key)) for key in keys}
    report = {'pid': a['args'].pid, 'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'scope': 'Read-only, non-atomic snapshot'}
    a['symbols'].clear()
    for mask in (b'*PlayerCargoLoading*', b'*PlayerMagnet*'):
        assert a['d'].SymEnumSymbols(a['handle'], a['base'], mask, a['visit'], None)
    for s in list(a['symbols']):
        t, p = s['type'], s['address']; key = s['name'].split('::')[-1]
        if key == 'status' and 'PlayerCargoLoading' in s['name']:
            report['hud'] = selected(t, p, ('onboard','suspended','magnet','dt','mounted','status','cargo','zoneCount'))
            if not report['hud']['cargo']:
                report['zones']=[]
                continue
            for vector_key in ('cargoMin','cargoMax'):
                report['hud'][vector_key] = struct.unpack('<3f', read(member(t,p,vector_key)[1],12))
            pose_t, pose_p = member(t,p,'cargoPose')
            report['hud']['cargo_position'] = struct.unpack('<3f', read(member(pose_t,pose_p,'Translation')[1],12))
            cargo_rotation = struct.unpack('<9f',read(member(pose_t,pose_p,'Rotation')[1],36))
            zt,zp=member(t,p,'zones');zt=info(zt,4)
            report['zones']=[]
            for index in range(min(report['hud']['zoneCount'],3)):
                at=zp+index*size(zt)
                row=selected(zt,at,('slot','distance','ready'))
                et,ep=member(zt,at,'entry')
                pos=struct.unpack('<3f',read(member(et,ep,'Translation')[1],12))
                rot=struct.unpack('<9f',read(member(et,ep,'Rotation')[1],36))
                delta=[x-y for x,y in zip(report['hud']['cargo_position'],pos)]
                row['local_delta']=[sum(rot[j*3+i]*delta[j] for j in range(3)) for i in range(3)]
                row['half']=struct.unpack('<3f',read(member(zt,at,'halfExtents')[1],12))
                cosine=(sum(x*y for x,y in zip(rot,cargo_rotation))-1)/2
                row['angle_degrees']=math.degrees(math.acos(max(-1,min(1,cosine))))
                report['zones'].append(row)
        if 'PlayerMagnet::' in s['name'] and key in ('heldEquipment', 'suspended'):
            report[key] = scalar(t, p)
    m, path = modules['common.dll']
    a['base'] = a['d'].SymLoadModuleExW(a['handle'],None,path,'Common',m,0,None,0)
    assert a['base']
    a['symbols'].clear()
    assert a['d'].SymEnumSymbols(a['handle'],a['base'],b'*G_ClassLists*',a['visit'],None)
    lists = next(s['address'] for s in a['symbols'] if s['name'].endswith('G_ClassLists'))
    report['objects'] = []
    player=None
    for index in (8,7):
        head=u32(lists+index*12+4); node=u32(head)
        for _ in range(1024):
            if node==head: break
            obj=u32(node+8)
            if index==8 or u32(obj+0xb4):
                row={'id':u32(obj+0xb0),'class':u32(obj+0x4c),
                    'owner':u32(obj+(0xe4 if index==8 else 0xb4)),'body':hex(u32(obj+0x54)),
                    'position':struct.unpack('<3f',read(obj+0x2c,12)),
                    'rotation':struct.unpack('<9f',read(obj+8,36))}
                if index==8:
                    part=u32(obj+0x58)
                    if part:
                        row['bounds']=list(struct.iter_unpack('<3f',read(part+8,24)))
                elif u32(obj+0x54): player=(obj,row)
                report['objects'].append(row)
            node=u32(node)
    if player:
        obj,ship=player
        equipment=[]
        for offset in (0x08,0x14):
            equipment_list=u32(obj+0xe4+offset); head=u32(equipment_list+4); node=u32(head)
            for _ in range(256):
                if node==head:break
                equipment.append(u32(node+8));node=u32(node)
        report['equipment_ids']=[int.from_bytes(read(eq+8,2),'little') for eq in equipment]
        for eq in equipment:
            if int.from_bytes(read(eq+8,2),'little')==report.get('heldEquipment'):
                hp=struct.unpack('<12f',read(eq+0x20,48))
                # Read the authored offset, do not modify it or assume its old value.
                offset=(0,0,-300)
                text=(Path(modules['freelancer.exe'][1]).parent.parent/'DATA/EQUIPMENT/misc_equip.ini').read_text()
                section=text.split('nickname = tractor01',1)[1].split('[',1)[0]
                for line in section.splitlines():
                    if line.strip().startswith('magnet_offset ='):
                        offset=tuple(float(v) for v in line.split('=',1)[1].split(','))
                local=[hp[9+i]+sum(hp[i*3+j]*offset[j] for j in range(3)) for i in range(3)]
                tip=[ship['position'][i]+sum(ship['rotation'][i*3+j]*local[j] for j in range(3)) for i in range(3)]
                report['beam_tip']=tip;report['configured_offset']=offset
                for row in report['objects']:
                    if 'bounds' not in row:continue
                    delta=[tip[i]-row['position'][i] for i in range(3)]
                    local=[sum(row['rotation'][j*3+i]*delta[j] for j in range(3)) for i in range(3)]
                    lo,hi=row['bounds']
                    row['tip_distance']=math.sqrt(sum((local[i]-max(lo[i],min(hi[i],local[i])))**2 for i in range(3)))
                break
    m, path = modules['server.dll']
    a['base'] = a['d'].SymLoadModuleExW(a['handle'],None,path,'Server',m,0,None,0)
    found=[]
    @a['Callback']
    def function(pointer, length, context):
        s=pointer.contents
        name=a['C'].string_at(a['C'].addressof(s)+a['Symbol'].Name.offset,s.NameLen).decode(errors='replace')
        found.append({'name':name,'tag':s.Tag,'address':s.Address,'size':s.Size,'type':s.TypeIndex})
        return True
    a['d'].SymEnumSymbols(a['handle'],a['base'],b'*routeRuntime*',function,None)
    import capstone
    decoder=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
    decoder.detail=True
    pointer_address=None
    for symbol in found:
        if symbol['tag']==5:
            code=read(symbol['address'],min(1024,symbol['size']))
            for ins in decoder.disasm(code,symbol['address']):
                if ins.mnemonic!='mov' or len(ins.operands)!=2:continue
                left,right=ins.operands
                if (left.type==capstone.x86.X86_OP_REG and left.reg==capstone.x86.X86_REG_EAX and
                    right.type==capstone.x86.X86_OP_MEM and not right.mem.base and not right.mem.index and not right.mem.segment):
                    pointer_address=right.mem.disp & 0xffffffff
    found=[]
    @a['Callback']
    def route_type(pointer, length, context):
        s=pointer.contents
        name=a['C'].string_at(a['C'].addressof(s)+a['Symbol'].Name.offset,s.NameLen).decode(errors='replace')
        if name.endswith('::RouteRuntime') and a['fields'](s.TypeIndex):
            found.append(s.TypeIndex)
        return True
    a['d'].SymEnumTypes.argtypes=[a['W'].HANDLE,a['C'].c_ulonglong,a['Callback'],a['C'].c_void_p]
    a['d'].SymEnumTypes(a['handle'],a['base'],route_type,None)
    if found and pointer_address:
        t,p=member(found[0],u32(pointer_address),'saved')
        report['route']=selected(t,p,('stage','outcome','accepted','cleanupPending','penalties','serviceActive',
            'inspected','pickupGranted','deliveryGranted','heldBox','magnetEnabled','locomotiveLost','returnRemaining'))
        def string(t,p):
            t,p=a['nested'](t,p,'_Mypair','_Myval2')
            length=scalar(*member(t,p,'_Mysize'));capacity=scalar(*member(t,p,'_Myres'))
            assert length<4096
            bp=member(t,p,'_Bx')[1]
            return read(u32(bp) if capacity>=16 else bp,length).decode(errors='replace') if length else ''
        for key in ('terminal','serviceCarrier'):report['route'][key]=string(*member(t,p,key))
        for key,columns in (('boxes',('id','location','shellHealth','contentsHealth')),('vehicles',('health','driven','coupled'))):
            vt,vp=a['nested'](*member(t,p,key),'_Mypair','_Myval2')
            pt,pp=member(vt,vp,'_Myfirst');begin=u32(pp);end=u32(member(vt,vp,'_Mylast')[1]);et=info(pt,4);stride=size(et)
            assert 0<=end-begin<=128*stride and (end-begin)%stride==0
            report['route'][key]=[selected(et,at,columns) for at in range(begin,end,stride)]
    out = (a['args'].output or a['ROOT'] / 'out/cargo_loading/route/live.json').resolve()
    assert out.is_relative_to(a['ROOT'] / 'out')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))
