"""Keep the BF28 frame/mount review, source identity and lessons in Markdown."""
import json
import sys
import bw_freighter_bactrian_05 as build
import bw_freighter_bf28_forebody_04_record as registry

ROOT,OUT,SOURCE=build.ROOT,build.OUT,build.SOURCE
TOPIC=OUT.parent.parent


def docs():
    note='''# BF28 — Бактриан /05: UV рам и независимые крепления двигателей

2 декабря 2026. Офлайн-прототип на основе /04. Художественное принятие ожидается.

## Запрос и решения

Пользователь подтвердил, что локальная правка диагонального стыка /04 не решила
видимый дефект. Последняя разметка уточнила причину: рисунок рам и наклонных
поверхностей шёл горизонтально, вразнобой с геометрией. Микроскопический стык
/04 сохраняется как техническая история, но не считается успешным визуальным
исправлением. В /05 UV верхних плеч следует физической длине профиля, включая
повороты и два горба. Диагональные участки боковой рамы получают оси вдоль
подъёма/спуска, узкие возвраты — спокойный фрагмент panel256. Механические
внутренности ниш сохранены. Форма этих поверхностей не меняется.
Обрамления боковых ниш разделены на направления по биссектрисам их углов;
UV переходит на соседнюю сторону рамки чистым усовым стыком. Первый проход
с общей проекцией этих внутренних рам был недостаточен и заменён этой схемой.
У плеч длина считается отдельно для каждого профиля полосы. Проба с общей
усреднённой касательной дала лишнее искажение на повороте и была отклонена.
Маленький треугольный торец у начала уступа получает собственную плоскую UV:
три его точки на изогнутой границе нельзя схлопывать в одну линию развёртки.
Нулевые численные обрезки меньше 1e-10 площади удалены, сохранность площади
основной поверхности проверяется с допуском 1e-6. У боковых
пилонов материал стенок размещён в физическом масштабе вместо растяжки целого
прямоугольного фрагмента на короткую трапецию.

Кормовые боковые пилоны /04 были касательны наклонному корпусу — пользователь
это отклонил. Теперь их квадратные верхушки строго в плоскости YZ, нормали
портового/правого пилона соответственно −X/+X. Основание подогнано к обшивке.
Верхние кормовые и крыльевые пилоны остаются как в /04.

Изучена фактическая геометрия оригинального bw_freighter: двигатель соединён
непосредственно с корпусом ниже отдельного крыла. Старая высокая общая опора
удалена; новая скошенная опора идёт от нижнего борта к внутреннему плечу гондолы.
Крыло не является её несущей частью. Гондолы симметрично перенесены внутрь на
0.40: |X центра| 5.539 → 5.139, форма двигателей, нормали и UV сохранены.
Граница будущего отделения двигателя находится на конце опоры; сама опора —
отдельный редактируемый объект. Это заготовка конструкции, не готовая игровая
система разрушения.

## Источник, материалы и ограничения

Источник — сохранённый и проверенный bf28_bactrian_04. authoring_controls.json
побайтно сохранён. Это исторические native-контролы, не финальный rig нового
корабля. Перед native-экспортом нужно согласовать реальные HP перемещённых
двигателей; визуальные пилоны не подменяют HP. Новые MAT не создаются; общий
bw_pir_ships.mat и исходный bw_freighter.cmp проверяются по прежним хэшам.
Внешний metal не применяется. CMP, LOD, SUR и damage пока не выпускаются.
DATA, Pythonlancer и установленная игра не менялись.

## Проверки и опыт

Проверяются неизменные объекты целиком; для UV-поверхностей — границы и площадь,
для переноса двигателей — точный вектор и неизменность всех UV/нормалей/материалов.
Проверяются ненулевые UV, площади, конечные координаты, нормали, квадратность и
поперечная ориентация пилонов. Blender проверяет фактические пересечения опоры
с корпусом и двигателем и отсутствие контакта с крылом, свободные входы двигателей,
видимость решёток, профили крыши/днища и контакт пилонов с обшивкой.
Текстурированные виды обоих бортов и опор проверяются отдельно от численных тестов.
Рендер: OptiX, NVIDIA GeForce RTX 5080. Blend сохранён с текстурами и повторно открыт.

Урок: выбор доминирующей мировой оси подходит плоским полям, но не длинным рамам.
Для рам нужны собственные продольная/поперечная координаты, физическая длина
через повороты и проверка соседних фасок. Успешная проверка геометрического
контакта не подтверждает художественную целостность UV. Касательная посадка
оборудования также не универсальна: явное требование направления HP важнее.

Следующий старт — пользовательское ревью /05. Оригинальный out сохранён целиком.
Текущий редактируемый Blend и опыт зарегистрированы в локальном архиве проекта;
это не внешний backup, не commit и не push.
'''
    for path in (SOURCE/'geometry.json',SOURCE/'bw_pir_freighter_bf28.blend',OUT/'geometry.json',OUT/'authoring_controls.json'):
        note+=f'\n[{path}]({path.as_posix()}), SHA256 `{build.u.digest(path)}`.\n'
    (OUT/'README.md').write_text(note,encoding='utf8')
    labels=[('frame_rise','Рама и плечо: направление UV'),('before_frame_rise','До правки /04'),
        ('frame_rise_other','Второй борт'),('flank_repair','Боковая диагональная рама'),
        ('shoulder_close','Повороты верхнего плеча'),('aft_flank_pad','Строго боковой пилон'),
        ('engine_mount','Независимая опора двигателя'),('engine_mount_other','Опора другого борта'),
        ('engine_mount_side','Разделение крыла и двигателя'),('engine_mount_rear','Опора с кормы'),
        ('clay_engine_mount_rear','Разделение деталей без текстуры'),('native_mount','Конструкция оригинального bw_freighter'),
        ('front_quarter','Общий вид'),('rear_quarter','Корма'),('belt_side','Боковой силуэт')]
    html='''<!doctype html><meta charset="utf-8"><title>Бактриан /05</title>
<style>body{background:#20252b;color:#eee;font:18px system-ui;max-width:1600px;margin:32px auto;padding:16px}a{color:#9bcaff}img{width:100%;display:block}figure{background:#2d333b;margin:0}figcaption{padding:14px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}@media(max-width:850px){.grid{grid-template-columns:1fr}}</style>
<h1>Бактриан /05</h1><p>UV вдоль рам; боковые пилоны; отдельные опоры двигателей и перенос гондол внутрь на 0.40. Офлайн-ревью.</p>'''
    html+=f'<p><a href="bw_pir_freighter_bf28.blend">{OUT/"bw_pir_freighter_bf28.blend"}</a></p><div class="grid">'
    for name,label in labels:html+=f'<figure><img src="{name}.png"><figcaption>{label}</figcaption></figure>'
    html+='</div><p><a href="README.md">Журнал, проверки и ограничения</a></p>'
    (OUT/'index.html').write_text(html,encoding='utf8')


