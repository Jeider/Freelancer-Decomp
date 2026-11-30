"""Pin the UV/12 review and inspect actual hull cross sections and native atlases."""
import json,shutil
from pathlib import Path
import numpy as np
import bw_elite_b04_uv_11 as prev
b=prev.b;f=prev.f
OUT=prev.OUT.parent/'b04_uv_12'
REF=prev.OUT.parents[1]/'references/uv_12_user_review'

def main():
    assert shutil.disk_usage(b.ROOT).free>2*1024**3
    OUT.mkdir(exist_ok=True);REF.mkdir(parents=True,exist_ok=True)
    images=['3Y7g6z','VBoNRd','mTYwtV','R3w0Ws','AM1Fbm','tr8Ulz','3ko08u','4jpbaF','E9Ivrc','pUwxfX','7bEqkD','36Dhpx']
    refs=[]
    for i,n in enumerate(images,1):
        src=Path('C:/Users/Freel/AppData/Local/Temp')/('codex-clipboard-'+n+'.png');dest=REF/f'image_{i:02d}.png'
        if not dest.exists():shutil.copyfile(src,dest)
        refs.append(dict(path=str(dest),sha256=f.digest(dest)))
    b.dump(REF/'manifest.json',refs)
    data=json.loads((prev.OUT/'geometry.json').read_text(encoding='utf8'))
    report=[]
    for o in data['objects']:
        if not any(k in o['name'] for k in ('Octagonal_upper','Compact_lower_gondola','Upper_Native','Lower_Native')):continue
        p=np.unique(np.round(np.concatenate([np.array(g['corners']).reshape(-1,8)[:,:3] for g in o['groups']]),7),axis=0)
        z=sorted(set(p[:,2]));rings=[]
        for at in z:
            q=p[abs(p[:,2]-at)<1e-7]
            if len(q)>4:rings.append(dict(z=at,lo=q.min(0),hi=q.max(0),points=q))
        report.append(dict(name=o['name'],lo=p.min(0),hi=p.max(0),rings=rings))
        print(o['name'])
        for r in rings:
            if r['z']>4.9 or 'gondola' in o['name'] or 'Lower_Native' in o['name']:
                print(round(r['z'],4),np.round(r['lo'],3),np.round(r['hi'],3))
    b.dump(OUT/'source_sections.json',report)

if __name__=='__main__':main()
