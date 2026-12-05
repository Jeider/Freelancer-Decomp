"""Bounded read-only F2 state capture through the existing PDB reader."""
import datetime
import json
import struct
from pathlib import Path


def capture(a, modules):
    read,u32,info,fields,member=(a[k] for k in ('read','u32','info','fields','member'))
    def size(t):return info(t,2,a['C'].c_ulonglong)
    def value(t,p,depth=0):
        tag=info(t,0)
        if tag==17:return value(info(t,4),p,depth)
        if tag==14:return hex(u32(p))
        if tag==11:
            if depth>3:return {'type':a['name'](t)}
            return {k:value(f['type'],p+f['offset'],depth+1) for k,f in fields(t).items()}
        raw=read(p,size(t))
        if info(t,5)==8 and size(t) in (4,8):return struct.unpack('<f' if size(t)==4 else '<d',raw)[0]
        return int.from_bytes(raw,'little',signed=info(t,5)==6)
    def deque(t,p):
        t,p=member(t,p,'_Mypair');t,p=member(t,p,'_Myval2')
        while '_Map' not in fields(t):t,p=member(t,p,'_Myval2')
        pt,pp=member(t,p,'_Map');mapping=u32(pp)
        et=info(info(pt,4),4);stride=size(et)
        count=u32(member(t,p,'_Mysize')[1]);offset=u32(member(t,p,'_Myoff')[1])
        capacity=u32(member(t,p,'_Mapsize')[1])
        assert 0<=count<=128 and stride>0 and (count==0 or 0<capacity<=4096)
        block=16 if stride<=1 else 8 if stride<=2 else 4 if stride<=4 else 2 if stride<=8 else 1
        result=[]
        for i in range(count):
            at=offset+i;page=(at//block)&(capacity-1)
            result.append(value(et,u32(mapping+page*4)+(at%block)*stride))
        assert count==u32(member(t,p,'_Mysize')[1]) and offset==u32(member(t,p,'_Myoff')[1])
        return result
    a['symbols'].clear()
    for mask in (b'*PlayerRoute*',b'*G_PlayerWaypoint*',b'*G_PlayerShipWatcher*'):
        assert a['d'].SymEnumSymbols(a['handle'],a['base'],mask,a['visit'],None)
    symbols=list(a['symbols'])
    report={'pid':a['args'].pid,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'scope':'Read-only non-atomic snapshot','route':{},'map':[]}
    out=(a['args'].output or a['ROOT']/'out/route_autopilot/waypoint_restart/live.json').resolve()
    assert out.is_relative_to(a['ROOT']/'out');out.parent.mkdir(parents=True,exist_ok=True)
    for s in symbols:
        if not s['size']:continue
        key=s['name'].split('::')[-1];t,p=s['type'],s['address']
        try:
            if 'PlayerRoute::' in s['name']:
                if key in ('route','leg','missionSnapshot'):v=deque(t,p)
                elif size(t)<=64:v=value(t,p)
                else:continue
                report['route'][key]=v
            elif key=='G_PlayerWaypointCount':report['map_count']=u32(p)
            elif key=='G_PlayerWaypoints':
                count=next(x for x in symbols if x['name'].endswith('G_PlayerWaypointCount'))
                n=u32(count['address']);assert n<=99
                et=info(t,4)
                report['map']=[value(et,p+i*size(et)) for i in range(n)]
            elif key=='G_PlayerShipWatcher':
                watched=u32(p)
                if watched:
                    raw=u32(watched-8+0x10)
                    report['ship']={'address':hex(raw),'position':struct.unpack('<3f',read(raw+0x2c,12))}
        except (KeyError,StopIteration,OSError,AssertionError,TypeError) as error:
            report.setdefault('errors',{})[s['name']]=repr(error)
    out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