def register():
    registry.OUT=OUT;registry.register()
    path=ROOT/'assets/design/retained_models.json'
    data=json.loads(path.read_text('utf8'));model=next(m for m in data['models'] if m['model']=='bw_pir_freighter')
    model.update(status='active_uninstalled_bf28_bactrian_05_review',
        notes='Frame-following UV; lateral aft pads; independent hull engine supports; pods 0.40 inward. Offline review; historical controls unchanged.')
    registry.save(path,data)


def index():
    marker='**2 декабря: BF28 Бактриан /05'
    intro=f'{marker} — UV вдоль рам, боковые пилоны и независимые опоры двигателей.** Офлайн-ревью. [{OUT/"index.html"}]({(OUT/"index.html").as_posix()}).'
    for path in (TOPIC/'README.md',ROOT/'docs/ru/ship_design/README.md',ROOT/'docs/ru/design_sources.md'):
        registry.prepend(path,marker,intro)
    path=ROOT/'docs/ru/ship_design/model_work_experience.md'
    text=path.read_text('utf8');note=(OUT/'README.md').read_text('utf8')
    if '# BF28 — Бактриан /05:' not in text:path.write_text(text+'\n\n'+note,encoding='utf8')
    path=ROOT/'docs/ru/ship_design/model_review_lessons.md'
    text=path.read_text('utf8');marker='## BF28 Бактриан /05 — оси UV по раме, 2 декабря 2026'
    if marker not in text:
        text+='\n\n'+marker+'\n\nВизуальная правка диагонали /04 не принята: мелкая геометрическая коррекция не устранила мировую горизонтальную ориентацию текстуры. На рамных элементах вести UV по физическому профилю и через его повороты; на диагоналях использовать ось самой рамы. Сравнивать текстурированные крупные планы обоих бортов, а не только площадь/контакты. Сохранять механические поля ниш.\n\nКормовой боковой пилон должен иметь строго поперечную верхушку для HP, даже на наклонной обшивке: подгоняется основание. При независимом разрушении двигателя и крыла опора должна идти из корпуса к гондоле и не пересекать крыло. Изучать реальные детали native bw_freighter, а не только силуэт. Перенос прототипа двигателя требует будущего согласования native HP, не молчаливого обновления старых controls.\n'
        path.write_text(text,encoding='utf8')
    for name in ('selection.json','design_direction.json'):
        path=TOPIC/name;data=json.loads(path.read_text('utf8'))
        data.update(current_prototype=OUT.as_posix(),current_stage_notes=(OUT/'README.md').as_posix(),
            model_status='offline_bf28_bactrian_05_review',scope='Frame-aligned UV; lateral aft pads; independent hull engine mounts; engines inward 0.40.')
        if not any(row['stage']=='bf28_bactrian_05' for row in data['local_review_history']):
            data['local_review_history'].append(dict(stage='bf28_bactrian_05',date='2026-12-02',request=data['scope']))
        registry.save(path,data)


if __name__=='__main__':
    if '--register' in sys.argv:register()
    elif '--index' in sys.argv:index()
    else:docs()
