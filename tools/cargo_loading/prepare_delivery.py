"""Stage focused RU/EN resources and their Pythonlancer source; no DATA build or installation."""
from pathlib import Path
import ast
import hashlib
import json
import re
import sys

ROOT=Path(__file__).resolve().parents[2]
GAME=Path('D:/Games/FL_MOD')
OUT=ROOT/'out/cargo_loading/delivery/resources'
ROWS=[
    (238420, 'Контейнер отцеплён', 'Container released'),
    (238428, 'Контейнер принят. Перемещение внутрь майнера', 'Container captured. Moving inside the miner'),
    (238429, 'Груз принят. Доставлено контейнеров: %u', 'Cargo received. Containers delivered: %u'),
    (238430, 'Этот контейнер не соответствует оставшейся заявке', 'This container does not match the remaining order'),
    (238431, 'Выберите майнер и нажмите «Связь», чтобы запросить грузовые операции', 'Select the miner and press Hail to request cargo operations'),
    (238432, 'Запросить погрузку', 'Request loading'),
    (238433, 'Запросить разгрузку', 'Request unloading'),
    (238434, 'Погрузка разрешена', 'Loading authorized'),
    (238435, 'Разгрузка разрешена', 'Unloading authorized'),
    (238436, 'Можно снять контейнеров: %u', 'Containers available to remove: %u'),
    (238437, '%ls: осталось %u, принимается %u', '%ls: remaining %u, receiving %u'),
    (238438, 'Подлетите ближе для запроса грузовых операций', 'Move closer to request cargo operations'),
    (238439, 'Грузовые операции сейчас недоступны', 'Cargo operations are currently unavailable'),
    (238440, 'Свободный лимит этой операции исчерпан', 'No allowance remains for this operation'),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    relative='Assets/Pythonlancer/text/static.py'
    original=GAME/relative
    raw=original.read_bytes();text=raw.decode('utf-8');newline='\r\n' if '\r\n' in text else '\n'
    tree=ast.parse(text)
    existing={n.args[0].value for n in ast.walk(tree) if isinstance(n,ast.Call) and
              isinstance(n.func,ast.Name) and n.func.id=='Static' and isinstance(n.args[0],ast.Constant)}
    for number,ru,en in ROWS:
        row=f'    Static({number}, MS({ru!r}, {en!r})),  # CargoLoading'+newline
        if number in existing:
            text,count=re.subn(r'(?m)^    Static\('+str(number)+r',.*\r?\n',lambda _:row,text)
            assert count==1, f'Expected one simple Static row: {number}'
        else:
            text=text.replace('STATIC_NAMES = ['+newline,'STATIC_NAMES = ['+newline+row,1)
    ast.parse(text)
    files={}
    def put(relative,data):
        if isinstance(data,str):data=data.encode('utf-8')
        target=OUT/'files'/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        files[relative]=dict(before=digest(GAME/relative),after=digest(target),staged=str(target))
    put(relative,text)
    sys.path.insert(0,str(ROOT/'tools/train_courier'))
    sys.path.insert(0,str(ROOT/'tools/targeting_hud'))
    import text_resources as resources
    import stage_interface_strings as ids
    from export import sections
    from launchers import startup_inis
    # New IDs must also be free in each installed DLL, not only in the source.
    for ini in startup_inis(GAME):
        dll=next(s for k,s in sections(ini) if k=='resources')['dll'][2]
        blocks=ids.resources(GAME/'bin'/dll.replace('\\','/'))
        for number,ru,en in ROWS:
            if number in existing:continue
            block=(number&65535)//16+1
            for (kind,key,lang),data in blocks.items():
                if kind==6 and key==block:assert not ids.decode_block(data)[number%16], f'Occupied resource {number}'
    resources.RESOURCE_KEYS=[str(n) for n,ru,en in ROWS]
    resources.TEXT_IDS={str(n):n for n,ru,en in ROWS}
    resources.TEXTS={'ru':[ru for n,ru,en in ROWS],'en':[en for n,ru,en in ROWS]}
    resources.stage_localized(GAME,OUT,put,OUT/'files'/relative)
    for name in ('courier_names_en.dll','courier_names_ru.dll'):
        temp=OUT/name
        if temp.exists():temp.unlink()
    assert original.read_bytes()==raw, 'Source changed during staging'
    manifest=dict(files=files,source=str(original),ids=[n for n,ru,en in ROWS],data_written=False,installed=False)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('Prepared focused Pythonlancer source and RU/EN resources; nothing installed')


if __name__=='__main__':main()
