"""Standalone comparison built from the two animated CMP files and the actual nozzle sections."""
import numpy as np
import json
from li_pir_elite_ingame_02 import OUT,SHIP,MODEL,ENGINES,read,sha,wire_poses,span


def view(state,angle,paint):
    eye=np.array(angle,dtype=float)
    eye/=np.linalg.norm(eye)
    right=np.cross([0,1,0],eye) if eye[1]<.999 else np.array([1.,0.,0.])
    right/=np.linalg.norm(right)
    down=np.cross(right,eye)
    basis=np.column_stack([right,down])
    paths=[]
    for part,segments in state.items():
        xy=(segments-[0,0,1.54])@basis*22+[258,224]
        assert (xy>0).all() and (xy<[516,448]).all()
        d=''.join('M%.2f %.2fL%.2f %.2f'%tuple(edge.ravel()) for edge in xy)
        colour=paint if 'wing' in part.lower() else '#adc3d6'
        paths.append(f'<path stroke="{colour}" d="{d}"/>')
    return ''.join(paths)


def wire(state,title,paint):
    views=[]
    for i,angle in enumerate([(0,1,0),(-1,.8,.58),(-1,0,0)]):
        hidden='' if i==0 else ' hidden'
        views.append(f'<div data-id="{i}"{hidden}><h2>{title}<b style="color:{paint}">'
                     +f'{span(state):.2f}'.replace('.',',')+' м</b></h2>'
                     +'<svg viewBox="0 0 516 448" stroke-width="1.45" stroke-linecap="round">'
                     +view(state,angle,paint)+'</svg></div>')
    return '<article>'+''.join(views)+'</article>'


def exhaust(data,check,part,key,title):
    # Cut the actual engine through its centreline, keeping the recessed grille.
    rows=[(m,np.asarray(t)[:,:3]) for o in data['ship'][0] if o['part']==part
          for m,t in o['faces'] if 'drive' in o['label']]
    _,y,z=check['changed'][key]['world']
    def point(p):
        return 273+148*(p[2]-z),145-148*(p[1]-y)
    edges=set()
    for m,t in rows:
        pts=[]
        for a,b in zip(t,np.roll(t,-1,axis=0)):
            if (a[0]<0)!=(b[0]<0):
                p=a+(b-a)*(-a[0]/(b[0]-a[0]))
                pts.append(tuple(round(v,3) for v in point(p)))
        if len(pts)==2 and pts[0]!=pts[1]:
            edges.add((m=='engine_grill01',*sorted(pts)))
    elements=[]
    for grille,a,b in sorted(edges):
        color='#ecf4ff' if grille else '#819fb7'
        elements.append(f'<path stroke="{color}" d="M{a[0]} {a[1]}L{b[0]} {b[1]}"/>')
    old=read(OUT/'manifest.json')['exhaust'][key]
    x0,y0=point(old['previous'])
    gap=round(1000*old['old_gap'])
    return f'''<article><h2>{title} · {key}<b>{gap} → 5 мм</b></h2>
<svg viewBox="0 0 516 290" stroke-width="2">
<path stroke="#334559" stroke-dasharray="6 6" d="M0 145H516"/>
{''.join(elements)}
<circle cx="{x0}" cy="{y0}" r="6" stroke="#fdad78" fill="#121e2c"/>
<circle cx="273" cy="145" r="6" fill="#60edcd" stroke="#121e2c"/>
</svg></article>'''


def build():
    report=read(OUT/'manifest.json')
    # The HUD caches a single transform per part. Keep only the two static
    # comparisons so the page can be rebuilt after package cleanup.
    path=OUT/'wire_comparison.json'
    if not path.exists():
        assert sha(SHIP)==report['source_cmp'] and sha(MODEL)==report['animated']['sha256']
        snapshots={sha(p):{k:v.tolist() for k,v in wire_poses(p)[0].items()} for p in (SHIP,MODEL)}
        path.write_text(json.dumps(snapshots)+'\n','utf8')
    snapshots=read(path)
    before={k:np.array(v) for k,v in snapshots[report['source_cmp']].items()}
    after={k:np.array(v) for k,v in snapshots[report['animated']['sha256']].items()}
    data=read(OUT/'levels.json')
    check=read(OUT/'verified.json')
    html="""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LI_PIR_ELITE · Крылья и сопла</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#09121e;color:#eff6fc;font:15px/1.5 system-ui,sans-serif}
main{width:min(96vw,1070px);margin:24px auto 44px}header,nav,h2{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
h1{font-size:23px;margin:0}h2{font-size:15px;margin:0;padding:16px 18px 0;font-weight:550}
p{color:#9cb6cf;margin:6px 0 12px}nav{justify-content:flex-start;gap:5px}
button{color:#b4cbe0;font:inherit;font-size:14px;background:#192739;padding:7px 12px;border:0;border-radius:6px;cursor:pointer}
button[aria-pressed=true]{color:#09121e;background:#b9daef}button:hover{outline:1px solid #60edcd}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:12px 0 22px}
article{background:#101d2c;border:1px solid #273c50;border-radius:10px;overflow:hidden}
svg{display:block;width:100%;fill:none}b{color:#60edcd;font-variant-numeric:tabular-nums}
@media(max-width:720px){section{grid-template-columns:1fr}h2{padding:10px 12px 0}main{margin-top:14px}}
</style><main><header><h1>LI_PIR_ELITE · Вайрфрейм</h1>
<nav id="angles"><button aria-pressed="true">Сверху</button><button>Под углом</button><button>Сбоку</button></nav>
</header><p>Две фиксированные схемы в одном масштабе. Кнопки меняют только ракурс.</p>
<section>"""
    html+=wire(before,'Прежний CMP · исходная поза','#fdad78')+wire(after,'Новый CMP · полный размах','#60edcd')
    html+='''</section><h1>Выхлоп · разрез по оси</h1>
<p>Белая линия показывает решётку. <span style="color:#fdad78">○ Прежняя точка</span> &nbsp;
<span style="color:#60edcd">● Новая точка</span></p><section>'''
    html+=exhaust(data,check,ENGINES[0],'HpEngine01','Верхнее сопло')
    html+=exhaust(data,check,ENGINES[1],'HpEngine02','Нижнее сопло')
    html+='''</section><p>Данные из CMP · 190 рёбер · Разрезы LOD 0 · Без имитации игрового эффекта</p></main>
<script>
const buttons=document.querySelectorAll('nav button')
buttons.forEach((button,i)=>button.onclick=()=>{
  buttons.forEach(b=>b.setAttribute('aria-pressed',b===button))
  for(const frame of document.querySelectorAll('[data-id]')) frame.hidden=frame.dataset.id!==String(i)
})
</script></html>'''
    (OUT/'index.html').write_text(html,'utf8')


if __name__=='__main__':
    build()
