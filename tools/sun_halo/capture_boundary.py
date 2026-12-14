"""Bounded read-only solar diagnosis through matching local PDBs.

Entry: inspect_asteroids.py --pid PID --sun [--output PATH].
Never suspends, calls into, injects into, writes or launches the game.
"""
import datetime,hashlib,json,struct
from pathlib import Path

def capture(a,modules):
 d,h,base=a['d'],a['handle'],a['base']
 read,u32,fields,info,member,nested=[a[k] for k in ('read','u32','fields','info','member','nested')]
 def decode(t,p,depth=0):
  size=info(t,2,a['C'].c_ulonglong) or 0;tag=info(t,0)
  if not size or size>8192:return {'type':a['name'](t),'bytes':size}
  if tag==17:return decode(info(t,4),p,depth)
  if tag==14:return hex(u32(p))
  if tag==15:
   et=info(t,4);es=info(et,2,a['C'].c_ulonglong) or 1
   if size//es>512:return {'bytes':size}
   return [decode(et,p+i*es,depth+1) for i in range(size//es)]
  if tag==11:
   if depth>3:return {'type':a['name'](t),'bytes':size}
   return {k:decode(f['type'],p+f['offset'],depth+1) for k,f in fields(t).items() if f['size'] and f['size']<=8192}
  raw=read(p,size)
  if info(t,5)==8 and size in (4,8):return struct.unpack('<f' if size==4 else '<d',raw)[0]
  return int.from_bytes(raw,'little') if size<=8 else raw.hex()
 def enum(mask):
  a['symbols'].clear();assert d.SymEnumSymbols(h,base,('*'+mask+'*').encode(),a['visit'],None)
  return list(a['symbols'])
 def find(key):
  result=[s for s in enum(key) if s['name']==key or s['name'].endswith('::'+key)]
  assert len(result)==1,(key,result)
  return result[0]
 def value(key):
  s=find(key);return decode(s['type'],s['address'])
 def bounded(key,count):
  s=find(key);et=info(s['type'],4);es=info(et,2,a['C'].c_ulonglong)
  assert es and 0<=count<=16 and count*es<=s['size']
  return [decode(et,s['address']+i*es) for i in range(count)]
 out=a['args'].output or a['ROOT']/'out/graphics_settings/sun_halo/boundary_capture/runtime.json'
 out=out.resolve();assert out.is_relative_to(a['ROOT']/'out/graphics_settings/sun_halo')
 out.parent.mkdir(parents=True,exist_ok=True)
 report={'pid':a['args'].pid,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'scope':'Non-atomic bounded reads, no suspension or process writes','modules':{}}
 for key in ('freelancer.exe','rp9.dll','common.dll','server.dll'):
  if key not in modules:continue
  addr,path=modules[key];disk=Path(path).read_bytes();pe=int.from_bytes(disk[0x3c:0x40],'little')
  memory_pe=u32(addr+0x3c);loaded_stamp=u32(addr+memory_pe+8);disk_stamp=int.from_bytes(disk[pe+8:pe+12],'little')
  report['modules'][key]={'path':path,'sha256':hashlib.sha256(disk).hexdigest(),
   'base':hex(addr),'loaded_timestamp':loaded_stamp,'disk_timestamp':disk_stamp,'timestamp_matches':loaded_stamp==disk_stamp}
 def attempt(key,fn):
  try:report[key]=fn()
  except (AssertionError,KeyError,OSError,ValueError) as e:report[key]={'error':str(e)}
  out.write_text(json.dumps(report,indent=2))
 for key in ('G_FieldController','G_FieldEnclosure','G_FieldFogOpacity','G_DrawCtxZFar','GFrameLightingCount','GEntryCount','GbProgramFailed',
             'G_StarBillboardEnabled','G_SunEffectQuality','GFrameCamPos','GSolarOpticalImmersion',
             'GRaymarchConstants','GCompositeConstants','GFarSphereCount','GStarGlowCount'):
  attempt(key,lambda key=key:value(key))
 attempt('volume_entries',lambda:bounded('GEntries',int(report['GFrameLightingCount'])))
 attempt('far_spheres',lambda:bounded('GFarSpheres',int(report['GFarSphereCount'])))
 attempt('star_notes',lambda:bounded('GStarGlows',int(report['GStarGlowCount'])))
 def controller():
  s=find('G_FieldController');p=u32(s['address'])
  if not p:return None
  result=decode(info(s['type'],4),p)
  result['immersion_294']=struct.unpack('<f',read(p+0x294,4))[0]
  return result
 attempt('controller',controller)
 def suns():
  s=find('G_StarSphereListOwner');t,p=member(s['type'],s['address'],'List')
  ht,hp=member(t,p,'Sentinel');head=u32(hp);nt=info(ht,4);nf=fields(nt)
  count=u32(member(t,p,'Count')[1]);assert count<=16
  node=u32(head+nf['Next']['offset']);rows=[]
  for _ in range(count):
   assert node!=head;st,sp=member(nt,node,'Sphere');sun=u32(sp);st=info(st,4)
   row={'address':hex(sun),'sphere':decode(st,sun)}
   for key in ('StarCenter','StarGlow'):
    dt,dp=member(st,sun,key);obj=u32(dp);dt=info(dt,4)
    row[key]=decode(dt,obj) if obj else None
    if obj:
     df=fields(dt);row[key]['shape_name']=read(obj+df['ShapeName']['offset'],32).split(b'\0')[0].decode(errors='replace')
   rows.append(row);node=u32(node+nf['Next']['offset'])
  assert node==head and u32(hp)==head
  return rows
 attempt('suns',suns)
 def states():
  s=find('GSolarNebulaStates');t,p=member(s['type'],s['address'],'_List');t,p=nested(t,p,'_Mypair','_Myval2')
  while '_Myhead' not in fields(t):t,p=member(t,p,'_Myval2')
  ht,hp=member(t,p,'_Myhead');head=u32(hp);nt=info(ht,4);nf=fields(nt)
  count=u32(member(t,p,'_Mysize')[1]);assert count<=16;node=u32(head+nf['_Next']['offset']);rows=[]
  for _ in range(count):
   assert node!=head;vt,vp=member(nt,node,'_Myval');rows.append(decode(vt,vp));node=u32(node+nf['_Next']['offset'])
  assert node==head and u32(hp)==head;return rows
 attempt('solar_states',states)
 print(json.dumps({k:v for k,v in report.items() if k not in ('controller','volume_entries','GRaymarchConstants','GCompositeConstants')},indent=2))
 print('Capture:',out)
