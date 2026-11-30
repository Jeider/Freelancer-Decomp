"""Bounded live planet diagnostics: read-only, non-atomic, no game pause or calls."""
import collections,datetime,json,struct,time

def capture(a,modules):
 C,W,d,h=(a[k] for k in ('C','W','d','handle'))
 def load(key):
  address,path=modules[key];a['base']=d.SymLoadModuleExW(h,None,path,None,address,0,None,0);assert a['base']
 def symbols(pattern):
  a['symbols'].clear();assert d.SymEnumSymbols(h,a['base'],pattern.encode(),a['visit'],None);return list(a['symbols'])
 def find(pattern):
  result=symbols(pattern);assert len(result)==1,result;return result[0]
 def at(typ,address,key):return a['member'](typ,address,key)
 def data(typ,address,key):
  t,p=at(typ,address,key);size=a['info'](t,2,C.c_ulonglong);assert size<=65536;return a['read'](p,size)
 def integer(typ,address,key):return int.from_bytes(data(typ,address,key),'little')
 def floats(typ,address,key):
  b=data(typ,address,key);return struct.unpack('<'+'f'*(len(b)//4),b)
 report={'pid':a['args'].pid,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
  'scope':'bounded read-only non-atomic sampling; no pause, writes, injection or game launch'}
 app=find('*G_SpaceApp');t,p=at(app['type'],app['address'],'Turret')
 report['turret_tether']=floats(t,p,'Tether');report['turret_address']=hex(p)
 report['active_camera']=hex(integer(app['type'],app['address'],'ActiveCamera'))
 camera=int(report['active_camera'],16)
 report['camera']={k:floats(t,camera,k) for k in ('World','ZNear','ZFar','XScale','YScale','ScreenCenterX','ScreenCenterY') if k in a['fields'](t)}
 buckets=find('*G_Buckets');bt=a['info'](buckets['type'],4);bs=a['info'](bt,2,C.c_ulonglong)
 report['buckets']=[]
 for i in range(5):
  t,p=at(bt,buckets['address']+i*bs,'Nodes');t,p=a['nested'](t,p,'_Mypair','_Myval2')
  while '_Myfirst' not in a['fields'](t):t,p=at(t,p,'_Myval2')
  begin=integer(t,p,'_Myfirst');end=integer(t,p,'_Mylast');assert 0<=end-begin<=4096
  it=a['info'](a['info'](at(t,p,'_Myfirst')[0],4),4);itf=a['fields'](it)
  nodes=struct.unpack('<'+'I'*((end-begin)//4),a['read'](begin,end-begin)) if end>begin else ()
  row=[]
  for np in nodes:
   size=a['info'](it,2,C.c_ulonglong);nb=a['read'](np,size)
   if 'DistSq' in itf:
    f=itf['DistSq'];dist=struct.unpack('<f',nb[f['offset']:f['offset']+4])[0]
    if dist>1.e8:row.append({'node':hex(np),'distance':dist**.5,'raw':nb.hex()})
  report['buckets'].append({'index':i,'count':len(nodes),'far_nodes':row})
 load('dalib.dll');pipeline=a['u32'](find('*DALib::Pipeline')['address']);load('rp9.dll')
 raw=C.create_string_buffer(C.sizeof(a['Symbol'])+2048);sym=C.cast(raw,C.POINTER(a['Symbol']))
 sym.contents.SizeOfStruct=C.sizeof(a['Symbol']);sym.contents.MaxNameLen=2048
 d.SymGetTypeFromName.argtypes=[W.HANDLE,C.c_ulonglong,C.c_char_p,C.POINTER(a['Symbol'])]
 assert d.SymGetTypeFromName(h,a['base'],b'FDirectX9',sym)
 pt=sym.contents.TypeIndex;et,ep=at(pt,pipeline,'Ex_');ex=a['u32'](ep);et=a['info'](et,4)
 ef=a['fields'](et)
 # Snapshot complete queued shells, retaining their own projection/viewport.
 vt,vp=a['nested'](*at(et,ex,'AtmosphereDraws'),'_Mypair','_Myval2')
 while '_Myfirst' not in a['fields'](vt):vt,vp=at(vt,vp,'_Myval2')
 vf=a['fields'](vt);draw_type=a['info'](vf['_Myfirst']['type'],4)
 draw_size=a['info'](draw_type,2,C.c_ulonglong);df=a['fields'](draw_type)
 vsize=a['info'](vt,2,C.c_ulonglong)
 transforms_type,transforms_at=at(pt,pipeline,'Transforms_')
 transforms_size=a['info'](transforms_type,2,C.c_ulonglong)
 tf=a['fields'](transforms_type)
 atmosphere_samples=[];surface_samples=[]
 rt,rp=at(pt,pipeline,'RenderStates_');rt,rp=at(rt,rp,'Entries');entry_type=a['info'](rt,4)
 entry_size=a['info'](entry_type,2,C.c_ulonglong);entry_fields=a['fields'](entry_type)
 st,sp=at(pt,pipeline,'StreamCache_');stream_fields=a['fields'](st)
 # Resolve the actual device-call mirror, rather than calling D3D on the game thread.
 caches=[s for s in symbols('*Cache*') if a['name'](s['type'])=='FRp9DeviceCallCache'];report['cache_symbols']=[s['name'] for s in caches]
 cache=next((s for s in caches if a['name'](s['type'])=='FRp9DeviceCallCache'),None)
 wanted=('bPlanetActive','bPlanetRequested','bAtmosphereActive','bAtmosphereCollecting','bInPass',
         'PlanetSunHalos','PlanetSunHaloTextures','PlanetPs','AtmospherePs','AtmosphereCompositePs')
 start=min(ef[k]['offset'] for k in wanted);end=max(ef[k]['offset']+ef[k]['size'] for k in wanted)
 assert end-start<65536
 counts=collections.Counter();examples={};active_counts=collections.Counter();deadline=time.monotonic()+5;total=0
 while time.monotonic()<deadline:
  if len(atmosphere_samples)<80:
   v=a['read'](vp,vsize)
   def ptr(key):f=vf[key];return int.from_bytes(v[f['offset']:f['offset']+4],'little')
   first,last=ptr('_Myfirst'),ptr('_Mylast')
   if first and 0<last-first<=32*draw_size and (last-first)%draw_size==0:
    try:
     raw=a['read'](first,last-first)
     if a['read'](vp,vsize)==v:
      shells=[]
      for off in range(0,len(raw),draw_size):
       row={}
       for key in ('Pixel','Projection','InverseProjection'):
        f=df[key];row[key]=struct.unpack('<'+'f'*(f['size']//4),raw[off+f['offset']:off+f['offset']+f['size']])
       f=df['Viewport'];row['Viewport']=struct.unpack('<4I2f',raw[off+f['offset']:off+f['offset']+24])
       shells.append(row)
      atmosphere_samples.append(shells)
    except OSError:pass
  b=a['read'](ex+start,end-start);total+=1
  def field(k):f=ef[k];return b[f['offset']-start:f['offset']-start+f['size']]
  active=bool(int.from_bytes(field('bPlanetActive'),'little'))
  if active and len(surface_samples)<80:
   raw=a['read'](transforms_at,transforms_size)
   surface_samples.append({key:struct.unpack('<16f',raw[f['offset']:f['offset']+64]) for key,f in tf.items() if key in ('World','View','Projection')})
  active_counts[(active,bool(int.from_bytes(field('bPlanetRequested'),'little')))]+=1
  weights=struct.unpack('<28f',field('PlanetSunHalos'))
  requested=bool(int.from_bytes(field('bPlanetRequested'),'little'))
  # Read render-state entries in one bounded call before doing Python/PDB work.
  render_snapshot=a['read'](rp,entry_size*172) if active or requested else None
  verify=a['read'](ex+start,end-start) if active or requested else None
  if active or requested or any(weights[24:27]):
   row={k:int.from_bytes(field(k),'little') for k in wanted if ef[k]['size']<=4}
   row['halos']=weights;row['halo_textures']=list(struct.unpack('<3I',field('PlanetSunHaloTextures')))
   if active or requested:
    row['logical_render']={}
    for key in (7,14,15,19,20,27,28,34,35,36,37,38,168,171):
     eb=render_snapshot[key*entry_size:(key+1)*entry_size]
     row['logical_render'][str(key)]={n:int.from_bytes(eb[f['offset']:f['offset']+f['size']],'little') for n,f in entry_fields.items()}
    row['stable_planet_scope']=all(field(k)==verify[ef[k]['offset']-start:ef[k]['offset']-start+ef[k]['size']] for k in ('bPlanetActive','bPlanetRequested','PlanetPs'))
   if cache:
    ct,cp=cache['type'],cache['address'];cf=a['fields'](ct)
    cb=a['read'](cp,min(a['info'](ct,2,C.c_ulonglong),65536))
    def cv(k):f=cf[k];return cb[f['offset']:f['offset']+f['size']]
    render=struct.unpack('<256I',cv('Render'));row['device_render']={str(k):render[k] for k in (7,14,15,19,20,27,168,171)}
    row['device_ps']=int.from_bytes(cv('Ps'),'little')
    pc=struct.unpack('<896f',cv('Pc'));row['device_halos']=pc[240:268];row['planet_centre']=pc[60:64]
   key=json.dumps(row,sort_keys=True);counts[key]+=1
   if len(examples)<120 or key in examples or active or requested:examples[key]=row
  time.sleep(.0005)
 report['samples']=total;report['active_counts']={str(k):n for k,n in active_counts.items()};report['draws']=[dict(examples[k],count=n) for k,n in counts.most_common() if k in examples]
 report['atmosphere_samples']=atmosphere_samples;report['surface_samples']=surface_samples
 out=a['args'].output.resolve();assert out.is_relative_to(a['ROOT']/'out/graphics_settings/sun_halo')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2))
 print(json.dumps({'output':str(out),'samples':total,'states':len(counts),'cache':report['cache_symbols'],
  'turret_tether':report['turret_tether'],'active_camera':report['active_camera'],'turret_address':report['turret_address']}))
