"""Archive built-in TF concept calls and make their local review gallery."""
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
ROUND = ROOT/'out/ship_design/pi_family/freighter/concepts/round_01'
ARCHIVE = ROOT/'out/ship_design/prompt_archive/pi_family/freighter/round_01'
DOC = ROOT/'docs/ru/ship_design/prompt_archive/pi_family_freighter_round_01.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_checked(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        assert sha(source)==sha(dest), f'Existing asset differs: {dest}'
    else:
        shutil.copyfile(source,dest)
    assert sha(source)==sha(dest)
    return dict(path=dest.as_posix(),sha256=sha(dest))


def write(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def main(round_name='round_01', record=None):
    global ROUND, ARCHIVE, DOC
    assert re.fullmatch(r'round_[0-9]{2}',round_name), round_name
    ROUND=ROOT/'out/ship_design/pi_family/freighter/concepts'/round_name
    ARCHIVE=ROOT/'out/ship_design/prompt_archive/pi_family/freighter'/round_name
    DOC=ROOT/'docs/ru/ship_design/prompt_archive'/f'pi_family_freighter_{round_name}.json'
    data=json.loads((ROUND/'prompts.json').read_text(encoding='utf8'))
    selected=data.get('selected_concept')
    provisional=(data.get('selection') or {}).get('status')=='selected_provisionally_by_user'
    if selected:
        assert any(row['id']==selected and row['status']=='generated' for row in data['generations'])
    if record:
        concept_id,original=record
        assert re.fullmatch(r'TF[0-9]{2}',concept_id), concept_id
        row=next(g for g in data['generations'] if g['id']==concept_id)
        assert row['status']=='prepared', 'Do not overwrite a prior generation; create a correction entry instead.'
        original=Path(original).resolve()
        assert original.is_file() and original.suffix.lower()=='.png'
        row['status']='generated'
        row['output']=dict(original_path=original.as_posix(),workspace_path=(ROUND/(concept_id+'.png')).as_posix())
    archived_refs=[]
    for ref in data['references']:
        saved=copy_checked(Path(ref['path']),ARCHIVE/'references'/f"{ref['order']:02d}_{Path(ref['path']).name}")
        archived_refs.append(dict(ref,archive=saved))
    entries=[]
    cards=[]
    review_path=ROUND/'review.json'
    review=json.loads(review_path.read_text(encoding='utf8')) if review_path.exists() else None
    for row in data['generations']:
        if row['status']!='generated':
            continue
        output=row['output']
        path=Path(output['workspace_path'])
        assert path.parent.resolve()==ROUND.resolve()
        saved=copy_checked(Path(output['original_path']),path)
        archive_output=copy_checked(path,ARCHIVE/'outputs'/path.name)
        with Image.open(path) as im:
            size=list(im.size)
            im.verify()
        output.update(sha256=saved['sha256'],size=size,archive=archive_output)
        if review and row['id'] in review['variants']:
            row['review']=dict(review['common'],**review['variants'][row['id']],scope=review['scope'])
        if selected:
            row.setdefault('review',{})['selected']=row['id']==selected
        by_path={r['path']:r for r in archived_refs}
        ordered=[dict(by_path[path],order=i+1) for i,path in enumerate(row['request']['referenced_image_paths'])]
        entries.append(dict(row,ordered_archived_references=ordered))
        if not row.get('disposition','').startswith('rejected'):
            badge=(' — ПРЕДВАРИТЕЛЬНО ВЫБРАН' if provisional else ' — ВЫБРАН') if row['id']==selected else ''
            cards.append((row.get('gallery_order',len(cards)),
                f'<article><h2>{row["id"]}{badge} — {html.escape(row["title"])}</h2>'
                f'<a href="{path.as_uri()}"><img src="{path.as_uri()}" alt="{row["id"]}: {html.escape(data.get("view_label","четыре вида"))}"></a>'
                f'<p class="path"><a href="{path.as_uri()}">{html.escape(str(path))}</a></p></article>'))
    write(ROUND/'prompts.json',data)
    history=dict(schema_version=1,family='pi_family_freighter',round=round_name,date=data['date'],
        mode='built-in image_gen',selected_concept=selected,
        status=(f'{selected} selected by user for further work' if selected else f'{len(cards)} current concept sheets awaiting user review; {len(entries)-len(cards)} rejected historical sheets retained'),
        selection=data.get('selection'),
        original_user_request=data['user_request'],generations=entries,
        interpretation=data.get('interpretation'),user_corrections=data.get('user_corrections',[]),
        preferred_prior_concept=data.get('preferred_prior_concept'),current_base_concept=data.get('current_base_concept'),
        web_research=data.get('web_research',[]),
        corrections=data.get('corrections',[]),
        notes=['Exact tool prompts and parameters retained.', 'Reference order preserved with independent archived image copies.',
               'Historical results do not imply selection.', 'No CLI/API fallback, new model, rig or game installation.'])
    write(DOC,history)
    write(ARCHIVE/'manifest.json',history)
    if review:
        write(ARCHIVE/'visual_review.json',review)
    snapshot=ARCHIVE/'history'/f'snapshot_{len(entries):02d}.json'
    if not snapshot.exists():
        write(snapshot,history)
    if selected:
        selection_snapshot=ARCHIVE/'history'/f'selection_{selected}.json'
        if not selection_snapshot.exists():
            write(selection_snapshot,history)
    source=ROUND/'prompts.json'
    page='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TF01 / TF02 — грузовик Титанов</title><style>body{max-width:1700px;margin:auto;padding:28px;background:#20252b;color:#ece8df;font:17px/1.6 system-ui}a{color:#c2dce5}img{width:100%;height:auto;display:block}article{padding:20px;margin:24px 0;background:#2a3037;border-radius:8px}h1{font-size:31px}h2{font-size:23px}.path{font:13px/1.5 monospace;overflow-wrap:anywhere}</style>
<h1>Грузовик «Титанов»: TF01 и TF02</h1><p>Два пробных концепта. Главный источник — собственные раскрытые истребители;
BW freighter задаёт грузовые пропорции, KU fighter — происхождение кабины, KU capships — поверхности.</p>
<p>TF01 — вытянутый центральный трюм и высокий киль. TF02 — широкие бортовые объёмы и низкий длинный гребень.
Передний и задний 3/4, профиль и верх показывают целый корабль в полётной позе.</p>
<p>Это ИИ-арты для выбора формы. Точное сохранение меша кабины, согласование всех проекций и зазоры механизма проверяются при моделировании. Выбор пользователя пока не сделан.</p>__CARDS__
<p>Генерация: встроенный image_gen. Точные промпты, параметры, порядок референсов и выходные файлы:</p>__PROMPTS__</html>'''
    if round_name=='round_02':
        page=page.replace('TF01 / TF02','TF03–TF07').replace('TF01 и TF02','TF03–TF07')
        page=page.replace('Два пробных концепта. Главный источник — собственные раскрытые истребители;\nBW freighter задаёт грузовые пропорции, KU fighter — происхождение кабины, KU capships — поверхности.',
            'Пять разных идей на основе корпуса TF02: плоский грузовик, два двигателя, полностью без боковых крыльев. '
            'Кабины KU freighter / KU elite, короткие вертикальные плавники или отсутствие плавников. Поверхности KU capships.')
        page=page.replace('TF01 — вытянутый центральный трюм и высокий киль. TF02 — широкие бортовые объёмы и низкий длинный гребень.\nПередний и задний 3/4, профиль и верх показывают целый корабль в полётной позе.',
            'TF03 — низкий цельный корпус; TF04 — ступенчатая продольная форма; TF05 — развитая корма с двумя плавниками; '
            'TF06 — двухуровневый трюм и нижний плавник; TF07 — два продольных грузовых объёма без плавников. '
            'Каждый лист показывает целый корабль спереди и сзади в 3/4, сбоку и сверху.')
    if 'gallery' in data:
        gallery=data['gallery']
        page=re.sub(r'<title>.*?</title>', '<title>'+html.escape(gallery['title'])+'</title>',page)
        current=(f'<h1>{html.escape(gallery["title"])}</h1>'
                 f'<p>{html.escape(gallery["intro"])}</p>'
                 f'<p>{html.escape(gallery["details"])}</p>'
                 '<p>ИИ-концепты для выбора формы. Точное совпадение геометрии во всех проекциях '
                 'и зазоры механизмов проверяются на стадии модели. Выбор пользователя пока не сделан.</p>')
        page=re.sub(r'<h1>.*?__CARDS__',current+'__CARDS__',page,flags=re.S)
    if selected:
        page=page.replace('Выбор пользователя пока не сделан.',
            f'Пользователь {"предварительно выбрал" if provisional else "выбрал"} {html.escape(selected)} для дальнейшей работы. Улучшения будут уточняться по ходу.')
    page=page.replace('__CARDS__',''.join(card for _,card in sorted(cards))).replace('__PROMPTS__',
        ''.join(f'<p class="path"><a href="{p.as_uri()}">{html.escape(str(p))}</a></p>' for p in [source,DOC]))
    (ROUND/'index.html').write_text(page,encoding='utf8')
    from urllib.parse import unquote, urlparse
    link_urls=re.findall(r'(?:href|src)="(file:[^"]+)"',page)
    assert all(Path(unquote(urlparse(s).path).lstrip('/')).exists() for s in link_urls)
    assert len(re.findall(r'<article>',page))==len(cards)
    # Validate from the permanent archive, without relying on the experimental images.
    verified=[]
    for entry in history['generations']:
        items=[entry['output']['archive']]+[r['archive'] for r in entry['ordered_archived_references']]
        for item in items:
            assert sha(Path(item['path']))==item['sha256']
            verified.append(item['path'])
    write(ROUND/'validation.json',dict(generated_images=len(cards),expected_images=data.get('expected_count',len(data['generations'])),total_generated_including_history=len(entries),rejected_historical_images=len(entries)-len(cards),permanent_assets_verified=len(set(verified)),gallery_links_checked=len(link_urls),
        prompt_count=len(entries),selected=bool(selected),selected_concept=selected,model_authored=False,installed=False))
    print(json.dumps(dict(gallery=str(ROUND/'index.html'),prompt_archive=str(DOC),
                         outputs=[x['output']['workspace_path'] for x in entries],verified_assets=len(set(verified)))))


if __name__=='__main__':
    record=(sys.argv[3],sys.argv[4]) if len(sys.argv)==5 and sys.argv[2]=='--record' else None
    main(sys.argv[1] if len(sys.argv)>1 else 'round_01',record)
