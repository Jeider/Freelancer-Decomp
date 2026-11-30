"""Read-only room/FPS snapshot via the installed PDB. No GPU work or process writes."""
import collections
import datetime
import json
import struct
import time


def capture(a, modules):
    C,W,d,h=(a[k] for k in ('C','W','d','handle'))
    read,u32=a['read'],a['u32']
    def load(key):
        address,path=modules[key]
        disk=open(path,'rb').read()
        pe=struct.unpack_from('<I',disk,0x3c)[0]
        assert u32(address+u32(address+0x3c)+8)==struct.unpack_from('<I',disk,pe+8)[0], 'Loaded binary differs from disk'
        if a['base']==address:
            return
        a['base']=d.SymLoadModuleExW(h,None,path,None,address,0,None,0)
        assert a['base']
    def find(pattern,optional=False):
        a['symbols'].clear()
        assert d.SymEnumSymbols(h,a['base'],pattern.encode(),a['visit'],None)
        rows=list(a['symbols'])
        if optional and not rows:return None
        assert len(rows)==1,(pattern,rows)
        return rows[0]
    def scalar_at(p,size,real=False):
        raw=read(p,size)
        return struct.unpack('<d' if size==8 else '<f',raw)[0] if real else int.from_bytes(raw,'little')
    load('freelancer.exe')
    names=('G_FrameCount','G_AvgFrameTime','G_FrameDtRaw','GEntryCount','G_FieldEnclosure')
    client={key:s for key in names if (s:=find('*'+key,optional=True))}
    assert 'G_FrameCount' in client
    completed=find('*G_CompletedMilliseconds',optional=True)
    objects=find('*G_RoomObjects',optional=True)
    room_objects=[]
    if objects:
        t,p=a['nested'](objects['type'],objects['address'],'_Mypair','_Myval2')
        fs=a['fields'](t)
        while '_Myhead' not in fs:
            t,p=a['member'](t,p,'_Myval2');fs=a['fields'](t)
        head=u32(p+fs['_Myhead']['offset']);count=u32(p+fs['_Mysize']['offset'])
        assert count<2048
        nt=a['info'](fs['_Myhead']['type'],4);nf=a['fields'](nt)
        ot=a['info'](nf['_Myval']['type'],4);of=a['fields'](ot)
        node=u32(head+nf['_Next']['offset'])
        for _ in range(count):
            if node==head:break
            obj=u32(node+nf['_Myval']['offset'])
            room_objects.append({'object':hex(obj),'vtable':hex(u32(obj)),**{
                k:scalar_at(obj+of[k]['offset'],of[k]['size']) for k in
                ('Owner','bNoUpdate','bVisible','bLit','bFog','Layer','RenderMode') if k in of}})
            node=u32(node+nf['_Next']['offset'])
    load('dalib.dll');pipeline=u32(find('*DALib::Pipeline')['address'])
    load('rp9.dll')
    raw=C.create_string_buffer(C.sizeof(a['Symbol'])+2048)
    symbol=C.cast(raw,C.POINTER(a['Symbol']));symbol.contents.SizeOfStruct=C.sizeof(a['Symbol']);symbol.contents.MaxNameLen=2048
    d.SymGetTypeFromName.argtypes=[W.HANDLE,C.c_ulonglong,C.c_char_p,C.POINTER(a['Symbol'])]
    assert d.SymGetTypeFromName(h,a['base'],b'FDirectX9',symbol)
    et,ep=a['member'](symbol.contents.TypeIndex,pipeline,'Ex_')
    ex=u32(ep);et=a['info'](et,4);ef=a['fields'](et)
    a['symbols'].clear();assert d.SymEnumSymbols(h,a['base'],b'*Cache*',a['visit'],None)
    caches=[s for s in a['symbols'] if a['name'](s['type'])=='FRp9DeviceCallCache']
    if not caches:
        d.SymSearch.argtypes=[W.HANDLE,C.c_ulonglong,W.DWORD,W.DWORD,C.c_char_p,C.c_ulonglong,C.c_void_p,C.c_void_p,W.DWORD]
        d.SymSearch.restype=W.BOOL
        a['symbols'].clear();assert d.SymSearch(h,a['base'],0,0,b'*Cache*',0,a['visit'],None,8)
        caches=[s for s in a['symbols'] if a['name'](s['type'])=='FRp9DeviceCallCache']
    if not caches:
        rows=[]
        @a['Callback']
        def all_symbols(pointer,size,context):
            s=pointer.contents
            rows.append({'name':C.string_at(C.addressof(s)+a['Symbol'].Name.offset,s.NameLen).decode(errors='replace'),
                         'type':s.TypeIndex,'address':s.Address,'tag':s.Tag,'size':s.Size})
            return True
        assert d.SymEnumSymbols(h,a['base'],b'*Cache*',all_symbols,None)
        caches=[s for s in rows if s['name'].endswith("::`2'::Cache") and 'Rp9DeviceCalls' in s['name']]
        if caches:
            assert d.SymGetTypeFromName(h,a['base'],b'FRp9DeviceCallCache',symbol)
            caches[0]['type']=symbol.contents.TypeIndex
    cache=caches[0] if caches else None;cf=a['fields'](cache['type']) if cache else {}
    profile=find('*G_RoomCpuProfile',optional=True)
    cpu_frames={}
    if profile:
        pf=a['fields'](profile['type']);sample_type=a['info'](pf['Completed']['type'],4)
        sample_size=a['info'](sample_type,2,C.c_ulonglong);sf=a['fields'](sample_type)
        sections=('Frame','Draw','State','MaterialSelect','MaterialBind','ShadowBegin','ShadowBind','ShadowEnd','Contact','DeviceDraw','IndexUpload')
        assert pf['Completed']['size']==len(sections)*sample_size
    map_sizes={}
    for label in ('G_LightRecords','G_SurfaceActiveLights','GRoomFinishRules'):
        s=find('*'+label,optional=True)
        if not s:continue
        t,p=a['nested'](s['type'],s['address'],'_Mypair','_Myval2');fs=a['fields'](t)
        while '_Mysize' not in fs and '_Myfirst' not in fs:
            t,p=a['member'](t,p,'_Myval2');fs=a['fields'](t)
        if '_Mysize' in fs:map_sizes[label]=u32(p+fs['_Mysize']['offset'])
        else:
            st=a['info'](fs['_Myfirst']['type'],4);size=a['info'](st,2,C.c_ulonglong)
            map_sizes[label]=(u32(p+fs['_Mylast']['offset'])-u32(p+fs['_Myfirst']['offset']))//size
    ck=('Submitted','Skipped','ConstantVectors','MainDraws','ShadowDraws','MainPrimitives','ShadowPrimitives','InstancedDraws','Instances')
    cstart=cf[ck[0]]['offset'] if cache else 0;cend=cf[ck[-1]]['offset']+cf[ck[-1]]['size'] if cache else 0
    def field(key):
        f=ef[key];return scalar_at(ex+f['offset'],f['size'],a['info'](f['type'],5)==8)
    def string(key):
        t,p=a['member'](et,ex,key);t,p=a['nested'](t,p,'_Mypair','_Myval2')
        fields=a['fields'](t)
        while '_Mysize' not in fields:
            t,p=a['member'](t,p,'_Myval2');fields=a['fields'](t)
        size=u32(p+fields['_Mysize']['offset']);capacity=u32(p+fields['_Myres']['offset'])
        assert size<=256 and capacity<=4096
        buffer=p+fields['_Bx']['offset']
        return read(buffer if capacity<16 else u32(buffer),size).decode(errors='replace') if size else ''
    keys=('RoomFrame','RoomTextureLoads','RoomShadowDraws','bRoomFrame','bRoomShadowDrawing',
          'bRoomFailed','bRoomShadowFailed','bRoomAoFailed','bRoomEnabled','bRoomBar',
          'BackBufferWidth','BackBufferHeight','bRenderStats','bShadowFrameValid')
    report={'pid':a['args'].pid,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'scope':'Bounded non-atomic read-only sample; flags are not GPU time attribution',
            'room_base':string('RoomBase'),'room_detail':string('RoomDetail'),
            'room_objects':room_objects,'container_sizes':map_sizes,'samples':[],'cache_peaks':dict.fromkeys(ck,0)}
    start=time.monotonic()
    for _ in range(2000):
        row={'time':time.monotonic()-start}
        for key,s in client.items():
            row[key]=scalar_at(s['address'],s['size'],key in ('G_AvgFrameTime','G_FrameDtRaw'))
        row.update({key:field(key) for key in keys if key in ef})
        raw=read(cache['address']+cstart,cend-cstart) if cache else b''
        counters={k:int.from_bytes(raw[cf[k]['offset']-cstart:cf[k]['offset']-cstart+cf[k]['size']],'little') if cache else 0 for k in ck}
        report['cache_peaks']={k:max(v,counters[k]) for k,v in report['cache_peaks'].items()}
        row['calls']=counters
        if profile:
            pbytes=read(profile['address'],profile['size'])
            def pv(k):f=pf[k];return int.from_bytes(pbytes[f['offset']:f['offset']+f['size']],'little')
            frame=pv('Frames');freq=pv('Frequency')
            if frame and freq and frame not in cpu_frames:
                values={}
                for i,key in enumerate(sections):
                    off=pf['Completed']['offset']+i*sample_size
                    def sv(k):f=sf[k];return int.from_bytes(pbytes[off+f['offset']:off+f['offset']+f['size']],'little')
                    values[key]={'ms':sv('Ticks')*1000/freq,'calls':sv('Calls')}
                cpu_frames[frame]=values
        if completed:
            raw=read(completed['address'],completed['size']);row['client_ms']=struct.unpack('<'+'d'*(len(raw)//8),raw)
        report['samples'].append(row);time.sleep(.001)
    first,last=report['samples'][0],report['samples'][-1]
    report['frame_counter_fps']=(last['G_FrameCount']-first['G_FrameCount'])/(last['time']-first['time'])
    report['room_frames_advanced']=last['RoomFrame']-first['RoomFrame']
    report['texture_loads_during_sample']=last['RoomTextureLoads']-first['RoomTextureLoads']
    report['flags']={key:dict(collections.Counter(row[key] for row in report['samples'])) for key in keys if key.startswith('b') and key in ef}
    if cpu_frames:
        report['cpu_frame_count']=len(cpu_frames)
        report['cpu_average']={key:{metric:sum(row[key][metric] for row in cpu_frames.values())/len(cpu_frames) for metric in ('ms','calls')} for key in sections}
        report['cpu_frames']=cpu_frames
    out=a['args'].output or a['ROOT']/'out/base_interiors/performance/runtime.json'
    out=out.resolve();assert out.is_relative_to(a['ROOT']/'out/base_interiors')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2))
    print(json.dumps({key:value for key,value in report.items() if key not in ('samples','room_objects','cpu_frames')},indent=2))
    print('Last sample:',json.dumps(last))
