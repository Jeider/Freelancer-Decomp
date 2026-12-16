"""Compare both decoded wires against LF47/09 LOD0 at the same projection and scale."""
import json
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, distance_transform_edt
from li_freighter_lf47_09_wire import (OUT, TARGET, RELEASE, MODEL, audit, mesh, pose,
    decode, place, view, read, sha)
from li_freighter_lf47_07_verify import world
from li_freighter_lf47_09 import SHIP, CAP

VIEWS = [
    ('profile','Борт',[-1,0,0],'flight'), ('approach','Спереди под углом',[-1,.5,-.63],'flight'),
    ('tail','От кормы',[1,.68,.78],'flight'), ('stern','Корма',[0,0,1],'flight'),
    ('belly','Днище',[-.69,-1,-.38],'flight'), ('roof','Люк открыт',[-.44,1,.21],'open'),
    ('dock','В доке',[-1,.26,.12],'dock')]


def generate():
    prior = read(RELEASE/'manifest.json')['animated']
    report = read(OUT/'manifest.json')
    assert sha(MODEL)==report['source_sha256'] and sha(TARGET)==report['sha256']
    old = mesh.read_tree(MODEL.read_bytes())[1]
    new = mesh.read_tree(TARGET.read_bytes())[1]
    a = decode(old,prior['resources'])
    b = decode(new,report['resources'])
    mats = {**audit.material_table([CAP]),**audit.material_table([SHIP])}
    folder = OUT/'views'
    folder.mkdir(exist_ok=True)
    views = []
    checks = {}
    for key,label,axis,state in VIEWS:
        matrices = pose(new,state!='dock',state=='open')
        groups = world(new,report,0,matrices)
        projection = view(axis)
        xyz = np.concatenate([g['corners'][:,:,:3].reshape(-1,3) for g in groups])
        xy = xyz @ projection
        lo,hi = xy.min(0),xy.max(0)
        center = projection @ ((lo+hi)/2)
        width,height = 1460,670
        scale = min((width-104)/(hi-lo)[0],(height-74)/(hi-lo)[1])
        sides = []
        for g in groups:
            tri = g['corners']
            normal = np.cross(tri[:,1,:3]-tri[:,0,:3],tri[:,2,:3]-tri[:,0,:3])
            facing = normal @ axis > 0
            if facing.any():
                sides.append(dict(g,corners=tri[facing]))
        model = audit.render(sides,mats,center,width*.46/scale,axis,size=width,mode='texture')
        top = (width-height)//2
        model = model.crop((0,top,width,top+height))
        model.save(folder/(key+'-model.png'))
        rgb = np.asarray(model)
        mask = (rgb != rgb[0,0]).any(axis=2)
        border = mask & ~binary_erosion(mask)
        checks[key] = {}
        for kind,parts in [('old',a),('new',b)]:
            canvas = Image.new('RGBA',(width*3,height*3))
            draw = ImageDraw.Draw(canvas)
            for edges in place(parts,matrices).values():
                planar = ((edges-center) @ projection * scale + [width/2,height/2])*3
                for segment in planar:
                    draw.line(segment.flatten().tolist(),fill='#92e5ff',width=5)
            canvas = canvas.resize((width,height),Image.Resampling.LANCZOS)
            canvas.save(folder/(key+'-'+kind+'.png'))
            distance = distance_transform_edt(np.asarray(canvas)[:,:,3]<100)[border]
            checks[key][kind] = dict(mean_px=round(float(distance.mean()),2),
                                     p95_px=round(float(np.percentile(distance,95)),2),
                                     within_5px=round(float((distance<=5).mean())*100,1))
        views.append([key,label])
        print(key,flush=True)
    (OUT/'projection_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
    html = PAGE.replace('VIEW_LIST',json.dumps(views,ensure_ascii=False))
    (OUT/'index.html').write_text(html,encoding='utf8')


PAGE = """<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Дикси · сравнение контуров</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0d121a;color:#ecf5fd;font:16px/1.5 "Segoe UI",sans-serif}
main{width:min(1460px,96%);margin:0 auto;padding:24px 0}header,nav,footer,.mix{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
header,footer{justify-content:space-between}header{margin-bottom:20px}h1{font-size:clamp(23px,3vw,34px);line-height:1.15;letter-spacing:-.03em;margin:4px 0}
small{font:14px Consolas,monospace;color:#85cae1}button{font:inherit;color:#c5d6e7;cursor:pointer;background:#16202e;border-radius:6px;border:1px solid #29394b;padding:7px 13px}
button:hover{border-color:#86c9ed}button[aria-pressed=true]{background:#98e6f9;color:#08141f;border-color:#98e6f9}
figure{margin:15px 0;background:#181d25;position:relative;overflow:hidden;border:1px solid #2a3848;border-radius:10px;aspect-ratio:1460/670}
img{position:absolute;width:100%;height:100%;inset:0;pointer-events:none}
input{accent-color:#98e6f9;width:min(34vw,260px)}footer,p{color:#a7bacd}p{margin-top:12px;font-size:14px}
</style><main><header><div><small>LI_PIR_FREIGHTER · LF47/09</small><h1>Дикси · контур HUD</h1></div>
<nav id="modes"><button data-mode="old">Установлен · 216</button><button data-mode="new">Новый · 658</button><button data-mode="model">Модель · LOD 0</button></nav>
</header><nav id="views"></nav><figure><img id="ship" alt="Модель с текстурами"><img id="wire" alt="Контур из CMP"></figure>
<footer><label class="mix">Модель под контуром <input type="range" min="0" max="100" value="0" id="mix"><output id="percentage">0%</output></label>
<span>Пробел переключает контуры. Стрелки меняют ракурс.</span></footer>
<p>Офлайн-проверка по двум CMP. Дальние линии видны насквозь. Ползунок нужен для сравнения с корпусом. Стекло на модели показано без игрового отражения.</p>
</main><script>
const views=VIEW_LIST, $=id=>document.getElementById(id)
let index=0,mode='new'
function show(){
  const key=views[index][0],value=$('mix').value
  $('ship').src='views/'+key+'-model.png'
  $('ship').style.opacity=mode==='model'?1:value/100
  $('wire').hidden=mode==='model'
  if(mode!=='model') $('wire').src='views/'+key+'-'+mode+'.png'
  $('mix').disabled=mode==='model'
  $('percentage').textContent=value+'%'
  for(const [i,b] of [...$('views').children].entries()) b.setAttribute('aria-pressed',i===index)
  for(const b of $('modes').children) b.setAttribute('aria-pressed',b.dataset.mode===mode)
}
views.forEach(([key,label],i)=>{
  const b=document.createElement('button')
  b.textContent=label
  b.onclick=()=>{index=i;show()}
  $('views').append(b)
})
for(const b of $('modes').children)b.onclick=()=>{mode=b.dataset.mode;show()}
$('mix').oninput=show
document.onkeydown=e=>{
  if(e.target.tagName==='INPUT')return
  if(e.key===' ')mode=mode==='old'?'new':'old'
  else if(e.key==='ArrowRight')index=(index+1)%views.length
  else if(e.key==='ArrowLeft')index=(index+views.length-1)%views.length
  else return
  e.preventDefault()
  show()
}
show()
</script></html>"""


if __name__=='__main__':
    generate()
